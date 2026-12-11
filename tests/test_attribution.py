import datetime as dt
import json
import math
from pathlib import Path
import unittest

from backtesting import corrected, engine
from validation import attribution as a

D = [dt.date(2020, 1, 2) + dt.timedelta(days=i) for i in range(8)]
LADDERS = [p for p in (Path("results/independent-audit/attribution/ladder-v3.json"),
                       Path("results/independent-audit/attribution/ladder-v3-d3.json")) if p.is_file()]


def signal(scores):
    return dict(signal_date=D[0], blocks={t: [v] for t, v in scores.items()},
                ranks={"Profitability": scores}, g5={t: "Other" for t in scores})


class ToggleTests(unittest.TestCase):
    def market(self):
        prices = {t: {d: 10.0 + i * k for i, d in enumerate(D)} for k, t in enumerate("ABCD", 1)}
        del prices["C"][D[4]]
        # A leaves on D[2], D settles on D[5], C has no quote on its execution day.
        intervals = {"A": [(D[0], D[2])], "B": [(D[0], None)], "C": [(D[0], None)], "D": [(D[0], None)]}
        for d in D[6:]:
            del prices["D"][d]
        return a.Market(D, prices, intervals, {("C", D[4])}, {"D": (D[5], 1.0)})

    def signals(self):
        return {D[0]: signal({"A": 3.0, "B": 2.0, "D": 1.0}), D[4]: signal({"C": 3.0, "B": 2.0, "D": 1.0})}

    def test_all_toggles_equal_the_corrected_engine(self):
        market, signals, spec = self.market(), self.signals(), ("Profitability", "PO1", 2, 1)
        mine = engine.simulate(market, signals, D[0], D[-1], spec, planner=a.planner,
                               exec_filter=False, unfilled=True, exact_fee=True, known_exits=True)
        other = corrected.simulate(market, signals, D[0], D[-1], spec)
        self.assertEqual([r["nav"] for r in mine["nav"]], [r["nav"] for r in other["nav"]])
        reasons = {(f["symbol"], f["reason"]) for f in mine["fills"]}
        self.assertIn(("A", "membership_exit"), reasons)

    def test_each_toggle_changes_one_rule(self):
        market, signals, spec = self.market(), {D[0]: self.signals()[D[0]]}, ("Profitability", "PO1", 3, 1)
        legacy = engine.simulate(market, signals, D[0], D[-1], spec, planner=a.planner)
        exits = engine.simulate(market, signals, D[0], D[-1], spec, planner=a.planner, known_exits=True)
        sold = lambda r: [f["date"] for f in r["fills"] if f["symbol"] == "A" and f["delta_shares"] < 0]
        self.assertEqual((sold(legacy), sold(exits)), ([D[2]], [D[3]]))
        self.assertEqual([f["reason"] for f in exits["fills"] if f["symbol"] == "D"][-1], "terminal_settlement")
        exact = engine.simulate(market, signals, D[0], D[-1], spec, planner=a.planner, exact_fee=True)
        traded = sum(f["notional"] for f in exact["fills"] if f["date"] == D[0])
        self.assertAlmostEqual(exact["nav"][0]["fees"], 0.001 * traded, places=9)
        self.assertNotEqual(exact["nav"][0]["nav"], legacy["nav"][0]["nav"])


