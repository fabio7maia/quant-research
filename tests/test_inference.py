import datetime as dt
import json
import math
from pathlib import Path
import random
import statistics as st
import unittest

from validation import inference as inf
from validation import inference_run as runner
from validation import ranking_ic as ic

D = dt.date


class MultiplicityTests(unittest.TestCase):
    def test_holm_and_bh_textbook_example(self):
        # Holm-Bonferroni textbook example: adjusted 0.03, 0.06, 0.06, 0.02; H1 and H4 rejected at 5%.
        p = {"H1": 0.01, "H2": 0.04, "H3": 0.03, "H4": 0.005}
        for k, v in {"H1": 0.03, "H2": 0.06, "H3": 0.06, "H4": 0.02}.items():
            self.assertAlmostEqual(inf.holm(p)[k], v)
        for k, v in {"H1": 0.02, "H2": 0.04, "H3": 0.04, "H4": 0.02}.items():
            self.assertAlmostEqual(inf.benjamini_hochberg(p)[k], v)
        with self.assertRaises(ValueError):
            inf.benjamini_hochberg({"x": 2})


class SuperiorAbilityTests(unittest.TestCase):
    @staticmethod
    def noise(seed, models=20, n=500):
        rng = random.Random(seed)
        return {f"m{k:02d}": [rng.gauss(0, 0.01) for _ in range(n)] for k in range(models)}

    def test_null_is_not_rejected_and_planted_alpha_is(self):
        null = self.noise(1)
        r = inf.superior_ability(null, trials=500, mean_block=10, seed=3)
        self.assertGreater(r["reality_check"]["p"], 0.10)
        self.assertGreater(r["spa"]["p_consistent"], 0.10)
        self.assertLessEqual(r["spa"]["p_lower"], r["spa"]["p_consistent"])
        self.assertLessEqual(r["spa"]["p_consistent"], r["spa"]["p_upper"])
        planted = dict(null, alpha=[v + 0.003 for v in null["m00"]])
        r = inf.superior_ability(planted, trials=500, mean_block=10, seed=3)
        self.assertLess(r["reality_check"]["p"], 0.01)
        self.assertLess(r["spa"]["p_consistent"], 0.01)
        self.assertEqual((r["spa"]["best"], r["reality_check"]["best"]), ("alpha", "alpha"))

    def test_size_under_the_null(self):
        rejected = sum(inf.superior_ability(self.noise(100 + i, 5, 120), trials=200, mean_block=1,
                                            seed=i)["reality_check"]["p"] < 0.10 for i in range(60))
        self.assertLessEqual(rejected, 14)  # nominal 6

    def test_single_model_matches_the_normal_approximation(self):
        rng = random.Random(7)
        x = [rng.gauss(0, 1) for _ in range(1000)]
        shift = 2 * st.pstdev(x) / math.sqrt(len(x)) - st.mean(x)  # t statistic of exactly 2
        r = inf.superior_ability({"a": [v + shift for v in x]}, trials=4000, mean_block=1, seed=1)
        self.assertAlmostEqual(r["reality_check"]["p"], 1 - st.NormalDist().cdf(2), delta=0.008)
        self.assertAlmostEqual(r["spa"]["p_consistent"], r["reality_check"]["p"], delta=0.005)

    def test_deterministic_and_blocks_cover_the_sample(self):
        for starts, ends in inf.stationary_blocks(50, 20, 21, 5):
            index = range(200)
            self.assertEqual(sum(ends(index)) - sum(starts(index)), 50)
        null = self.noise(2, 3, 60)
        self.assertEqual(inf.superior_ability(null, 100, 5, 9), inf.superior_ability(null, 100, 5, 9))


class DeflatedSharpeTests(unittest.TestCase):
    def test_published_example(self):
        # Bailey and Lopez de Prado (2014): annualised SR 2.5 over 1250 days, 100 trials with
        # annualised variance 0.5, skewness -3, kurtosis 10: SR0 about 0.1132, DSR about 0.9004.
        benchmark = inf.expected_max_sharpe(0.5 / 250, 100)
        self.assertAlmostEqual(benchmark, 0.1132, places=4)
        self.assertAlmostEqual(inf.probabilistic_sharpe(2.5 / math.sqrt(250), benchmark, 1250, -3, 10),
                               0.9004, places=3)

    def test_moments_and_monotonicity(self):
        self.assertEqual(inf.shape([-1, 1, -1, 1]), (0.0, 1.0))
        rng = random.Random(3)
        r = [rng.gauss(0.001, 0.01) for _ in range(750)]
        self.assertGreater(inf.deflated_sharpe(r, 0.001, 144)["dsr"], inf.deflated_sharpe(r, 0.001, 200)["dsr"])


