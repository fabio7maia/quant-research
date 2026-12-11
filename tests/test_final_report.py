"""Guards for the Phase 11 verdicts, scores and report. Committed aggregates only, no market data."""
import json
import re
import unittest

from validation import final_report as fr

REPORT_PRESENT = fr.TEMPLATE.exists() or fr.REPORT.exists()


class RuleTests(unittest.TestCase):
    def refutation(self, low21=False, low63=False, point=False):
        return {"upper_cagr_difference_below_half": {"21": low21, "63": low63},
                "point_not_positive_and_percentile_below_075": point}

    def test_corrected_status(self):
        status = fr.corrected_status
        self.assertEqual(status(0.5, self.refutation(), True, 1.0, 3, 1), "inconclusive_for_data")
        self.assertEqual(status(0.9, self.refutation(point=True), False, 0.2, 0, -1), "refuted")
        self.assertEqual(status(0.9, self.refutation(low21=True), False, 0.8, 2, 1), "inconclusive")
        self.assertEqual(status(0.9, self.refutation(True, True), False, 0.8, 2, 1), "refuted")
        self.assertEqual(status(0.9, self.refutation(), True, 0.95, 2, 0.1), "supported")
        self.assertEqual(status(0.9, self.refutation(), False, 0.99, 3, 5), "inconclusive")

    def test_final_verdict_keeps_both_statuses(self):
        self.assertEqual(fr.final_verdict("reproduced", "inconclusive"),
                         "reproduzida; inconclusiva na versão corrigida")
        self.assertEqual(fr.final_verdict("reproduced", "refuted"), "refutada na versão corrigida")

    def test_scores(self):
        self.assertEqual(fr.methodological_quality("S01")["score"], 0)
        self.assertNotIn("F05", fr.methodological_quality("S09")["findings"])
        self.assertAlmostEqual(fr.robustness_score(1, 1, 3, 1), 100)
        self.assertAlmostEqual(fr.reproducibility_score("not_reproduced", 1.0), 51)
        self.assertAlmostEqual(fr.risk_score(-30, 20, -15), 100 - 20 - 15 - 15)
        self.assertAlmostEqual(fr.risk_score(-90, 100, -80), 0)
        self.assertAlmostEqual(fr.potential_score("refuted", 50, 20), 25)

    def test_worst_rolling_excess(self):
        nav = [(1, 100), (2, 110), (3, 99), (4, 99)]
        flat = [(d, 100) for d, _ in nav]
        worst, at = fr.worst_rolling_excess(nav, flat, sessions=2)
        self.assertAlmostEqual(worst, -10)
        self.assertEqual(at, 4)
        with self.assertRaises(ValueError):
            fr.worst_rolling_excess(nav, flat[:-1], sessions=2)

    def test_hand_typed_numbers(self):
        self.assertEqual(fr.hand_typed_numbers("a {{x}} 2026 S01 FF5 144 5%"), [])
        self.assertEqual(fr.hand_typed_numbers("CAGR 20,49 e 517 linhas"), ["20,49", "517"])


class SummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = fr.load()
        cls.summary = fr.read(fr.SUMMARY)

    def test_summary_is_current(self):
        self.assertEqual(self.summary, json.loads(fr.encode(fr.build_summary(self.data))))

    def test_every_strategy_has_statuses_verdict_and_five_scores(self):
        self.assertEqual(list(self.summary["strategies"]), fr.STRATEGIES)
        for key, s in self.summary["strategies"].items():
            with self.subTest(key):
                self.assertTrue(s["legacy_status"] and s["corrected_status"] and s["final_verdict"])
                self.assertEqual(len(s["scores"]), 5)
                self.assertTrue(all(0 <= v <= 100 for v in s["scores"].values()))

    def test_refuted_strategies_do_not_exclude_a_positive_excess(self):
        """The report says so: keep it true."""
        for key, s in self.summary["strategies"].items():
            if s["corrected_status"] == "refuted":
                block = self.data["bootstrap"]["results"]["corrected/U_PIT"][key]["base"]["EW"]["R"]
                self.assertGreater(block["63"]["cagr_difference_pp"][2], 0, key)

    def test_sources_exist_with_their_run(self):
        for row in self.summary["sources"]:
            with self.subTest(row["file"]):
                path = fr.ROOT / row["file"]
                self.assertEqual(fr.sha(path), row["sha256"])
                self.assertEqual(fr.read(path).get("run_sha256"), row["run_sha256"])

    def test_rolling_matches_the_committed_run(self):
        self.assertEqual(self.data["rolling"]["run_sha256"], self.data["corrected"]["run_sha256"])

    def test_no_email_address(self):
        for path in (fr.SUMMARY, fr.PROSPECTIVE, fr.ROLLING):
            self.assertNotIn("@", path.read_text(encoding="utf-8"), path.name)


@unittest.skipUnless(REPORT_PRESENT, "report template not written yet (Phase 11 in progress)")
class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = fr.load()
        cls.report = fr.REPORT.read_text(encoding="utf-8")

    def test_report_is_what_the_aggregates_render(self):
        self.assertEqual(self.report, fr.render(self.data, fr.build_summary(self.data)))

    def test_template_has_no_hand_typed_number(self):
        self.assertEqual(fr.hand_typed_numbers(fr.TEMPLATE.read_text(encoding="utf-8")), [])

    def test_cited_runs_and_hashes_exist(self):
        known = {r["sha256"] for r in fr.traceability(self.data)}
        known |= {r["run_sha256"] for r in fr.traceability(self.data)}
        known |= {fr.sha(p) for p in (fr.RESULTS / "sources").glob("*.json")}
        for digest in re.findall(r"\b[0-9a-f]{64}\b", self.report):
            self.assertIn(digest, known)

    def test_tables_against_the_raw_aggregates(self):
        """Read two printed tables back without the renderer's helpers."""
        cells = {}
        for line in self.report.split("### 8.1")[1].split("### 8.2")[0].splitlines():
            parts = [p.strip() for p in line.strip("|").split("|")]
            if line.startswith("| S"):
                cells[parts[0]] = float(parts[1].replace(",", "."))
        for key in fr.STRATEGIES:
            raw = self.data["corrected"]["universes"]["U_PIT"][key]["R"]["metrics"]["cagr_pct"]
            self.assertAlmostEqual(cells[key], raw, delta=0.0051, msg=key)


if __name__ == "__main__":
    unittest.main()
