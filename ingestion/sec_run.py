"""Every SEC download of audit Phases 4 and 5, in one resumable command.

    SEC_USER_AGENT="<research name> <e-mail>" python -m ingestion.sec_run --accept-source-terms

Steps: company_tickers.json and cik-lookup-data.txt; sub.txt of every Financial Statement
Data Sets quarter; submissions (all pages) of every candidate CIK of the universe; companyfacts
of the CIKs the mapping rules can use. Files already downloaded are never requested again:
run the same command after any interruption. At most 5 requests per second; HTTP 401/403
stops at once; every file keeps 5 GiB of disk free. The identification is only sent to
sec.gov and never written or printed.
"""
import argparse
import http.client
import json
import os
from pathlib import Path
import sys
import time
import urllib.error

from ingestion import fsds, sec, security_master as sm, successors
from ingestion.core import Staging, check_file
from ingestion.disk import ensure_disk
from ingestion.download import read_json
from ingestion.normalize import verified

TICKERS = ("sec-tickers", "https://www.sec.gov/files/company_tickers.json", "sec/tickers.json.gz")
LOOKUP = ("sec-cik-lookup", "https://www.sec.gov/Archives/edgar/cik-lookup-data.txt", "sec/cik-lookup-data.txt.gz")
SUBMISSIONS = "https://data.sec.gov/submissions/"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
# Stored bytes expected for the whole run (compressed), with headroom.
EXPECTED_BYTES = 1536 * 1024**2
MAX_CONSECUTIVE_FAILURES = 10


def say(*parts):
    print(*parts, flush=True)


class Collector:
    """Documents of the versioned snapshots <prefix>-vN: read frozen ones, add what is missing.

    A new version is only started when something is missing; it hard links the previous
    version, so nothing is downloaded or stored twice.
    """
    def __init__(self, data_root, prefix, agent, seeds=()):
        self.data_root = Path(data_root)
        self.prefix = prefix
        self.agent = agent
        self.staging = None
        self.failed = []
        self.consecutive = 0
        self.downloaded = 0
        self.frozen = None
        self.pending = None  # staged but not frozen
        self.index, self.missing = {}, {}
        found = sm.snapshots(self.data_root, prefix)
        number = 0
        if found:
            self.frozen = found[-1]
            number = int(self.frozen.name.rsplit("-v", 1)[1])
            manifest, _ = verified(self.frozen)
            self.index = {e["url"]: e for e in manifest["files"]}
            self.missing = {u["url"]: u for u in manifest.get("unavailable", [])}
        self.name = f"{prefix}-v{number + 1}"
        self.seeds = {}
        for root in seeds:
            if (Path(root) / "manifest.json").is_file():
                manifest, _ = verified(Path(root))
                for e in manifest["files"]:
                    self.seeds[e["url"]] = (Path(root), e)
        if (self.data_root / "staging" / self.name).is_dir():
            self._open()

    def _open(self):
        s = Staging(self.name, dict(profile=self.prefix), self.data_root).__enter__()
        self.staging = s
        # Leftovers of a killed run are not eligible data; those files are fetched again.
        for p in s.root.rglob("*"):
            if p.is_file() and p != s.root / "manifest.json" and p.relative_to(s.root).as_posix() not in s.entries:
                p.unlink()
        self.missing.update({u["url"]: u for u in s.manifest.get("unavailable", [])})
        if self.frozen:
            for e in self.index.values():
                if e["path"] not in s.entries:
                    self._link(self.frozen, e, e["path"], self.frozen.name)

    def _link(self, root, entry, name, seed):
        target = self.staging.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        check_file(root, entry)
        os.link(root / entry["path"], target)
        self.staging.register(dict(entry, path=name, seed_snapshot=entry.get("seed_snapshot", seed)))

    def get(self, job, fetcher=sec.fetch):
        """Local path of the document, or None when unavailable (404) or failed this run."""
        source, url, name = job
        if self.staging is None:
            if url in self.index:
                return self.frozen / self.index[url]["path"]
            if url in self.missing:
                return None
            self._open()
        s = self.staging
        if name in s.entries:
            if s.entries[name]["url"] != url:
                raise ValueError("Source changed: " + name)
            return s.root / name
        if url in self.missing:
            return None
        if url in self.seeds:
            root, entry = self.seeds[url]
            self._link(root, entry, name, root.name)
            return s.root / name
        if (s.root / name).exists():
            (s.root / name).unlink()
        try:
            entry = fetcher(s.root, job, self.agent)
        except sec.SecBlocked as ex:
            s.note(blocked=dict(status=ex.status, at=ex.at, url=ex.url))
            raise
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                self.missing[url] = dict(url=url, status=404)
                s.note(unavailable=[self.missing[k] for k in sorted(self.missing)])
                say(name, "not available (404)")
                return None
            return self._fail(url, f"HTTP {ex.code}")
        except (OSError, http.client.HTTPException) as ex:
            return self._fail(url, type(ex).__name__)
        self.consecutive = 0
        self.downloaded += 1
        s.register(entry)
        say(self.name, name, entry["bytes"])
        return s.root / name

    def _fail(self, url, reason):
        self.failed.append(dict(url=url, reason=reason))
        self.consecutive += 1
        say("FAILED", url, reason)
        if self.consecutive >= MAX_CONSECUTIVE_FAILURES:
            raise IOError("Too many consecutive failures; run the same command again later")
        return None

    def root(self):
        """Directory holding the documents collected so far."""
        return self.staging.root if self.staging else self.pending or self.frozen

    def close(self, complete=True):
        """Freeze the new version if it is complete; otherwise keep it staged for the next run."""
        s = self.staging
        if s is None:
            return
        try:
            if complete and not self.failed and s.entries:
                s.freeze(set(s.entries))
                self.frozen = s.raw
                say("Frozen snapshot", self.name, len(s.entries), "files")
            else:
                self.pending = s.root
        finally:
            self.staging = None
            s.__exit__()


