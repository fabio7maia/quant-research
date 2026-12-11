"""Protocol v3: successor registrants and the cash flow fallback. Synthetic data only."""
import collections
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

from factors import panel
from factors.engine import CFO_FALLBACK, TAGS, primary_first
from ingestion import security_master as sm, successors
from tests import pit_fixture as fixture
from tests.test_security_master import submissions
from validation import pit_build as pb
from validation.pit_data import FALLBACK, PITData

D = dt.date
NEW, OLD = "0000000002", "0000000001"


def company(cik, filings):
    return sm.company(submissions(cik, "X", filings), [])


def notice(accepted, form="8-K12B"):
    return ("n" + accepted, form, accepted[:10], "", accepted)


def accepted_date(stamp):
    return sm.acceptance_et(stamp).date()


def history(filed, values, start=2000):
    return [("Assets", None, f"{start + i}-12-31", filed, v) for i, v in enumerate(values)]


class Linking(unittest.TestCase):
    def resolve(self, new_filings, new_values, old_values=(100.0,) * 12):
        companies = {NEW: company(NEW, new_filings), OLD: company(OLD, [])}
        facts = {NEW: history(D(2015, 3, 1), new_values), OLD: history(D(2013, 3, 1), old_values)}
        return successors.resolve([(NEW, OLD, "r")], companies, facts.get, accepted_date)[0]

    def test_needs_a_notice_and_matching_comparatives(self):
        # 02:00 UTC is the previous day in New York.
        r = self.resolve([notice("2015-01-03T02:00:00.000Z")], [100.0] * 10 + [150.0] * 2)
        self.assertEqual((r["status"], r["succession_date"]), ("linked", D(2015, 1, 2)))
        self.assertEqual((r["common_periods"], r["matching_periods"]), (12, 10))
        self.assertEqual(self.resolve([], [100.0] * 12)["status"], "no_successor_notice")
        mismatch = self.resolve([notice("2015-01-02T15:00:00.000Z")], [100.0] * 9 + [150.0] * 3)
        self.assertEqual(mismatch["status"], "comparatives_do_not_match")
        few = self.resolve([notice("2015-01-02T15:00:00.000Z")], [100.0] * 9)
        self.assertEqual(few["status"], "insufficient_common_periods")
        self.assertEqual(self.resolve([notice("2009-09-01T15:00:00.000Z")], [])["status"], "notice_before_2010")

    def test_missing_documents_stay_unlinked(self):
        companies = {NEW: company(NEW, [notice("2015-01-02T15:00:00.000Z")]), OLD: None}
        r = successors.resolve([(NEW, OLD, "r")], companies, {NEW: [], OLD: None}.get, accepted_date)[0]
        self.assertEqual(r["status"], "predecessor_documents_missing")

    def test_chain_windows_by_date(self):
        links = {"3": ("2", D(2018, 4, 4)), "2": ("1", D(2016, 2, 2))}
        self.assertEqual(successors.chain("3", links), [("3", D(2018, 4, 4), None), ("2", D(2016, 2, 2), D(2018, 4, 4)),
                                                         ("1", None, D(2016, 2, 2))])
        self.assertEqual(successors.chain("9", links), [("9", None, None)])
        with self.assertRaises(ValueError):
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "p.csv"
                p.write_text("successor_cik,predecessor_cik,relationship\n1,1,x\n")
                successors.read_pairs(p)
        self.assertTrue(successors.read_pairs(Path(__file__).parents[1] / successors.PAIRS))

    def test_facts_and_history_follow_the_windows(self):
        cut = D(2020, 6, 1)
        labels_of = {NEW: [("A", cut, None)], OLD: [("A", None, cut)]}
        raw = [(cik, "Assets", "10-Q", None, D(2019, 12, 31), filed, accession, value) for cik, filed, accession, value in
               ((OLD, D(2020, 2, 3), "a", 1.0), (NEW, D(2020, 3, 3), "shell", 2.0),
                (NEW, D(2020, 7, 1), "b", 3.0), (OLD, D(2020, 8, 3), "late", 4.0))]
        counts = collections.Counter()
        rows, _ = pb.facts_rows(raw, {}, [D(2019, 1, 2)], labels_of, counts)
        self.assertEqual(sorted(r[6] for r in rows), [1.0, 3.0])
        self.assertEqual(counts["outside_successor_window"], 2)
        sectors = {OLD: [(None, "o", "o"), (dt.datetime(2019, 1, 2), "a", "a"), (dt.datetime(2020, 7, 2), "x", "x")],
                   NEW: [(None, "n", "n"), (dt.datetime(2020, 1, 2), "s", "s"), (dt.datetime(2021, 1, 2), "b", "b")]}
        events, first = pb.history_rows("A", successors.chain(NEW, {NEW: (OLD, cut)}), sectors,
                                        {OLD: {D(2019, 2, 1)}, NEW: {D(2020, 1, 1), D(2021, 2, 1)}})
        self.assertEqual([(e[1], e[3]) for e in events], [(FALLBACK, "n"), (D(2019, 1, 2), "a"), (D(2021, 1, 2), "b")])
        self.assertEqual(first, D(2019, 2, 1))


