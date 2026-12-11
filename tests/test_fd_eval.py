import datetime as dt
import json
import math
import random
import statistics as st
import tempfile
import unittest
from pathlib import Path

from tests import fd_fixture as fx
from tests import pit_fixture
from validation import factor_eval as fe, fd_protocol, fd_report, ranking_ic
from validation.inference import newey_west
from validation.pit_data import PITData

D = dt.date


class RankingAdditionsTest(unittest.TestCase):
    def test_buckets_and_monotonicity_known_answer(self):
        scores = {f"t{i}": i for i in range(10)}
        returns = {t: s / 100 for t, s in scores.items()}
        means = ranking_ic.buckets(scores, returns, 5)
        self.assertEqual([round(v, 3) for v in means], [0.085, 0.065, 0.045, 0.025, 0.005])
        self.assertAlmostEqual(ranking_ic.monotonicity(means), 1.0)
        self.assertAlmostEqual(ranking_ic.monotonicity(means[::-1]), -1.0)
        self.assertEqual(len(ranking_ic.buckets(scores, returns, 10)), 10)

    def test_hansen_hodrick_known_answer(self):
        # mean 3, residuals -2..2 reordered: sum e^2 = 10, sum e_t e_(t-1) = 4, variance (10 + 2*4)/25
        series = [1.0, 2.0, 3.0, 4.0, 5.0]
        out = ranking_ic.ic_inference(series, 2, trials=500)
        self.assertAlmostEqual(out["hac"]["se"], math.sqrt(18 / 25))
        self.assertEqual((out["hac"]["estimator"], out["hac"]["lags"], out["hac"]["df"]), ("hansen_hodrick", 1, 1))
        t = 3 / math.sqrt(18 / 25)
        self.assertAlmostEqual(out["hac"]["t"], t)
        self.assertAlmostEqual(out["hac"]["p_one_sided"], 0.5 - math.atan(t) / math.pi)
        self.assertAlmostEqual(out["hac"]["p_two_sided"], 2 * out["hac"]["p_one_sided"])
        self.assertAlmostEqual(out["icir"], 3 / st.stdev(series))
        self.assertEqual(out["positive_share"], 1.0)
        self.assertLess(out["ci95"][0], 3)
        self.assertGreater(out["ci95"][1], 3)
        self.assertEqual(out, ranking_ic.ic_inference(series, 2, trials=500))

    def test_non_positive_variance_falls_back_to_newey_west(self):
        series = [1.0, -0.8] * 10
        self.assertLess(ranking_ic.hansen_hodrick_variance(series, 1), 0)
        out = ranking_ic.hac_mean(series, 2)
        self.assertEqual((out["estimator"], out["lags"]), ("newey_west", 4))
        expected = newey_west(series, [], lags=4)["coefficients"]["alpha"]
        self.assertAlmostEqual(out["t"], expected["t"])
        self.assertEqual(out["p_one_sided"], ranking_ic.student_t_sf(out["t"], out["df"]))
        short = ranking_ic.hac_mean([1.0, -0.8] * 2, 2)
        self.assertEqual((short["estimator"], short["t"]), ("newey_west", None))

    def test_size_under_the_pure_overlap_null(self):
        """Monthly cohorts of 6 month sums of independent shocks, true mean 0, nominal 5%."""
        rng, trials, n = random.Random(7), 4000, 156
        old = new = 0
        for _ in range(trials):
            shocks = [rng.gauss(0, 1) for _ in range(n + 5)]
            series = [math.fsum(shocks[i:i + 6]) for i in range(n)]
            # The test it replaces: Bartlett with 6 lags against the normal.
            old += newey_west(series, [], lags=6)["coefficients"]["alpha"]["t"] > st.NormalDist().inv_cdf(0.95)
            new += ranking_ic.hac_mean(series, 6)["p_one_sided"] < 0.05
        self.assertGreater(old / trials, 0.08)
        self.assertLess(new / trials, old / trials - 0.015)
        self.assertLessEqual(new / trials, 0.07)

    def test_student_t_tail_matches_table_values(self):
        table = {(6.314, 1): 0.05, (12.706, 1): 0.025, (2.920, 2): 0.05, (2.015, 5): 0.05, (2.571, 5): 0.025,
                 (1.812, 10): 0.05, (2.228, 10): 0.025, (2.764, 10): 0.01, (1.697, 30): 0.05, (2.750, 30): 0.005,
                 (1.658, 120): 0.05}
        for (t, df), tail in table.items():
            self.assertAlmostEqual(ranking_ic.student_t_sf(t, df), tail, delta=tail * 2e-3, msg=(t, df))
            self.assertAlmostEqual(ranking_ic.student_t_sf(-t, df), 1 - ranking_ic.student_t_sf(t, df))
        for t in (0.3, 2.0, 15.0):  # closed forms of df 1 and 2
            self.assertAlmostEqual(ranking_ic.student_t_sf(t, 1), 0.5 - math.atan(t) / math.pi, places=12)
            self.assertAlmostEqual(ranking_ic.student_t_sf(t, 2), 0.5 * (1 - t / math.sqrt(2 + t * t)), places=12)
        self.assertEqual(ranking_ic.student_t_sf(0, 7), 0.5)
        self.assertAlmostEqual(ranking_ic.student_t_sf(1.96, 10 ** 6), 1 - st.NormalDist().cdf(1.96), places=5)
        with self.assertRaises(ValueError):
            ranking_ic.student_t_sf(1, 0)

    def test_degrees_of_freedom_follow_cohorts_and_horizon(self):
        self.assertEqual([ranking_ic.hac_df(n, h) for n, h in ((163, 6), (163, 3), (163, 36), (11, 6), (0, 6))],
                         [26, 53, 3, 1, 1])
        series = [0.1, 0.3, -0.1, 0.4, 0.2, 0.0] * 8
        hac = ranking_ic.hac_mean(series, 6)
        self.assertEqual(hac["df"], 7)
        self.assertEqual(hac["p_two_sided"], 2 * ranking_ic.student_t_sf(abs(hac["t"]), 7))
        self.assertGreater(hac["p_two_sided"], 2 * (1 - st.NormalDist().cdf(abs(hac["t"]))))
        statistics = fd_protocol.design()["statistics"]
        self.assertEqual(statistics["p_reference"]["distribution"], "student_t")
        self.assertEqual(statistics["hac"]["estimator"], "hansen_hodrick")
        self.assertNotIn("hac_lags", statistics)

    def test_lags_and_degenerate_series(self):
        series = [0.001 * i for i in range(48)]
        self.assertEqual([ranking_ic.hac_mean(series, h)["lags"] for h in (3, 12)], [2, 11])
        self.assertIsNone(ranking_ic.ic_inference([0.1] * 40, 6, trials=0)["hac"]["p_one_sided"])
        self.assertIsNone(ranking_ic.ic_inference([0.1, 0.2], 6, trials=0)["hac"]["t"])