class InputTests(unittest.TestCase):
    def test_availability_dates_and_strictness(self):
        row = (D[1], D[3], D[0], None, 0, 5.0, False)
        spare = (D[1], D[3], D[0], None, 1, 7.0, True)
        facts = {"cfo": [row, spare], "asset": []}
        self.assertEqual(a.dated(facts, "le", False)["cfo"][0][0], D[1])
        self.assertEqual(len(a.dated(facts, "le", False)["cfo"]), 1)
        records = a.dated(facts, "acc", True)
        self.assertEqual(a.visible(records, D[3], True, True)["cfo"], [])
        self.assertEqual([r[4] for r in a.visible(records, D[4], True, True)["cfo"]], [5.0])
        self.assertEqual(len(a.visible(a.dated(facts, "le", False), D[1], False, False)["cfo"]), 1)
        self.assertEqual(a.visible(a.dated(facts, "lt", False), D[1], True, False)["cfo"], [])

    def test_split_basis_is_read_from_the_price_jump(self):
        self.assertTrue(a.split_adjusted({D[0]: 50.0, D[1]: 51.0}, D[1], 2.0))
        self.assertFalse(a.split_adjusted({D[0]: 100.0, D[1]: 51.0}, D[1], 2.0))

    def test_spin_off_replaces_only_the_event_return(self):
        yahoo = {"A": {D[0]: 100.0, D[1]: 90.0, D[2]: 99.0}}
        out = a.spin_off_series(yahoo, {"A": {D[0]: 10.0, D[1]: 10.0, D[2]: 20.0}}, {("A", D[1])})["A"]
        self.assertAlmostEqual(out[D[1]] / out[D[0]], 1.0)
        self.assertAlmostEqual(out[D[2]] / out[D[1]], 1.1)


class PassTests(unittest.TestCase):
    def test_passes_add_up(self):
        steps = a.STEPS
        values = {}
        for cfg in a.configurations(steps):
            x = sum(int(s[1:]) if s != a.SPIN else 0.25 for s in cfg)
            values[cfg] = {k: x + 0.1 * len(cfg) ** 2 for k in a.DELTAS}
        out = a.passes(values, steps)
        total = out["total"]["cagr_pct"]
        for name in ("cumulative", "reverse"):
            self.assertAlmostEqual(sum(d["cagr_pct"] for d in out[name].values()), total)
        self.assertAlmostEqual(sum(d["cagr_pct"] for d in out["one_at_a_time"].values())
                               + out["interactions"]["cagr_pct"], total)
        self.assertAlmostEqual(sum(out["category_share_pct"].values()), 100.0)
        spin = out["spin_off_part_of_a1"]["cagr_pct"]
        self.assertAlmostEqual(out["categories"]["cumulative"]["corporate_actions_delisting"]["cagr_pct"],
                               out["cumulative"]["A7"]["cagr_pct"] + spin)

    def test_names_and_jaccard(self):
        self.assertEqual(a.name_of(frozenset({"A10", "A2"})), "A2+A10")
        self.assertEqual(a.name_of(frozenset()), "A0")
        self.assertEqual(a.jaccard({(D[0], 0): {"A", "B"}}, {(D[0], 0): {"A"}, (D[1], 0): {"B"}}), (0.5, 1))


@unittest.skipUnless(LADDERS, "ladder results not committed yet")
class CommittedLadderTests(unittest.TestCase):
    def test_committed_ladder_adds_up(self):
        strategies = [(path.name, k, v) for path in LADDERS
                      for k, v in json.loads(path.read_text())["strategies"].items()]
        for name, strategy, windows in strategies:
            for window, r in windows.items():
                with self.subTest(ladder=name, strategy=strategy, window=window):
                    for k in a.DELTAS:
                        total = r["corrected"][k] - r["legacy"][k]
                        self.assertTrue(math.isclose(r["total"][k], total, abs_tol=1e-6))
                        for part in (r["cumulative"], r["reverse"], r["categories"]["cumulative"]):
                            self.assertTrue(math.isclose(sum(x[k] for x in part.values()), total, abs_tol=1e-6))
                        self.assertTrue(math.isclose(
                            sum(x[k] for x in r["one_at_a_time"].values()) + r["interactions"][k], total,
                            abs_tol=1e-6))
                    shares = list(r["category_share_pct"].values())
                    if None not in shares:
                        self.assertTrue(math.isclose(sum(shares), 100, abs_tol=1e-6))


if __name__ == "__main__":
    unittest.main()
