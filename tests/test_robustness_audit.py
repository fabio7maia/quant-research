import datetime as dt
import json
import math
import multiprocessing
from pathlib import Path
import unittest

from backtesting import corrected, engine
from factors.engine import KEYS, components
from strategies.ranking import SPECS, plan
from validation import robustness_audit as ra
from validation.robustness import paired_bootstrap

REPORT = Path("results/independent-audit/robustness/summary.json")
NAMES = [f"N{i:02d}" for i in range(12)]


def weekdays(first, last):
    return [first + dt.timedelta(days=i) for i in range((last - first).days + 1)
            if (first + dt.timedelta(days=i)).weekday() < 5]


DAYS = weekdays(dt.date(2025, 6, 2), dt.date(2026, 6, 30))
PRICES = {t: {d: 100 * (1 + (i - 5) / 20000) ** n * (1 + 0.02 * math.sin(n * (i + 1) / 7))
              for n, d in enumerate(DAYS)} for i, t in enumerate(NAMES + ["SPY", "QQQ"])}


class Market:
    """Synthetic prices spanning the end of 2025; values are invented for software tests."""
    days, P = DAYS, PRICES
    halts, terminal = set(), {}

    def member(self, t, d):
        return True


def context():
    data = Market()
    signals = {}
    for i in range(1, len(data.days)):
        if data.days[i - 1].month != data.days[i].month:
            signals[data.days[i]] = dict(
                signal_date=data.days[i - 1], blocks={t: [0.5] * 4 for t in NAMES},
                features={t: {} for t in NAMES}, ranks={k: {t: 0.5 for t in NAMES} for k in KEYS},
                g5={t: "abc"[n % 3] for n, t in enumerate(NAMES)})
    return ra.Context("corrected", "U_PIT", data, {"v7": signals, "v6": signals})


def trial(args):
    return ra.trial_row(ra._STATE["contexts"][("corrected", "U_PIT")], ("corrected", "U_PIT"), *args)


class RandomPortfolioTests(unittest.TestCase):
    def test_same_seed_gives_identical_trial_metrics(self):
        ra._STATE["contexts"] = {("corrected", "U_PIT"): context()}
        tasks = [(s, i) for s in ("S01", "S04", "S11") for i in range(3)]
        here = [trial(x) for x in tasks]
        self.assertEqual(here, [trial(x) for x in tasks])
        with multiprocessing.get_context("fork").Pool(2) as pool:
            there = pool.map(trial, tasks[::-1], chunksize=1)
        self.assertEqual(here, there[::-1])
        self.assertNotEqual(here[0]["C"], here[1]["C"])
        ra._STATE.clear()

    def test_sleeves_have_their_own_seeds_and_the_strategy_shape(self):
        c = context()
        planners = ra.planners_for(("corrected", "U_PIT"), "S11", 0, 6)
        signals = c.signals("v7")
        result = c.simulate(signals, "v7", ra.parts("S11"), c.data.days[0], c.data.days[-1], 0.001, planners)
        first = {d["sleeve"]: set(d["shares"]) for d in result["decisions"] if d["date"] == min(signals)}
        self.assertEqual(len(first), 6)
        self.assertEqual({len(v) for v in first.values()}, {5})
        self.assertGreater(len({frozenset(v) for v in first.values()}), 1)

    def test_planner_argument_of_the_corrected_engine_keeps_the_default(self):
        c = context()
        signals = c.signals("v7")

        def same(date, signal, mode, allocation, n, held, g5):
            return plan(signal, mode, allocation, n, held, g5)
        args = (c.data, signals, c.data.days[0], c.data.days[-1], SPECS["S06"])
        self.assertEqual(corrected.simulate(*args), corrected.simulate(*args, planner=same))

    def test_continuous_prefix_equals_a_run_that_stops_there(self):
        c = context()
        found = ra.run_windows(c, c.signals("v7"), "v7", ra.parts("S03"), 0.001)
        stopped = c.simulate(c.signals("v7"), "v7", ra.parts("S03"), ra.START, ra.R_END, 0.001)
        self.assertEqual(engine.metrics(found["R"])["cagr_pct"], engine.metrics(stopped)["cagr_pct"])
        self.assertEqual(found["Y26C"]["initial"], found["R"]["nav"][-1]["nav"])