class GateTest(unittest.TestCase):
    def setUp(self):
        self.p = fd_protocol.design()

    def gate(self, fid="A2", **changes):
        return fe.gates(self.p["factors"][fid], fx.values(**changes), self.p)

    def test_all_gates_pass(self):
        out = self.gate()
        self.assertTrue(out["promoted"] and out["indication"] and not out["abandoned"])
        self.assertIsNone(out["gates"]["g9_exposed"])

    def test_each_gate_alone_blocks_promotion(self):
        cases = dict(g1_sign=dict(ic=-0.05), g2_bh=dict(bh=0.11), g3_min_ic=dict(ic=0.0199),
                     g4_horizons=dict(ic_consistency=[0.03, -0.01]), g5_subperiods=dict(subperiod_ic=[0.1, -0.1, None]),
                     g6_q1_excess=dict(q1_excess_pp_year=0.99), g7_unseen=dict(unseen_ic=-0.001),
                     g8_hist=dict(hist_ic=-0.001))
        for gate, change in cases.items():
            out = self.gate(**change)
            self.assertFalse(out["gates"][gate], gate)
            self.assertFalse(out["promoted"], gate)
        self.assertFalse(self.gate(promotable=False)["promoted"])

    def test_boundaries_are_inclusive_where_registered(self):
        self.assertTrue(self.gate(ic=0.02, bh=0.10, q1_excess_pp_year=1.0, p=0.05)["promoted"])
        self.assertTrue(self.gate(ic=0.02, q1_excess_pp_year=1.0, p=0.05)["indication"])
        self.assertFalse(self.gate(p=0.0501)["indication"])

    def test_price_and_exposed_rules(self):
        self.assertIsNone(self.gate("C1", hist_ic=None)["gates"]["g8_hist"])
        self.assertTrue(self.gate("C1", hist_ic=None)["promoted"])
        self.assertFalse(self.gate("A2", hist_ic=None)["promoted"])
        self.assertFalse(self.gate("B1", unseen_q1_excess_pp=-0.1)["gates"]["g9_exposed"])
        self.assertTrue(self.gate("C1", unseen_q1_excess_pp=-0.1)["promoted"])

    def test_abandoned_only_on_sign_or_bh(self):
        self.assertTrue(self.gate(ic=-0.1)["abandoned"])
        self.assertTrue(self.gate(bh=0.5)["abandoned"])
        self.assertFalse(self.gate(q1_excess_pp_year=0)["abandoned"])
        self.assertTrue(self.gate(p=None, bh=1.0)["abandoned"])

    def test_missing_p_stays_in_the_family(self):
        out = fe.family_adjust(dict(a=0.01, b=None))
        self.assertEqual((out["a"]["holm"], out["a"]["bh"]), (0.02, 0.02))
        self.assertEqual((out["b"]["p"], out["b"]["holm"]), (None, 1.0))


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.p = fd_protocol.design()

    def decide(self, promoted=(), indications=(), fragile=(), post_hoc=False):
        members = self.p["families"]["F_P"]["members"]
        base = {f: dict(promoted=f in promoted, indication=f in indications) for f in members}
        variants = {v["id"]: {f: dict(promoted=f in promoted and not (f in fragile and v["id"] == "df_void"),
                                      indication=False) for f in members} for v in self.p["sensitivities"]}
        return fe.decide(base, variants, self.p, post_hoc)

    def test_known_answers(self):
        self.assertEqual(self.decide(promoted=["C1"])["decision"], "GO")
        self.assertEqual(self.decide(promoted=["C1"], fragile=["C1"])["decision"], "HOLD")
        self.assertEqual(self.decide(promoted=["C1"], fragile=["C1"])["fragile_promoted"], {"C1": ["df_void"]})
        self.assertEqual(self.decide(indications=["A1", "C1"])["decision"], "HOLD")
        self.assertEqual(self.decide(indications=["A1", "A2", "A3"])["decision"], "STOP")
        self.assertEqual(self.decide()["decision"], "STOP")
        self.assertEqual(self.decide(promoted=["C1", "A1"], fragile=["A1"])["robust_promoted"], ["C1"])

    def test_post_hoc_promotes_nothing(self):
        out = self.decide(promoted=["C1"], post_hoc=True)
        self.assertIsNone(out["decision"])
        self.assertEqual(out["promoted"], [])

    def test_every_mandatory_sensitivity_is_needed(self):
        with self.assertRaises(ValueError):
            fe.decide({f: dict(promoted=False, indication=False) for f in self.p["families"]["F_P"]["members"]},
                      {}, self.p)


