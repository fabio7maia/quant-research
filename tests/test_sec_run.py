"""The SEC acquisition run against an in-memory sec.gov. No network."""
import contextlib
import csv
import datetime as dt
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
import zipfile

import duckdb
from ingestion import fsds, sec, sec_run, security_master as sm
from ingestion.normalize import digest, verified
from tests.test_security_master import AGENT, D, Response, block, filing, sub_zip, submissions


class FakeSec:
    """In-memory sec.gov: URL -> bytes, everything else 404."""
    def __init__(self, documents):
        self.documents = documents
        self.requests = []
        self.refuse = None
        self.broken = None

    def __call__(self, request):
        url = request.full_url
        assert request.get_header("User-agent") == AGENT and sec.is_sec(url)
        self.requests.append(url)
        if url == self.refuse:
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        if url == self.broken:
            raise urllib.error.URLError("reset")
        if url not in self.documents:
            raise urllib.error.HTTPError(url, 404, "Not found", {}, None)
        return Response(self.documents[url])


def snapshot(data, name, profile, files, **extra):
    root = data / "raw" / name
    entries = []
    for path, body, url in files:
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
        entries.append(dict(path=path, source_id="synthetic", url=url or "https://example.invalid/" + path,
                            sha256=digest(p), bytes=len(body), retrieved_at="2026-12-11T00:00:00Z"))
    (root / "manifest.json").write_text(json.dumps(dict(snapshot_id=name, profile=profile, status="reconstructed",
                                                        created_at="x", completed_at="x", files=entries, **extra)))


def facts_body(cik, accessions):
    observations = [dict(end="2013-12-31", filed="2014-02-09", accn=a, form="10-K", val=1) for a in accessions]
    return json.dumps(dict(cik=int(cik), facts={"us-gaap": {"Assets": {"units": {"USD": observations}}}})).encode()


