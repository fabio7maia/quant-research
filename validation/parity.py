"""Compare completed full-period parity run with frozen reported checkpoints.

Within tolerance is numerical agreement, not independent validation.
"""
import argparse
import csv
import json
import math
from pathlib import Path
from ingestion.normalize import digest

# NAV checkpoints from dossier V.1; do not optimize to fit.
NAV={"SPY":58420.54,"QQQ":101880.20,"EqualWeight":58107.84,
     "S01":112633.89,"S02":110369.53,"S03":96426.59,"S04":89539.17,
     "S05":73381.88,"S06":92210.02,"S07":73358.37,"S08":79102.86,
     "S10":79954.39,"S11":79569.05}
TOL={"cagr_pct":.05,"max_drawdown_pct":.10,"sharpe":.01,"final_nav_relative_pct":.5}

def compare(run, checkpoints):
    if run.get("status")!="completed_exploratory_parity" or run.get("start")!="2013-01-01" or run.get("end")!="2025-12-31" or run.get("fee")!=.001:
        raise ValueError("Not the frozen full-period parity protocol")
    rows=[]
    for k,nav in NAV.items():
        ref=checkpoints["CashQuality" if k=="S08" else k]
        target={x:float(ref[x]) for x in ("cagr_pct","max_drawdown_pct","sharpe")}
        target["final_nav"]=nav
        actual=run["strategies"].get(k)
        if not actual:
            rows.append(dict(strategy=k,status="not_run",reference=target)); continue
        if not all(isinstance(actual.get(x),(int,float)) and math.isfinite(actual[x]) for x in target):
            rows.append(dict(strategy=k,status="invalid_metrics",reference=target)); continue
        delta={x:actual[x]-target[x] for x in ("cagr_pct","max_drawdown_pct","sharpe")}
        delta["final_nav_relative_pct"]=100*(actual["final_nav"]/nav-1)
        passed=all(abs(delta[x])<=TOL[x] for x in TOL)
        rows.append(dict(strategy=k,status="within_tolerance" if passed else "divergence",
                         reference=target,actual={x:actual[x] for x in target},delta=delta))
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run=json.loads(a.run.read_text())
    refs=Path("results/reported-checkpoints.csv")
    with refs.open() as f:
        checkpoints={r["strategy"]:r for r in csv.DictReader(f) if r["period"]=="2013-2025"}
    rows=compare(run,checkpoints)
    report=dict(status="exploratory_parity_comparison",run_sha256=digest(a.run),
                reference_sha256=digest(refs),tolerances=TOL,rows=rows,
                note="Tolerance agreement is not independent validation; original snapshots lost.")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x") as f: json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if all(r["status"]=="within_tolerance" for r in rows) else 1)
if __name__=="__main__": main()
