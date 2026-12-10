"""Local/private research API contract. Standard library; no broker integration."""
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid

ID=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
STOCK=("S01","S02","S03","S04","S05","S06","S07","S08","S10","S11")
CONTROLS=("SPY","QQQ","EqualWeight")
KINDS=("parity","robustness","independent","benchmark")
MAX_ACTIVE=32
MAX_SUMMARY=32*1024*1024

class Problem(Exception):
    def __init__(self,status,code):
        super().__init__(code);self.status=status;self.code=code

def valid_id(x):
    if not isinstance(x,str) or not ID.fullmatch(x): raise Problem(400,"invalid_identifier")
    return x

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)

def read_json(path,limit=MAX_SUMMARY):
    with Path(path).open("rb") as f:
        b=f.read(limit+1)
    if len(b)>limit: raise Problem(413,"artifact_too_large")
    return json.loads(b)

def iso(x):
    if not isinstance(x,str):raise Problem(400,"invalid_date")
    try:d=dt.date.fromisoformat(x)
    except ValueError:raise Problem(400,"invalid_date")
    if str(d)!=x:raise Problem(400,"invalid_date")
    return d

def integer(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:raise Problem(400,"invalid_integer")
    return x

def normalize_request(body):
    if not isinstance(body,dict):raise Problem(400,"invalid_request")
    kind=body.get("kind")
    if kind not in KINDS:raise Problem(400,"unknown_experiment")
    dataset=valid_id(body.get("dataset"))
    common={"kind","dataset"}
    args={"kind":kind,"dataset":dataset}
    if kind in ("parity","benchmark"):
        fields=common|{"start","end"}|({"strategy","fee"} if kind=="parity" else set())
        start=iso(body.get("start","2013-01-01"));end=iso(body.get("end","2025-12-31"))
        if start<dt.date(2013,1,1) or end<=start or (end-start).days>365*20:raise Problem(400,"invalid_window")
        args.update(start=str(start),end=str(end))
        if kind=="parity":
            s=body.get("strategy","all")
            if s not in STOCK+CONTROLS+("all",):raise Problem(400,"unknown_strategy")
            fee=body.get("fee",.001)
            if type(fee) not in (int,float) or not math.isfinite(fee) or not 0<=fee<=.01:raise Problem(400,"invalid_fee")
            args.update(strategy=s,fee=float(fee))
    elif kind=="robustness":
        fields=common|{"strategy","random_trials","bootstrap_trials","seed"}
        s=body.get("strategy","S01")
        if s not in STOCK+("all",):raise Problem(400,"unknown_strategy")
        args.update(strategy=s,random_trials=integer(body.get("random_trials",100),1,1000),
                    bootstrap_trials=integer(body.get("bootstrap_trials",2000),1,10000),
                    seed=integer(body.get("seed",20261210),0,2**32-1))
    else: fields=common
    if set(body)-fields:raise Problem(400,"unknown_fields")
    return args

class Registry:
    """Operator-only registry. Fixed paths; no client-supplied path or URL."""
    def __init__(self,root,path):
        self.root=Path(root).resolve();self.path=Path(path).resolve()
    def safe_path(self,*parts):
        p=self.root.joinpath(*parts).resolve()
        if not p.is_relative_to(self.root):raise Problem(409,"dataset_path_outside_root")
        return p
    def entries(self):
        obj=read_json(self.path,1024*1024)
        if not isinstance(obj,dict):raise ValueError("Invalid registry")
        for key,row in obj.items():
            valid_id(key)
            if not isinstance(row,dict) or row.get("kind") not in ("core","benchmark","independent") or not isinstance(row.get("label"),str):raise ValueError("Invalid registry row")
        return obj
    def fingerprints(self,dataset,row):
        kind=row["kind"]
        if kind=="independent":
            paths={"manifest":self.safe_path("data","independent",dataset,"manifest.json"),
                   "plan":self.safe_path("data","plans",dataset+".json")}
        else:
            paths={"raw":self.safe_path("data","raw",dataset,"manifest.json"),
                   "normalized":self.safe_path("data","normalized",dataset,"manifest.json"),
                   "validation":self.safe_path("data","validation",dataset+".json")}
        actual={k:sha(p) for k,p in paths.items()}
        if actual!=row.get("sha256"):raise Problem(409,"dataset_fingerprint_mismatch")
        if row.get("authorized_internal_use") is not True:raise Problem(409,"dataset_not_authorized")
        return actual
    def catalog(self):
        rows=[]
        for key,row in sorted(self.entries().items()):
            try:self.fingerprints(key,row);ready=True;reason=None
            except (OSError,Problem):ready=False;reason="missing_unpinned_or_unauthorized"
            rows.append(dict(id=key,label=row["label"],kind=row["kind"],ready=ready,reason=reason))
        return rows
    def check(self,request):
        row=self.entries().get(request["dataset"])
        if row is None:raise Problem(404,"unknown_dataset")
        required={"parity":"core","robustness":"core","benchmark":"benchmark","independent":"independent"}[request["kind"]]
        if row["kind"]!=required:raise Problem(409,"dataset_kind_mismatch")
        try:return self.fingerprints(request["dataset"],row)
        except OSError:raise Problem(409,"dataset_unavailable")

class Jobs:
    def __init__(self,db):
        self.db=Path(db);self.db.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("""CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY,request TEXT NOT NULL,fingerprint TEXT NOT NULL,
                idem TEXT UNIQUE,state TEXT NOT NULL,created REAL NOT NULL,
                started REAL,ended REAL,error TEXT)""")
    def connect(self):
        c=sqlite3.connect(self.db,timeout=10)
        c.row_factory=sqlite3.Row
        return c
    @staticmethod
    def view(r):
        return dict(id=r["id"],request=json.loads(r["request"]),dataset_fingerprint=json.loads(r["fingerprint"]),
                    state=r["state"],created_at=r["created"],started_at=r["started"],ended_at=r["ended"],error=r["error"])
    def submit(self,request,fingerprint,idem=None):
        if idem is not None:valid_id(idem)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if idem is not None:
                r=c.execute("SELECT * FROM jobs WHERE idem=?",(idem,)).fetchone()
                if r:
                    if (r["request"],r["fingerprint"])!=(canonical(request),canonical(fingerprint)):raise Problem(409,"idempotency_conflict")
                    return self.view(r),False
            if c.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]>=MAX_ACTIVE:
                raise Problem(429,"queue_full")
            key=uuid.uuid4().hex
            c.execute("INSERT INTO jobs(id,request,fingerprint,idem,state,created) VALUES(?,?,?,?,?,?)",
                      (key,canonical(request),canonical(fingerprint),idem,"queued",time.time()))
            return self.view(c.execute("SELECT * FROM jobs WHERE id=?",(key,)).fetchone()),True
    def get(self,key):
        valid_id(key)
        with self.connect() as c:r=c.execute("SELECT * FROM jobs WHERE id=?",(key,)).fetchone()
        if r is None:raise Problem(404,"unknown_job")
        return self.view(r)
    def list(self,limit=20,offset=0):
        with self.connect() as c:
            return [self.view(r) for r in c.execute("SELECT * FROM jobs ORDER BY created DESC,id DESC LIMIT ? OFFSET ?",(limit,offset))]
    def claim(self):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created,id LIMIT 1").fetchone()
            if r is None:return None
            c.execute("UPDATE jobs SET state='running',started=? WHERE id=?",(time.time(),r["id"]))
            return self.view(c.execute("SELECT * FROM jobs WHERE id=?",(r["id"],)).fetchone())
    def finish(self,key,state,error=None):
        if state not in ("succeeded","failed"):raise ValueError("Invalid terminal state")
        with self.connect() as c:
            if c.execute("UPDATE jobs SET state=?,ended=?,error=? WHERE id=? AND state='running'",(state,time.time(),error,key)).rowcount!=1:
                raise ValueError("Job is not running")
    def cancel(self,key):
        self.get(key)
        with self.connect() as c:
            if c.execute("UPDATE jobs SET state='cancelled',ended=? WHERE id=? AND state='queued'",(time.time(),key)).rowcount!=1:
                raise Problem(409,"only_queued_jobs_cancellable")
        return self.get(key)
    def interrupt(self,key):
        """Operator only; after confirming no worker owns the running job."""
        self.finish(key,"failed","operator_marked_interrupted")