class RegressionTests(unittest.TestCase):
    def test_exact_coefficients_on_synthetic_data(self):
        rng = random.Random(4)
        a = [rng.gauss(0, 1) for _ in range(120)]
        b = [rng.gauss(0, 1) for _ in range(120)]
        y = [0.5 + 2 * u - 3 * v for u, v in zip(a, b)]
        r = inf.newey_west(y, [("a", a), ("b", b)])
        for name, value in (("alpha", 0.5), ("a", 2.0), ("b", -3.0)):
            self.assertAlmostEqual(r["coefficients"][name]["value"], value)
            self.assertAlmostEqual(r["coefficients"][name]["se"], 0.0, places=8)
        self.assertAlmostEqual(r["r_squared"], 1.0)

    def test_intercept_only_error_is_the_bartlett_long_run_variance(self):
        y = [1.0, 3.0, 2.0, 5.0, 4.0, 6.0]
        mean = 3.5
        u = [v - mean for v in y]
        gamma = lambda lag: sum(u[t] * u[t - lag] for t in range(lag, 6))
        for lags in (0, 1, 2):
            variance = (gamma(0) + 2 * sum((1 - j / (lags + 1)) * gamma(j) for j in range(1, lags + 1))) / 36
            c = inf.newey_west(y, [], lags)["coefficients"]["alpha"]
            self.assertAlmostEqual(c["value"], mean)
            self.assertAlmostEqual(c["se"], math.sqrt(variance))

    def test_noisy_fit_recovers_alpha_and_white_errors(self):
        rng = random.Random(5)
        x = [rng.gauss(0, 0.04) for _ in range(600)]
        y = [0.002 + 1.2 * v + rng.gauss(0, 0.01) for v in x]
        c = inf.newey_west(y, [("m", x)], 6)["coefficients"]
        self.assertAlmostEqual(c["m"]["value"], 1.2, delta=0.05)
        self.assertAlmostEqual(c["alpha"]["value"], 0.002, delta=0.001)
        self.assertAlmostEqual(c["alpha"]["se"], 0.01 / math.sqrt(600), delta=0.00008)

    def test_monthly_returns(self):
        nav = [(D(2020, 1, 30), 90.0), (D(2020, 1, 31), 110.0), (D(2020, 2, 3), 99.0)]
        out = inf.monthly_returns(100.0, nav)
        self.assertAlmostEqual(out[(2020, 1)], 0.1)
        self.assertAlmostEqual(out[(2020, 2)], -0.1)


class WalkForwardTests(unittest.TestCase):
    def curves(self):
        days = [D(y, m, 2) for y in range(2013, 2019) for m in range(1, 13)]
        rates = {"early": lambda d: 0.02 if d.year < 2016 else -0.01, "late": lambda d: 0.0 if d.year < 2016 else 0.01}
        out = {}
        for name, rate in rates.items():
            value, nav = 100.0, []
            for d in days:
                value *= 1 + rate(d)
                nav.append((d, value))
            out[name] = dict(initial=100.0, nav=nav, weights={y: {name: 1.0} for y in range(2013, 2019)})
        return out

    def test_choice_uses_the_past_only_and_switching_costs(self):
        curves = self.curves()
        best = {y: max(curves, key=lambda k: inf.trailing(curves[k], y, "cagr")) for y in (2016, 2017, 2018)}
        self.assertEqual(best, {2016: "early", 2017: "early", 2018: "late"})
        out = inf.chain(curves, best, 0.001)
        self.assertEqual(out[0], (D(2016, 1, 2), 0.999))
        value = dict(out)
        # The first session of 2018 still belongs to the 2017 choice; the switch is paid there.
        self.assertAlmostEqual(value[D(2018, 1, 2)] / value[D(2017, 12, 2)], 0.99 * (1 - 0.002))
        self.assertAlmostEqual(value[D(2018, 2, 2)] / value[D(2018, 1, 2)], 1.01)
        self.assertEqual(out[-1][0], D(2018, 12, 2))
        self.assertEqual(len(out), 36)

    def test_performance(self):
        p = inf.performance([(D(2020, 1, 1), 1.0), (D(2020, 7, 1), 0.5), (D(2021, 1, 1), 1.21)])
        self.assertAlmostEqual(p["total_return_pct"], 21.0)
        self.assertAlmostEqual(p["max_drawdown_pct"], -50.0)


