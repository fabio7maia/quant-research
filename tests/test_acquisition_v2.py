"""Acquisition v2 guards on synthetic inputs. No network."""
import collections
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

import duckdb
from factors.engine import TAGS
from ingestion import core, disk, sec, source_manifest
from ingestion.normalize import allowed_tags, digest, sec_tables
from ingestion.validate import validate

AGENT = "Test agent test@example.invalid"
URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json"
JOB = ("sec-facts", URL, "sec/0000000001-facts.json.gz")


class Response(io.BytesIO):
    def __init__(self, body):
        super().__init__(body)
        self.headers = {"Content-Length": str(len(body))}


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def written(self):
        return [p.read_bytes() for p in self.root.rglob("*") if p.is_file()]

    def test_gzip_round_trip_keeps_both_hashes(self):
        body = json.dumps({"cik": 1, "facts": {}}).encode()
        seen = []
        def opener(request):
            seen.append(request.get_header("User-agent"))
            return Response(body)
        entry = sec.fetch(self.root, JOB, AGENT, opener=opener)
        stored = (self.root / JOB[2]).read_bytes()
        self.assertEqual(gzip.decompress(stored), body)
        self.assertEqual(entry["sha256"], hashlib.sha256(stored).hexdigest())
        self.assertEqual(entry["bytes"], len(stored))
        self.assertEqual((entry["content_sha256"], entry["content_bytes"]), (hashlib.sha256(body).hexdigest(), len(body)))
        self.assertEqual(seen, [AGENT])

    def test_identification_is_never_written_and_403_stops(self):
        calls = []
        def refused(request):
            calls.append(1)
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)
        def fetch(root, job, agent):
            if job[0].startswith("sec-"):
                return sec.fetch(root, job, agent, opener=refused)
            path = root / job[2]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")
            return dict(path=job[2], source_id=job[0], url=job[1], sha256=hashlib.sha256(b"{}").hexdigest(), bytes=2)
        jobs = [("yahoo-chart", "https://example.invalid/a", "yahoo/A.json")]
        messages = io.StringIO()
        with patch("ingestion.core.market_jobs", return_value=jobs), contextlib.redirect_stdout(messages):
            core.acquire("market", "market", data_root=self.root, fetch=fetch, end_exclusive="2026-12-01")
            with self.assertRaises(sec.SecBlocked) as caught:
                core.acquire("core", "core", "market", AGENT, self.root, fetch, end_exclusive="2026-12-01")
        self.assertEqual(len(calls), 1)
        manifest = json.loads((self.root / "staging/core/manifest.json").read_text())
        self.assertEqual(manifest["blocked"]["status"], 403)
        self.assertTrue(manifest["blocked"]["at"])
        for data in self.written() + [str(caught.exception).encode(), messages.getvalue().encode()]:
            self.assertNotIn(b"example.invalid>", data)
            self.assertNotIn(AGENT.encode(), data)
            self.assertNotIn(b"test@", data)

    def test_identification_must_look_real_and_is_not_echoed(self):
        for value in ("", "nospace@example.invalid", "no contact here"):
            with self.assertRaises(ValueError) as caught:
                sec.user_agent({"SEC_USER_AGENT": value})
            if value:
                self.assertNotIn(value, str(caught.exception))
        self.assertEqual(sec.user_agent({"SEC_USER_AGENT": AGENT}), AGENT)

    def test_identification_stays_on_sec_gov(self):
        self.assertFalse(sec.is_sec("https://sec.gov.example.invalid/x"))
        self.assertFalse(sec.is_sec("http://www.sec.gov/x"))
        with self.assertRaises(ValueError):
            sec.fetch(self.root, ("sec-x", "https://example.invalid/x", "sec/x.json.gz"), AGENT)
        request = urllib.request.Request(URL, headers={"User-Agent": AGENT})
        with self.assertRaises(ValueError):
            sec._SecOnlyRedirects().redirect_request(request, None, 302, "Found", {}, "https://example.invalid/")

    def test_retry_after_is_honoured_then_gives_up(self):
        slept = []
        def throttled(request):
            raise urllib.error.HTTPError(request.full_url, 429, "Slow", {"Retry-After": "7"}, None)
        with self.assertRaises(urllib.error.HTTPError):
            sec.fetch(self.root, JOB, AGENT, opener=throttled, sleep=slept.append)
        self.assertEqual(slept, [7, 7])

    def test_disk_floor_aborts_before_any_request(self):
        usage = collections.namedtuple("usage", "total used free")
        calls = []
        with patch("ingestion.disk.shutil.disk_usage", return_value=usage(10, 5, disk.FLOOR)):
            with self.assertRaises(disk.DiskFloor):
                sec.fetch(self.root, JOB, AGENT, opener=calls.append)
            with self.assertRaises(disk.DiskFloor):
                core.download(self.root, ("yahoo-chart", "https://example.invalid/a", "yahoo/A.json"), "agent")
        self.assertEqual(calls, [])

    def test_allowlist_drops_other_tags_with_counts(self):
        self.assertLessEqual({("us-gaap", t) for ts in TAGS.values() for t in ts}, allowed_tags())
        fact = {"end": "2020-12-31", "val": 1, "filed": "2021-02-01", "accn": "a-1", "form": "10-K"}
        facts = {"us-gaap": {"Assets": {"units": {"USD": [fact]}}, "Goodwill": {"units": {"USD": [fact, fact]}}},
                 "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [dict(fact, accn="a-2")]}}}}
        path = self.root / "0000000001-facts.json.gz"
        with gzip.open(path, "wt") as f:
            json.dump({"cik": 1, "facts": facts}, f)
        out = self.root / "out"
        out.mkdir()
        con = duckdb.connect()
        counts, dropped = sec_tables(con, out, [path])
        self.assertEqual(counts, {"fundamental_facts_sec": 2, "sec_accessions": 2})
        self.assertEqual(dropped, {"kept_facts": 2, "dropped_facts": 2, "dropped_distinct_tags": 1})
        tags = con.execute("SELECT tag FROM read_parquet(?) ORDER BY tag", [str(out / "fundamental_facts_sec.parquet")]).fetchall()
        self.assertEqual([t for t, in tags], ["Assets", "EntityCommonStockSharesOutstanding"])
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["fundamental_facts_sec.parquet", "sec_accessions.parquet"])
        con.close()

    def test_facts_dated_after_their_filing_are_quarantined_not_dropped(self):
        fact = {"end": "2020-12-31", "val": 1, "filed": "2021-02-01", "accn": "a-1", "form": "10-K"}
        typo = dict(fact, end="2021-08-31", val=2)
        path = self.root / "0000000001-facts.json.gz"
        with gzip.open(path, "wt") as f:
            json.dump({"cik": 1, "facts": {"us-gaap": {"Assets": {"units": {"USD": [fact, typo]}}}}}, f)
        out = self.root / "out"
        out.mkdir()
        con = duckdb.connect()
        counts, _ = sec_tables(con, out, [path])
        con.close()
        self.assertEqual((counts["fundamental_facts_sec"], counts["sec_quarantined_facts"]), (1, 1))

        def report(name):
            artifacts = [{"path": p.name, "sha256": digest(p), "bytes": p.stat().st_size, "rows": counts[p.stem]}
                         for p in sorted(out.glob("*.parquet"))]
            (out / "manifest.json").write_text(json.dumps({"snapshot_id": "x", "profile": "partial", "artifacts": artifacts}))
            return validate(out, self.root / name)

        result = report("report.json")
        self.assertEqual(result["errors"], [])
        self.assertEqual([r[2] for r in result["coverage"]["sec_quarantined"]], ["2021-08-31"])
        self.assertTrue(any("quarantined" in w["check"] for w in result["warnings"] if isinstance(w, dict)))

        # The quarantine cannot hide a usable fact.
        con = duckdb.connect()
        con.execute(f"COPY (SELECT * FROM read_parquet('{out / 'fundamental_facts_sec.parquet'}')) TO '{out / 'sec_quarantined_facts.parquet'}' (FORMAT PARQUET)")
        con.close()
        counts["sec_quarantined_facts"] = 1
        self.assertEqual([e["check"] for e in report("report2.json")["errors"]],
                         ["quarantined SEC fact that is not dated after its filing"])

    def test_end_is_required(self):
        for argv, module in ((["core", "--snapshot", "x", "--accept-source-terms"], core),
                             (["download", "--snapshot", "x", "--source", "yahoo", "--accept-source-terms"], None)):
            if module is None:
                from ingestion import download as module
            errors = io.StringIO()
            with patch.object(sys, "argv", argv), contextlib.redirect_stderr(errors):
                with self.assertRaises(SystemExit):
                    module.main()
            self.assertIn("--end-exclusive", errors.getvalue())

    def test_names_profile_freezes_only_name_tables(self):
        def fetch(root, job, agent):
            path = root / job[2]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")
            return dict(path=job[2], source_id=job[0], url=job[1], sha256=hashlib.sha256(b"x").hexdigest(), bytes=1,
                        retrieved_at="2026-12-11T00:00:00Z")
        with contextlib.redirect_stdout(io.StringIO()):
            manifest = core.acquire("names", "sp500-names", data_root=self.root, fetch=fetch, end_exclusive="2026-12-01")
        self.assertEqual([e["path"] for e in manifest["files"]], ["sp500-names/perma_names_report.txt", "sp500-names/wiki_changes.csv"])
        described = source_manifest.describe_raw("names", self.root)
        self.assertEqual((described["profile"], len(described["files"])), ("sp500-names", 2))

if __name__ == "__main__":
    unittest.main()
