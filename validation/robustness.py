"""Reproducible, exploratory robustness tests for frozen legacy candidates.

No strategy selection, parameter fitting or broker execution. All scenarios
preserve the underlying parity execution convention. Results are not
independent validation. Requires an already validated complete core snapshot.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
import statistics as st
import subprocess
from backtesting.engine import simulate, run, metrics
from factors.engine import Data
from ingestion.normalize import digest
from strategies.ranking import ELIGIBILITY, SPECS

STOCK_IDS=("S01","S02","S03","S04","S05","S06","S07","S08","S10","S11")
FEES=(0.,.001,.0025,.005)
SIZES=(5,10,15)
FREQUENCIES=(1,3,6,12)
PERIODS=(("2013-2016","2013-01-01","2016-12-31"),
         ("2017-2020","2017-01-01","2020-12-31"),
         ("2021-2025","2021-01-01","2025-12-31"),
         ("2026-observed","2026-01-01","2026-11-30"))

def stable_seed(*parts):
    return int.from_bytes(hashlib.sha256(json.dumps(parts,separators=(",",":"),default=str).encode()).digest()[:8],"big")

def quantile(values,p):
    x=sorted(values)
    if not x: raise ValueError("Empty distribution")
    i=(len(x)-1)*p; lo=math.floor(i); hi=math.ceil(i)
    return x[lo]+(x[hi]-x[lo])*(i-lo)

def distribution(values):
    return dict(n=len(values),mean=st.mean(values),p025=quantile(values,.025),
                median=quantile(values,.5),p975=quantile(values,.975))

def daily_log(result):
    prev=result["initial"]; out=[]
    for row in result["nav"]:
        v=row["nav"]
        if v<=0 or prev<=0: raise ValueError("Nonpositive NAV")
        out.append(math.log(v/prev)); prev=v
    return out

def paired_bootstrap(candidate,benchmark,trials,block,seed,difference=False):
    """Circular moving-block resampling of paired daily log excess returns.

    Preserves contemporaneous pairing and within-block dependence. Conditional
    on the realized NAV path, not a resimulation of stock selection.
    """
    dates=[r["date"] for r in candidate["nav"]]
    if dates!=[r["date"] for r in benchmark["nav"]]:
        raise ValueError("Unaligned benchmark")
    a,b=daily_log(candidate),daily_log(benchmark)
    x=[u-v for u,v in zip(a,b)]; n=len(x)
    if not 1<=block<=n or trials<1: raise ValueError("Invalid bootstrap parameters")
    extended=x+x; prefix=[0.]
    for v in extended: prefix.append(prefix[-1]+v)
    sums=[prefix[i+block]-prefix[i] for i in range(n)]
    whole,tail=divmod(n,block)
    rng=random.Random(seed); out=[]; picks=[]
    for _ in range(trials):
        starts=[rng.randrange(n) for _ in range(whole)]
        total=sum(sums[i] for i in starts)
        if tail:
            i=rng.randrange(n); total+=prefix[i+tail]-prefix[i]
            starts.append(i)
        out.append(100*math.expm1(total*252/n))
        if difference: picks.append(starts)
    extra={}
    if difference:
        # Same resamples, as a difference of the two compound annual growth rates (percentage points).
        years=(candidate["nav"][-1]["date"]-candidate["nav"][0]["date"]).days/365.25
        mine=[0.]; other=[0.]
        for u,v in zip(a+a,b+b):
            mine.append(mine[-1]+u); other.append(other[-1]+v)
        lengths=[block]*whole+([tail] if tail else [])
        gaps=[100*(math.exp(sum(mine[i+k]-mine[i] for i,k in zip(row,lengths))/years)
                   -math.exp(sum(other[i+k]-other[i] for i,k in zip(row,lengths))/years)) for row in picks]
        extra=dict(observed_cagr_difference_pp=100*(math.exp(sum(a)/years)-math.exp(sum(b)/years)),
                   cagr_difference_pp=distribution(gaps))
    return dict(block_sessions=block,seed=seed,**extra,
                observed_annualized_geometric_relative_pct=100*math.expm1(sum(x)*252/n),
                interval=distribution(out),fraction_positive=sum(v>0 for v in out)/trials,
                interpretation="Descriptive paired path bootstrap, not a p-value or multiple-testing-adjusted inference.")

def random_planner(seed):
    """Uniform random ranking over identical eligible names, retaining PO rules.

    Each signal uses an independently seeded ordering, invariant to dict order.
    For PO5 the greedy group-cap rule matches the strategy, not an exact match
    to its realized sector mix. PO6 retains incumbents in the random N+5.
    """
    def choose(date,signal,mode,allocation,n,held,g5):
        order=sorted(signal["blocks"])
        random.Random(stable_seed(seed,date)).shuffle(order)
        if allocation=="PO5":
            selected=[]; counts=collections.Counter(); cap=max(1,int(.4*n))
            for t in order:
                if counts[g5[t]]<cap:
                    selected.append(t); counts[g5[t]]+=1
                if len(selected)==n: break
        elif allocation=="PO6":
            keep=[t for t in order[:n+5] if t in held]
            selected=(keep+[t for t in order if t not in keep])[:n]
        elif allocation=="PO1": selected=order[:n]
        else: raise ValueError("Unsupported random allocation")
        return {t:1/n for t in selected}
    return choose

def random_controls(data,signals,start,end,strategy,fee,trials,seed,observed):
    if strategy not in SPECS: raise ValueError("Single-sleeve strategies only")
    results=[]
    for i in range(trials):
        s=stable_seed(seed,strategy,"random",i)
        r=simulate(data,signals,start,end,SPECS[strategy],fee,planner=random_planner(s))
        m=metrics(r)
        results.append(dict(trial=i,seed=s,cagr_pct=m["cagr_pct"],
                            max_drawdown_pct=m["max_drawdown_pct"],sharpe=m["sharpe"],
                            annual_turnover=m["annual_turnover"],mean_positions=m["mean_positions"]))
    c=[r["cagr_pct"] for r in results]
    return dict(trials=results,cagr_distribution=distribution(c),
                candidate_percentile=sum(v<=observed for v in c)/len(c),
                note="Same eligible universe, size, rebalance, fee and allocation constraint; not an exact turnover/sector exposure match or a formal p-value.")

def contributions(result):
    """Gross mark-to-market P&L by symbol, excluding estimated fees.

    Change in position value minus signed actual fill notional. Aggregate
    across sleeves; cash flows between sleeves are not assumed.
    """
    flows=collections.defaultdict(float)
    for f in result["fills"]:
        flows[(f["date"],f["symbol"])]+=f["delta_shares"]*f["price"]
    prev={}; pnl=collections.defaultdict(float)
    for row in result["nav"]:
        book=row["book"]; d=row["date"]
        for t in sorted(set(prev)|set(book)):
            pnl[t]+=book.get(t,0)-prev.get(t,0)-flows.get((d,t),0)
        prev=book
    return dict(sorted(pnl.items(),key=lambda x:(-x[1],x[0])))

def exclude(signals,names):
    """Remove names from all signals but retain original factor percentiles.

    Consensus reranks surviving base scores by its existing rule. No future
    return or price imputation. This is ex-post attribution stress, never OOS.
    """
    names=set(names)
    out={}
    for d,s in signals.items():
        row=dict(s)
        row["blocks"]={t:v for t,v in s["blocks"].items() if t not in names}
        row["features"]={t:v for t,v in s.get("features",{}).items() if t not in names}
        row["ranks"]={k:{t:v for t,v in r.items() if t not in names} for k,r in s["ranks"].items()}
        if not row["blocks"]: raise ValueError("Exclusion exhausts eligible universe")
        out[d]=row
    return out

def summarize(data,signals,start,end,strategy,random_trials=100,bootstrap_trials=2000,seed=20261210):
    base=run(data,signals,strategy,start,end)
    base_m=metrics(base)
    report=dict(strategy=strategy,baseline=base_m,costs=[],sizes=[],frequencies=[],calendar_phases=[],
                exclusion=[],bootstrap={},random_control=None)
    for fee in FEES:
        r=base if fee==.001 else run(data,signals,strategy,start,end,fee)
        report["costs"].append(dict(fee=fee,metrics=metrics(r)))
    if strategy in SPECS:
        mode,allocation,n,freq=SPECS[strategy]
        for size in SIZES:
            r=simulate(data,signals,start,end,(mode,allocation,size,freq))
            report["sizes"].append(dict(positions=size,metrics=metrics(r)))
        for f in FREQUENCIES:
            r=simulate(data,signals,start,end,(mode,allocation,n,f))
            report["frequencies"].append(dict(months=f,metrics=metrics(r)))
        for phase in range(6):
            r=simulate(data,signals,start,end,(mode,allocation,n,6),phase=phase)
            report["calendar_phases"].append(dict(months=[phase+1,phase+7],metrics=metrics(r)))
        report["random_control"]=random_controls(data,signals,start,end,strategy,.001,random_trials,seed,base_m["cagr_pct"])
    else:
        report["sweep_limitation"]="Size, frequency, calendar and random sweeps apply only to single-sleeve candidates; ensemble topology is kept frozen."
    pnl=contributions(base); report["gross_pnl_by_symbol"]=pnl
    for n in (1,3,5):
        names=list(pnl)[:n]
        if len(names)<n:
            report["exclusion"].append(dict(n=n,status="insufficient_contributors")); continue
        try: filtered=exclude(signals,names)
        except ValueError as ex:
            report["exclusion"].append(dict(n=n,status="ineligible",excluded=names,reason=str(ex)));continue
        r=run(data,filtered,strategy,start,end)
        report["exclusion"].append(dict(n=n,status="executed_ex_post",excluded=names,metrics=metrics(r)))
    for benchmark in ("SPY","QQQ","EqualWeight"):
        b=run(data,signals,benchmark,start,end)
        report["bootstrap"][benchmark]=[paired_bootstrap(base,b,bootstrap_trials,block,stable_seed(seed,strategy,benchmark,block))
                                         for block in (21,63) if len(base["nav"])>=block]
    return report

def subperiods(data,strategy):
    out=[]
    for label,lo,hi in PERIODS:
        start,end=dt.date.fromisoformat(lo),dt.date.fromisoformat(hi)
        if data.days[0]>start or data.days[-1]<end:
            # Jan 1 can be a holiday; data contains warm-up before the window.
            out.append(dict(period=label,status="outside_available_data"));continue
        signals=data.signals(start,end,ELIGIBILITY.get(strategy,"v7"))
        out.append(dict(period=label,status="executed",metrics={k:metrics(run(data,signals,k,start,end))
                         for k in (strategy,"SPY","QQQ","EqualWeight")}))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True)
    p.add_argument("--strategy",choices=list(STOCK_IDS)+["all"],default="S01")
    p.add_argument("--random-trials",type=int,default=100)
    p.add_argument("--bootstrap-trials",type=int,default=2000)
    p.add_argument("--seed",type=int,default=20261210)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if Path(a.dataset).name!=a.dataset or a.dataset in (".","..") or not 1<=a.random_trials<=10000 or not 1<=a.bootstrap_trials<=100000:
        p.error("Invalid dataset identifier or trial count")
    root=Path("data")
    data=Data(root/"raw"/a.dataset,root/"normalized"/a.dataset,root/"validation"/(a.dataset+".json"))
    start,end=dt.date(2013,1,1),dt.date(2025,12,31)
    if data.days[0]>start or data.days[-1]<end: raise ValueError("Full frozen period required")
    profiles={p:data.signals(start,end,p) for p in sorted({ELIGIBILITY.get(k,"v7") for k in (STOCK_IDS if a.strategy=="all" else (a.strategy,))})}
    a.out.mkdir(parents=True,exist_ok=False)
    ids=STOCK_IDS if a.strategy=="all" else (a.strategy,)
    def write(path,obj):
        with path.open("x") as f: json.dump(obj,f,default=str,indent=2,allow_nan=False);f.write("\n")
    try: commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError): commit=None
    config=dict(status="exploratory_robustness",dataset=data.provenance,code_commit=commit,start=start,end=end,
                seed=a.seed,random_trials=a.random_trials,bootstrap_trials=a.bootstrap_trials,strategies=ids,
                source_hashes={p:digest(Path(p)) for p in ("validation/robustness.py","backtesting/engine.py","factors/engine.py","strategies/ranking.py")},
                warnings=["Legacy parity biases remain. All historical periods already observed.",
                          "No multiple-testing correction; bootstrap is conditional on realized paths.",
                          "Exclusions are ex-post; not investment recommendations."])
    write(a.out/"config.json",config)
    summary={}
    for k in ids:
        report=summarize(data,profiles[ELIGIBILITY.get(k,"v7")],start,end,k,a.random_trials,a.bootstrap_trials,a.seed)
        report["subperiods"]=subperiods(data,k)
        write(a.out/(k+".json"),report)
        summary[k]={"baseline":report["baseline"],"random_candidate_percentile":report["random_control"]["candidate_percentile"] if report["random_control"] else None}
        print(k,json.dumps(summary[k],allow_nan=False),flush=True)
    write(a.out/"completed.json",dict(status="completed",summary=summary))
if __name__=="__main__":main()