class SensitivityTest(unittest.TestCase):
    def setUp(self):
        self.data, _ = fx.market(n=20)
        self.by_id = {v["id"]: v for v in fx.protocol()["sensitivities"]}

    def returns(self, data, t, d):
        i = data.days.index(d)
        return data.P[t][d] / data.P[t][data.days[i - 1]] - 1

    def test_void_day_and_day_return_leave_other_days_alone(self):
        original = self.data.P["DF"][D(2013, 5, 24)]
        view, _ = fe.adjust(self.data, self.by_id["df_void"])
        self.assertAlmostEqual(self.returns(view, "DF", D(2013, 5, 24)), 0)
        self.assertAlmostEqual(self.returns(view, "DF", D(2013, 5, 27)), self.returns(self.data, "DF", D(2013, 5, 27)))
        self.assertEqual(self.data.P["DF"][D(2013, 5, 24)], original)
        view, _ = fe.adjust(self.data, self.by_id["f17_yahoo"])
        self.assertAlmostEqual(self.returns(view, "T10", D(2015, 3, 2)), 0.03)
        with self.assertRaises(ValueError):
            fe.adjust(self.data, dict(kind="void_day", events=[["NOPE", "2013-05-24"]]))

    def test_terminal_variants(self):
        view, _ = fe.adjust(self.data, self.by_id["sivb_sbny_zero"])
        self.assertEqual(view.terminal["SIVB"][1], 0.0)
        view, options = fe.adjust(self.data, self.by_id["unverified_minus30"])
        self.assertAlmostEqual(view.terminal["T00"][1], 0.7 * self.data.P["T00"][max(self.data.P["T00"])])
        self.assertAlmostEqual(view.terminal["T01"][1], 0.7 * self.data.P["T01"][max(self.data.P["T01"])])
        self.assertGreater(view.terminal["T01"][0], max(self.data.P["T01"]))
        for t in ("WBA", "ABMD", "SIVB"):
            self.assertEqual(view.terminal[t], self.data.terminal[t])
        self.assertEqual(options["changed"], 2)
        view, _ = fe.adjust(self.data, self.by_id["contingent_nominal"])
        self.assertAlmostEqual(view.terminal["WBA"][1] / self.data.terminal["WBA"][1], 14.45 / 11.45)
        self.assertAlmostEqual(view.terminal["ABMD"][1] / self.data.terminal["ABMD"][1], 415 / 380)

    def test_hist_delisting_needs_the_drop(self):
        view, options = fe.adjust(self.data, self.by_id["hist_delisting_minus30"])
        self.assertEqual(options["changed"], 0)
        last = max(self.data.P["T01"])
        self.data.P["T01"][last] = self.data.P["T01"][last] * 0.01
        view, options = fe.adjust(self.data, self.by_id["hist_delisting_minus30"])
        self.assertEqual(options["changed"], 1)
        self.assertAlmostEqual(view.terminal["T01"][1], 0.7 * self.data.P["T01"][last])


