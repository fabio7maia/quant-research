"""Freeze a security-cohort split, then run fixed rolling validation folds.

No parameter fitting or strategy selection. The data source must independently
supply the curated historical input contract. A frozen split is not proof
that the source or historical dates were never inspected.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import duckdb
from ingestion.normalize import digest
from validation.pit_data import verify_manifest, PITData
from validation.robustness import daily_log, stable_seed
from backtesting.corrected import run, metrics

CANDIDATES=("S01","S02","S03","S04","S05")
CONTROLS=("SPY","QQQ","EqualWeight")
PRIMARY="SPY"
FEE=.001
MIN_COVERAGE=.8
BLOCK=21
TRIALS=5000
SEED=20261210

def write(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x") as f: json.dump(obj,f,default=str,indent=2,allow_nan=False);f.write("\n")

def split(ledger,seed=SEED):
    """Fixed 40% hash partition, independent of price/fundamental availability."""
    holdout=sorted(t for t,prior in ledger.items() if not prior and stable_seed(seed,"holdout-v1",t)%100<40)
    development=sorted(set(ledger)-set(holdout))
    if min(len(holdout),len(development))<5:
        raise ValueError("Insufficient independent-cohort partition; expand source universe, don't tune seed")
    return development,holdout

def folds(first,last):
    if last-first<3 or first<2010 or last>2025: raise ValueError("Need three development years and at least one test year, ending no later than 2025")
    return [dict(development_start=f"{y-3}-01-01",development_end=f"{y-1}-12-31",
                 test_start=f"{y}-01-01",test_end=f"{y}-12-31") for y in range(first+3,last+1)]

def freeze(root,first=2013,last=2025):
    m,h=verify_manifest(root)
    con=duckdb.connect()
    try: rows=con.execute("SELECT security_id,prior_research FROM read_parquet(?)",[str(Path(root)/"securities.parquet")]).fetchall()
    finally: con.close()
    ledger={}
    for t,p in rows:
        if not isinstance(t,str) or not t or t in CONTROLS or t in ledger or type(p) is not bool:
            raise ValueError("Invalid security ledger or unresolved prior exposure")
        ledger[t]=p
    dev,hold=split(ledger)
    return dict(schema="independent-plan-v1",snapshot_id=m["snapshot_id"],manifest_sha256=h,kind=m["kind"],
                first_year=first,last_year=last,development=dev,holdout=hold,
                prior_research_count=sum(ledger.values()),ledger_count=len(ledger),folds=folds(first,last),
                candidates=list(CANDIDATES),controls=list(CONTROLS),primary_benchmark=PRIMARY,
                seed=SEED,fee=FEE,min_coverage=MIN_COVERAGE,bootstrap_block=BLOCK,bootstrap_trials=TRIALS,
                status="frozen_protocol_not_independence_certification")

def holm(pvalues):
    """Holm step-down adjusted p-values for a fixed declared family."""
    n=len(pvalues);out={};running=0.
    for i,(k,p) in enumerate(sorted(pvalues.items(),key=lambda x:(x[1],x[0]))):
        if not 0<=p<=1: raise ValueError("Invalid p-value")
        running=max(running,min(1.,(n-i)*p))
        out[k]=running
    return out

def centered_test(fold_excess,trials=TRIALS,block=BLOCK,seed=SEED):
    """Approximate one-sided centered circular block bootstrap under mean=0.

    Resample each nonoverlapping test fold separately; preserve fold lengths.
    This is conditional on frozen realized paths and stationarity within folds.
    """
    if trials<1 or not fold_excess or any(len(x)<block for x in fold_excess) or block<1:
        raise ValueError("Insufficient observations for fixed block inference")
    observed=sum(map(sum,fold_excess));n=sum(map(len,fold_excess))
    if not math.isfinite(observed): raise ValueError("Nonfinite excess return")
    pools=[]
    for x in fold_excess:
        length=len(x);prefix=[0.]
        for v in x+x: prefix.append(prefix[-1]+v)
        sums=[prefix[i+block]-prefix[i] for i in range(length)]
        full,tail=divmod(length,block)
        pools.append((length,prefix,sums,full,tail))
    rng=random.Random(seed);hits=0
    for _ in range(trials):
        sample=0.
        for length,prefix,sums,full,tail in pools:
            sample+=sum(sums[rng.randrange(length)] for _ in range(full))
            if tail:
                i=rng.randrange(length);sample+=prefix[i+tail]-prefix[i]
        # Center the resampled statistic at the observed mean under the null.
        hits+=sample-observed>=observed-1e-12
    return dict(p_raw=(hits+1)/(trials+1),observed_annualized_geometric_relative_pct=100*math.expm1(observed*252/n),
                observations=n,trials=trials,block=block,seed=seed)

def run_folds(data,protocol,out):
    expected=freeze(out["root"],protocol["first_year"],protocol["last_year"])
    if protocol!=expected: raise ValueError("Frozen plan does not match snapshot/protocol")
    dates=lambda x:dt.date.fromisoformat(x)
    a=dates(protocol["folds"][0]["development_start"]); b=dates(protocol["folds"][-1]["test_end"])
    if data.days[0]>=a or data.days[-1]<b-dt.timedelta(days=6):
        raise ValueError("Insufficient calendar coverage including warmup")
    if sum(d<a for d in data.days)<252: raise ValueError("Missing 252-session warmup")
    dev=data.signals(protocol["development"],a,dates(protocol["folds"][-1]["development_end"]),MIN_COVERAGE)
    test=data.signals(protocol["holdout"],dates(protocol["folds"][0]["test_start"]),b,MIN_COVERAGE)
    excess={k:[] for k in CANDIDATES};fold_reports=[]
    def evaluate(signals,lo,hi):
        sub={d:s for d,s in signals.items() if lo<=d<=hi}
        results={k:run(data,sub,k,lo,hi,FEE) for k in CANDIDATES+CONTROLS}
        return sub,results
    for i,f in enumerate(protocol["folds"]):
        ds,de,ts,te=[dates(f[k]) for k in ("development_start","development_end","test_start","test_end")]
        dsignals,dr=evaluate(dev,ds,de)
        tsignals,tr=evaluate(test,ts,te)
        def stats(r):
            return {k:dict(metrics(v),unfilled_orders=v["unfilled_orders"]) for k,v in r.items()}
        for k in CANDIDATES:
            if [x["date"] for x in tr[k]["nav"]]!=[x["date"] for x in tr[PRIMARY]["nav"]]:
                raise ValueError("Unaligned test sessions")
            excess[k].append([a-b for a,b in zip(daily_log(tr[k]),daily_log(tr[PRIMARY]))])
        row=dict(fold=f,development=stats(dr),test=stats(tr),
                 development_coverage={str(d):s["coverage"] for d,s in dsignals.items()},
                 test_coverage={str(d):s["coverage"] for d,s in tsignals.items()})
        fold_reports.append(row)
        # Keep audit trail local. No third-party data or trading orders published.
        for label,group in (("development",dr),("test",tr)):
            for k,r in group.items():
                write(out["path"]/f"fold-{i+1:02d}"/label/(k+".json"),r)
        write(out["path"]/f"fold-{i+1:02d}"/"summary.json",row)
    inference={k:centered_test(x,seed=stable_seed(SEED,k,"centered-folds")) for k,x in excess.items()}
    adjusted=holm({k:v["p_raw"] for k,v in inference.items()})
    for k,v in inference.items():v["p_holm"]=adjusted[k]
    return dict(status="completed_curated_cohort_experiment" if protocol["kind"]=="curated_historical" else "completed_synthetic_only",
                folds=fold_reports,inference=inference,
                limitations=["No fitting or winner selection; rolling development diagnostics only.",
                             "Historical dates were already examined. Exposure ledger is curator-attested, not proven independent.",
                             "Holm covers five fixed candidates vs SPY only, not prior research search or other metrics.",
                             "Centered block inference is approximate conditional on observed test paths.",
                             "Total-return units and date-only conservative availability are research approximations."])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    f=sub.add_parser("freeze")
    f.add_argument("--dataset",type=Path,required=True)
    f.add_argument("--first-year",type=int,default=2013)
    f.add_argument("--last-year",type=int,default=2025)
    f.add_argument("--out",type=Path,required=True)
    r=sub.add_parser("run")
    r.add_argument("--dataset",type=Path,required=True)
    r.add_argument("--plan",type=Path,required=True)
    r.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.command=="freeze":
        obj=freeze(a.dataset,a.first_year,a.last_year);write(a.out,obj)
        print("Frozen",len(obj["development"]),len(obj["holdout"]),len(obj["folds"]))
    else:
        protocol=json.loads(a.plan.read_text())
        data=PITData(a.dataset)
        a.out.mkdir(parents=True,exist_ok=False)
        try: commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
        except (OSError,subprocess.CalledProcessError):commit=None
        write(a.out/"config.json",dict(plan=protocol,plan_sha256=digest(a.plan),commit=commit,
             source_hashes={p:digest(Path(p)) for p in ("validation/independent.py","validation/pit_data.py","backtesting/corrected.py","factors/engine.py","strategies/ranking.py","backtesting/engine.py","validation/robustness.py")}))
        report=run_folds(data,protocol,dict(root=a.dataset,path=a.out))
        write(a.out/"completed.json",report)
        print(json.dumps({"status":report["status"],"inference":report["inference"]},indent=2))
if __name__=="__main__":main()
