"""Integrity scan rules on synthetic values only; no data/ needed."""
import csv
import datetime as dt
import io
import json
import tempfile
import unittest
from pathlib import Path

import duckdb

from tests.pit_fixture import sessions
from validation import data_integrity as di
from validation.pit_data import FALLBACK
from validation.ranking_ic import forward_return

D = dt.date
DAYS = sessions(D(2012, 11, 1), D(2014, 12, 31))
OLD = D(2012, 11, 15)
JUMP = D(2013, 3, 4)


def quote(label, date, previous_adj, adj, **extra):
    previous = DAYS[DAYS.index(date) - 1]
    row = dict(label=label, date=date, close=adj, adj=adj, volume=500.0, dividend=0.0, split=0.0, source="yahoo",
               previous_adj=previous_adj, previous_close=previous_adj, previous_date=previous,
               previous_source="yahoo", later_adj=adj, median_volume=100.0)
    row.update(extra)
    return row


def filing(cik, accession, accepted, items, form="8-K"):
    return dict(cik=cik, accession=accession, form=form, filed=accepted.isoformat(), accepted=accepted, items=items)


def data():
    """AAA: moves and fallback sector. BBB: acquired. SPN: spin-off. MRNA: unexplained jump."""
    names = ("AAA", "BBB", "SPN", "MRNA")
    universe = {t: [(D(2000, 1, 1), None)] for t in names}
    priced = {t: set(DAYS) for t in names}
    settled = D(2013, 7, 1)
    priced["BBB"] = {d for d in DAYS if d < settled}
    priced["AAA"] = set(DAYS) - {D(2013, 9, 2)}
    last = max(priced["BBB"])
    ex = D(2013, 4, 1)
    ciks = {"AAA": "1", "BBB": "2", "SPN": "3", "MRNA": "4"}
    return dict(
        sessions=DAYS, universe=universe, priced=priced,
        members={t: [(D(2000, 1, 1), D(2000, 1, 1), True)] for t in names},
        sectors={t: [(FALLBACK, FALLBACK, "Cnsmr", "NoDur")] for t in names},
        identity={t: (c, "verified_auto") for t, c in ciks.items()}, exclusions={}, links={},
        moves=[quote("AAA", OLD, 10.0, 14.0), quote("AAA", JUMP, 10.0, 5.0, later_adj=9.5),
               quote("MRNA", JUMP, 60.0, 170.0)],
        splits=[dict(quote("SPN", D(2013, 5, 2), 100.0, 50.0, split=2.0, source="tiingo")),
                dict(quote("AAA", OLD, 50.0, 50.0, split=2.0))],
        quotes={("BBB", last): quote("BBB", last, 20.0, 20.0), ("SPN", ex): quote("SPN", ex, 100.0, 95.0, dividend=5.0)},
        spinoffs=[dict(ticker="SPN", ex_date=ex.isoformat(), parent_prev_close="100", parent_close="90",
                       parent_shares="1", spinco="NEW", ratio="0.5", spinco_close="10", cash="", note="")],
        override_days=set(), yahoo={}, f17=[], halts=[("AAA", D(2013, 9, 2))], terminal={"BBB": (settled, 20.0)},
        no_trade={("AAA", D(2013, 9, 2))}, exit_gaps={},
        notes={"BBB": ["series_end.csv: $14.50 cash + 1 NEWCO share per share"]},
        filings={"2": [filing("2", "0002-13-1", last, "2.01,3.01")],
                 "4": [filing("4", "0004-13-1", D(2013, 3, 20), "8.01")]},
        fundamentals=dict(facts=0), coverage_by_name=[], successor_review=[])


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


