"""Compare completed full-period parity run with frozen reported checkpoints.

Within tolerance is numerical agreement, not independent validation.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import statistics as st
from ingestion.normalize import digest
from strategies.ranking import ELIGIBILITY, SPECS

CHECKPOINTS=Path("results/independent-audit/frozen/checkpoints-v1.csv")
BASE_FEE=.001
ENSEMBLES=("S04","S11")
ALLOCATIONS=("PO1","PO2","PO3","PO4","PO5","PO6")
LEGACY_IDS=("S01","S02","S03","S04","S05","S06","S07","S08","S10","S11","EqualWeight","SPY","QQQ")
# Dossier labels that denote a computable configuration (selector, allocation, positions, months).
ALIASES={"CFO Growth PO1 5/3M":("CFOGrowth","PO1",5,3),"E2 Consensus 6M":("Consensus","PO1",5,6),
         "E2 6M":("Consensus","PO1",5,6),"E2 PO1 10 3M":("Consensus","PO1",10,3),
         "E2 PO5 10 3M":("Consensus","PO5",10,3),"E2 PO5 10 6M":("Consensus","PO5",10,6),
         "E2 PO5 5 3M":("Consensus","PO5",5,3),"E2 PO5 5 6M":("Consensus","PO5",5,6)}
FACTORS=("CFOGrowth","CFOBlend","Profitability","EqualFactors","CashQuality","ROIC","RevenueGrowth","M12")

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

def resolve(row):
    """Map a checkpoint row to run keys (spec, profile, fee, phase, window), or give the reason not to."""
    table,name,window=row["table"],row["strategy"],row["window"]
    if table=="structural": return [],"structural item, reported by validation.legacy_diagnostics"
    if table.startswith("qarp"): return [],"QARP family (S09) is replicated in Phase 6"
    profile="v6" if table.startswith("v6") else None
    v6=re.fullmatch(r"v6:(\w+?)(/N10)?",name)
    cfg=re.fullmatch(r"(\w+)/(PO\d)/N(\d+)/(\d+)M",name)
    if name in SPECS or name in ENSEMBLES:
        spec=SPECS.get(name,name)
        profile=profile or ELIGIBILITY.get(name,"v7")
    elif name in ALIASES: spec=ALIASES[name]
    elif v6 and v6.group(1) in FACTORS:
        spec=(v6.group(1),"PO1",10 if v6.group(2) else 5,3)
    elif cfg:
        if cfg.group(2) not in ALLOCATIONS: return [],"unknown allocation "+cfg.group(2)
        spec=(cfg.group(1),cfg.group(2),int(cfg.group(3)),int(cfg.group(4)))
    else: return [],"not one of S01-S11 or the controls; not implemented"
    profile=profile or "v7"
    if spec in (SPECS["SPY"],SPECS["QQQ"]): profile="v7"
    fee=float(row["fee_pct"])/100 if row["fee_pct"] else BASE_FEE
    run_window="R" if window=="2013-2025" or re.fullmatch(r"20(1\d|2[0-5])",window) else window
    months=row["rebalance"].split("/")
    phase=int(months[0])-1 if len(months)==2 else 0
    if row["metric"]=="mean_phase_cagr_pct":
        return [(spec,profile,fee,p,run_window) for p in range(6)],None
    return [(spec,profile,fee,phase,run_window)],None

def computed(row,keys,results):
    """Value of one checkpoint from the run results, or None when a needed run is missing."""
    found=[results.get(k) for k in keys]
    if any(x is None for x in found): return None
    metric,window=row["metric"],row["window"]
    if metric=="mean_phase_cagr_pct": return st.mean(x["metrics"]["cagr_pct"] for x in found)
    m=found[0]["metrics"]
    if metric=="return_pct":
        return found[0]["annual_returns"].get(window) if window.isdigit() else m["total_return_pct"]
    if metric in ("delta_vs_spy_pp","delta_vs_qqq_pp"):
        bench=SPECS["SPY" if "spy" in metric else "QQQ"]
        other=results.get((bench,"v7",BASE_FEE,0,keys[0][4]))
        return None if other is None else m["cagr_pct"]-other["metrics"]["cagr_pct"]
    names={"final_nav_usd":"final_nav","turnover_annual_v8":"annual_turnover",
           "turnover_annual_v7":"annual_turnover_excl_forced","turnover_annual_v6":"annual_turnover_excl_forced"}
    return m.get(names.get(metric,metric))

def judge(metric,reference,actual):
    delta=actual-reference
    if metric=="final_nav_usd": delta=100*(actual/reference-1)
    limit={"cagr_pct":TOL["cagr_pct"],"mean_phase_cagr_pct":TOL["cagr_pct"],"max_drawdown_pct":TOL["max_drawdown_pct"],
           "sharpe":TOL["sharpe"],"final_nav_usd":TOL["final_nav_relative_pct"]}.get(metric)
    if limit is None: return delta,"reported_only"
    return delta,"within_tolerance" if abs(delta)<=limit else "divergence"

def compare_rows(checkpoints,results):
    """One output row per checkpoint row; nothing is dropped."""
    out=[]
    for row in checkpoints:
        entry={k:row[k] for k in ("table","strategy","label","window","metric","rebalance","fee_pct","dossier_line")}
        entry["reference"]=float(row["value"])
        keys,reason=resolve(row)
        value=None if reason else computed(row,keys,results)
        if value is None:
            entry.update(status="not_computed",reason=reason or "no run for this configuration")
        else:
            delta,status=judge(row["metric"],entry["reference"],value)
            entry.update(status=status,actual=value,delta=delta,profile=keys[0][1])
        out.append(entry)
    return out

def sign(x):
    return (x>0)-(x<0)

def data_rule(coverage):
    """Protocol v2: when legacy 'inconclusive for data' applies."""
    reasons=[]
    if abs(coverage["mean_eligible_v7"]/21.75-1)>.05:
        reasons.append("mean eligible names %.2f differs from 21.75 by more than 5%%"%coverage["mean_eligible_v7"])
    for key,label in (("cohort_without_fundamentals","fundamentals"),("cohort_without_prices","prices")):
        if coverage[key]: reasons.append("no usable "+label+": "+", ".join(coverage[key]))
    return reasons

def legacy_status(rows,coverage):
    """Verdict per strategy from the V.1 rows of window R."""
    main={(r["strategy"],r["metric"]):r for r in rows if r["table"]=="V.1" and r["window"]=="2013-2025"}
    reasons=data_rule(coverage); out={}
    for k in LEGACY_IDS:
        need=[main.get((k,m)) for m in ("cagr_pct","max_drawdown_pct","sharpe","final_nav_usd","delta_vs_spy_pp","delta_vs_qqq_pp")]
        if any(r is None or "actual" not in r for r in need):
            out[k]=dict(status="not_run"); continue
        cagr,mdd,sharpe,nav,spy,qqq=need
        if all(r["status"]=="within_tolerance" for r in (cagr,mdd,sharpe,nav)): status="reproduced"
        elif (abs(cagr["delta"])<=1 and abs(mdd["delta"])<=3
              and sign(round(spy["actual"],2))==sign(spy["reference"]) and sign(round(qqq["actual"],2))==sign(qqq["reference"])):
            status="partially_reproduced"
        else: status="inconclusive_for_data" if reasons else "not_reproduced"
        out[k]=dict(status=status,original={r["metric"]:r["reference"] for r in need[:4]},
                    reproduced={r["metric"]:r["actual"] for r in need[:4]},
                    delta={"cagr_pp":cagr["delta"],"max_drawdown_pp":mdd["delta"],"sharpe":sharpe["delta"],"final_nav_relative_pct":nav["delta"]},
                    excess_vs_spy_pp=spy["actual"],excess_vs_qqq_pp=qqq["actual"],data_rule=reasons)
    out["S09"]=dict(status="not_run",reason="Phase 6")
    return out

def load_results(run):
    return {(r["spec"] if isinstance(r["spec"],str) else tuple(r["spec"]),r["profile"],r["fee"],r["phase"],r["window"]):r
            for r in run["results"]}

WINDOW_METRICS=("final_nav","cagr_pct","total_return_pct","max_drawdown_pct","sharpe","annual_turnover","total_fees",
                "mean_positions","forced_exits","missing_position_days","sessions")

def window_table(results):
    """Every legacy strategy on every protocol window at the base fee, including those with no checkpoint."""
    out={}
    for k in LEGACY_IDS:
        spec=SPECS.get(k,k)
        for (s,profile,fee,phase,window),r in results.items():
            if s==spec and profile==ELIGIBILITY.get(k,"v7") and fee==BASE_FEE and phase==0:
                out.setdefault(k,{})[window]={m:r["metrics"][m] for m in WINDOW_METRICS}
    return out

def protocol_report(run_path,checkpoints=CHECKPOINTS):
    run=json.loads(Path(run_path).read_text())
    with Path(checkpoints).open(newline="",encoding="utf-8") as f: refs=list(csv.DictReader(f))
    results=load_results(run)
    rows=compare_rows(refs,results)
    counts={}
    for r in rows: counts[r["status"]]=counts.get(r["status"],0)+1
    return dict(status="legacy_parity_comparison",run_id=run["run_id"],run_sha256=digest(Path(run_path)),
                engine=run["engine"],commit=run["commit"],non_reproducible=run["non_reproducible"],
                protocol_sha256=run["protocol_sha256"],reference_sha256=digest(Path(checkpoints)),datasets=run["datasets"],
                tolerances=TOL,coverage=run["coverage"],windows=run["windows"],window_results=window_table(results),strategies=legacy_status(rows,run["coverage"]),row_counts=counts,rows=rows,
                note="Data is reconstructed, not the lost original. Tolerance agreement is not independent validation.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run=json.loads(a.run.read_text())
    if run.get("status")=="completed_legacy_protocol":
        report=protocol_report(a.run)
        a.out.parent.mkdir(parents=True,exist_ok=True)
        with a.out.open("x") as f: json.dump(report,f,indent=1,allow_nan=False)
        print(json.dumps(dict(strategies={k:v["status"] for k,v in report["strategies"].items()},row_counts=report["row_counts"]),indent=2))
        return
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
