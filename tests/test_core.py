import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from ingestion.core import acquire
from ingestion.normalize import digest,verified
from validation.parity import compare,NAV

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.calls=[]
        self.jobs=[("yahoo-chart","https://example.invalid/a","yahoo/A.json"),("sp500-history","https://example.invalid/b","sp500/b")]
    def fake(self,root,job,agent):
        self.calls.append(job[2])
        p=root/job[2]; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(job[2])
        return dict(path=job[2],source_id=job[0],url=job[1],sha256=digest(p),bytes=p.stat().st_size,retrieved_at="2026-12-10T00:00:00Z",redistribution="pending_review")
    def test_resume_and_seal(self):
        def fail(root,job,agent):
            if job==self.jobs[1]: raise RuntimeError("interrupted")
            return self.fake(root,job,agent)
        with patch("ingestion.core.market_jobs",return_value=self.jobs):
            with self.assertRaises(RuntimeError):
                acquire("test","market",data_root=self.root,end_exclusive="2026-12-01",fetch=fail)
            self.assertFalse((self.root/"raw/test").exists())
            with self.assertRaises(ValueError): verified(self.root/"staging/test")
            acquire("test","market",data_root=self.root,end_exclusive="2026-12-01",fetch=self.fake)
            self.assertEqual(self.calls,[x[2] for x in self.jobs])
            self.assertEqual(len(verified(self.root/"raw/test")[1]),2)
            with self.assertRaises(FileExistsError): acquire("test","market",data_root=self.root,end_exclusive="2026-12-01",fetch=self.fake)
    def test_core_seed_and_blocked_sec(self):
        import urllib.error
        with patch("ingestion.core.market_jobs",return_value=self.jobs):
            acquire("market","market",data_root=self.root,end_exclusive="2026-12-01",fetch=self.fake)
            def blocked(root,job,agent):
                raise urllib.error.HTTPError(job[1],403,"Forbidden",{},None)
            with self.assertRaises(urllib.error.HTTPError):
                acquire("core","core","market","Actual contact",self.root,blocked,end_exclusive="2026-12-01")
            self.assertFalse((self.root/"raw/core").exists())
            m=json.loads((self.root/"staging/core/manifest.json").read_text())
            self.assertEqual(len(m["files"]),2)
            self.assertEqual(m["status"],"acquiring")
    def test_tamper_before_resume(self):
        def fail(root,job,agent):
            if job==self.jobs[1]: raise RuntimeError("interrupted")
            return self.fake(root,job,agent)
        with patch("ingestion.core.market_jobs",return_value=self.jobs):
            with self.assertRaises(RuntimeError): acquire("test","market",data_root=self.root,end_exclusive="2026-12-01",fetch=fail)
            (self.root/"staging/test/yahoo/A.json").write_text("corrupt")
            with self.assertRaisesRegex(ValueError,"integrity"): acquire("test","market",data_root=self.root,end_exclusive="2026-12-01",fetch=self.fake)
    def test_parity_comparison(self):
        refs={("CashQuality" if k=="S08" else k):dict(cagr_pct="10",max_drawdown_pct="-30",sharpe="1") for k in NAV}
        run=dict(status="completed_exploratory_parity",start="2013-01-01",end="2025-12-31",fee=.001,
                 strategies={"S01":dict(cagr_pct=10.02,max_drawdown_pct=-30,sharpe=1,final_nav=NAV["S01"]),
                             "S02":dict(cagr_pct=11,max_drawdown_pct=-30,sharpe=1,final_nav=NAV["S02"])})
        rows={r["strategy"]:r["status"] for r in compare(run,refs)}
        self.assertEqual(rows["S01"],"within_tolerance")
        self.assertEqual(rows["S02"],"divergence")
        self.assertEqual(rows["S03"],"not_run")
        with self.assertRaises(ValueError): compare(dict(run,fee=.002),refs)
if __name__=="__main__": unittest.main()
