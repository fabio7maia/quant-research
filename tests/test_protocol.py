"""Guards for the frozen audit protocol and the reported checkpoints. No market data."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import unittest

from ingestion.normalize import COHORT
from strategies.ranking import SPECS, SUPPORTED
from validation.parity import NAV

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/independent-audit"
PROTOCOL = RESULTS / "frozen/protocol-v1.json"
CHECKPOINTS = RESULTS / "frozen/checkpoints-v1.csv"
MARKDOWN = ROOT / "research/independent-audit/PROTOCOL.md"
PROTOCOL_V2 = RESULTS / "frozen/protocol-v2.json"
MARKDOWN_V2 = ROOT / "research/independent-audit/PROTOCOL-v2.md"
PROTOCOL_V3 = RESULTS / "frozen/protocol-v3.json"
MARKDOWN_V3 = ROOT / "research/independent-audit/PROTOCOL-v3.md"
V2_SHA = "09e0d23b2b73fdbd37b5e3ba3cc26873b6bd90154168e7ef5316d496275a34f4"
V1_SHA = "f3641afa9e57d528168005672a6956f080909aafc3de73fdcfbe1913e00701fe"
KEYS = {"end_rule", "windows", "strategies", "controls", "universes", "corrected_rules", "ladder",
        "interpretation_variants", "metrics", "statistics", "verdict_rules", "score_rubric",
        "tolerances", "seeds"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(text):
    """Dossier notation: decimal comma, dot for thousands, optional %, $ and signs."""
    t = text.replace("−", "-").replace("%", "").replace("$", "").replace("+", "").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    return float(t)


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
        with CHECKPOINTS.open(newline="", encoding="utf-8") as f:
            cls.rows = list(csv.DictReader(f))

    def test_protocol_has_every_section(self):
        self.assertLessEqual(KEYS, set(self.protocol))
        self.assertEqual(self.protocol["protocol_version"], "v1")

    def test_hashes_are_frozen(self):
        text = MARKDOWN.read_text(encoding="utf-8")
        self.assertIn(sha(PROTOCOL), text)
        self.assertIn(sha(CHECKPOINTS), text)
        self.assertEqual(self.protocol["checkpoints"]["sha256"], sha(CHECKPOINTS))
        source = self.protocol["source"]
        self.assertEqual(source["dossier_sha256"], sha(ROOT / source["dossier"]))

    def test_legacy_specs_match_code(self):
        declared = {**self.protocol["strategies"], **self.protocol["controls"]}
        self.assertEqual(set(declared), set(SUPPORTED) | {"S09"})
        for key, spec in SPECS.items():
            with self.subTest(key):
                got = declared[key]
                self.assertEqual((got["score"], got["allocation"], got["positions"], got["frequency_months"]), spec)

    def test_ensembles_and_special_cases(self):
        strategies = self.protocol["strategies"]
        self.assertEqual(strategies["S04"]["sleeves"], ["S01", "S06", "S07", "S10"])
        self.assertEqual((strategies["S11"]["base"], strategies["S11"]["sleeves"]), ("S01", 6))
        self.assertEqual(strategies["S08"]["eligibility_profile"], "v6")
        self.assertEqual(strategies["S09"]["implemented_in"], "phase-6")
        self.assertEqual(self.protocol["universes"]["U34"]["tickers"], COHORT)

    def test_candidates_catalog(self):
        catalog = json.loads((ROOT / "strategies/candidates.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog["common"]["leverage"], 1.0)
        entries = {s["id"]: s for s in catalog["strategies"]}
        self.assertEqual(list(entries), [f"S{i:02d}" for i in range(1, 12)])
        for key in ("S08", "S09"):
            self.assertEqual(entries[key]["status"], "reported_unreplicated")
        frozen = self.protocol["strategies"]
        for key, entry in entries.items():
            if "months" in entry:
                with self.subTest(key):
                    self.assertEqual((entry["n"], entry["allocation"], entry["months"]),
                                     (frozen[key]["positions"], frozen[key].get("allocation", "PO1"),
                                      frozen[key]["rebalance_months"]))

    def test_checkpoints_match_dossier_lines(self):
        dossier = (ROOT / self.protocol["source"]["dossier"]).read_text(encoding="utf-8").split("\n")
        self.assertTrue(self.rows)
        for row in self.rows:
            with self.subTest(row=row):
                line = int(row["dossier_line"])
                self.assertTrue(1 <= line <= len(dossier))
                self.assertIn(row["value_as_written"], dossier[line - 1])
                value = float(row["value"])
                self.assertTrue(math.isfinite(value))
                self.assertEqual(value, number(row["value_as_written"]))
                self.assertTrue(row["strategy"] and row["metric"] and row["window"])

    def test_checkpoints_are_unique(self):
        keys = [tuple(r[k] for k in ("table", "label", "universe", "window", "metric", "positions",
                                     "rebalance", "fee_pct", "dossier_line")) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_main_table_agrees_with_existing_references(self):
        main = {(r["strategy"], r["metric"], r["window"]): float(r["value"])
                for r in self.rows if r["table"] == "V.1"}
        for key, nav in NAV.items():
            self.assertEqual(main[(key, "final_nav_usd", "2013-2025")], nav, key)
        with (ROOT / "results/reported-checkpoints.csv").open(newline="") as f:
            for ref in csv.DictReader(f):
                key = {"CashQuality": "S08", "QARP4": "S09"}.get(ref["strategy"], ref["strategy"])
                table = "qarp-results" if key == "S09" else "V.1"
                for metric in ("cagr_pct", "max_drawdown_pct", "sharpe"):
                    values = [float(r["value"]) for r in self.rows
                              if (r["table"], r["strategy"], r["metric"], r["window"]) == (table, key, metric, "2013-2025")]
                    self.assertEqual(values, [float(ref[metric])], (key, metric))

    def test_no_at_sign_in_committed_results(self):
        files = [p for p in RESULTS.rglob("*") if p.is_file()]
        self.assertTrue(files)
        for path in files:
            self.assertNotIn(b"@", path.read_bytes(), str(path))

    def test_v1_is_untouched(self):
        self.assertEqual(sha(PROTOCOL), V1_SHA)

    def test_v2_hash_and_supersedes(self):
        v2 = json.loads(PROTOCOL_V2.read_text(encoding="utf-8"))
        text = MARKDOWN_V2.read_text(encoding="utf-8")
        self.assertEqual(v2["protocol_version"], "v2")
        self.assertIn(sha(PROTOCOL_V2), text)
        self.assertIn(V1_SHA, text)
        self.assertEqual(v2["supersedes"]["sha256"], V1_SHA)

    def test_v2_changes_only_the_open_points(self):
        v2 = json.loads(PROTOCOL_V2.read_text(encoding="utf-8"))
        v1 = self.protocol
        changed = {k for k in v1 if v1[k] != v2[k]}
        self.assertEqual(changed, {"protocol_version", "change_rule", "corrected_rules", "verdict_rules"})
        self.assertEqual(set(v2) - set(v1), {"supersedes", "amendments"})
        self.assertEqual(v2["corrected_rules"]["eligibility_profiles"]["S08"], "v6")
        verdict = v2["verdict_rules"]
        self.assertIn("BOTH", verdict["corrected_on_U_PIT_over_R"]["refuted_in_corrected_version"])
        self.assertEqual(verdict["corrected_on_U_PIT_over_R"]["supported"],
                         v1["verdict_rules"]["corrected_on_U_PIT_over_R"]["supported"])
        self.assertIn("only not_reproduced", verdict["legacy"]["inconclusive_for_data"]["replaces"])

    def test_v3_changes_only_the_corrected_engine(self):
        self.assertEqual(sha(PROTOCOL_V2), V2_SHA)
        v2 = json.loads(PROTOCOL_V2.read_text(encoding="utf-8"))
        v3 = json.loads(PROTOCOL_V3.read_text(encoding="utf-8"))
        self.assertIn(sha(PROTOCOL_V3), MARKDOWN_V3.read_text(encoding="utf-8"))
        self.assertEqual(v3["supersedes"]["sha256"], V2_SHA)
        changed = {k for k in v2 if v2[k] != v3[k]}
        self.assertEqual(changed, {"protocol_version", "status", "corrected_rules", "ladder", "supersedes", "amendments"})
        self.assertEqual(set(v3) - set(v2), {"corrected_sensitivities"})
        rules = v3["corrected_rules"]
        for key in v2["corrected_rules"]:
            self.assertEqual(rules[key], v2["corrected_rules"][key], key)
        self.assertEqual(v3["ladder"]["order"][:10], v2["ladder"]["order"])
        for section, name in (("identity", "overrides"), ("successor_linking", "pairs")):
            frozen = rules[section]
            self.assertEqual(frozen[name + "_sha256"], sha(ROOT / frozen[name + "_file"]), section)


if __name__ == "__main__":
    unittest.main()