class RankingTests(unittest.TestCase):
    def test_spearman_with_ties(self):
        self.assertAlmostEqual(ic.spearman([1, 2, 3, 4, 5], [10, 20, 30, 40, 50]), 1.0)
        self.assertAlmostEqual(ic.spearman([1, 2, 3, 4, 5], [5, 4, 3, 2, 1]), -1.0)
        self.assertEqual(ic.average_ranks([3, 1, 3]), [1.5, 0.0, 1.5])
        self.assertIsNone(ic.spearman([1, 1, 1], [1, 2, 3]))

    def test_forward_return_never_drops_silently(self):
        days = [D(2020, 1, 2), D(2020, 3, 2), D(2020, 4, 2)]
        prices = {days[0]: 10.0, days[1]: 11.0, days[2]: 12.0}
        self.assertEqual(ic.forward_return(days, prices, None, days[0], 3)[1], "priced")
        self.assertEqual(ic.forward_return(days, {days[0]: 10.0, days[1]: 11.0}, None, days[0], 3)[1], "last_price")
        value, status = ic.forward_return(days, {days[0]: 10.0}, (days[1], 5.0), days[0], 3)
        self.assertEqual((value, status), (-0.5, "settlement"))
        self.assertEqual(ic.forward_return(days, {}, None, days[0], 3)[1], "no_entry_price")
        self.assertEqual(ic.forward_return(days, prices, None, days[0], 12)[1], "horizon_beyond_data")
        self.assertEqual(ic.add_months(D(2020, 11, 30), 3), D(2021, 2, 28))

    def test_cohort_quintiles(self):
        scores = {f"t{i}": float(i) for i in range(10)}
        returns = {f"t{i}": i / 100 for i in range(10)}
        c = ic.cohort(scores, returns)
        self.assertAlmostEqual(c["ic"], 1.0)
        self.assertAlmostEqual(c["quintiles"][0], 0.085)
        self.assertAlmostEqual(c["top_quintile_minus_universe"], 0.085 - 0.045)
        self.assertAlmostEqual(c["top_minus_universe"], 0.07 - 0.045)
        s = ic.summarize([c, c])
        self.assertEqual((s["cohorts"], s["ic"]["n"]), (2, 2))


class RunnerTests(unittest.TestCase):
    def test_grid_has_the_144_documented_configurations(self):
        self.assertEqual(len(runner.GRID), 144)
        self.assertTrue(set(runner.SAME_AS.values()) <= set(runner.GRID))

    def test_holm_needs_both_block_lengths(self):
        tests = {(f, s, b): dict(p_raw=0.0001 if s == "S01" or (s == "S02" and b == 21) else 0.5,
                                 observed_annualized_geometric_relative_pct=1.0)
                 for f in runner.FAMILIES for s in runner.RANKED for b in runner.BLOCKS}
        cells = runner.multiplicity(tests)[runner.PRIMARY]["strategies"]
        self.assertTrue(cells["S01"]["holm_below_0_05_both_blocks"])
        self.assertFalse(cells["S02"]["holm_below_0_05_both_blocks"])


class CommittedAggregateTests(unittest.TestCase):
    ROOT = Path("results/independent-audit/inference")

    def load(self, name):
        return json.loads((self.ROOT / (name + ".json")).read_text())

    def test_one_run_and_consistent_adjustments(self):
        names = ("search_space", "grid", "multiplicity", "deflated_sharpe", "walk_forward", "ranking",
                 "regressions", "parity_po")
        found = {n: self.load(n) for n in names}
        self.assertEqual(len({(v["run_id"], v["run_sha256"]) for v in found.values()}), 1)
        self.assertFalse(found["grid"]["non_reproducible"])
        self.assertEqual({len(v) for v in found["grid"]["results"].values()}, {144})
        family = found["multiplicity"]["families"]["corrected/U_PIT"]["strategies"]
        for block in ("block_21", "block_63"):
            raw = {s: v[block]["p_raw"] for s, v in family.items()}
            holm = inf.holm(raw)
            for s, v in family.items():
                self.assertAlmostEqual(v[block]["p_holm"], holm[s], delta=2e-5)
        self.assertNotIn("divergence", found["parity_po"]["status_counts"])


if __name__ == "__main__":
    unittest.main()
