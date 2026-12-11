"""The SEC filing documents listed in datasets/sec_document_requests.csv, in one resumable command.

    SEC_USER_AGENT="<research name> <e-mail>" python -m ingestion.sec_docs --accept-source-terms
    python -m ingestion.sec_docs --dry-run    # no network, no identification, writes nothing

For each requested filing: the filing index page, the main document and every EX-99.* and
EX-2.* exhibit, gzip-compressed in the snapshot sec-docs-v1. Files already downloaded are never
requested again: run the same command after any interruption. At most 5 requests per second;
HTTP 401/403 stops at once; every file keeps 5 GiB of disk free. The identification is only
sent to sec.gov and never written or printed.

The snapshot is frozen only when every request was handled. A 404 is recorded in the manifest
as unavailable; an index page that cannot be read as expected keeps the snapshot in staging.
"""
import argparse
import csv
import gzip
import html.parser
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import parse_qs, urljoin, urlsplit

from ingestion import sec, security_master as sm
from ingestion.disk import ensure_disk
from ingestion.normalize import verified
from ingestion.sec_run import Collector, MAX_CONSECUTIVE_FAILURES, say

REQUESTS = Path("datasets/sec_document_requests.csv")
PREFIX = "sec-docs"
SOURCE = "sec-filing-docs"
ARCHIVES = "https://www.sec.gov/Archives/edgar/data/"
EXHIBIT = re.compile(r"EX-(99|2)(\.[0-9A-Z]+)*")
FILE_NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*")
# Stored bytes expected for the whole run (compressed), with headroom.
EXPECTED_BYTES = 300 * 1024**2


class IndexFormat(ValueError):
    """The filing index page does not look as expected."""


def read_requests(path=REQUESTS):
    """One entry per (cik, accession). A malformed row stops the run: none is dropped."""
    found = {}
    with open(path, newline="", encoding="utf-8") as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            cik, accession, form = (row.get(k) or "" for k in ("cik", "accession", "form"))
            if not (re.fullmatch(r"\d{10}", cik) and re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) and form):
                raise ValueError(f"Invalid request at line {line} of {path}")
            if found.setdefault((cik, accession), dict(cik=cik, accession=accession, form=form))["form"] != form:
                raise ValueError(f"Conflicting form at line {line} of {path}")
    if not found:
        raise ValueError(f"No requests in {path}")
    return list(found.values())


def index_job(item):
    cik, accession = item["cik"], item["accession"]
    return (SOURCE, f"{ARCHIVES}{int(cik)}/{accession}-index.html", f"sec/docs/{cik}/{accession}/filing-index.html.gz")


class _Tables(html.parser.HTMLParser):
    """Tables as rows of cells; each cell is [text, first link]."""
    def __init__(self):
        super().__init__()
        self.tables, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in ("td", "th") and self.tables and self.tables[-1]:
            self.cell = ["", None]
            self.tables[-1][-1].append(self.cell)
        elif tag == "a" and self.cell is not None and self.cell[1] is None:
            self.cell[1] = dict(attrs).get("href")

    def handle_endtag(self, tag):
        if tag in ("td", "th", "tr", "table"):
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[0] += data


def _document_url(href, page_url, accession):
    url = urljoin(page_url, href)
    parts = urlsplit(url)
    if parts.path in ("/ix", "/ixviewer/ix.html"):  # inline XBRL viewer around the document
        url = urljoin(page_url, (parse_qs(parts.query).get("doc") or [""])[0])
        parts = urlsplit(url)
    folder, _, name = parts.path.rpartition("/")
    wanted = r"/Archives/edgar/data/\d+/" + accession.replace("-", "")
    if (not sec.is_sec(url) or parts.query or not re.fullmatch(wanted, folder) or not FILE_NAME.fullmatch(name)):
        raise IndexFormat("Unexpected document link in the index of " + accession)
    return url, name


def documents(page, item):
    """Jobs for the main document and the EX-99.* and EX-2.* exhibits listed on the index page."""
    parser = _Tables()
    parser.feed(page)
    parser.close()
    rows = []
    for table in parser.tables:
        header = [c[0].strip() for c in table[0]] if table else []
        if not {"Seq", "Document", "Type"} <= set(header):
            continue
        seq, document, kind = (header.index(h) for h in ("Seq", "Document", "Type"))
        rows += [(r[seq][0].strip(), r[document][1], r[kind][0].strip().upper())
                 for r in table[1:] if len(r) == len(header)]
    if not rows:
        raise IndexFormat("No document table in the index of " + item["accession"])
    main = [r for r in rows if r[2] == item["form"].upper()] or [r for r in rows if r[0] == "1"]
    if not main or not main[0][1]:
        raise IndexFormat("No main document in the index of " + item["accession"])
    wanted = main[:1] + [r for r in rows if EXHIBIT.fullmatch(r[2])]
    jobs = {}
    page_url = index_job(item)[1]
    for _, href, kind in wanted:
        if not href:
            raise IndexFormat(f"{kind} without a link in the index of {item['accession']}")
        url, name = _document_url(href, page_url, item["accession"])
        jobs.setdefault(url, (SOURCE, url, f"sec/docs/{item['cik']}/{item['accession']}/{name}.gz"))
    return list(jobs.values())