def artifact_path(root,key,kind):
    base=Path(root).resolve()/"data"/"api"/"runs"/valid_id(key)
    name={"parity":"run.json","robustness":"completed.json","independent":"completed.json","benchmark":"benchmark.json"}[kind]
    p=(base/name).resolve()
    if not p.is_relative_to(base):raise Problem(409,"unsafe_artifact")
    return p

def read_sealed(root,job):
    if job["state"]!="succeeded":raise Problem(409,"job_not_succeeded")
    try:
        p=artifact_path(root,job["id"],job["request"]["kind"])
        seal=read_json(p.parent/"api-completion.json",65536)
        if seal["summary_sha256"]!=sha(p) or seal["job_id"]!=job["id"] or seal["dataset_fingerprint"]!=job["dataset_fingerprint"]:raise Problem(409,"artifact_integrity_failure")
        return p,seal
    except (OSError,KeyError,ValueError):raise Problem(409,"result_missing_or_invalid")

def signals(root,job,date):
    if job["request"]["kind"]!="parity":raise Problem(400,"signals_require_parity")
    d=str(iso(date))
    p,seal=read_sealed(root,job)
    try:
        f=p.parent/"signals.json"
        if sha(f)!=seal["signals_sha256"]:raise Problem(409,"artifact_integrity_failure")
        signal=read_json(f).get(d)
        if signal is None:raise Problem(404,"unknown_signal_date")
        return {"date":d,"signal_date":signal["signal_date"],"ranks":signal["ranks"],
                "evidence":"exploratory_parity","note":"Historical percentiles, not trading instructions."}
    except (OSError,KeyError,ValueError):raise Problem(409,"result_missing_or_invalid")

