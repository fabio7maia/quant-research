"""Dedicated single-job worker. No network or broker commands are exposed."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from research_api.service import Jobs,Registry,Problem,artifact_path,read_json,sha

def command(root,job):
    q=job["request"];key=job["id"];d=q["dataset"];kind=q["kind"]
    path=artifact_path(root,key,kind);out=path.parent
    if kind=="parity":
        return [sys.executable,"-m","backtesting.run","--dataset",d,"--strategy",q["strategy"],
                "--start",q["start"],"--end",q["end"],"--fee",str(q["fee"]),"--out",str(out)]
    if kind=="benchmark":
        return [sys.executable,"-m","backtesting.benchmark","--dataset",d,"--start",q["start"],"--end",q["end"],"--out",str(path)]
    if kind=="robustness":
        return [sys.executable,"-m","validation.robustness","--dataset",d,"--strategy",q["strategy"],
                "--random-trials",str(q["random_trials"]),"--bootstrap-trials",str(q["bootstrap_trials"]),
                "--seed",str(q["seed"]),"--out",str(out)]
    if kind=="independent":
        return [sys.executable,"-m","validation.independent","run","--dataset",str(root/"data"/"independent"/d),
                "--plan",str(root/"data"/"plans"/(d+".json")),"--out",str(out)]
    raise ValueError("Unknown job kind")

def code_fingerprint(root):
    import hashlib
    h=hashlib.sha256()
    for folder in ("backtesting","factors","strategies","validation","ingestion","research_api"):
        for p in sorted((root/folder).glob("*.py")):
            h.update(p.relative_to(root).as_posix().encode());h.update(bytes.fromhex(sha(p)))
    return h.hexdigest()

def execute(root,jobs,registry,job,timeout=1800,runner=subprocess.run):
    root=Path(root).resolve();key=job["id"];q=job["request"]
    try:
        if registry.check(q)!=job["dataset_fingerprint"]:raise Problem(409,"dataset_changed_after_queue")
        p=artifact_path(root,key,q["kind"])
        if p.parent.exists():raise Problem(409,"job_output_already_exists")
        # No shell, no user command, no inherited API/broker credentials.
        env={k:v for k,v in os.environ.items() if k in ("PATH","SYSTEMROOT","WINDIR","LANG","LC_ALL","TZ")}
        env["PYTHONUNBUFFERED"]="1"
        p.parent.parent.mkdir(parents=True,exist_ok=True)
        code=code_fingerprint(root)
        proc=runner(command(root,job),cwd=root,env=env,stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=timeout,check=False)
        if proc.returncode:raise Problem(409,"research_command_failed")
        x=read_json(p)
        allowed={"parity":("completed_exploratory_parity",),"benchmark":("benchmark_only",),
                 "robustness":("completed",),"independent":("completed_curated_cohort_experiment","completed_synthetic_only")}
        if x.get("status") not in allowed[q["kind"]]:raise Problem(409,"invalid_completion_marker")
        if registry.check(q)!=job["dataset_fingerprint"]:raise Problem(409,"dataset_changed_during_run")
        if code_fingerprint(root)!=code:raise Problem(409,"code_changed_during_run")
        seal=dict(job_id=key,dataset_fingerprint=job["dataset_fingerprint"],summary_sha256=sha(p),code_sha256=code)
        if q["kind"]=="parity":seal["signals_sha256"]=sha(p.parent/"signals.json")
        # Seal only explicitly named, derived artifacts. Existing summaries remain compatible.
        if q["kind"]=="parity":
            seal["nav_sha256"]={k:sha(p.parent/k/"nav.json") for k in x["strategies"]}
        if q["kind"]=="robustness":
            seal["robustness_sha256"]={k:sha(p.parent/(k+".json")) for k in x["summary"]}
        with (p.parent/"api-completion.json").open("x") as f:json.dump(seal,f)
        jobs.finish(key,"succeeded")
    except subprocess.TimeoutExpired:jobs.finish(key,"failed","execution_timeout")
    except Problem as ex:jobs.finish(key,"failed",ex.code)
    except Exception:jobs.finish(key,"failed","worker_error")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd())
    p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--once",action="store_true")
    p.add_argument("--timeout",type=int,default=1800)
    p.add_argument("--mark-interrupted",help="Operator only, confirm the worker is stopped first")
    a=p.parse_args()
    if not 1<=a.timeout<=7200:p.error("Invalid timeout")
    root=a.root.resolve();jobs=Jobs(root/"data"/"api"/"jobs.sqlite3");registry=Registry(root,a.registry)
    if a.mark_interrupted:jobs.interrupt(a.mark_interrupted);return
    while True:
        job=jobs.claim()
        if job:execute(root,jobs,registry,job,a.timeout)
        if a.once:return
        if not job:time.sleep(1)
if __name__=="__main__":main()
