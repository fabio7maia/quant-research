import datetime as dt
import json
import math
from pathlib import Path
import unittest

from backtesting import run_corrected as rc
from validation import metrics as m

D = [dt.date(2020, 1, 2) + dt.timedelta(days=i) for i in range(6)]
REPORT = Path("results/independent-audit/corrected/results.json")


def result(navs, books, fills=(), initial=100.0):
    return dict(initial=initial, fills=list(fills), forced_exits=0, missing_position_days=0, unfilled_orders=0,
                nav=[dict(date=D[i], nav=v, cash=v - sum(b.values()), book=b, turnover_notional=0.0, fees=0.0)
                     for i, (v, b) in enumerate(zip(navs, books))])


def buy(date, name, notional):
    return dict(date=date, symbol=name, delta_shares=1.0, notional=notional, reason="rebalance")


class MetricTests(unittest.TestCase):
    def test_contributions_add_up_to_the_change_in_value(self):
        sold = dict(date=D[2], symbol="B", delta_shares=-1.0, notional=45.0, reason="terminal_settlement")
        r = result([100, 120, 115], [{"A": 50, "B": 50}, {"A": 60, "B": 60}, {"A": 70}],
                   [buy(D[0], "A", 50), buy(D[0], "B", 50), sold])
        pnl = m.contributions(r)
        self.assertEqual(pnl, {"A": 20.0, "B": -5.0})
        self.assertAlmostEqual(sum(pnl.values()), 115 - 100)
        self.assertEqual(m.top_share(pnl), 100.0)
        # The settlement is not a trade; one-way turnover counts the two purchases only.
        s = m.summarize(r)
        self.assertAlmostEqual(s["one_way_turnover"], 0.5 * 1.0 / ((D[2] - D[0]).days / 365.25))

    def test_drawdown_concentration_and_relative(self):
        r = result([100, 90, 95, 101, 99], [{"A": 40, "B": 20}] * 5)
        self.assertEqual(m.longest_drawdown(r), (3, False))
        c = m.concentration(r, lambda t, d: "x")
        self.assertAlmostEqual(c["max_weight_pct"], 100 * 40 / 90)
        returns = m.returns(r)
        same = m.relative(returns, returns)
        self.assertAlmostEqual(same["beta"], 1.0)
        self.assertEqual((same["tracking_error_pct"], same["information_ratio"]), (0.0, None))
        self.assertAlmostEqual(m.sortino([0.01, -0.01]), 0.0)


class RunnerTests(unittest.TestCase):
    def test_sleeves_and_position_override(self):
        self.assertEqual(len(rc.legs("S04")), 4)
        self.assertEqual([p for _, p in rc.legs("S11")], list(range(6)))
        self.assertEqual({spec[2] for spec, _ in rc.legs("S04", 20)}, {20})
        self.assertEqual(rc.legs("EW-S", 20)[0][0][2:], (0, 6))
        self.assertEqual(len(rc.legs("EW-E4")), 6)

    def test_every_run_is_listed_once(self):
        tasks = rc.tasks()
        self.assertEqual(len(tasks), len(set(tasks)))
        self.assertIn(("corrected", "U_UNSEEN", "S09", "probe", None), tasks)
        self.assertIn(("corrected", "U_PIT", "S09", "R", 5), tasks)
        self.assertNotIn(("corrected", "U_PIT", "S09", "R", 10), tasks)

    def test_big_moves_on_held_names_only(self):
        class Data:
            days = D
            P = {"A": {D[0]: 10.0, D[1]: 10.0, D[3]: 16.0}, "B": {D[0]: 10.0, D[1]: 30.0}}
            terminal = {"C": (D[3], 1.0)}
        Data.P["C"] = {D[0]: 10.0, D[1]: 10.0}
        books = [{"A": 50}, {"A": 50, "C": 10}, {"A": 50, "C": 10}, {"A": 80}]
        moves = rc.held_moves(Data, result([100, 100, 100, 121], books))
        self.assertEqual([(x["label"], x["date"], x["settlement"]) for x in moves], [("A", D[3], False), ("C", D[3], True)])
        self.assertAlmostEqual(moves[0]["move_pct"], 60.0)
        self.assertAlmostEqual(moves[0]["contribution_pp"], 30.0)

    def test_move_classification(self):
        def row(close, volume=100.0, splits=0.0, source="x"):
            return dict(close=close, adj_close=close, volume=volume, dividends=0.0, stock_splits=splits, source=source)
        event = dict(label="A", date=D[1], previous_date=D[0], move_pct=70.0, settlement=False)
        rows = {D[0]: row(10), D[1]: row(17), D[2]: row(17)}
        self.assertEqual(rc.classify(event, rows, {})["status"], "unverified")
        found = rc.classify(event, rows, {"y": {D[0]: 5.0, D[1]: 8.6}})
        self.assertEqual((found["status"], found["second_source_move_pct"]), ("corroborated", {"y": 72.0}))
        spike = rc.classify(event, {D[0]: row(10), D[1]: row(17), D[2]: row(10.5)}, {})
        self.assertEqual((spike["status"], spike["flags"]), ("suspect", ["reverses_next_session"]))


@unittest.skipUnless(REPORT.is_file(), "corrected results not committed yet")
class CommittedResultTests(unittest.TestCase):
    def test_every_run_is_present_or_reported(self):
        r = json.loads(REPORT.read_text())
        self.assertEqual(r["failures"], [])
        for universe, strategies in r["universes"].items():
            for strategy in rc.STRATEGIES:
                with self.subTest(universe=universe, strategy=strategy):
                    self.assertEqual(set(strategies[strategy]), set(rc.WINDOWS) | {"Y26C"})
                    for row in strategies[strategy].values():
                        self.assertTrue(math.isfinite(row["metrics"]["final_nav"]))


if __name__ == "__main__":
    unittest.main()
