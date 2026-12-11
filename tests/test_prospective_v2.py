"""prospective-v2 only clarifies the universe of the audit's prospective record. Committed files only."""
import hashlib
import json
import unittest

from validation import final_report as fr

V1 = fr.PROSPECTIVE
V2 = V1.with_name("prospective-v2.json")
V1_SHA256 = "fb5ecce25b3dc837e5e04378b619ca2ebd60152cd3ff0b55af5e96c53d50fd4b"


class ProspectiveV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v1 = json.loads(V1.read_text(encoding="utf-8"))
        cls.v2 = json.loads(V2.read_text(encoding="utf-8"))

    def test_v1_is_byte_identical(self):
        self.assertEqual(hashlib.sha256(V1.read_bytes()).hexdigest(), V1_SHA256)

    def test_v2_supersedes_v1(self):
        self.assertEqual(self.v2["supersedes"], {"file": V1.relative_to(fr.ROOT).as_posix(), "sha256": V1_SHA256})
        self.assertTrue(self.v2["clarification"])

    def test_every_strategy_is_on_u_pit_and_keeps_its_original_universe(self):
        self.assertEqual(list(self.v2["strategies"]), fr.STRATEGIES)
        for key, rule in self.v2["strategies"].items():
            with self.subTest(key):
                self.assertEqual(rule["universe"], "U_PIT")
                self.assertEqual(rule["original_universe"], "U150" if key == "S09" else "U34")

    def test_nothing_else_changes(self):
        restored = {k: v for k, v in self.v2.items() if k not in ("supersedes", "clarified_on", "clarification")}
        restored["strategies"] = {
            key: {**{f: v for f, v in rule.items() if f != "original_universe"}, "universe": rule["original_universe"]}
            for key, rule in self.v2["strategies"].items()
        }
        self.assertEqual(restored, self.v1)

    def test_no_email_address(self):
        self.assertNotIn("@", V2.read_text(encoding="utf-8"))

    def test_final_report_check_still_passes(self):
        fr.main(["--check"])  # raises SystemExit when a committed output is stale


if __name__ == "__main__":
    unittest.main()
