"""The filing document download against an in-memory sec.gov. No network."""
import contextlib
import gzip
import io
from pathlib import Path
import tempfile
import unittest

from ingestion import sec, sec_docs
from ingestion.normalize import verified
from tests.test_sec_run import FakeSec
from tests.test_security_master import AGENT

CIK = "0000000001"
ACC = "0000000001-20-000001"
OTHER = "0000000001-20-000002"
FOLDER = "https://www.sec.gov/Archives/edgar/data/1/000000000120000001/"
INDEX = f"https://www.sec.gov/Archives/edgar/data/1/{ACC}-index.html"
OTHER_INDEX = f"https://www.sec.gov/Archives/edgar/data/1/{OTHER}-index.html"


def table(rows):
    cells = "".join(
        f'<tr><td scope="row">{seq}</td><td scope="row">d</td><td scope="row"><a href="{href}">{href[-12:]}</a>'
        f' &nbsp;<span>iXBRL</span></td><td scope="row">{kind}</td><td scope="row">10</td></tr>'
        for seq, kind, href in rows)
    return ('<html><table class="tableFile" summary="Document Format Files"><tr><th scope="col">Seq</th>'
            '<th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>' + cells + "</table></html>").encode()


def path(name, accession="000000000120000001"):
    return f"/Archives/edgar/data/1/{accession}/{name}"


PAGE = table([("1", "8-K", "/ix?doc=" + path("main.htm")), ("2", "EX-2.1", path("deal.htm")),
              ("3", "EX-99.1", path("press.htm")), ("4", "EX-21.1", path("subs.htm")),
              ("5", "EX-101.SCH", path("x.xsd")), ("6", "GRAPHIC", path("logo.jpg")),
              ("&nbsp;", "&nbsp;", path("full.txt"))])
WANTED = [FOLDER + n for n in ("main.htm", "deal.htm", "press.htm")]


class FilingDocuments(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.requests = Path(temp.name) / "requests.csv"
        self.write_requests(ACC)
        self.fake = FakeSec({INDEX: PAGE, **{u: b"<p>" + u.encode() + b"</p>" for u in WANTED}})

    def write_requests(self, *accessions):
        lines = ["cik,accession,reason,label,form,filing_date,items"]
        lines += [f'{CIK},{a},r,X,8-K,2020-01-01,"2.01,9.01"' for a in accessions]
        self.requests.write_text("\n".join(lines) + "\n")

    def run_it(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = sec_docs.run(self.data, self.requests, agent=AGENT, opener=self.fake, sleep=lambda _: None)
        self.assertNotIn(AGENT, out.getvalue())
        return result

    def dry(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            return sec_docs.dry_run(self.data, self.requests), out.getvalue()

    def test_downloads_index_main_and_exhibits_and_freezes(self):
        result = self.run_it()
        self.assertTrue(result["complete"])
        self.assertEqual(self.fake.requests, [INDEX] + WANTED)
        root = self.data / "raw/sec-docs-v1"
        manifest, _ = verified(root)
        self.assertEqual(len(manifest["files"]), 4)
        with gzip.open(root / f"sec/docs/{CIK}/{ACC}/press.htm.gz") as f:
            self.assertIn(b"press.htm", f.read())
        for p in self.data.rglob("*"):
            if p.is_file():
                self.assertNotIn(AGENT.encode(), p.read_bytes())
        self.fake.requests.clear()
        self.assertTrue(self.run_it()["complete"])
        self.assertEqual(self.fake.requests, [])
        self.assertFalse((self.data / "raw/sec-docs-v2").exists())

    def test_resumes_without_requesting_staged_files(self):
        self.fake.broken = WANTED[1]
        self.assertFalse(self.run_it()["complete"])
        self.assertFalse((self.data / "raw/sec-docs-v1").exists())
        report, text = self.dry()
        self.assertEqual((report["index_pages_to_get"], report["documents_to_get"]), (0, 1))
        self.assertIn("GET " + WANTED[1], text)
        self.fake.broken = None
        self.fake.requests.clear()
        self.assertTrue(self.run_it()["complete"])
        self.assertEqual(self.fake.requests, [WANTED[1]])

    def test_refusal_stops_at_once(self):
        self.fake.refuse = WANTED[0]
        with self.assertRaises(sec.SecBlocked), contextlib.redirect_stdout(io.StringIO()):
            sec_docs.run(self.data, self.requests, agent=AGENT, opener=self.fake, sleep=lambda _: None)
        self.assertEqual(self.fake.requests, [INDEX, WANTED[0]])
        self.assertFalse((self.data / "raw/sec-docs-v1").exists())
        self.assertFalse((self.data / "staging/sec-docs-v1.lock").exists())

    def test_missing_files_are_recorded(self):
        self.write_requests(ACC, OTHER)
        del self.fake.documents[WANTED[2]]
        result = self.run_it()
        self.assertTrue(result["complete"])
        self.assertEqual(result["unavailable"], sorted([WANTED[2], OTHER_INDEX]))
        manifest, _ = verified(self.data / "raw/sec-docs-v1")
        self.assertEqual([u["url"] for u in manifest["unavailable"]], result["unavailable"])

    def test_unreadable_index_is_reported_and_not_frozen(self):
        self.fake.documents[INDEX] = b"<html>Something else</html>"
        result = self.run_it()
        self.assertFalse(result["complete"])
        self.assertEqual(result["unreadable"][0]["accession"], ACC)
        self.assertFalse((self.data / "raw/sec-docs-v1").exists())

    def test_links_outside_the_filing_folder_are_refused(self):
        item = dict(cik=CIK, accession=ACC, form="8-K")
        for href in ("https://example.invalid/a.htm", "/ix?doc=https://example.invalid/a.htm",
                     path("a.htm", "000000000120000009"), path("..")):
            with self.assertRaises(sec_docs.IndexFormat, msg=href):
                sec_docs.documents(table([("1", "8-K", href)]).decode(), item)

    def test_dry_run_needs_no_network_and_writes_nothing(self):
        report, text = self.dry()
        self.assertEqual(report["index_pages_to_get"], 1)
        self.assertIn("GET " + INDEX, text)
        self.assertFalse(self.data.exists())

    def test_malformed_request_stops(self):
        self.write_requests("bad")
        with self.assertRaises(ValueError):
            sec_docs.read_requests(self.requests)


if __name__ == "__main__":
    unittest.main()