class UniverseTest(unittest.TestCase):
    def setUp(self):
        self.p = fx.protocol()
        self.data, q = fx.market(n=20)
        self.panel = fx.panel(self.data, q, self.p)
        self.signals = fe.period_signals(self.data, self.p, "primary")

    def cohorts(self, **options):
        merged = dict(fe.adjust(self.data, None)[1], **options)
        return fe.universe_cohorts(self.data, self.panel, self.signals, merged)

    def names(self, universe, fid, row_filter):
        return {t for t, r in row_filter["names"].items() if fe.in_universe(r, fid, universe, self.p)}

    def test_every_member_is_a_name_or_a_counted_exclusion(self):
        for c in self.cohorts():
            self.assertEqual(len(c["names"]) + sum(c["excluded"].values()), 20)
        self.assertGreater(self.cohorts()[-1]["excluded"]["terminal"], 0)

    def test_universes(self):
        c = self.cohorts()[0]
        u = self.names("U_EVAL", "C1", c)
        self.assertEqual(set(c["names"]) - u, {"T02", "T03", "T04"})  # Money, unknown sector, mcap
        self.assertEqual(self.names("U_PIT_ALL", "A1", c), set(c["names"]))
        self.assertIn("T04", self.names("U_OWN", "C1", c))
        self.assertNotIn("T04", self.names("U_OWN", "D1", c))
        self.assertFalse(self.names("U_UNSEEN", "C1", c) & {t for t, p in self.data.prior.items() if p})

    def test_universe_variants_report_the_member_dates_they_touch(self):
        by_id = {v["id"]: v for v in self.p["sensitivities"]}
        months = len(self.signals)
        for name in ("current_sector", "mrna_excluded", "exclude_debt_assumed_zero", "exclude_mcap_fallback"):
            sample = fe.Sample(self.data, self.panel, self.p, by_id[name])
            self.assertEqual(sample.options["changed"], months, name)  # one security at every signal
        self.assertEqual(fe.Sample(self.data, self.panel, self.p).options["changed"], 0)

    def test_variants_of_the_universe(self):
        c = self.cohorts(current_sector=True)[0]
        self.assertIn("T03", self.names("U_EVAL", "C1", c))
        c = self.cohorts(exclude_flag="debt_assumed_zero", exclude_labels=frozenset({"MRNA"}))[0]
        self.assertFalse({"T06", "MRNA"} & set(c["names"]))

    def test_missing_rows_and_wrong_sectors_are_errors(self):
        key = ("DF", self.signals[0][1])
        row = self.panel.pop(key)
        with self.assertRaisesRegex(ValueError, "no row"):
            self.cohorts()
        self.panel[key] = dict(row, sector_ff12="Money")
        with self.assertRaisesRegex(ValueError, "point-in-time sector"):
            self.cohorts()
        self.panel[key] = {k: v for k, v in row.items() if k != "mcap_unreliable"}
        with self.assertRaisesRegex(ValueError, "lacks"):
            self.cohorts()

    def test_coverage_rule_drops_the_least_covered_factor(self):
        for i, key in enumerate(sorted(self.panel)):
            if i % 2:
                del self.panel[key]["SUE"]
        out = fe.coverage_rule(self.cohorts(), self.p["factors"], self.p["families"]["F_P"]["members"], minimum=12)
        self.assertEqual(out["dropped_factors"], ["E1"])