class Documents(unittest.TestCase):
    def test_factor_facts_of_a_companyfacts_document(self):
        row = dict(end="2019-12-31", filed="2020-02-03", accn="a", form="10-K", val=5)
        document = dict(cik=1, facts={"us-gaap": {"Assets": {"units": {"USD": [row]}},
                                                  "Other": {"units": {"USD": [row]}}}})
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / f"{OLD}-facts.json"
            p.write_text(json.dumps(document))
            self.assertEqual(successors.factor_facts(p), [("Assets", None, "2019-12-31", D(2020, 2, 3), 5.0)])


class CashFlowFallback(unittest.TestCase):
    def test_primary_wins_per_period_whatever_the_filing_order(self):
        quarter = (D(2019, 3, 31), D(2019, 1, 1))
        records = [(D(2019, 5, 1), *quarter, 0, 1.0), (D(2020, 5, 1), *quarter, 1, 2.0),
                   (D(2019, 8, 1), D(2019, 6, 30), D(2019, 1, 1), 1, 5.0)]
        self.assertEqual([r[4] for r in primary_first(records)], [1.0, 5.0])

    def test_dataset_and_panel_apply_it_only_in_the_corrected_mode(self):
        days = fixture.sessions()
        tables = collections.defaultdict(list)
        tables["securities"].append(("A", False))
        tables["membership_events"].append(("A", D(2015, 1, 2), D(2015, 1, 2), True))
        tables["prices"] = {t: {d: 100.0 + i for i, d in enumerate(days)} for t in ("A", "SPY", "QQQ")}
        tables["fundamental_facts"] += [
            ("A", TAGS["cfo"][0], "10-K", D(2018, 1, 1), D(2018, 12, 31), D(2019, 2, 1), 7.0),
            ("A", CFO_FALLBACK, "10-K", D(2018, 1, 1), D(2018, 12, 31), D(2019, 2, 1), 6.0),
            ("A", CFO_FALLBACK, "10-K", D(2019, 1, 1), D(2019, 12, 31), D(2020, 2, 3), 9.0),
            ("A", "NetIncomeLoss", "10-K", D(2019, 1, 1), D(2019, 12, 31), D(2020, 2, 3), 1.0),
            ("A", "OperatingIncomeLoss", "10-K", D(2019, 1, 1), D(2019, 12, 31), D(2020, 2, 3), 2.0),
            ("A", "OperatingIncomeLoss", "10-K", D(2018, 1, 1), D(2018, 12, 31), D(2019, 2, 1), 2.0),
            ("A", "Assets", "10-K", None, D(2019, 12, 31), D(2020, 2, 3), 100.0),
            ("A", "Assets", "10-K", None, D(2018, 12, 31), D(2019, 2, 1), 100.0)]
        with tempfile.TemporaryDirectory() as tmp:
            root = fixture.write(Path(tmp) / "pit", days, tables, optional=())
            i = days.index(D(2020, 3, 2))
            plain, corrected = PITData(root), PITData(root, cfo_fallback=True)
            self.assertNotIn("CashQuality", plain.features("A", i))
            self.assertAlmostEqual(corrected.features("A", i)["CashQuality"], 0.08)
            days_, prices, facts, _ = panel.load(root)
            filed, available, fallback = facts["A"]
            merged = panel.sort_records({k: available[k] + fallback[k] for k in TAGS})
            for mode, records, data in (("accepted_lt", available, plain), ("accepted_lt_fallback", merged, corrected)):
                got = panel.compute(panel.sort_records(records), prices["A"], days_, [i], mode)[days_[i]]
                self.assertEqual(got, data.features("A", i), mode)


if __name__ == "__main__":
    unittest.main()
