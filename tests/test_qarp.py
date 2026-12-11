"""S09 QARP rules on synthetic facts. Values are invented for software tests."""
import datetime as dt
import unittest

from strategies import qarp
from validation import qarp_replication as rep

D = dt.date
S = D(2020, 3, 31)
E, P = D(2019, 12, 31), D(2018, 12, 31)


def flow(end, value, filed=None, priority=0):
    return (filed or end + dt.timedelta(days=45), end, D(end.year, 1, 1), priority, value)


def instant(end, value, filed=None, priority=0):
    return (filed or end + dt.timedelta(days=45), end, None, priority, value)


def records(**changes):
    out = {k: [] for k in qarp.TAGS}
    out["ebit"] = [flow(P, 80.0), flow(E, 100.0)]
    out["ni"] = [flow(P, 50.0), flow(E, 70.0)]
    out["cfo"] = [flow(E, 90.0)]
    out["capex"] = [flow(E, 30.0)]
    out["asset"] = [instant(P, 1000.0), instant(E, 1200.0)]
    out["cl"] = [instant(P, 200.0), instant(E, 200.0)]
    out["cash"] = [instant(P, 100.0), instant(E, 100.0)]
    out["debt_noncurrent"] = [instant(E, 300.0)]
    out["debt_current"] = [instant(E, 20.0)]
    out["shares"] = [instant(D(2020, 1, 31), 10.0, D(2020, 2, 14))]
    out.update(changes)
    return out


class Rules(unittest.TestCase):
    def test_formulas(self):
        z = qarp.factors(records(), S, 50.0, {D(2019, 6, 1): 7.0, D(2021, 6, 1): 2.0})
        cap = 50.0 * 10.0 * 2.0  # only the split after the share date applies
        self.assertAlmostEqual(z["ROIC"], 0.79 * 100 / 800)
        self.assertAlmostEqual(z["EY"], 70 / cap)
        self.assertAlmostEqual(z["FCFY"], 60 / cap)
        self.assertAlmostEqual(z["EBIT_EV"], 100 / (cap + 320 - 100))
        self.assertAlmostEqual(z["Growth"], 20 / 1000)
        self.assertAlmostEqual(qarp.roic(records(), S), z["ROIC"])

    def test_debt_hierarchy(self):
        b = {k: {} for k in qarp.TAGS}
        self.assertIsNone(qarp.debt(b, E))
        b["debt_short"] = {E: 5.0}
        self.assertIsNone(qarp.debt(b, E))
        b["debt_total"] = {E: 100.0}
        self.assertEqual(qarp.debt(b, E), 105.0)
        b["debt_noncurrent"] = {E: 80.0}
        self.assertEqual(qarp.debt(b, E), 85.0)
        b["debt_current"] = {E: 9.0}
        self.assertEqual(qarp.debt(b, E), 89.0)

    def test_filter_excludes_incomplete_or_stale_names(self):
        self.assertIsNone(qarp.factors(records(capex=[]), S, 50.0, {}))
        self.assertIsNone(qarp.factors(records(), S, None, {}))
        self.assertIsNone(qarp.factors(records(), D(2021, 8, 1), 50.0, {}))  # fiscal year too old
        self.assertIsNone(qarp.factors(records(cash=[instant(E, 100.0)]), S, 50.0, {}))
        self.assertIsNone(qarp.factors(records(cl=[instant(P, 900.0), instant(E, 1090.0)]), S, 50.0, {}))
        self.assertIsNotNone(qarp.factors(records(), S, 50.0, {}))

    def test_a_filing_of_the_signal_date_is_visible_and_a_later_one_is_not(self):
        late = records(ni=[flow(P, 50.0), flow(E, 70.0), flow(E, 700.0, S + dt.timedelta(days=1))])
        self.assertAlmostEqual(qarp.factors(late, S, 50.0, {})["EY"], 70 / 500)
        same_day = records(ni=[flow(P, 50.0), flow(E, 70.0), flow(E, 700.0, S)])
        self.assertAlmostEqual(qarp.factors(same_day, S, 50.0, {})["EY"], 700 / 500)

    def test_ordinal_ranking_and_ticker_ties(self):
        features = {t: {"ROIC": v, "EY": v, "Growth": v} for t, v in (("B", 1.0), ("A", 1.0), ("C", 0.5))}
        self.assertEqual(qarp.scores(features, "ROIC"), {"A": 0.5, "B": 1.0, "C": 0.0})
        weights = qarp.planner(None, {"features": features}, "QARP4", "PO1", 2, {}, {})
        self.assertEqual(weights, {"B": 0.5, "A": 0.5})
        self.assertEqual(qarp.planner(None, {}, "SPY", "PO1", 1, {}, {}), {"SPY": 1.0})


class Replication(unittest.TestCase):
    def test_cohort_selection(self):
        universe = {f"T{i}": [(D(2010, 1, 1), None)] for i in range(3)}
        universe["LATE"] = [(D(2014, 1, 1), None)]
        c = rep.cohort_selection(universe, {"T0": ("1", "x"), "T1": ("2", "y"), "LATE": ("3", "z")}, {"2", "3"})
        self.assertEqual((c["members"], len(c["sample"]), sorted(c["mapped"]), list(c["cohort"])),
                         (3, 3, ["T0", "T1"], ["T1"]))

    def test_checkpoint_keys_and_configurations(self):
        row = dict(strategy="QARP4/N20/1/7", window="2013-2025", positions="20", rebalance="1/7")
        self.assertEqual(rep.key_of(row), ("QARP4", 20, 6, "R"))
        self.assertEqual(rep.key_of(dict(strategy="S09", window="Y26N", positions="", rebalance="")),
                         ("QARP4", 10, 3, "Y26N"))
        self.assertEqual(rep.key_of(dict(strategy="EqualWeight", window="R", positions="", rebalance="")),
                         ("EqualWeight", 0, 3, "R"))
        keys = rep.configurations()
        self.assertEqual(len(keys), len(set(keys)))

    def test_legacy_status_rules(self):
        def row(strategy, metric, reference, actual):
            delta = actual - reference
            return dict(table="qarp-results", strategy=strategy, metric=metric, reference=reference, actual=actual,
                        delta=delta, status="within_tolerance" if abs(delta) < 0.01 else "divergence")
        results = {(b, 1, 3, "R"): {"metrics": {"cagr_pct": v}} for b, v in (("SPY", 14.0), ("QQQ", 19.0))}

        def status(cagr, mdd, reasons):
            rows = [row("SPY", "cagr_pct", 14.0, 14.0), row("QQQ", "cagr_pct", 19.0, 19.0),
                    row("S09", "cagr_pct", 16.0, cagr), row("S09", "max_drawdown_pct", -35.0, mdd),
                    row("S09", "sharpe", 0.9, 0.9), row("S09", "final_nav_usd", 100.0, 100.0)]
            return rep.verdict(results, rows, reasons)["status"]
        self.assertEqual(status(16.0, -35.0, []), "reproduced")
        self.assertEqual(status(15.5, -37.0, ["x"]), "partially_reproduced")
        self.assertEqual(status(13.0, -35.0, []), "not_reproduced")
        self.assertEqual(status(13.0, -35.0, ["x"]), "inconclusive_for_data")
        self.assertEqual(rep.data_reasons(45.0, [], []), [])
        self.assertEqual(len(rep.data_reasons(40.0, ["A"], [])), 2)


if __name__ == "__main__":
    unittest.main()