class ScenarioTests(unittest.TestCase):
    def test_sleeves_and_matched_controls(self):
        self.assertIsNone(ra.parts("S11", freq=1, phase=0))
        self.assertEqual({spec[3] for spec, _ in ra.parts("S04", freq=6, phase=2)}, {6})
        self.assertEqual(ra.parts("S09", n=5)[0][0], ("QARP4", "PO1", 5, 3))
        self.assertEqual(ra.control_parts("S01"), ((("Universe", "PO1", 0, 6), 0),))
        self.assertEqual(ra.control_parts("S01", 3, 1), ((("Universe", "PO1", 0, 3), 1),))
        self.assertEqual(len(ra.control_parts("S11")), 6)
        names = [s[0] for s in ra.SCENARIOS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sum(s[1] == "phase" for s in ra.SCENARIOS), 9)

    def test_rerank_without_names_matches_the_original_and_drops_them(self):
        rows = {t: {k: float((i * (j + 2)) % 13) for j, k in enumerate(KEYS + ["vol"])} for i, t in enumerate(NAMES)}
        g = {t: "a" for t in NAMES}
        el, ranks, blocks = components(rows, g, g, "v7")
        signals = {dt.date(2025, 1, 2): dict(signal_date=dt.date(2024, 12, 31), features=el, ranks=ranks,
                                             blocks=blocks, g5=g)}
        same = ra.rerank(signals, set(), "v7", lambda s, names: g)
        self.assertEqual(same, signals)
        fewer = ra.rerank(signals, {"N00"}, "v7", lambda s, names: g)[dt.date(2025, 1, 2)]
        self.assertNotIn("N00", fewer["blocks"])
        self.assertEqual(max(fewer["ranks"]["M12"].values()), 1.0)

    def test_qarp_original_variant_skips_names_after_scoring(self):
        z = {t: dict(ROIC=i, EY=i, Growth=i) for i, t in enumerate("ABCD")}
        signal = dict(features=z, drop={"D"})
        self.assertEqual(ra.qarp_planner(None, signal, "QARP4", "PO1", 2, {}, {}), {"C": 0.5, "B": 0.5})
        self.assertEqual(set(ra.qarp_planner(None, signal, "EqualWeight", "PO1", 0, {}, {})), {"A", "B", "C"})

    def test_bootstrap_difference_adds_to_the_same_resamples(self):
        c = context()
        runs = [corrected.simulate(c.data, c.signals("v7"), c.data.days[0], c.data.days[-1], SPECS[s])
                for s in ("S06", "SPY")]
        plain = paired_bootstrap(*runs, 200, 21, 5)
        extended = paired_bootstrap(*runs, 200, 21, 5, difference=True)
        self.assertEqual(plain["interval"], extended["interval"])
        self.assertAlmostEqual(extended["observed_cagr_difference_pp"],
                               engine.metrics(runs[0])["cagr_pct"] - engine.metrics(runs[1])["cagr_pct"])
        self.assertEqual(paired_bootstrap(runs[0], runs[0], 20, 21, 5, difference=True)["cagr_difference_pp"]["p975"], 0)

    def test_regimes_and_stress_window(self):
        days = weekdays(dt.date(2023, 1, 2), dt.date(2024, 6, 28))
        rising = {d: 100 * 1.001 ** i for i, d in enumerate(days)}
        falling = {d: 100 * 0.999 ** i for i, d in enumerate(days)}
        self.assertEqual(ra.regime(rising, days, 250), "Bull")
        self.assertEqual(ra.regime(falling, days, 250), "Bear")
        nav = (100.0, list(zip(days[:4], [100.0, 90.0, 95.0, 99.0])))
        total, drawdown = ra.stress_window(nav, days[0], days[3])
        self.assertAlmostEqual(total, -1.0)
        self.assertAlmostEqual(drawdown, -10.0)


@unittest.skipUnless(REPORT.is_file(), "no committed robustness report")
class CommittedReportTests(unittest.TestCase):
    def test_every_evaluated_strategy_has_the_protocol_trials_and_no_failure(self):
        report = json.loads(REPORT.read_text())
        self.assertFalse(report["failures"])
        trials = report["checks"]["random_trials_per_strategy_and_universe"]
        expected = {"/".join(c) + "/" + s for c in ra.CONTEXTS for s in ra.strategies_of(c)}
        self.assertEqual(set(trials), expected)
        self.assertGreaterEqual(min(trials.values()), 1000)


if __name__ == "__main__":
    unittest.main()