class AcquisitionRun(unittest.TestCase):
    ACME, GONE, HELD = "0000000001", "0000000002", "0000000003"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.root = Path(temp.name)
        self.make_local_inputs()
        self.documents = self.make_documents()

    def make_local_inputs(self):
        sp = self.root / "build"
        sp.mkdir()
        con = duckdb.connect()
        con.execute("CREATE TABLE m (ticker VARCHAR, start TIMESTAMP, \"end\" TIMESTAMP)")
        con.executemany("INSERT INTO m VALUES (?,?,?)", [
            ("ACME", "2010-01-01", None), ("GONE", "2010-01-01", "2016-01-01"), ("LOST", "2010-01-01", "2014-01-01"),
            ("HELD", "2010-01-01", None)])
        con.execute(f"COPY m TO '{sp / 'm.parquet'}' (FORMAT PARQUET)")
        prices = self.data / "normalized/sp500-v1/daily_prices_sp500.parquet"
        prices.parent.mkdir(parents=True)
        con.execute("CREATE TABLE p (date DATE, ticker VARCHAR, adj_close DOUBLE)")
        con.executemany("INSERT INTO p VALUES (?,?,?)", [(D(2013, 1, 2), t, 1.0) for t in ("SPY", "ACME", "GONE")])
        con.execute(f"COPY p TO '{prices}' (FORMAT PARQUET)")
        con.close()
        sic = io.BytesIO()
        with zipfile.ZipFile(sic, "w") as z:
            z.writestr("Siccodes.txt", " 3 HiTec  Business Equipment\n          3570-3579\n")
        snapshot(self.data, "sp500-v1", "sp500", [
            ("sp500/membership_intervals.parquet", (sp / "m.parquet").read_bytes(), None),
            ("sp500/renames.csv", b"old,new\n", None), ("sp500/recycled_tickers.csv", b"ticker,left,px_start\n", None),
            ("sp500-repo/perma_ids.csv", b"label,permaTicker,company,delisted,note\n", None),
            ("french/Siccodes5.zip", sic.getvalue(), None), ("french/Siccodes12.zip", sic.getvalue(), None)],
            end_exclusive="2026-12-10")
        wiki = (b"date,added_ticker,added_name,removed_ticker,removed_name,reason\n"
                b"2016-01-01,,,GONE,Gone Industries,x\n")
        snapshot(self.data, "names-v1", "sp500-names", [
            ("sp500-names/wiki_changes.csv", wiki, None), ("sp500-names/perma_names_report.txt", b"report\n", None)])
        snapshot(self.data, "core34-v2", "core", [
            ("sec/held-facts.json.gz", gzip.compress(facts_body(self.HELD, ["h1"])), sec_run.FACTS.format(cik=self.HELD))])

    def make_documents(self):
        docs = {
            sec_run.TICKERS[1]: json.dumps({"0": dict(cik_str=1, ticker="ACME", title="Acme Corp"),
                                            "1": dict(cik_str=3, ticker="HELD", title="Held Inc")}).encode(),
            sec_run.LOOKUP[1]: b"GONE INDUSTRIES INC:0000000002:\nUNRELATED CO:0000000009:\n",
            sec_run.SUBMISSIONS + f"CIK{self.ACME}.json": json.dumps(submissions(
                self.ACME, "Acme Corp", [filing("a2", "2020-12-31")], pages=[f"CIK{self.ACME}-submissions-001.json"])).encode(),
            sec_run.SUBMISSIONS + f"CIK{self.ACME}-submissions-001.json": json.dumps(block([filing("a1", "2013-12-31")])).encode(),
            sec_run.SUBMISSIONS + f"CIK{self.GONE}.json": json.dumps(submissions(
                self.GONE, "Gone Industries Inc", [filing("g1", "2013-12-31")], sic="")).encode(),
            sec_run.SUBMISSIONS + f"CIK{self.HELD}.json": json.dumps(submissions(
                self.HELD, "Held Inc", [filing("h1", "2013-12-31")])).encode(),
            sec_run.FACTS.format(cik=self.ACME): facts_body(self.ACME, ["a1", "a9"]),
        }
        sub = [dict(adsh="a1", cik="1", sic="3571", form="10-K", filed="20140209", accepted="2014-02-09 16:00:00.0",
                    period="20131231", instance="acme-20131231.xml")]
        for q in fsds.quarters("2026-12-09")[:-1]:  # the last quarter is not published
            docs[fsds.job(q)[1]] = sub_zip(sub if q == "2014q1" else [])
        return docs

    def acquire(self, server):
        messages = io.StringIO()
        original = sec.MIN_INTERVAL
        sec.MIN_INTERVAL = 0
        try:
            with contextlib.redirect_stdout(messages):
                result = sec_run.run(self.data, AGENT, opener=server, sleep=lambda s: None,
                                     overrides_path=self.overrides(), links_path=self.links())
        finally:
            sec.MIN_INTERVAL = original
            self.assertNotIn(AGENT, messages.getvalue())
            for p in self.root.rglob("*"):
                if p.is_file():
                    self.assertNotIn(AGENT.encode(), p.read_bytes(), p.name)
        return result

    def links(self):
        p = self.root / "links.csv"
        if not p.exists():
            p.write_text("successor_cik,predecessor_cik,relationship\n")
        return p

    def overrides(self):
        p = self.root / "overrides.csv"
        if not p.exists():
            p.write_text("label,cik,evidence_url,note\n")
        return p

    def test_full_run_build_and_no_second_download(self):
        server = FakeSec(self.documents)
        result = self.acquire(server)
        self.assertTrue(result["complete"], result)
        self.assertEqual((result["candidate_ciks"], result["facts_ciks"]), (3, 3))
        self.assertEqual(len(server.requests), len(set(server.requests)))
        self.assertNotIn(sec_run.FACTS.format(cik=self.HELD), server.requests)  # reused from core34-v2
        for name in ("sec-index-v1", "fsds-v1", "sec-submissions-v1", "sec-universe-v1"):
            verified(self.data / "raw" / name)
        self.assertFalse(list((self.data / "staging").iterdir()))
        again = FakeSec(self.documents)
        self.assertTrue(self.acquire(again)["complete"])
        self.assertEqual(again.requests, [])
        summary = sm.build(self.data, self.data / "derived/sm", self.root / "results", self.overrides(), self.links())
        with (self.root / "results/security_master_v1.csv").open() as f:
            rows = {r["label"]: r for r in csv.DictReader(f)}
        self.assertEqual(sorted(rows), ["ACME", "GONE", "HELD", "LOST", "QQQ", "SPY"])
        self.assertEqual((rows["ACME"]["status"], rows["ACME"]["method"], rows["ACME"]["sic_source"]),
                         ("verified_auto", "current_ticker", "fsds"))
        self.assertEqual((rows["GONE"]["method"], rows["GONE"]["sic_source"]), ("name_match", "none"))
        self.assertEqual((rows["LOST"]["status"], rows["LOST"]["reason"]), ("unmapped", "no_independent_name"))
        self.assertEqual(rows["ACME"]["acceptance_coverage"], "0.5")  # a9 has no acceptance time
        self.assertEqual(rows["HELD"]["sic_source"], "current_sic_fallback")
        self.assertEqual(rows["GONE"]["notes"], "no_companyfacts")
        self.assertEqual(summary["acceptance"]["periodic_accessions"], 3)
        self.assertEqual(summary["status"], {"unmapped": 1, "verified_auto": 3})
        con = duckdb.connect()
        events = con.execute("SELECT cik,sic,ff5,source FROM read_parquet(?) WHERE source='fsds'",
                             [str(self.data / "derived/sm/sector_events.parquet")]).fetchall()
        con.close()
        self.assertEqual(events, [(self.ACME, 3571, "HiTec", "fsds")])

    def test_interrupted_run_resumes_without_repeating(self):
        page = sec_run.SUBMISSIONS + f"CIK{self.ACME}-submissions-001.json"
        server = FakeSec(self.documents)
        server.broken = page
        result = self.acquire(server)
        self.assertEqual((result["complete"], result["failed"]), (False, 1))
        self.assertTrue((self.data / "staging/sec-submissions-v1").is_dir())
        self.assertFalse(list((self.data / "staging").glob("*.lock")))
        again = FakeSec(self.documents)
        self.assertTrue(self.acquire(again)["complete"])
        self.assertEqual(again.requests[0], page)
        self.assertTrue(set(again.requests) <= {page, sec_run.FACTS.format(cik=self.ACME)})
        self.assertFalse(list((self.data / "staging").iterdir()))

    def test_refusal_stops_at_once_and_is_recorded(self):
        server = FakeSec(self.documents)
        server.refuse = sec_run.SUBMISSIONS + f"CIK{self.ACME}.json"
        with self.assertRaises(sec.SecBlocked):
            self.acquire(server)
        self.assertEqual(server.requests[-1], server.refuse)
        self.assertEqual(server.requests.count(server.refuse), 1)
        manifest = json.loads((self.data / "staging/sec-submissions-v1/manifest.json").read_text())
        self.assertEqual(manifest["blocked"]["status"], 403)
        self.assertFalse(list((self.data / "staging").glob("*.lock")))

    def test_a_later_override_downloads_only_what_is_new(self):
        self.acquire(FakeSec(self.documents))
        new = "0000000007"
        self.documents[sec_run.SUBMISSIONS + f"CIK{new}.json"] = json.dumps(submissions(
            new, "Lost Co", [filing("l1", "2013-06-30")])).encode()
        self.documents[sec_run.FACTS.format(cik=new)] = facts_body(new, ["l1"])
        self.overrides().write_text("label,cik,evidence_url,note\nLOST,7,https://www.sec.gov/cgi-bin/browse-edgar?CIK=7,n\n")
        server = FakeSec(self.documents)
        self.assertTrue(self.acquire(server)["complete"])
        self.assertEqual(server.requests, [sec_run.SUBMISSIONS + f"CIK{new}.json", sec_run.FACTS.format(cik=new)])
        verified(self.data / "raw/sec-universe-v2")

    def test_a_missing_old_quarter_is_reported_and_the_others_are_kept(self):
        del self.documents[fsds.job("2012q3")[1]]
        result = self.acquire(FakeSec(self.documents))
        self.assertEqual((result["complete"], result["errors"]), (False, ["FSDS quarters not found: 2012q3"]))
        verified(self.data / "raw/fsds-v1")
        self.assertEqual(sm.unavailable_quarters(self.data / "raw/fsds-v1"), ["2012q3", "2026q4"])

    def test_wrong_fsds_url_is_reported_and_the_rest_still_runs(self):
        documents = {k: v for k, v in self.documents.items() if "financial-statement" not in k}
        result = self.acquire(FakeSec(documents))
        self.assertFalse(result["complete"])
        self.assertIn("FSDS", result["errors"][0])
        verified(self.data / "raw/sec-universe-v1")


if __name__ == "__main__":
    unittest.main()