def read_page(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        return f.read()


def run(data_root=Path("data"), requests_path=REQUESTS, agent=None, opener=sec._open, sleep=time.sleep):
    data_root = Path(data_root)
    items = read_requests(requests_path)
    agent = agent or sec.user_agent()
    ensure_disk(data_root, EXPECTED_BYTES)

    def sec_fetch(root, job, ua):
        return sec.fetch(root, job, ua, opener=opener, sleep=sleep)
    docs = Collector(data_root, PREFIX, agent)
    unreadable, consecutive, complete = [], 0, False
    try:
        say(f"{len(items)} filings requested")
        for i, item in enumerate(items, 1):
            index = docs.get(index_job(item), sec_fetch)
            if index is not None:
                try:
                    jobs = documents(read_page(index), item)
                except IndexFormat as ex:
                    unreadable.append(dict(cik=item["cik"], accession=item["accession"], reason=str(ex)))
                    say("UNREADABLE", ex)
                    consecutive += 1
                    if consecutive >= MAX_CONSECUTIVE_FAILURES:
                        raise IOError("Too many unreadable index pages in a row: the parser needs a fix")
                else:
                    consecutive = 0
                    for job in jobs:
                        docs.get(job, sec_fetch)
            if i % 25 == 0:
                say(f"  {i}/{len(items)}")
        complete = not unreadable
    finally:
        docs.close(complete)

    result = dict(complete=not docs.failed and not unreadable, filings=len(items), downloaded=docs.downloaded,
                  failed=docs.failed, unreadable=unreadable, unavailable=sorted(docs.missing))
    say(json.dumps(result, indent=2))
    say("Done." if result["complete"] else
        "INCOMPLETE: run the same command again (downloaded files are kept); if errors persist, report this output.")
    return result


def cached(data_root):
    """url -> local path and the unavailable urls, from the latest frozen and the staged version.

    Read only: takes no lock and changes nothing.
    """
    data_root = Path(data_root)
    paths, missing, number = {}, set(), 0
    roots = []
    found = sm.snapshots(data_root, PREFIX)
    if found:
        number = int(found[-1].name.rsplit("-v", 1)[1])
        roots.append((found[-1], verified(found[-1])[0]))
    staged = data_root / "staging" / f"{PREFIX}-v{number + 1}"
    if (staged / "manifest.json").is_file():
        roots.append((staged, json.loads((staged / "manifest.json").read_text())))
    for root, manifest in roots:
        paths.update({e["url"]: root / e["path"] for e in manifest["files"]})
        missing.update(u["url"] for u in manifest.get("unavailable", []))
    return paths, missing


def dry_run(data_root=Path("data"), requests_path=REQUESTS):
    """List what run() would request. No network."""
    items = read_requests(requests_path)
    paths, missing = cached(data_root)
    indexes, files, unread, unreadable = [], [], 0, []
    for item in items:
        url = index_job(item)[1]
        if url in missing:
            continue
        if url not in paths:
            indexes.append(url)
            unread += 1
            say("GET", url, f"(then the {item['form']} and its EX-99.*/EX-2.* exhibits)")
            continue
        try:
            jobs = documents(read_page(paths[url]), item)
        except IndexFormat as ex:
            unreadable.append(str(ex))
            say("UNREADABLE", ex)
            continue
        for _, document, _name in jobs:
            if document not in paths and document not in missing:
                files.append(document)
                say("GET", document)
    result = dict(filings=len(items), index_pages_to_get=len(indexes), documents_to_get=len(files),
                  filings_with_documents_not_yet_known=unread, cached=len(paths), unavailable=len(missing),
                  unreadable=len(unreadable))
    say(json.dumps(result, indent=2))
    say("Dry run: nothing was requested or written.")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--requests", type=Path, default=REQUESTS)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--accept-source-terms", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    try:
        if a.dry_run:
            dry_run(a.data_root, a.requests)
            return
        result = run(a.data_root, a.requests)
    except (ValueError, FileNotFoundError, FileExistsError, sec.SecBlocked, IOError, RuntimeError) as ex:
        sys.exit(f"Stopped: {ex}")
    except KeyboardInterrupt:
        sys.exit("Interrupted: run the same command again; downloaded files are kept.")
    sys.exit(0 if result["complete"] else 1)


if __name__ == "__main__":
    main()
