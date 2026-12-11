"""PITData records coverage per member and never aborts on low coverage. Synthetic data only."""
import datetime as dt
from pathlib import Path
import tempfile
import unittest

from tests import pit_fixture as fixture
from validation.pit_coverage import report, summarise
from validation.pit_data import FALLBACK, PITData

D = dt.date


class CoverageRecords(unittest.TestCase):
    def test_statuses_coverage_and_exclusions(self):
        days = fixture.sessions()
        names = ["GOOD", "NOID", "NOPRICE", "NOSECTOR", "DUP"]
        flat = {d: 100.0 + i * 0.01 for i, d in enumerate(days)}
        tables = dict(
            securities=[(t, False) for t in names],
            membership_events=[(t, D(2018, 1, 1), D(2018, 1, 1), True) for t in names],
            sector_events=[(t, FALLBACK, FALLBACK, "Other", "Other") for t in names if t != "NOSECTOR"],
            identity=[(t, None if t == "NOID" else "0000000001", "x") for t in names],
            annual_reports=[(t, D(2019, 2, 1)) for t in names if t != "NOID"],
            exclusions=[("DUP", D(2018, 1, 1), None, "duplicate_issuer_class")],
            prices={**{t: dict(flat) for t in names + ["SPY", "QQQ"] if t != "NOPRICE"}})
        with tempfile.TemporaryDirectory() as tmp:
            data = PITData(fixture.write(Path(tmp) / "pit", days, tables))
            signals = data.signals(names, D(2020, 6, 1), D(2020, 6, 30))
            summary, dates, rows = report(data, signals, data.signals(names, D(2020, 6, 1), D(2020, 6, 30), profile="v6"),
                                          {t: ("", "x") for t in names},
                                          dict(settlements=[], facts_without_acceptance_time_by_label={}))
        self.assertEqual(summary["all_signals"]["covered_share"], 0.5)
        self.assertEqual(summary["uncovered_member_dates_by_first_reason"],
                         {"no_verified_cik": 1, "no_prior_10k": 0, "no_price_window": 1})
        by_name = {r["label"]: r for r in rows}
        self.assertEqual(set(by_name), set(names))  # nothing dropped
        self.assertEqual((by_name["DUP"]["member_dates"], by_name["DUP"]["duplicate_class_dates"]), (0, 1))
        self.assertEqual(summarise([(0, 0, 0, 0)])["covered_share"], None)
        (signal,) = signals.values()
        self.assertEqual(signal["status"], {
            "GOOD": "missing:Profitability+ROIC+CashQuality+CFOGrowth+RevenueGrowth",
            "NOID": "unverified_identity", "NOPRICE": "signal_price_or_halt",
            "NOSECTOR": "historical_sector_missing"})
        self.assertEqual(signal["duplicates"], ["DUP"])
        coverage = signal["coverage"]
        self.assertEqual((coverage["active"], coverage["eligible"], coverage["data_covered"]), (4, 0, 2))
        self.assertEqual(sorted(signal["covered"]), ["GOOD", "NOSECTOR"])
        self.assertEqual((coverage["sector_fallback"], coverage["below_min_names"]), (1, True))

    def test_optional_tables_are_optional(self):
        days = fixture.sessions()
        tables = dict(securities=[("A", False)], membership_events=[("A", D(2018, 1, 1), D(2018, 1, 1), True)],
                      prices={t: {d: 1.0 for d in days} for t in ("A", "SPY", "QQQ")})
        with tempfile.TemporaryDirectory() as tmp:
            data = PITData(fixture.write(Path(tmp) / "pit", days, tables, optional=()))
            (signal,) = data.signals(["A"], D(2020, 6, 1), D(2020, 6, 30)).values()
        self.assertIsNone(signal["coverage"]["data_covered"])


if __name__ == "__main__":
    unittest.main()
