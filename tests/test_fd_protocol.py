import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from factors import panel as panels
from validation import factor_eval, fd_protocol, fd_registry, fd_report

CODE = ("code.py",)
INPUTS = (str(fd_protocol.SPINOFFS), str(fd_protocol.EVIDENCE), *map(str, fd_protocol.RIGHTS))


class Repo(unittest.TestCase):
    """A throwaway Git repository with synthetic code, inputs and dataset manifests."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.data = Path(tmp.name) / "data"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "fixture")
        self.git("config", "commit.gpgsign", "false")
        self.write("code.py", "x = 1\n")
        rows = "".join(f"S{i},2015-01-0{i + 1},yes,{i}.5\n" for i in range(9))
        self.write(str(fd_protocol.SPINOFFS), "label,ex_date,f17_event,yahoo_return_pct\n" + rows)
        self.write(str(fd_protocol.EVIDENCE),
                   "label,verdict,action\nOK,confirmed,none\nFIX,contradicted,override\n"
                   "OPEN,unresolved,sensitivity\nOPEN,confirmed,none\n")
        header = "label,value_per_share_usd,contingent_nominal_usd\n"
        self.write(str(fd_protocol.RIGHTS[0]), header + "FIX,10,3\nOK,5,0\n")
        self.write(str(fd_protocol.RIGHTS[1]), header + "OK2,380,35\n")
        self.write(str(fd_protocol.U_EVAL), json.dumps(dict(required_factors=[k for k in fd_protocol.PRIMARY
                                                                              if k != "E1"])))
        for name, relative in fd_protocol.DATA_PATHS.items():
            (self.data / relative).mkdir(parents=True)
            (self.data / relative / "manifest.json").write_text(json.dumps(dict(name=name)))
        self.commit()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")

    def freeze(self):
        return fd_protocol.freeze(self.root, self.data, code_files=CODE, inputs=INPUTS)

    def refused(self, message):
        with self.assertRaisesRegex(fd_protocol.NotFrozen, message):
            fd_protocol.require_frozen(self.root, self.data)


class FreezeTest(Repo):
    def test_freeze_commit_then_guard_passes(self):
        self.refused("No frozen protocol")
        sha = self.freeze()
        self.refused("Not committed")
        self.commit()
        frozen = fd_protocol.require_frozen(self.root, self.data)
        self.assertEqual((frozen.sha, frozen.post_hoc), (sha, False))
        p = frozen.protocol
        self.assertEqual(p["universes"]["dropped_factors"], ["E1"])
        by_id = {v["id"]: v for v in p["sensitivities"]}
        self.assertEqual(by_id["f17_yahoo"]["events"][1], ["S1", "2015-01-02", 0.015])
        self.assertEqual(by_id["unverified_minus30"]["verified"], ["FIX", "OK"])
        self.assertEqual(by_id["contingent_nominal"]["rights"],
                         {"FIX": dict(cash_usd=10.0, contingent_usd=3.0), "OK2": dict(cash_usd=380.0, contingent_usd=35.0)})
        self.assertLessEqual(len(p["cells"]), 130)
        self.assertEqual(set(p["data"]), set(fd_protocol.DATA_PATHS))
        self.assertEqual((p["primary_tests"], p["secondary_tests"]), (14, 6))
        self.assertEqual([e["kind"] for e in fd_registry.load(self.root)], ["protocol_freeze"])
        with self.assertRaisesRegex(fd_protocol.NotFrozen, "already frozen"):
            self.freeze()

    def test_dirty_tree_and_missing_coverage_refuse_the_freeze(self):
        self.write("other.py", "")
        with self.assertRaisesRegex(fd_protocol.NotFrozen, "dirty"):
            self.freeze()
        (self.root / "other.py").unlink()
        (self.root / fd_protocol.U_EVAL).unlink()
        self.commit()
        with self.assertRaisesRegex(fd_protocol.NotFrozen, "U_EVAL"):
            self.freeze()
        self.assertFalse((self.root / fd_protocol.PROTOCOL).exists())

    def test_changes_after_the_freeze_are_refused(self):
        self.freeze()
        self.commit()
        self.write("results/factor-discovery/factors/out.json", "{}")  # outputs do not dirty the tree
        fd_protocol.require_frozen(self.root, self.data)
        self.write("code.py", "x = 2\n")
        self.refused("dirty")
        self.commit()
        self.refused("code hashes differ")
        self.write("code.py", "x = 1\n")
        self.commit()
        manifest = self.data / fd_protocol.DATA_PATHS["pit"] / "manifest.json"
        manifest.write_text("{}")
        self.refused("data hashes differ")

    def test_an_edited_protocol_is_refused(self):
        self.freeze()
        self.commit()
        text = (self.root / fd_protocol.PROTOCOL).read_text().replace('"min_ic": 0.02', '"min_ic": 0.01')
        self.write(str(fd_protocol.PROTOCOL), text)
        self.refused("Modified")
        self.commit()
        self.refused("does not match")
        self.write(str(fd_protocol.SHA), fd_protocol.digest(self.root / fd_protocol.PROTOCOL) + "\n")
        self.commit()
        self.refused("exactly one commit")

    def amend(self):
        self.write("code.py", "x = 2\n")
        self.write(str(fd_protocol.AMENDMENTS / "a1.json"), json.dumps(dict(
            reason="synthetic fix", code={"code.py": fd_protocol.digest(self.root / "code.py")})))
        self.commit()

    def record_run(self, state="done"):
        fd_registry.append(self.root, [dict(kind="factor_run", config={}, state=state,
                                            commit=fd_protocol.head(self.root))])
        self.commit()

    def test_amendment_before_results_is_accepted_and_after_is_post_hoc(self):
        self.freeze()
        self.commit()
        self.amend()
        self.assertFalse(fd_protocol.require_frozen(self.root, self.data).post_hoc)
        self.record_run()
        self.assertFalse(fd_protocol.require_frozen(self.root, self.data).post_hoc)

    def test_a_failed_run_counts_as_results_seen(self):
        self.freeze()
        self.commit()
        self.record_run("failed")
        self.amend()
        self.assertTrue(fd_protocol.require_frozen(self.root, self.data).post_hoc)

    def test_amendment_after_results_is_post_hoc(self):
        self.freeze()
        self.commit()
        self.record_run()
        self.amend()
        self.assertTrue(fd_protocol.require_frozen(self.root, self.data).post_hoc)


class RunTest(Repo):
    """Registry and checkpoint of a run; the data and the evaluation are stubs."""

    def setUp(self):
        super().setUp()
        self.freeze()
        self.commit()
        stub = dict(primary={}, secondary={}, cells={}, redundancy={}, decision=dict(decision="STOP"))
        for patcher in (mock.patch.object(factor_eval, "PITData"), mock.patch.object(panels, "read"),
                        mock.patch.object(factor_eval, "evaluate", return_value=stub)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_stage(self, **kwargs):
        return factor_eval.run(self.root, self.data, **kwargs)

    def test_every_cell_is_registered_and_a_done_run_needs_force(self):
        self.assertEqual(self.run_stage()["decision"], "STOP")
        entries = fd_registry.load(self.root)
        kinds = [e["kind"] for e in entries]
        self.assertEqual(kinds.count("factor_cell"), len(fd_protocol.require_frozen(
            self.root, self.data).protocol["cells"]))
        self.assertEqual(kinds.count("sensitivity"), 12)
        run = entries[-1]
        checkpoint = json.loads((self.data / "runs/fd" / run["run_id"] / "run.json").read_text())
        self.assertEqual((checkpoint["state"], checkpoint["seed"]), ("done", 0))
        with self.assertRaisesRegex(SystemExit, "already done"):
            self.run_stage()
        self.run_stage(force="synthetic rerun")
        again = fd_registry.load(self.root)
        self.assertEqual(again[:len(entries)], entries)
        self.assertEqual(again[-1]["forced_reason"], "synthetic rerun")
        self.assertNotIn("skipped_budget", {e["state"] for e in again})

    def test_a_failure_is_recorded_and_raised(self):
        factor_eval.evaluate.side_effect = ValueError("boom")
        with self.assertRaisesRegex(ValueError, "boom"):
            self.run_stage()
        self.assertEqual(fd_registry.load(self.root)[-1]["state"], "failed")


class RegistryAndReportTest(unittest.TestCase):
    def test_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [dict(kind="portfolio_config", config=dict(n=i), state="done") for i in range(3)]
            out = fd_registry.append(tmp, rows, dict(portfolio_config=2))
            self.assertEqual([r["state"] for r in out], ["done", "done", "skipped_budget"])
            with self.assertRaises(ValueError):
                fd_registry.append(tmp, [dict(kind="x", state="running")])
            self.assertEqual(len(fd_registry.load(tmp)), 3)

    def test_report_blocks_are_filled_and_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / fd_report.RESULTS).mkdir(parents=True)
            (root / fd_report.DOCS).mkdir(parents=True)
            (root / fd_report.RESULTS / "secondary.json").write_text(json.dumps(
                dict(factors=dict(S1=dict(ic=0.0123, p=None, holm=1.0, bh=1.0)))))
            doc = root / fd_report.DOCS / "R.md"
            doc.write_text("text\n<!-- fd:secondary -->\n<!-- /fd:secondary -->\nmore\n")
            self.assertEqual(fd_report.run(root), [str(fd_report.DOCS / "R.md")])
            fd_report.run(root, write=True)
            self.assertIn("| S1 | 0,012 | — | 1,000 | 1,000 |", doc.read_text())
            self.assertEqual(fd_report.run(root), [])
            doc.write_text("<!-- fd:nope -->\n<!-- /fd:nope -->\n")
            with self.assertRaises(ValueError):
                fd_report.run(root)


if __name__ == "__main__":
    unittest.main()
