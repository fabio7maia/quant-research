import datetime as dt
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from types import SimpleNamespace
from research_api.service import Jobs,Registry,Problem,normalize_request,sha,artifact_path,summary,compare
from research_api.server import create_server
from research_api.worker import execute,command

TOKEN="test-only-token-0123456789-abcdefghijk"

class ResearchAPITests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.registry_path=self.root/"registry.json"
        def dataset(name,kind):
            files={"raw":self.root/"data/raw"/name/"manifest.json",
                   "normalized":self.root/"data/normalized"/name/"manifest.json",
                   "validation":self.root/"data/validation"/(name+".json")}
            if kind=="independent":
                files={"manifest":self.root/"data/independent"/name/"manifest.json",
                       "plan":self.root/"data/plans"/(name+".json")}
            for p in files.values():
                p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps({"fixture":name}))
            return dict(kind=kind,label=name,authorized_internal_use=True,sha256={k:sha(p) for k,p in files.items()})
        self.registry_path.write_text(json.dumps({"test-core":dataset("test-core","core"),
            "test-bench":dataset("test-bench","benchmark"),"test-independent":dataset("test-independent","independent")}))
        self.registry=Registry(self.root,self.registry_path)
        self.jobs=Jobs(self.root/"data/api/jobs.sqlite3")
        p=self.root/"strategies/candidates.json";p.parent.mkdir();p.write_text('{"status":"reported_unreplicated"}')
    def enqueue(self,kind="parity",dataset="test-core",idem=None,**kwargs):
        q=normalize_request(dict(kind=kind,dataset=dataset,**kwargs))
        return self.jobs.submit(q,self.registry.check(q),idem)[0]
    def runner(self,job):
        def fake(argv,**kwargs):
            self.assertIsInstance(argv,list)
            self.assertNotIn("QUANT_API_TOKEN",kwargs["env"])
            p=artifact_path(self.root,job["id"],job["request"]["kind"])
            p.parent.mkdir(parents=True)
            kind=job["request"]["kind"]
            data={"parity":{"status":"completed_exploratory_parity","strategies":{"S01":{"cagr_pct":10.}},"warnings":["fixture"]},
                  "benchmark":{"status":"benchmark_only","metrics":{"SPY":{"cagr_pct":10.}}},
                  "robustness":{"status":"completed","summary":{"S01":{"baseline":{"cagr_pct":10.}}}},
                  "independent":{"status":"completed_synthetic_only","inference":{},"folds":[],"limitations":["fixture"]}}[kind]
            p.write_text(json.dumps(data))
            if kind=="parity":(p.parent/"signals.json").write_text(json.dumps({"2025-01-02":{"signal_date":"2024-12-31","ranks":{"CFOGrowth":{"A":.5}},"features":{"A":{"raw":42}}}}))
            if kind=="parity":
                nav=p.parent/"S01"/"nav.json";nav.parent.mkdir()
                nav.write_text(json.dumps([{"date":"2025-01-02","nav":9990,"book":{"A":9990}},{"date":"2025-01-03","nav":11000}]))
            if kind=="robustness":
                (p.parent/"S01.json").write_text(json.dumps({"costs":[],"random_control":{"cagr_distribution":{"median":10},"candidate_percentile":.5,"trials":[{"private":"not exposed"}]}}))
            return SimpleNamespace(returncode=0)
        return fake
    def execute_job(self,job):
        claimed=self.jobs.claim();self.assertEqual(claimed["id"],job["id"])
        execute(self.root,self.jobs,self.registry,claimed,runner=self.runner(job))
        return self.jobs.get(job["id"])
    def test_strict_request_validation(self):
        for body in [{"kind":"trade","dataset":"test-core"},{"kind":"parity","dataset":"../secret"},
                     {"kind":"parity","dataset":"test-core","strategy":"S09"},
                     {"kind":"robustness","dataset":"test-core","random_trials":1001},
                     {"kind":"parity","dataset":"test-core","fee":float("nan")},
                     {"kind":"parity","dataset":"test-core","command":"sh"}]:
            with self.subTest(body=body),self.assertRaises(Problem):normalize_request(body)
        with self.assertRaisesRegex(Problem,"dataset_kind_mismatch"):
            self.registry.check(normalize_request({"kind":"benchmark","dataset":"test-core"}))
    def test_idempotency_cancel_and_claim(self):
        a=self.enqueue(idem="one");b=self.enqueue(idem="one")
        self.assertEqual(a["id"],b["id"])
        with self.assertRaisesRegex(Problem,"idempotency_conflict"):
            self.enqueue(idem="one",strategy="S02")
        self.assertEqual(self.jobs.cancel(a["id"])["state"],"cancelled")
        self.assertIsNone(self.jobs.claim())
        b=self.enqueue()
        self.assertEqual(self.jobs.claim()["id"],b["id"])
        self.assertIsNone(self.jobs.claim())
        with self.assertRaisesRegex(Problem,"only_queued"):
            self.jobs.cancel(b["id"])
        self.jobs.interrupt(b["id"])
        self.assertEqual(self.jobs.get(b["id"])["state"],"failed")
    def test_all_worker_modes_and_seals(self):
        for kind,ds in [("parity","test-core"),("benchmark","test-bench"),("robustness","test-core"),("independent","test-independent")]:
            j=self.enqueue(kind,ds)
            args=command(self.root,j)
            self.assertEqual(args[1],"-m")
            self.assertNotIn("shell",args)
            done=self.execute_job(j)
            self.assertEqual(done["state"],"succeeded")
            self.assertIn("evidence",summary(self.root,done))
            p=artifact_path(self.root,j["id"],kind);p.write_text("{}")
            with self.assertRaisesRegex(Problem,"artifact_integrity_failure"):summary(self.root,done)
    def test_changed_dataset_fails_before_runner(self):
        j=self.enqueue()
        p=self.root/"data/raw/test-core/manifest.json";p.write_text("changed")
        claimed=self.jobs.claim()
        def unexpected(*args,**kwargs):self.fail("Should not launch subprocess")
        execute(self.root,self.jobs,self.registry,claimed,runner=unexpected)
        self.assertEqual(self.jobs.get(j["id"])["state"],"failed")
    def test_comparison_rejects_mismatches(self):
        a=self.execute_job(self.enqueue(strategy="S01"))
        b=self.execute_job(self.enqueue(strategy="S02"))
        self.assertEqual(len(compare(self.root,self.jobs,[a["id"],b["id"]])["runs"]),2)
        c=self.execute_job(self.enqueue(strategy="S01",fee=.002))
        with self.assertRaisesRegex(Problem,"incomparable"):compare(self.root,self.jobs,[a["id"],c["id"]])
    def test_dashboard_details_and_legacy_seals(self):
        from research_api.details import curve,robustness,dataset_details
        j=self.execute_job(self.enqueue(strategy="S01"))
        result=curve(self.root,j,"S01")
        self.assertAlmostEqual(result["points"][0]["drawdown_pct"],-.1)
        self.assertEqual(result["points"][1]["drawdown_pct"],0)
        self.assertNotIn("book",result["points"][0])
        p=artifact_path(self.root,j["id"],"parity").parent
        (p/"S01"/"nav.json").write_text("[]")
        with self.assertRaisesRegex(Problem,"artifact_integrity_failure"):curve(self.root,j,"S01")
        seal=p/"api-completion.json";s=json.loads(seal.read_text());del s["nav_sha256"];seal.write_text(json.dumps(s))
        with self.assertRaisesRegex(Problem,"rerun_required"):curve(self.root,j,"S01")
        self.assertIn("evidence",summary(self.root,j))
        r=self.execute_job(self.enqueue(kind="robustness"))
        result=robustness(self.root,r,"S01")
        self.assertNotIn("trials",result["scenarios"]["random_control"])
        self.assertEqual(dataset_details(self.registry,"test-core")["kind"],"core")
    def test_http_end_to_end(self):
        server=create_server(self.root,self.registry_path,TOKEN,port=0)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        self.addCleanup(server.server_close);self.addCleanup(t.join,3);self.addCleanup(server.shutdown)
        url=f"http://127.0.0.1:{server.server_port}"
        def request(path,body=None,token=TOKEN,idem=None):
            headers={"Authorization":"Bearer "+token}
            if idem:headers["Idempotency-Key"]=idem
            raw=None
            if body is not None:raw=json.dumps(body).encode();headers["Content-Type"]="application/json"
            req=urllib.request.Request(url+path,data=raw,headers=headers)
            try:
                with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
            except urllib.error.HTTPError as e:return e.code,json.load(e)
        self.assertEqual(request("/v1/health",token="bad")[0],401)
        self.assertEqual(request("/v1/strategies")[0],200)
        self.assertEqual(len(request("/v1/datasets")[1]["datasets"]),3)
        body=dict(kind="parity",dataset="test-core",strategy="S01")
        status,j=request("/v1/jobs",body,idem="http-1");self.assertEqual(status,202)
        self.assertEqual(request("/v1/jobs",body,idem="http-1")[0],200)
        self.assertEqual(request("/v1/jobs/"+j["id"]+"/result")[0],409)
        self.execute_job(j)
        status,result=request("/v1/jobs/"+j["id"]+"/result")
        self.assertEqual(status,200);self.assertEqual(result["evidence"],"completed_exploratory_parity")
        status,signal=request("/v1/jobs/"+j["id"]+"/signals?date=2025-01-02")
        self.assertEqual(status,200);self.assertNotIn("features",signal)
        self.assertEqual(request("/v1/jobs?limit=1")[0],200)
        self.assertEqual(request("/v1/trading/orders",{})[0],404)
        self.assertEqual(request("/v1/jobs",dict(body,command="shell"))[0],400)
if __name__=="__main__":unittest.main()