class Rules(unittest.TestCase):
    def test_split_basis(self):
        self.assertEqual(di.split_basis(2.0, 100.0, 50.5), "raw")
        self.assertEqual(di.split_basis(2.0, 50.0, 50.5), "adjusted")
        self.assertEqual(di.split_basis(0.125, 10.0, 81.0), "raw")
        self.assertEqual(di.split_basis(1.05, 100.0, 100.0), "indeterminate")
        self.assertEqual(di.split_basis(2.0, 100.0, 150.0), "indeterminate")

    def test_only_yahoo_closes_are_unadjusted_for_later_splits(self):
        splits = [(D(2014, 1, 2), 4.0, "yahoo"), (D(2012, 1, 3), 2.0, "yahoo")]
        self.assertEqual(di.raw_close(25.0, "yahoo", D(2013, 1, 2), splits), 100.0)
        self.assertEqual(di.raw_close(25.0, "tiingo", D(2013, 1, 2), splits), 25.0)

    def test_membership_end_is_exclusive(self):
        spans = [(D(2013, 1, 2), D(2013, 2, 1))]
        self.assertEqual([di.inside(d, spans) for d in (D(2013, 1, 2), D(2013, 2, 1))], [True, False])

    def test_move_class_needs_an_action_that_can_explain_the_move(self):
        self.assertEqual(di.move_class(["split"], None, True, []), "booked_action")
        self.assertEqual(di.move_class(["dividend"], 0.2, False, []), "booked_action")
        self.assertEqual(di.move_class(["dividend"], 0.01, True, []), "second_source_agrees")
        self.assertEqual(di.move_class(["dividend"], 0.01, None, [1]), "filing_same_day")
        self.assertEqual(di.move_class([], None, False, []), "needs_external_check")

    def test_deal_class(self):
        self.assertEqual(di.deal_class(["$62.93 + 0.6019 ACE per share"], False), "mixed")
        self.assertEqual(di.deal_class(["each share became 1.282 DowDuPont"], False), "stock")
        self.assertEqual(di.deal_class(["last day before the buyout closed"], False), "cash")
        self.assertEqual(di.deal_class(["merger completed"], False), "unknown")
        self.assertEqual(di.deal_class([], True), "bankruptcy")

    def test_forward_status_matches_ranking_ic_and_has_no_value(self):
        days = sessions(D(2012, 1, 2), D(2016, 12, 30))
        entry = D(2013, 1, 2)
        end = D(2014, 1, 2)
        full = {d: 10.0 for d in days}
        cases = [(full, None, entry), (full, (D(2013, 6, 3), 5.0), entry),
                 ({d: v for d, v in full.items() if d < end}, None, entry),
                 ({d: v for d, v in full.items() if d != entry}, None, entry), (full, None, D(2016, 6, 1))]
        seen = set()
        for prices, terminal, start in cases:
            status, _ = di.forward_status(days, set(prices), terminal[0] if terminal else None, start)
            self.assertEqual(status, forward_return(days, prices, terminal, start, 12)[1])
            seen.add(status)
        self.assertEqual(seen, {"priced", "settlement", "last_price", "no_entry_price", "horizon_beyond_data"})


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public, cls.local, cls.requests = di.analyze(data())
        cls.summary = json.loads(cls.public["summary.json"])

    def test_pre_2013_rows_stay_local_and_only_counts_are_public(self):
        self.assertEqual([r["date"] for r in rows(self.public["extreme_moves.csv"])], [JUMP.isoformat()] * 2)
        self.assertEqual([r["date"] for r in rows(self.local["extreme_moves_pre2013.csv"])], [OLD.isoformat()])
        self.assertEqual(self.summary["extreme_moves"]["years_1995_2012"]["over_25pct"], 1)
        for name, text in self.public.items():
            self.assertNotIn(OLD.isoformat(), text, name)

    def test_extreme_move_flags(self):
        moves = {r["label"]: r for r in rows(self.public["extreme_moves.csv"])}
        self.assertEqual((moves["AAA"]["return_pct"], moves["AAA"]["reverted_within_5_sessions"]), ("-50.0", "yes"))
        self.assertEqual(moves["MRNA"]["class"], "needs_external_check")
        self.assertEqual(moves["MRNA"]["volume_to_63d_median"], "5.0")

    def test_unpriced_sessions(self):
        found = {(r["label"], r["class"]): r for r in rows(self.public["unpriced_member_sessions.csv"])}
        self.assertEqual(found[("AAA", "no_trade_days")]["sessions"], "1")
        self.assertIn(("BBB", "after_series_end"), found)

    def test_settlement_and_requests(self):
        self.assertFalse(set(di.PRICE_LEVEL_FIELDS) & set(rows(self.public["settlements.csv"])[0]))
        (row,) = rows(self.local["settlements_levels.csv"])
        self.assertEqual((row["label"], row["kind"], row["proposed_class"]), ("BBB", "series_end", "mixed"))
        self.assertIn("0002-13-1", row["eight_k"])
        self.assertEqual([(r["cik"], r["accession"]) for r in rows(self.requests)], [("2", "0002-13-1")])

    def test_spinoff_does_not_count_the_booked_distribution_twice(self):
        (row,) = rows(self.public["spinoff_consistency.csv"])
        self.assertEqual((row["holder_return_pct"], row["consistent"], row["dividend_in_holder_return"]),
                         ("-5.0", "yes", "no"))

    def test_sector_fallback_and_forward_status(self):
        self.assertEqual(self.summary["sector_fallback"]["labels_with_a_fallback_row"], 4)
        self.assertEqual(len(rows(self.public["sector_fallback.csv"])), 4)
        forward = json.loads(self.public["forward_status.json"])
        self.assertEqual(forward["unexplained"], 0)
        self.assertEqual(sum(forward["by_status"].values()), forward["member_dates"])
        self.assertIn("settled_at_entry", {e["reason"] for e in forward["exceptions"]})
        self.assertFalse(any("return" in k for e in forward["exceptions"] for k in e))

    def test_output_is_deterministic(self):
        self.assertEqual(di.analyze(data()), (self.public, self.local, self.requests))

    def test_check_reports_missing_and_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = di.targets(self.public, self.requests, Path(tmp) / "out", Path(tmp) / "requests.csv")
            self.assertEqual(len(di.differences(files)), len(files))
            di.write(files)
            self.assertEqual(di.differences(files), [])
            (Path(tmp) / "requests.csv").write_text("changed\n")
            self.assertEqual(di.differences(files), [str(Path(tmp) / "requests.csv")])