def collect_fsds(collector, end, opener, sleep):
    """sub.txt of every quarter. The probe quarter validates the URL and the columns first.

    Returns the quarters, other than the two latest, that were not found.
    """
    def fetcher(root, job, agent):
        return fsds.fetch(root, job, agent, opener=opener, sleep=sleep)
    wanted = fsds.quarters(end)
    recent = set(wanted[-2:])  # may not be published yet
    order = [fsds.PROBE] + [q for q in wanted if q != fsds.PROBE]
    absent = []
    for quarter in order:
        path = collector.get(fsds.job(quarter), fetcher)
        failed = bool(collector.failed)
        if path is None and not failed and quarter == fsds.PROBE:
            raise ValueError("FSDS quarter not found at the expected URL: " + quarter)
        if path is None and fsds.job(quarter)[1] in collector.missing and quarter not in recent:
            absent.append(quarter)
        if quarter == fsds.PROBE and path is not None and collector.staging:
            say("sub.txt header:", " ".join(collector.staging.entries[fsds.job(quarter)[2]]["header"]))
    return absent


def run(data_root=Path("data"), agent=None, opener=sec._open, sleep=time.sleep,
        overrides_path=sm.OVERRIDES, links_path=successors.PAIRS):
    data_root = Path(data_root)
    agent = agent or sec.user_agent()
    inputs = sm.local_inputs(data_root)
    overrides = sm.read_overrides(overrides_path)
    # Predecessor registrants of the successor pairs (protocol v3) are downloaded too.
    linked = {c for s, p, _ in successors.read_pairs(links_path) for c in (s, p)}
    ensure_disk(data_root, EXPECTED_BYTES)
    universe = inputs["universe"]
    say(f"Universe: {len(universe)} labels through {inputs['end']}")

    def sec_fetch(root, job, ua):
        return sec.fetch(root, job, ua, opener=opener, sleep=sleep)
    collectors, errors = [], []

    def collector(prefix, seeds=()):
        c = Collector(data_root, prefix, agent, seeds)
        collectors.append(c)
        return c

    try:
        say("1/4 Reference tables")
        index = collector("sec-index")
        tickers_file, lookup_file = index.get(TICKERS, sec_fetch), index.get(LOOKUP, sec_fetch)
        if tickers_file is None or lookup_file is None:
            raise IOError("Reference tables could not be downloaded; run the same command again")
        index.close()
        tickers_file = index.root() / TICKERS[2]
        lookup_file = index.root() / LOOKUP[2]

        say("2/4 Financial Statement Data Sets (large zips, deleted after sub.txt is kept)")
        history = collector("fsds")
        complete = True
        try:
            absent = collect_fsds(history, inputs["end"], opener, sleep)
            if absent:  # recorded as unavailable in the manifest; the other quarters are kept
                errors.append("FSDS quarters not found: " + " ".join(sorted(absent)))
                say(errors[-1])
        except RuntimeError:  # SEC refusal or disk floor: stop everything
            raise
        except Exception as ex:  # SIC history is optional: report it and keep going
            complete = False
            errors.append(f"FSDS incomplete: {type(ex).__name__}: {ex}")
            say(errors[-1])
        history.close(complete)

        say("3/4 Submissions of candidate CIKs")
        files = sm.fsds_paths(history.root()) if history.root() else []
        try:
            tickers, found = sm.candidate_inputs(inputs, tickers_file, lookup_file, files, overrides)
        except ValueError as ex:  # unreadable SIC history must not block the other downloads
            errors.append(f"FSDS unreadable: {ex}")
            say(errors[-1])
            tickers, found = sm.candidate_inputs(inputs, tickers_file, lookup_file, [], overrides)
        ciks = sorted({cik for v in found.values() for _, cik, _ in v} | linked)
        say(f"{len(ciks)} candidate CIKs")
        submissions = collector("sec-submissions")
        companies = {}
        for i, cik in enumerate(ciks, 1):
            main = submissions.get(("sec-submissions", f"{SUBMISSIONS}CIK{cik}.json",
                                    f"sec/submissions/CIK{cik}.json.gz"), sec_fetch)
            if main is None:
                continue
            data = read_json(main)
            pages = [submissions.get(("sec-submissions", SUBMISSIONS + n, f"sec/submissions/{n}.gz"), sec_fetch)
                     for n in sm.page_names(data, cik)]
            if all(pages):
                companies[cik] = sm.company(data, [read_json(p) for p in pages])
            if i % 100 == 0:
                say(f"  {i}/{len(ciks)}")
        submissions.close()

        say("4/4 Company facts")
        wanted = sorted(sm.facts_ciks(universe, found, companies) | linked)
        say(f"{len(wanted)} CIKs")
        facts = collector("sec-universe", seeds=[data_root / "raw/core34-v2"])
        for i, cik in enumerate(wanted, 1):
            facts.get(("sec-facts", FACTS.format(cik=cik), f"sec/facts/{cik}-facts.json.gz"), sec_fetch)
            if i % 100 == 0:
                say(f"  {i}/{len(wanted)}")
        facts.close()
    finally:
        for c in collectors:
            c.close(complete=False)

    failed = [f for c in collectors for f in c.failed]
    result = dict(complete=not failed and not errors, downloaded=sum(c.downloaded for c in collectors),
                  failed=len(failed), unavailable=sum(len(c.missing) for c in collectors), errors=errors,
                  candidate_ciks=len(ciks), facts_ciks=len(wanted))
    say(json.dumps(result, indent=2))
    say("Done." if result["complete"] else
        "INCOMPLETE: run the same command again (downloaded files are kept); if errors persist, report this output.")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--accept-source-terms", action="store_true", required=True)
    a = p.parse_args()
    try:
        result = run(a.data_root)
    except (ValueError, FileNotFoundError, FileExistsError, sec.SecBlocked, IOError, RuntimeError) as ex:
        sys.exit(f"Stopped: {ex}")
    except KeyboardInterrupt:
        sys.exit("Interrupted: run the same command again; downloaded files are kept.")
    sys.exit(0 if result["complete"] else 1)


if __name__ == "__main__":
    main()
