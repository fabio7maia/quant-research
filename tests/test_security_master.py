"""Security master rules on synthetic documents only. No network."""
import datetime as dt
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from ingestion import fsds, security_master as sm

AGENT = "Test agent test@example.invalid"
D = dt.date
HEADER = ["adsh", "cik", "name", "sic", "form", "filed", "accepted", "period", "instance"]


class Response(io.BytesIO):
    def __init__(self, body):
        super().__init__(body)
        self.headers = {"Content-Length": str(len(body))}


def sub_zip(rows, header=HEADER):
    text = "\t".join(header) + "\n" + "".join("\t".join(str(r.get(c, "")) for c in header) + "\n" for r in rows)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("sub.txt", text)
        z.writestr("num.txt", "ignored")
    return out.getvalue()


def block(filings):
    columns = list(zip(*filings)) if filings else [[]] * 5
    return dict(zip(sm.COLUMNS, [list(c) for c in columns]))


def submissions(cik, name, filings, sic="3571", former=(), pages=()):
    return dict(cik=cik, name=name, sic=sic, formerNames=[{"name": n} for n in former],
                filings={"recent": block(filings), "files": [{"name": p} for p in pages]})


def filing(accession, report, form="10-K", accepted=None):
    filed = D.fromisoformat(report) + dt.timedelta(days=40)
    return (accession, form, filed.isoformat(), report, accepted or filed.isoformat() + "T21:00:00.000Z")