class Inputs(unittest.TestCase):
    def test_missing_data_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FileNotFoundError):
            di.load(Path(tmp))

    def test_fundamentals_availability(self):
        with tempfile.TemporaryDirectory() as tmp:
            con = duckdb.connect()
            con.execute(f"""COPY (SELECT * FROM (VALUES ('A','10-K', DATE '2013-02-28', DATE '2012-12-31', DATE '2013-03-01'),
                ('A','10-K/A', DATE '2013-04-01', DATE '2012-12-31', DATE '2013-04-01'))
                t(security_id,form,available_date,period_end,filed_date)) TO '{tmp}/fundamental_facts.parquet'""")
            con.execute(f"""COPY (SELECT * FROM (VALUES ('1','10-K', DATE '2013-03-01', TIMESTAMP '2013-02-28 18:00:00'),
                ('1','10-K/A', DATE '2013-04-01', TIMESTAMP '2013-04-01 09:00:00'))
                t(cik,form,filed,acceptance_datetime_et)) TO '{tmp}/acceptance.parquet'""")
            out = di.fundamentals_availability(con, Path(tmp), Path(tmp) / "acceptance.parquet", {"1"})
        self.assertEqual((out["available_before_period_end"], out["available_before_filed_date"]), (0, 1))
        self.assertEqual(out["explanation"]["of_which_accepted_before_17_30_on_a_weekday"], 0)
        self.assertEqual(out["amended_filings_since_2013_of_mapped_ciks"], {"10-K/A": 1})


class Committed(unittest.TestCase):
    """The committed public tables, which need no data/."""

    def test_public_event_tables_start_in_2013(self):
        if not (di.OUT / "summary.json").is_file():
            self.skipTest("integrity tables not generated")
        for name, column in (("extreme_moves.csv", "date"), ("settlements.csv", "settlement_session"),
                             ("spinoff_consistency.csv", "ex_date"),
                             ("unpriced_member_sessions.csv", "first_session")):
            for r in rows((di.OUT / name).read_text()):
                self.assertGreaterEqual(r[column], "2013-01-01", name)


if __name__ == "__main__":
    unittest.main()