class ForwardAndGuardTest(unittest.TestCase):
    def test_guard_refuses_curated_data_without_a_frozen_protocol(self):
        data, panel, hist, hist_panel, p, variants = fx.study()
        data.manifest = dict(kind="curated_historical")
        with self.assertRaises(fd_protocol.NotFrozen):
            fe.forward_table(data, [], [6], p["periods"]["exploratory"])
        with self.assertRaises(fd_protocol.NotFrozen):
            fe.evaluate(data, panel, hist, hist_panel, p, variants)

    def test_run_refuses_without_a_protocol(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SystemExit, "No frozen protocol"):
            fe.run(tmp, tmp)

    def test_period_cut_and_cache(self):
        p = fx.protocol()
        data, q = fx.market(n=20)
        panel = fx.panel(data, q, p)
        period = p["periods"]["exploratory"]
        cohorts = fe.universe_cohorts(data, panel, fe.period_signals(data, p, "primary"))
        with tempfile.TemporaryDirectory() as tmp:
            first = fe.forward_table(data, cohorts, [6], period, cache_dir=tmp, key=dict(a=1))
            self.assertEqual(first, fe.forward_table(data, [], [6], period, cache_dir=tmp, key=dict(a=1)))
        self.assertLess(max(e for _, e, _ in first), D(2019, 7, 1))
        statuses = {s for _, s in first.values()}
        self.assertTrue({"priced", "settlement", "last_price"} <= statuses)

    def test_runs_on_a_pit_dataset(self):
        data, q = fx.market(n=20, last=D(2015, 12, 31))
        p = fx.protocol()
        p["statistics"]["min_names_per_cohort"] = 10
        old = D(1990, 1, 1)
        ids = sorted(data.prior)
        tables = dict(
            securities=[(t, data.prior[t]) for t in ids],
            membership_events=[(t, old, old, True) for t in ids],
            sector_events=[(t, *r) for t in ids for r in data.S[t]],
            identity=[(t, "1", "verified") for t in ids],
            prices={t: {d: v for d, v in s.items()} for t, s in data.P.items()})
        with tempfile.TemporaryDirectory() as tmp:
            pit = PITData(pit_fixture.write(Path(tmp) / "pit", data.days, tables, optional=("identity",)))
            panel = fx.panel(pit, q, p)
            sample = fe.Sample(pit, panel, p, cache_dir=Path(tmp) / "cache")
            cell = sample.cell(fe.factor_scorer("A1", "U_EVAL", 1, p), 6, full=False)
        self.assertGreater(cell["cohorts"], 10)


class EvaluationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data, panel, hist, hist_panel, cls.p, variants = fx.study()
        cls.out = fe.evaluate(data, panel, hist, hist_panel, cls.p, variants)

    def test_known_effects_are_promoted_with_their_sign(self):
        factors = self.out["decision"]["factors"]
        for fid in ("A1", "B3", "B2"):
            self.assertTrue(factors[fid]["promoted"], (fid, factors[fid]))
            self.assertGreater(factors[fid]["ic"], 0.1)
        self.assertEqual(factors["B2"]["direction"], -1)  # two-sided: the observed sign is used
        self.assertEqual(factors["B3"]["direction"], -1)  # registered negative
        for fid, f in factors.items():
            if fid not in ("A1", "B2", "B3"):
                self.assertFalse(f["promoted"], (fid, f))
        self.assertEqual(self.out["decision"]["decision"], "GO")

    def test_every_declared_cell_and_sensitivity_is_reported(self):
        self.assertEqual(set(self.out["cells"]["cells"]), {c["id"] for c in self.p["cells"]})
        self.assertLessEqual(len(self.p["cells"]), self.p["budgets"]["factor_cell"])
        self.assertEqual(set(self.out["decision"]["sensitivities"]), {v["id"] for v in self.p["sensitivities"]})
        self.assertEqual(len(self.out["secondary"]["factors"]), 6)
        self.assertFalse(any(f["promoted"] for f in self.out["secondary"]["factors"].values()))
        cell = self.out["cells"]["cells"]["A1|U_EVAL|6"]
        self.assertIn("settlement", cell["forward_status"])
        self.assertEqual(len(cell["decile_return_pct"]), 10)
        self.assertGreater(cell["q1_minus_universe_pp"], 0)
        self.assertGreater(cell["monotonicity"], 0.5)
        self.assertEqual(cell["sector_positive_share"], 1.0)
        self.assertIsNotNone(cell["monotonic_relation"])

    def test_cfo_momentum_and_redundancy_are_descriptive(self):
        out = self.out["redundancy"]
        self.assertEqual(len(out["pairs"]), 91)
        self.assertEqual(set(out["cfo_momentum"]["blends"]), {"K2", "K3", "K4"})
        slopes = out["cfo_momentum"]["fama_macbeth"]["slopes"]
        self.assertGreater(slopes["A1"]["t"], 2)
        self.assertLess(abs(slopes["B1"]["mean_pp"]), slopes["A1"]["mean_pp"])

    def test_every_report_block_renders_the_json_of_a_run(self):
        stored = {k: json.loads(json.dumps(v, default=str, allow_nan=False)) for k, v in self.out.items()}
        text = "".join(f"<!-- fd:{n} -->\n<!-- /fd:{n} -->\n" for n in sorted(fd_report.BLOCKS))
        out = fd_report.render(text, stored.__getitem__)
        self.assertIn("| Decisão | GO |", out)
        self.assertEqual(len(fd_report.BLOCKS), 7)
        self.assertEqual(out, fd_report.render(out, stored.__getitem__))

    def test_a_dropped_factor_is_gated_and_promotable_on_its_own_universe(self):
        data, panel, hist, hist_panel, _, variants = fx.study()
        p = fx.protocol(required=[f for f in fd_protocol.PRIMARY if f != "A1"], trials=0)
        self.assertEqual(p["universes"]["dropped_factor_rule"], "u_own_primary")
        sample = fe.Sample(data, panel, p)
        past = fe.Sample(hist, hist_panel, p, hist=True)
        out, cells, _ = fe.evaluate_family(sample, past, p)
        self.assertEqual(out["A1"]["universe"], "U_OWN")
        self.assertTrue(out["A1"]["promoted"] and out["A1"]["indication"])
        self.assertLess(out["A1"]["bh"], 0.10)
        self.assertEqual(out["A1"]["q1_excess_pp_year"], cells["A1|U_OWN|6"]["q1_excess_pp_year"])
        self.assertEqual(cells["A1|U_OWN|6"]["p"], out["A1"]["p"])
        self.assertIn("A1|U_OWN|3", cells)
        self.assertNotIn("A1|U_EVAL|6", cells)
        p["universes"]["dropped_factor_rule"] = "u_own_not_promotable"
        strict = fe.evaluate_family(sample, past, p)[0]
        self.assertFalse(strict["A1"]["promoted"] or strict["A1"]["indication"])

    def test_missing_variant_panel_is_refused(self):
        data, panel, hist, hist_panel, p, _ = fx.study()
        with self.assertRaisesRegex(ValueError, "variant panels"):
            fe.evaluate(data, panel, hist, hist_panel, p, {})


if __name__ == "__main__":
    unittest.main()