def summary(root,job):
    p,seal=read_sealed(root,job)
    try:x=read_json(p)
    except (OSError,ValueError):raise Problem(409,"result_missing_or_invalid")
    kind=job["request"]["kind"]
    if kind=="parity":
        return {"evidence":x["status"],"metrics":x["strategies"],"warnings":x.get("warnings",[])}
    if kind=="benchmark":
        return {"evidence":"benchmark_only","metrics":x["metrics"]}
    if kind=="robustness":
        return {"evidence":"exploratory_robustness","metrics":x["summary"]}
    return {"evidence":x["status"],"inference":x["inference"],
            "folds":[{"fold":r["fold"],"development":r["development"],"test":r["test"]} for r in x["folds"]],
            "warnings":x.get("limitations",[])}

def compare(root,jobs,ids):
    if not isinstance(ids,list) or not 2<=len(ids)<=10 or any(not isinstance(x,str) for x in ids) or len(set(ids))!=len(ids):
        raise Problem(400,"invalid_comparison")
    rows=[jobs.get(key) for key in ids]
    if any(r["request"]["kind"] not in ("parity","benchmark") for r in rows):
        raise Problem(400,"comparison_requires_backtests")
    first=rows[0]
    # Avoid accidental comparisons across different data, costs or periods.
    signature=lambda r:(r["request"]["kind"],r["dataset_fingerprint"],r["request"]["start"],r["request"]["end"],r["request"].get("fee",.001),read_sealed(root,r)[1]["code_sha256"])
    if any(signature(r)!=signature(first) for r in rows):raise Problem(409,"incomparable_runs")
    return {"runs":[{"id":r["id"],"result":summary(root,r)} for r in rows],
            "note":"Same dataset fingerprints, code, mode, period and fees; not independent validation."}