class Rules(unittest.TestCase):
    def test_name_normaliser(self):
        self.assertEqual(sm.name_key("The Walt Disney Company"), sm.name_key("WALT DISNEY CO/"))
        self.assertEqual(sm.name_key("Procter & Gamble"), sm.name_key("PROCTER AND GAMBLE Co"))
        self.assertEqual(sm.name_key("U.S. Bancorp"), sm.name_key("US BANCORP \\DE\\"))
        self.assertEqual(sm.name_key("J.P. Morgan"), sm.name_key("J P MORGAN"))
        self.assertEqual(sm.name_key("Alphabet Inc. (Class A)"), "alphabet")
        self.assertEqual(sm.name_key("McDonald's"), sm.name_key("MCDONALDS CORP"))
        self.assertEqual(sm.name_key("CONAGRA FOODS INC /DE/"), "conagra foods")
        self.assertLess(sm.jaccard("Ford", "FORD MOTOR CO"), sm.THRESHOLD)
        self.assertGreaterEqual(sm.jaccard("Cardinal Health Inc", "CARDINAL HEALTH"), sm.THRESHOLD)

    def test_universe_and_independent_names(self):
        universe = sm.load_universe([("OLD", D(2000, 1, 1), D(2013, 1, 2)), ("NEW", D(2026, 12, 20), None),
                                     ("XYZ", D(2005, 1, 1), D(2015, 6, 1)), ("META", D(2013, 12, 23), None)], D(2026, 12, 9))
        self.assertEqual(sorted(universe), ["META", "XYZ"])
        wiki = [dict(date="2015-06-01", added_ticker="", added_name="", removed_ticker="XYZ", removed_name="Xyz Corp"),
                dict(date="2020-01-01", added_ticker="XYZ", added_name="Recycled Ticker Inc", removed_ticker="", removed_name=""),
                dict(date="2013-12-23", added_ticker="FB", added_name="Facebook", removed_ticker="", removed_name="")]
        names = sm.independent_names(universe, {"FB": "META"}, wiki, {})
        self.assertEqual([n for n, _ in names["XYZ"]], ["Xyz Corp"])
        self.assertEqual([n for n, _ in names["META"]], ["Facebook"])

    def test_recycled_and_suffixed_labels_skip_the_current_ticker(self):
        universe = {t: [(D(2010, 1, 1), D(2015, 1, 1))] for t in ("ABC", "ABC-201501", "DEF")}
        tickers = {"ABC": ("0000000001", "Abc"), "DEF": ("0000000002", "Def")}
        found = sm.candidates(universe, {}, tickers, {}, {}, {}, {}, {"DEF"})
        self.assertEqual([c[:2] for c in found["ABC"]], [(1, "0000000001")])
        self.assertEqual((found["ABC-201501"], found["DEF"]), ([], []))

    def test_statuses_and_reasons(self):
        span = [(D(2012, 1, 1), D(2016, 1, 1))]
        universe = {k: span for k in ("GOOD", "NAME", "LATE", "TWO", "NONE", "OVR", "BADOVR")}
        names = {k: [("Good Company", "wiki_changes")] for k in universe if k != "NONE"}
        companies = {c: sm.company(submissions(c, n, [filing("a" + c, r)]), []) for c, n, r in (
            ("0000000001", "Good Co", "2013-12-31"), ("0000000002", "Other Business", "2013-12-31"),
            ("0000000003", "Good Co", "2019-12-31"), ("0000000004", "Good", "2014-12-31"))}
        found = {"GOOD": [(2, "0000000001", "e")], "NAME": [(2, "0000000002", "e")], "LATE": [(2, "0000000003", "e")],
                 "TWO": [(2, "0000000001", "e"), (2, "0000000004", "e")], "NONE": [],
                 "OVR": [(0, "0000000002", "url")], "BADOVR": [(0, "0000000003", "url")]}
        r = sm.map_labels(universe, names, {}, found, companies, {})
        self.assertEqual((r["GOOD"]["status"], r["GOOD"]["method"], r["GOOD"]["cik"]), ("verified_auto", "name_match", "0000000001"))
        self.assertEqual((r["NAME"]["status"], r["NAME"]["reason"], r["NAME"]["cik"]), ("ambiguous", "name_mismatch", ""))
        self.assertEqual(r["LATE"]["reason"], "no_periodic_report_in_membership")
        self.assertEqual(r["TWO"]["reason"], "multiple_verified_candidates")
        self.assertEqual((r["NONE"]["status"], r["NONE"]["reason"]), ("unmapped", "no_independent_name"))
        self.assertEqual(r["OVR"]["status"], "verified_manual")
        self.assertIn("override_name_differs", r["OVR"]["notes"])
        self.assertEqual(r["BADOVR"]["reason"], "override_failed_filing_check")

    def test_current_ticker_wins_over_predecessor_and_gap_is_noted(self):
        universe = {"GOOG": [(D(2006, 1, 1), None)]}
        companies = {c: sm.company(submissions(c, n, [filing("a" + c, r)]), []) for c, n, r in (
            ("0000000002", "Alphabet Inc.", "2016-12-31"), ("0000000001", "GOOGLE INC.", "2013-12-31"))}
        found = {"GOOG": [(1, "0000000002", "t"), (2, "0000000001", "n")]}
        r = sm.map_labels(universe, {"GOOG": [("Google", "wiki_changes")]}, {"GOOG": ("0000000002", "Alphabet Inc.")},
                          found, companies, {})["GOOG"]
        self.assertEqual(r["cik"], "0000000002")
        self.assertIn("other_verified_candidates=0000000001", r["notes"])
        self.assertTrue(any(n.startswith("periodic_reports_start_after_membership") for n in r["notes"]))

    def test_multi_class_keeps_the_longest_label_only_on_overlap(self):
        universe = {"GOOG": [(D(2014, 1, 1), None)], "GOOGL": [(D(2006, 1, 1), None)],
                    "OLDX": [(D(2010, 1, 1), D(2013, 6, 1))], "NEWX": [(D(2013, 6, 1), None)]}
        records = {k: dict(cik="1" if k.startswith("GOOG") else "2") for k in universe}
        sm.flag_duplicate_classes(universe, records)
        self.assertEqual({k: v["duplicate_issuer_class"] for k, v in records.items()},
                         {"GOOG": "GOOGL", "GOOGL": "", "OLDX": "", "NEWX": ""})

    def test_acceptance_time_is_converted_to_new_york(self):
        self.assertEqual(sm.acceptance_et("2024-01-02T22:31:00.000Z"), dt.datetime(2024, 1, 2, 17, 31))
        self.assertEqual(sm.acceptance_et("2024-07-02T02:00:00.000Z"), dt.datetime(2024, 7, 1, 22, 0))
        with self.assertRaises(ValueError):
            sm.acceptance_et("2024-01-02T22:31:00")
        cross = sm.agreement({"a": "2024-01-02T22:31:12.000Z", "b": "2024-07-02T02:00:00.000Z"},
                             {"a": dt.datetime(2024, 1, 2, 17, 31), "b": dt.datetime(2024, 7, 1, 22, 0)})
        self.assertEqual((cross["matched"], cross["share_as_utc"], cross["share_as_new_york"]), (2, 1.0, 0.0))

    def test_overrides_require_an_edgar_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "o.csv"
            p.write_text("label,cik,evidence_url,note\nABC,12,https://example.invalid/x,n\n")
            with self.assertRaisesRegex(ValueError, "EDGAR"):
                sm.read_overrides(p)
            p.write_text("label,cik,evidence_url,note\nABC,12,https://www.sec.gov/cgi-bin/browse-edgar?CIK=12,n\n")
            self.assertEqual(sm.read_overrides(p)["ABC"][0], "0000000012")
        reviewed = sm.read_overrides(Path(__file__).parents[1] / sm.OVERRIDES)
        self.assertTrue(reviewed)
        self.assertTrue(all(note for _, _, note in reviewed.values()))

    def test_fsds_sub_parser_and_columns(self):
        self.assertEqual(fsds.quarters("2009-07-01"), ["2009q1", "2009q2", "2009q3"])
        with tempfile.TemporaryDirectory() as tmp:
            row = dict(adsh="x-1", cik="12", name='A "quoted" name', sic="3571", form="10-K", filed="20240102",
                       accepted="2024-01-02 17:31:00.0", period="20231231", instance="abc-20231231.xml")
            body = sub_zip([row])
            entry = fsds.fetch(tmp, fsds.job("2024q1"), AGENT, opener=lambda r: Response(body), sleep=lambda s: None)
            self.assertEqual(entry["zip_sha256"], hashlib.sha256(body).hexdigest())
            self.assertEqual(list(fsds.rows(Path(tmp) / entry["path"])), [{k: row[k] for k in HEADER}])
            self.assertEqual([p.name for p in Path(tmp).rglob("*") if p.is_file()], ["2024q1-sub.txt.gz"])
            self.assertEqual(sm.instance_prefixes([row], {"abc"})["abc"], {"0000000012": [D(2023, 12, 31)]})
            bad = sub_zip([row], header=["adsh", "cik"])
            with self.assertRaisesRegex(ValueError, "missing"):
                fsds.fetch(tmp, fsds.job("2024q2"), AGENT, opener=lambda r: Response(bad), sleep=lambda s: None)
            self.assertEqual([p.name for p in Path(tmp).rglob("*") if p.is_file()], ["2024q1-sub.txt.gz"])


if __name__ == "__main__":
    unittest.main()
