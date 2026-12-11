"""Legacy replication rules on synthetic values. No market data."""
import csv
import datetime as dt
import unittest

from factors.engine import KEYS, asof, annual, components, ordinal_ranks
from backtesting.run import protocol_keys, require_clean
from strategies.ranking import ELIGIBILITY, SPECS
from validation.legacy_diagnostics import structural
from validation.parity import CHECKPOINTS, compare_rows, data_rule, judge, legacy_status, resolve, window_table, WINDOW_METRICS

COMPLETE = {"mean_eligible_v7": 21.75, "cohort_without_fundamentals": [], "cohort_without_prices": []}


class LegacyReplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with CHECKPOINTS.open(newline="", encoding="utf-8") as f:
            cls.rows = list(csv.DictReader(f))

    def test_v6_keeps_names_without_volatility(self):
        base = {k: 1.0 for k in KEYS}
        rows = {"A": dict(base, vol=.2), "B": base}
        groups = {"A": "x", "B": "x"}
        self.assertEqual(list(components(rows, groups, groups)[0]), ["A"])
        self.assertEqual(list(components(rows, groups, groups, "v6")[0]), ["A", "B"])
        self.assertEqual(ELIGIBILITY, {"S08": "v6"})

    def test_variant_rules_default_to_legacy(self):
        d = lambda m, day: dt.date(2020, m, day)
        # (filed, end, start, priority, value): a later filing under a lower-priority tag.
        records = [(d(2, 1), d(1, 1), None, 0, 10.0), (d(3, 1), d(1, 1), None, 1, 20.0)]
        self.assertEqual(asof(records, d(4, 1)), {(None, d(1, 1)): 20.0})
        self.assertEqual(asof(records, d(4, 1), per_tag=True), {(None, d(1, 1)): 10.0})
        year = {(dt.date(2019, 1, 1), dt.date(2019, 11, 16)): 1.0}  # 319 days
        self.assertEqual(annual(year), {})
        self.assertEqual(len(annual(year, 1)), 1)
        self.assertEqual(ordinal_ranks({"a": 1, "b": 1, "c": 2}), {"a": 0.0, "b": 0.5, "c": 1.0})

    def test_dirty_tree_is_refused(self):
        with self.assertRaises(SystemExit):
            require_clean("abc", True, False)
        with self.assertRaises(SystemExit):
            require_clean(None, True, False)
        self.assertTrue(require_clean("abc", True, True))
        self.assertFalse(require_clean("abc", False, False))

    def test_every_checkpoint_row_is_resolved_or_explained(self):
        keys = set(protocol_keys(self.rows))
        for row in self.rows:
            wanted, reason = resolve(row)
            self.assertTrue(wanted or reason, row)
            self.assertLessEqual(set(wanted), keys)
        out = compare_rows(self.rows, {})
        self.assertEqual(len(out), len(self.rows))
        self.assertTrue(all(r["status"] == "not_computed" and r["reason"] for r in out))
        by_label = {(r["table"], r["strategy"]): resolve(r)[0][0] for r in self.rows if resolve(r)[0]}
        self.assertEqual(by_label[("v6-results", "S07")][1], "v6")
        self.assertEqual(by_label[("V.1", "S07")][1], "v7")
        self.assertEqual(by_label[("V.1", "S08")][1], "v6")
        phases = {resolve(r)[0][0][3] for r in self.rows if r["table"] == "v7-calendar" and r["metric"] == "cagr_pct"}
        self.assertEqual(phases, set(range(6)))

    def test_tolerances(self):
        self.assertEqual(judge("cagr_pct", 10, 10.04)[1], "within_tolerance")
        self.assertEqual(judge("cagr_pct", 10, 10.06)[1], "divergence")
        self.assertEqual(judge("final_nav_usd", 1000, 1004)[1], "within_tolerance")
        self.assertEqual(judge("final_nav_usd", 1000, 1006)[1], "divergence")
        self.assertEqual(judge("mean_positions", 5, 4)[1], "reported_only")

    def v1(self, strategy, cagr, spy_excess):
        reference = {"cagr_pct": 20.0, "max_drawdown_pct": -30.0, "sharpe": 1.0, "final_nav_usd": 100.0,
                     "delta_vs_spy_pp": 5.0, "delta_vs_qqq_pp": 1.0}
        actual = dict(reference, cagr_pct=cagr, delta_vs_spy_pp=spy_excess)
        rows = []
        for metric, value in reference.items():
            delta, status = judge(metric, value, actual[metric])
            rows.append(dict(table="V.1", window="2013-2025", strategy=strategy, metric=metric, reference=value,
                             actual=actual[metric], delta=delta, status=status))
        return rows

    def test_legacy_status_and_data_rule(self):
        rows = self.v1("S01", 20.0, 5.0) + self.v1("S02", 19.5, 4.0) + self.v1("S03", 19.5, -1.0) + self.v1("S05", 15.0, 1.0)
        thin = dict(COMPLETE, mean_eligible_v7=20.0)
        self.assertEqual(data_rule(COMPLETE), [])
        self.assertEqual(len(data_rule(dict(thin, cohort_without_prices=["X"]))), 2)
        for coverage, other in ((COMPLETE, "not_reproduced"), (thin, "inconclusive_for_data")):
            got = {k: v["status"] for k, v in legacy_status(rows, coverage).items()}
            # The data rule only ever replaces "not reproduced".
            self.assertEqual(got["S01"], "reproduced")
            self.assertEqual(got["S02"], "partially_reproduced")
            self.assertEqual((got["S03"], got["S05"]), (other, other))
            self.assertEqual((got["S04"], got["S09"]), ("not_run", "not_run"))

    def test_structural_checkpoints(self):
        out = {r["item"]: r["status"] for r in structural({"eligible_mean": 21.752, "monthly_signals": 166, "ff5_count": {"Cnsmr": 11}})}
        self.assertEqual(out["eligible_mean"], "pass")
        self.assertEqual(out["monthly_signals"], "fail")
        self.assertEqual(out["ff5_count Cnsmr"], "pass")
        self.assertEqual(out["ff5_count Other"], "fail")
        self.assertEqual(out["yahoo_sessions"], "not_computed")

    def test_window_table_uses_base_fee_and_the_strategy_profile(self):
        result = lambda x: {"metrics": dict.fromkeys(WINDOW_METRICS, x)}
        results = {(SPECS["S08"], "v6", .001, 0, "R"): result(1), (SPECS["S08"], "v7", .001, 0, "R"): result(2),
                   (SPECS["S08"], "v6", 0., 0, "C"): result(3), ("S04", "v7", .001, 0, "Y26C"): result(4)}
        table = window_table(results)
        self.assertEqual((list(table["S08"]), table["S08"]["R"]["cagr_pct"]), (["R"], 1))
        self.assertEqual(table["S04"]["Y26C"]["cagr_pct"], 4)

    def test_specs_used_by_parity(self):
        self.assertEqual(SPECS["S01"], ("CFOGrowth", "PO5", 5, 6))


if __name__ == "__main__":
    unittest.main()
