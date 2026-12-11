"""Run the frozen, retrospective RWC experiment against local, licensed data.

No network, no orders, no tuning. Outputs are local; see research/weighted-consensus.
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import statistics as st
import subprocess

from backtesting import weighted_consensus as engine
from backtesting.engine import annual_returns
from backtesting.run_corrected import Dataset
from factors import panel
from ingestion.normalize import digest
from strategies import qarp
from strategies.weighted_consensus import STRATEGIES, GRID, WEIGHTS, SIGNALS, signal_rows, target
from validation import metrics
from validation.pit_data import FALLBACK
from validation.ranking_ic import add_months, spearman

SPEC = ("sp500pit-v4", "panel-rwc-sp500pit-v4", "accepted_lt_fallback", True,
        "security-master-v3", "sec-universe-v2-fd1")
WINDOWS = {
    "2013-2025": ("2013-01-01","2025-12-31"),
    "2026-reset": ("2026-01-01",None),
    "continuous": ("2013-01-01",None),
    "2013-2016": ("2013-01-01","2016-12-31"),
    "2017-2020": ("2017-01-01","2020-12-31"),
    "2021-2025": ("2021-01-01","2025-12-31"),
}
PASSIVE = {"SPY":{"SPY":1.}, "QQQ":{"QQQ":1.}, "SPY75-QQQ25":{"SPY":.75,"QQQ":.25},
           "SPY50-QQQ50":{"SPY":.5,"QQQ":.5}, "SPY25-QQQ75":{"SPY":.25,"QQQ":.75}}
FEE=.001
SEED=20261211
TRIALS=2000
RANDOM_TRIALS=199
HORIZONS=(3,6,12,24,36)
SUBPERIODS=("2013-2016","2017-2020","2021-2025")
PRIMARY="2013-2025"
PRIMARY_STRATEGY="RWC04"
PROTOCOL=Path("research/weighted-consensus/EXPERIMENT_PROTOCOL.md")
LIMITATIONS=[
    "Historical data already seen; all results exploratory, no fresh holdout.",
    "Legacy formulas rank separate v7, v6 and QARP universes; complete-case intersection can be selective.",
    "Legacy sector ranks can use SIC fallback; FF12 allocation excludes unknown historical sectors.",
    "Adjusted total-return execution units are not raw broker prices. QARP uses the legacy close/split loader.",
    "Five signals overlap economically; 551 weight vectors are not independent forecasts.",
    "No ETF historical constituent weights: effective look-through exposure is unavailable.",
    "Baseline cohort summaries are descriptive; not adjusted for overlapping observations or covariates.",
    "Full data sensitivities and independent validation not run by this initial runner; GO cannot be certified.",
]


def write(path, obj):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,default=str,allow_nan=False)+"\n",encoding="utf-8")


def avg(x):
    return st.mean(x) if x else None


def quantile(values, p):
    s=sorted(values)
    if not s:
        return None
    i=(len(s)-1)*p
    lo=int(i)
    return s[lo]+(s[min(lo+1,len(s)-1)]-s[lo])*(i-lo)


def sector(data,t,d):
    found=data.state(data.S.get(t,[]),d)
    return found[3] if found and found[0]!=FALLBACK else "UNKNOWN"


def build_rows(dataset,i):
    data=dataset.data
    d=dataset.days[i]
    ids=dataset.ids
    v7=dataset.signal(ids,i,"v7")
    v6=dataset.signal(ids,i,"v6")
    q=dataset.qarp_signal(ids,i)
    qs=qarp.scores(q["features"],"QARP4")
    sectors={t:sector(data,t,d) for t in ids if data.member(t,d) and not data.exclusion(t,d)}
    rows=signal_rows(v7,v6,qs,sectors,{t:data.P.get(t,{}).get(d) for t in sectors})
    return rows,{"v7":len(v7["blocks"]),"v6":len(v6["blocks"]),"qarp":len(qs),
                 "active":len(rows),"complete":sum(r["status"]=="complete" for r in rows.values()),
                 "unknown_sector":sum(r["sector"]=="UNKNOWN" for r in rows.values())}


def all_signals(dataset):
    signals={}
    for i in dataset.indices:
        if dataset.days[i+1]<dt.date(2013,1,1):
            continue
        rows,coverage=build_rows(dataset,i)
        signals[dataset.days[i+1]]=dict(signal_date=dataset.days[i],rows=rows,coverage=coverage)
    latest,coverage=build_rows(dataset,len(dataset.days)-1)
    return signals,latest,coverage


def period(data, name):
    a,b=WINDOWS[name]
    return dt.date.fromisoformat(a),dt.date.fromisoformat(b) if b else data.days[-1]


def plan_series(signals, strategy, excluded=()):
    return {d:target(s["rows"],strategy,excluded) for d,s in signals.items()}


def passive_series(signals, weights):
    return {d:weights for d in signals}


def run_portfolio(data, signals, key, window, fee=FEE, excluded=(), targets=None):
    if targets is None:
        targets=(passive_series(signals,PASSIVE[key]) if key in PASSIVE
                 else plan_series(signals,key,excluded))
    freq=12 if key in PASSIVE else 3
    start,end=period(data,window)
    return engine.simulate(data,targets,start,end,fee=fee,freq=freq)


def rolling(result, benchmark, years):
    n=result["nav"]
    b=benchmark["nav"]
    dates=[r["date"] for r in n]
    values=[]
    for i,d in enumerate(dates):
        j=bisect.bisect_left(dates,add_months(d,years*12))
        if j==len(n):
            break
        elapsed=(dates[j]-d).days/365.25
        if elapsed<=0:
            continue
        values.append(100*((n[j]["nav"]/n[i]["nav"])**(1/elapsed)
                           -(b[j]["nav"]/b[i]["nav"])**(1/elapsed)))
    return dict(n=len(values),mean_pp=avg(values),median_pp=quantile(values,.5),
                positive_share=avg([v>0 for v in values]),minimum_pp=min(values) if values else None)


def describe(result, benchmark, signals, data, strategy=None):
    r,b=metrics.returns(result),metrics.returns(benchmark)
    m=metrics.summarize(result,b,lambda t,d: t if t in PASSIVE else sector(data,t,d))
    base=metrics.summarize(benchmark)
    active=[sum(v for t,v in row["book"].items() if t not in ("SPY","QQQ"))/row["nav"] for row in result["nav"]]
    active_names=[sum(t not in ("SPY","QQQ") for t in row["book"]) for row in result["nav"]]
    a,bb=annual_returns(result),annual_returns(benchmark)
    direct={t:v for t,v in metrics.contributions(result).items() if t not in ("SPY","QQQ")}
    eligible_counts=[]
    if strategy in STRATEGIES:
        for x in result["decisions"]:
            rows=signals[x["date"]]["rows"]
            eligible_counts.append(sum(r["eligible"][strategy] for r in rows.values()))
    # Gross stock P&L is descriptive, not the incremental contribution vs passive.
    m.update(excess_cagr_pp=m["cagr_pct"]-base["cagr_pct"],
             annual_alpha_zero_rf_pct=None if m["beta"] is None else 100*252*(st.mean(r)-m["beta"]*st.mean(b)),
             annual_returns_pct=a,annual_outperformance_share=avg([a[y]>bb[y] for y in a if y in bb]),
             mean_active_weight_pct=100*st.mean(active),mean_active_names=st.mean(active_names),
             no_active_target_share=avg([not any(t not in ("SPY","QQQ") for t in x["planned_weights"])
                                         for x in result["decisions"]]),
             mean_eligible_names=avg(eligible_counts),
             active_gross_pnl=sum(direct.values()),direct_top5=sorted(direct,key=lambda t:(-direct[t],t))[:5],
             unfilled_orders=result["unfilled_orders"],
             locked_rebalances=sum(bool(x["locked"]) for x in result["decisions"]),
             rolling={str(y):rolling(result,benchmark,y) for y in (1,3,5)})
    return m


def bootstrap(result, benchmark, block, trials=TRIALS, seed=SEED):
    """Paired circular-block relative log-return inference, including a centered null."""
    r,b=metrics.returns(result),metrics.returns(benchmark)
    x=[math.log1p(a)-math.log1p(c) for a,c in zip(r,b)]
    n=len(x)
    observed=st.mean(x)
    twice=x+x
    prefix=[0.]
    for z in twice:
        prefix.append(prefix[-1]+z)
    rng=random.Random(seed+block)
    means=[]
    for _ in range(trials):
        left=n
        total=0.
        while left:
            k=rng.randrange(n)
            length=min(block,left)
            total+=prefix[k+length]-prefix[k]
            left-=length
        means.append(total/n)
    # Center draws at null; one-sided positive relative return test.
    p=(1+sum(v-observed>=observed for v in means))/(trials+1)
    annual=lambda v:100*math.expm1(v*252)
    return dict(block=block,trials=trials,observed_relative_annual_pct=annual(observed),
                ci95_pct=[annual(quantile(means,.025)),annual(quantile(means,.975))],
                p_one_sided=p)


def holm(p):
    ordered=sorted(p,key=lambda t:(p[t],t))
    out={}
    floor=0.
    for i,t in enumerate(ordered):
        floor=max(floor,min(1.,(len(p)-i)*p[t]))
        out[t]=floor
    return out


def random_targets(signals, base, seed):
    """Sector-matched random selection, identical target active weight/count/calendar.
    Draw from complete-score eligible universe (not threshold selected).
    """
    rng=random.Random(seed)
    out={}
    for d,weights in base.items():
        rows=signals[d]["rows"]
        counts=collections.Counter(rows[t]["sector"] for t in weights if t!="SPY")
        w={}
        for group,n in sorted(counts.items()):
            pool=sorted(t for t,r in rows.items() if r["status"]=="complete" and r["sector"]==group)
            for t in rng.sample(pool,n):
                w[t]=.05
        if len(w)<20:
            w["SPY"]=(20-len(w))/20
        out[d]=w
    return out


def forward_observation(data,t,entry,end):
    """Strict end-price rule: don't silently use a stale last quote.
    Mark a verified modeled terminal settlement; assume proceeds stay cash to horizon.
    """
    p=data.P.get(t,{})
    a=p.get(entry)
    if a is None or (t,entry) in data.halts:
        return None,"no_entry"
    terminal=data.terminal.get(t)
    settle=terminal and entry<terminal[0]<=end
    final=terminal[1] if settle else p.get(end)
    if final is None or (not settle and (t,end) in data.halts):
        return None,"no_end"
    # Daily risk requires observed prices or a documented halt; no forward fill of unexplained gaps.
    last=a
    peak=a
    dd=0.
    dr=[]
    valid=True
    for d in data.days[bisect.bisect_right(data.days,entry):bisect.bisect_right(data.days,end)]:
        if settle and d>=terminal[0]:
            price=terminal[1]
        elif d in p:
            price=p[d]
        elif (t,d) in data.halts:
            price=last
        else:
            valid=False
            break
        dr.append(price/last-1 if last>0 else 0.)
        last=price
        peak=max(peak,price)
        dd=min(dd,price/peak-1)
    return dict(ret=final/a-1,vol=st.stdev(dr)*math.sqrt(252) if valid and len(dr)>1 else None,
                dd=dd if valid else None),"settlement" if settle else "priced"


def bucket(value, edges):
    return bisect.bisect_right(edges,value)


def cohort_analysis(data,signals):
    """Descriptive monthly cohorts: pooled means, coverage and per-date IC.
    No overlapping-horizon inference is claimed. Missing endpoints are counted.
    """
    out={}
    for h in HORIZONS:
        groups=collections.defaultdict(list)
        counts=collections.Counter()
        ics=[]
        for entry,s in signals.items():
            pos=bisect.bisect_left(data.days,add_months(entry,h))
            if pos>=len(data.days):
                continue
            end=data.days[pos]
            market=data.P["SPY"][end]/data.P["SPY"][entry]-1
            xs,ys=[],[]
            for t,row in s["rows"].items():
                if row["status"]!="complete" or row["sector"]=="UNKNOWN":
                    continue
                keys=(("score",bucket(row["balanced"],(.60,.70,.80,.85,.90))),
                      ("stability",bucket(row["stability85"],(.25,.50,.75,.95))))
                val,status=forward_observation(data,t,entry,end)
                counts[status]+=1
                for k,i in keys:
                    counts[f"{k}:{i}:attempted"]+=1
                if val is None:
                    continue
                ret=val["ret"]
                for k,i in keys:
                    groups[f"{k}:{i}"].append(dict(**val,excess=ret-market))
                xs.append(row["balanced"]);ys.append(ret)
            ic=spearman(xs,ys)
            if ic is not None:
                ics.append(ic)
        report={}
        for key in [f"score:{i}" for i in range(6)]+[f"stability:{i}" for i in range(5)]:
            v=groups[key]
            rets=[z["ret"] for z in v]
            report[key]=dict(attempted=counts[f"{key}:attempted"],observations=len(v),
                             mean_ret=avg(rets),median_ret=quantile(rets,.5),
                             excess_mean=avg([z["excess"] for z in v]),
                             negative_share=avg([z["ret"]<0 for z in v]),
                             underperform_share=avg([z["excess"]<0 for z in v]),
                             vol_mean=avg([z["vol"] for z in v if z["vol"] is not None]),
                             dd_mean=avg([z["dd"] for z in v if z["dd"] is not None]),
                             percentiles={str(p):quantile(rets,p/100) for p in (5,25,50,75,95)})
        out[str(h)]=dict(groups=report,forward_status=dict(counts),ic_mean=avg(ics),ic_dates=len(ics))
        print("cohort horizon",h,flush=True)
    return out


def code_fingerprint():
    dirs=("backtesting","factors","ingestion","strategies","validation")
    paths=[p for d in dirs for p in Path(d).rglob("*.py")]+[PROTOCOL]
    return {str(p):digest(p) for p in sorted(paths)}


def pins(data_root):
    pit,panel_name,_,_,master,facts=SPEC
    paths=[f"pit/{pit}/manifest.json",f"derived/{panel_name}/manifest.json",
           f"derived/{panel_name}/panel.parquet",
           f"derived/{master}/acceptance.parquet",f"derived/{master}/successor_links.parquet",
           f"normalized/{facts}/manifest.json",f"normalized/{facts}/fundamental_facts_sec.parquet",
           "normalized/sp500-v1/daily_prices_sp500.parquet","runs/legacy-s09/cohort.json"]
    # Also hash every artifact in the PIT manifest before and after the run.
    root=data_root/"pit"/pit
    paths.extend(f"pit/{pit}/{r['path']}" for r in json.loads((root/"manifest.json").read_text())["artifacts"])
    return {p:digest(data_root/p) for p in paths}


def current_metadata(dataset,data_root,rows):
    import duckdb
    path=data_root/"pit"/SPEC[0]/"price_detail.parquet"
    con=duckdb.connect()
    prices=dict(con.execute("SELECT security_id,close FROM read_parquet(?) WHERE session_date=?",
                            [str(path),dataset.days[-1]]).fetchall())
    con.close()
    with Path("results/independent-audit/coverage/dataset-v3/security_master.csv").open(newline="",encoding="utf-8") as f:
        names={r["label"]:r for r in csv.DictReader(f)}
    for t,r in rows.items():
        r.update(security_id=t,ticker=names.get(t,{}).get("base_ticker"),company=names.get(t,{}).get("issuer_name"),
                 price_close_usd=prices.get(t),price_date=dataset.days[-1])
    return rows


def decision(summary):
    base=summary["windows"][PRIMARY]
    p=base[PRIMARY_STRATEGY]
    spy=base["SPY"]
    positive=sum(summary["windows"][w][PRIMARY_STRATEGY]["excess_cagr_pp"]>0 for w in SUBPERIODS)
    risk=(p["sharpe"] is not None and spy["sharpe"] is not None and p["sharpe"]>=spy["sharpe"]
          and p["max_drawdown_pct"]>=spy["max_drawdown_pct"]-5)
    checks=dict(economic=p["excess_cagr_pp"]>=1.,risk=risk,subperiods=positive>=2,
                bootstrap=summary["inference"][PRIMARY_STRATEGY]["63"]["ci95_pct"][0]>0,
                holm=summary["holm"][PRIMARY_STRATEGY]<=.05,
                high_cost=summary["cost_sensitivity"][PRIMARY_STRATEGY]["0.005"]["excess_cagr_pp"]>0,
                ex_top5=summary["exclude_top5"]["excess_cagr_pp"]>0,
                random=summary["matched_random"]["percentile"]>=.95)
    # This first implementation does not certify unresolved sensitivities or ETF look-through.
    if all(checks.values()):
        verdict="HOLD"
        reason="Primary retrospective gates passed; full data sensitivities and independent review still required."
    elif p["excess_cagr_pp"]>=.5 and risk and positive>=2:
        verdict="HOLD"
        reason="Some economic evidence, but no proof of robust incremental value; observation only."
    else:
        verdict="STOP"
        reason="Primary retrospective economic/risk/stability gates do not justify more research."
    return dict(decision=verdict,reason=reason,checks=checks,go_certified=False)


def run(data_root,out,workers):
    data_root=Path(data_root)
    out=Path(out)
    if out.exists():
        raise FileExistsError("Refusing to overwrite "+str(out))
    if shutil.disk_usage(data_root).free<5*1024**3:
        raise RuntimeError("Less than 5 GiB free; stop before building or running")
    commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    if subprocess.run(["git","diff","--quiet","HEAD","--","backtesting","factors","ingestion","strategies",
                       "validation",str(PROTOCOL)]).returncode:
        raise ValueError("Commit or restore research-code changes before running the frozen experiment")
    panel_dir=data_root/"derived"/SPEC[1]
    if not panel_dir.exists():
        print("Building the audit-v1 legacy formula panel from PIT v4",flush=True)
        panel.build(data_root/"pit"/SPEC[0],panel_dir,workers=workers,feature_set="audit-v1")
    if shutil.disk_usage(data_root).free<5*1024**3:
        raise RuntimeError("Less than 5 GiB free after building the panel")
    out.mkdir(parents=True)
    frozen=dict(commit=commit,code=code_fingerprint(),data=pins(data_root),grid_count=len(GRID),
                weights=WEIGHTS,seed=SEED,trials=TRIALS,random_trials=RANDOM_TRIALS,
                status="frozen_before_returns")
    write(out/"run-manifest.json",frozen)
    cohort=set(json.loads((data_root/"runs/legacy-s09/cohort.json").read_text())["cohort"])
    dataset=Dataset(data_root,SPEC,cohort,workers)
    data=dataset.data
    print("Building monthly complete-score signals",flush=True)
    signals,latest,coverage=all_signals(dataset)
    write(out/"current_rankings.json",dict(signal_date=data.days[-1],coverage=coverage,
                                         rows=current_metadata(dataset,data_root,latest)))
    write(out/"coverage.json",{str(d):s["coverage"] for d,s in signals.items()})
    summary=dict(status="retrospective_research_only",data_end=data.days[-1],commit=commit,
                 coverage_latest=coverage,windows={},inference={},cost_sensitivity={},limitations=LIMITATIONS)
    primary={}
    for window in WINDOWS:
        benchmark=run_portfolio(data,signals,"SPY",window)
        results={"SPY":benchmark}
        results.update({k:run_portfolio(data,signals,k,window) for k in (*PASSIVE,*STRATEGIES) if k!="SPY"})
        summary["windows"][window]={k:describe(v,benchmark,signals,data,k) for k,v in results.items()}
        write(out/"backtests.partial.json",summary)
        if window==PRIMARY:
            primary=results
            for k,v in results.items():
                write(out/"primary"/f"{k}.json",v)
        print("backtests",window,flush=True)
    for k in STRATEGIES:
        summary["inference"][k]={str(block):bootstrap(primary[k],primary["SPY"],block)
                                 for block in (21,63,252)}
        summary["cost_sensitivity"][k]={}
        for fee in (.0025,.005):
            b=run_portfolio(data,signals,"SPY",PRIMARY,fee)
            r=run_portfolio(data,signals,k,PRIMARY,fee)
            summary["cost_sensitivity"][k][str(fee)]=describe(r,b,signals,data,k)
    summary["holm"]=holm({k:summary["inference"][k]["63"]["p_one_sided"] for k in STRATEGIES})
    excluded=summary["windows"][PRIMARY][PRIMARY_STRATEGY]["direct_top5"]
    # Do not replace excluded contributors with additional names. Their slots go passive.
    base=plan_series(signals,PRIMARY_STRATEGY)
    ex={}
    for d,w in base.items():
        z={t:v for t,v in w.items() if t not in excluded}
        lost=sum(v for t,v in w.items() if t in excluded)
        if lost:
            z["SPY"]=z.get("SPY",0.)+lost
        ex[d]=z
    r=run_portfolio(data,signals,PRIMARY_STRATEGY,PRIMARY,targets=ex)
    summary["exclude_top5"]=dict(excluded=excluded,**describe(r,primary["SPY"],signals,data))
    print("matched random portfolios",flush=True)
    distribution=[]
    for i in range(RANDOM_TRIALS):
        r=run_portfolio(data,signals,PRIMARY_STRATEGY,PRIMARY,targets=random_targets(signals,base,SEED+i))
        distribution.append(metrics.metrics(r)["cagr_pct"])
    observed=summary["windows"][PRIMARY][PRIMARY_STRATEGY]["cagr_pct"]
    summary["matched_random"]=dict(trials=RANDOM_TRIALS,observed_cagr_pct=observed,
        median_cagr_pct=quantile(distribution,.5),p95_cagr_pct=quantile(distribution,.95),
        percentile=sum(v<observed for v in distribution)/len(distribution),distribution=distribution)
    summary["decision"]=decision(summary)
    write(out/"portfolio_summary.json",summary)
    print("portfolio decision",summary["decision"],flush=True)
    cohorts=cohort_analysis(data,signals)
    write(out/"cohorts.json",cohorts)
    if frozen["code"]!=code_fingerprint() or frozen["data"]!=pins(data_root):
        raise ValueError("Code or data changed during execution; results invalid")
    summary["status"]="completed_initial_retrospective"
    summary["cohort_results"]="cohorts.json"
    write(out/"summary.json",summary)
    print("Completed:",out/"summary.json",flush=True)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root",default="data")
    parser.add_argument("--out",default="data/runs/rwc-v1")
    parser.add_argument("--workers",type=int,default=2)
    a=parser.parse_args()
    if a.workers<1:
        parser.error("--workers must be positive")
    run(a.data_root,a.out,a.workers)


if __name__=="__main__":
    main()
