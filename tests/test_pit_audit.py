"""Restatement and cohort-rule counting on synthetic rows."""
import datetime as dt
import unittest

from validation import pit_audit as pa

D = dt.date


class Audit(unittest.TestCase):
    def test_restatements(self):
        base = ("1", "Assets", None, D(2019, 12, 31))
        rows = [(*base, D(2020, 2, 1), "a", "10-K", 2e8), (*base, D(2021, 2, 1), "b", "10-K/A", 3e8),
                ("1", "Assets", None, D(2020, 12, 31), D(2021, 2, 1), "b", "10-K", 1.0),
                ("1", "Assets", None, D(2020, 12, 31), D(2022, 2, 1), "c", "10-K", 1.0)]
        out = pa.restatements(rows)
        total = out["by_factor"]["all"]
        self.assertEqual((total["periods"], total["reported_more_than_once"], total["revised"]), (2, 2, 1))
        self.assertEqual((total["median_relative_change"], total["revised_with_an_amendment_form"]), (.5, 1))
        self.assertEqual(out["by_factor"]["asset"], total)
        (example,) = out["largest_material_examples"]
        self.assertNotIn(2e8, example.values())  # no raw value is published

    def test_cohort_rules_name_every_drop(self):
        tickers = {t: (str(i), t) for i, t in enumerate(("AAA", "BBB", "CCC", "DDD"))}
        records = pa.cohort_rules(["AAA", "GONE-201501", "BBB", "CCC", "DDD"], tickers, {"0", "1", "3"}, {"0", "3"}, first=3)
        self.assertEqual([r["dropped_reason"] for r in records],
                         ["", "not_in_current_ticker_table", "no_operating_income_filed_by_2013_01_01",
                          "company_facts_not_acquired", ""])
        self.assertEqual([r["in_first_50_mapped"] for r in records], [True, False, True, True, False])
        self.assertEqual([r["within_first_50_span"] for r in records], [True, True, True, True, False])


if __name__ == "__main__":
    unittest.main()
