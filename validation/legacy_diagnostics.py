"""Explain legacy parity: structural checkpoints, eligibility timelines and one-at-a-time variants.

Variants are the frozen V1-V10 of the protocol. They measure how much each
interpretation moves a result; none is ever adopted to match a reported number.
--market-only reports the checkpoints that need no SEC data.
"""
import argparse
import collections
import csv
import datetime as dt
import json
from pathlib import Path
import statistics as st
import duckdb
from backtesting.engine import metrics, run
from factors.engine import Data, KEYS, SIC, FEATURE_VARIANTS, ordinal_ranks, ranks
from ingestion.normalize import COHORT, digest
from strategies.ranking import ELIGIBILITY, SUPPORTED, plan
from validation.parity import CHECKPOINTS

R=(dt.date(2013,1,1),dt.date(2025,12,31))
VARIANTS=tuple(f"V{i}" for i in range(1,11))
CHECKED=(dt.date(2013,1,1),dt.date(2026,11,30))

def sector_counts(ranges):
    """ranges: (taxonomy, group, sic_start, sic_end). Uses the frozen cohort SIC codes."""
    out={}
    for taxonomy in ("FF5","FF12"):
        out[taxonomy]=collections.Counter(next((g for ty,g,a,b in ranges if ty==taxonomy and a<=SIC[t]<=b),"Other") for t in COHORT)
    return out

def structural(actual,checkpoints=CHECKPOINTS):
    """Pass or fail for each reported structural item of the 34-name cohort."""
    with Path(checkpoints).open(newline="",encoding="utf-8") as f:
        rows=[r for r in csv.DictReader(f) if r["table"]=="structural" and r["universe"]=="common34"]
    out=[]
    for r in rows:
        name,metric,reference=r["label"],r["metric"],float(r["value"])
        if metric in ("ff5_count","ff12_count"):
            counts=actual.get(metric)
            value=None if counts is None else counts.get(name,0)
            item=metric+" "+name
        else:
            value=actual.get(metric); item=metric
        if value is None:
            out.append(dict(item=item,reference=reference,status="not_computed")); continue
        decimals=len(r["value_as_written"].split(",")[1]) if "," in r["value_as_written"] else 0
        ok=round(value,decimals)==reference
        out.append(dict(item=item,reference=reference,actual=value,status="pass" if ok else "fail"))
    return out

def market_facts(prices,ranges):
    """prices: {symbol: {date: adjusted close}}."""
    sessions=lambda t:sum(d<=CHECKED[1] for d in prices.get(t,{}))
    others=collections.Counter(sessions(t) for t in COHORT+["SPY","QQQ"] if t!="DG")
    counts=sector_counts(ranges)
    return dict(yahoo_sessions=others.most_common(1)[0][0],yahoo_sessions_dg=sessions("DG"),
                ff5_count=counts["FF5"],ff12_count=counts["FF12"],
                series_with_other_session_counts={t:sessions(t) for t in COHORT+["SPY","QQQ"] if t!="DG" and sessions(t)!=others.most_common(1)[0][0]})

def signal_facts(signals):
    window={d:s for d,s in signals.items() if CHECKED[0]<=d<=CHECKED[1]}
    monthly=[len(s["blocks"]) for s in window.values()]
    quarterly={d:len(s["blocks"]) for d,s in window.items() if d.month in (1,4,7,10)}
    return dict(monthly_signals=len(monthly),eligible_min=min(monthly),eligible_max=max(monthly),eligible_mean=st.mean(monthly),
                quarterly_evaluations=len(quarterly),quarterly_evaluations_2013_2025=sum(d.year<=2025 for d in quarterly),
                eligible_mean_quarterly=st.mean(quarterly.values()))

def timelines(data,features):
    """Per name: first date each factor exists and why a signal date excluded it."""
    out={}
    for t in COHORT:
        first={}; reasons=collections.Counter()
        for d,(s,rows) in features.items():
            if t not in rows:
                if not data.member(t,s): reasons["not_member_at_signal"]+=1
                elif s not in data.P[t] or d not in data.P[t]: reasons["no_price"]+=1
                else: reasons["halted"]+=1
                continue
            for k in KEYS+["vol"]:
                if k in rows[t]: first.setdefault(k,str(d))
                else: reasons["missing_"+k]+=1
        out[t]=dict(first_available=first,excluded_signal_dates=dict(reasons))
    return out

def tag_mixing(data):
    """F18: periods where a later filing under a lower-priority tag overrides a different earlier value."""
    out={}
    for key in ("ni","rev","cash"):
        periods=overridden=0
        for t in COHORT:
            seen=collections.defaultdict(list)
            for filed,end,start,priority,value in data.F[t][key]: seen[(start,end)].append((filed,-priority,value))
            for versions in seen.values():
                periods+=1
                winner=max(versions)
                best=max(versions,key=lambda x:(x[1],x[0]))
                if winner[1]<best[1] and winner[2]!=best[2]: overridden+=1
        out[key]=dict(periods=periods,overridden=overridden)
    return out

def variant_result(data,features,strategy,variant):
    """Metrics on window R with exactly one interpretation changed; None when it does not apply."""
    benchmark=strategy in ("SPY","QQQ")
    if benchmark and variant!="V7": return None
    profile=ELIGIBILITY.get(strategy,"v7")
    if variant=="V9":
        if strategy not in ("S07","S08"): return None
        profile="v6" if profile=="v7" else "v7"
    start,end=R
    selected=features[variant] if variant in FEATURE_VARIANTS else features["base"]
    ranker=ordinal_ranks if variant=="V1" else ranks
    signals=data.rank(selected,profile,ranker)
    options={}
    if variant=="V1": options["planner"]=lambda d,signal,mode,allocation,n,held,g5: plan(signal,mode,allocation,n,held,g5,ordinal_ranks)
    if variant=="V5": options["exec_filter"]=False
    if variant=="V6": options["last_day_exit"]=True
    result=run(data,signals,strategy,start,end,**options)
    anchor=data.days[data.days.index(result["nav"][0]["date"])-1] if variant=="V7" else None
    return metrics(result,anchor)

def variant_table(data,strategies):
    start,end=R
    features={"base":data.features(start,end)}
    for v in sorted(FEATURE_VARIANTS-{"V1"}): features[v]=data.features(start,end,frozenset({v}))
    features["V1"]=features["base"]
    out={}
    for k in strategies:
        base=metrics(run(data,data.rank(features["base"],ELIGIBILITY.get(k,"v7")),k,start,end))
        rows={}
        for v in VARIANTS:
            try: m=variant_result(data,features,k,v)
            except ValueError as ex:
                rows[v]=dict(status="failed",reason=str(ex)); continue
            if m is None: rows[v]=dict(status="not_applicable"); continue
            rows[v]={name:dict(value=m[name],delta=m[name]-base[name]) for name in ("cagr_pct","max_drawdown_pct","sharpe","final_nav")}
        out[k]=dict(base={name:base[name] for name in ("cagr_pct","max_drawdown_pct","sharpe","final_nav")},variants=rows)
    return out,features["base"]

def read_market(dataset):
    root=Path("data/normalized")/dataset
    manifest=json.loads((root/"manifest.json").read_text())
    report=json.loads((Path("data/validation")/(dataset+".json")).read_text())
    if report["errors"] or report["normalized_manifest_sha256"]!=digest(root/"manifest.json"):
        raise ValueError("A passing validation report is required")
    for a in manifest["artifacts"]:
        if digest(root/a["path"])!=a["sha256"]: raise ValueError("Normalized artifact integrity failure: "+a["path"])
    prices=collections.defaultdict(dict)
    con=duckdb.connect()
    try:
        for t,d,v in con.execute("SELECT symbol,session_date,adjusted_close FROM read_parquet(?) WHERE adjusted_close>0",[str(root/"daily_prices_yahoo.parquet")]).fetchall():
            prices[t][d]=v
        ranges=con.execute("SELECT taxonomy,group_code,sic_start,sic_end FROM read_parquet(?)",[str(root/"sic_industry_ranges.parquet")]).fetchall()
    finally: con.close()
    return prices,ranges,digest(root/"manifest.json")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True)
    p.add_argument("--market-only",action="store_true")
    p.add_argument("--comparison",type=Path,help="parity report; variants run for strategies not reproduced exactly")
    p.add_argument("--all-variants",action="store_true",help="sensitivity of every strategy, including reproduced ones")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if Path(a.dataset).name!=a.dataset or a.dataset in (".","..") or (not a.market_only and not a.comparison):
        p.error("Pass a dataset ID and either --market-only or --comparison")
    if a.market_only:
        prices,ranges,sha=read_market(a.dataset)
        facts=market_facts(prices,ranges)
        report=dict(status="legacy_structural_market_only",dataset=a.dataset,normalized_manifest_sha256=sha,
                    series_with_other_session_counts=facts["series_with_other_session_counts"],structural=structural(facts))
    else:
        data=Data(Path("data/raw")/a.dataset,Path("data/normalized")/a.dataset,Path("data/validation")/(a.dataset+".json"))
        comparison=json.loads(a.comparison.read_text())
        outside=[k for k in SUPPORTED if comparison["strategies"].get(k,{}).get("status")!="reproduced"]
        variants,features=variant_table(data,SUPPORTED if a.all_variants else outside)
        signals=data.rank(features,"v7")
        all_signals=data.signals(CHECKED[0],CHECKED[1])
        prices={t:data.P[t] for t in COHORT+["SPY","QQQ"]}
        con=duckdb.connect()
        try: ranges=con.execute("SELECT taxonomy,group_code,sic_start,sic_end FROM read_parquet(?)",[str(Path("data/normalized")/a.dataset/"sic_industry_ranges.parquet")]).fetchall()
        finally: con.close()
        facts=dict(market_facts(prices,ranges),**signal_facts(all_signals))
        first=min(signals)
        holdings={}
        for k in SUPPORTED:
            result=run(data,data.rank(features,ELIGIBILITY.get(k,"v7")),k,*R)
            holdings[k]=sorted({t for x in result["decisions"] if x["date"]==first for t in x["weights"]})
        report=dict(status="legacy_diagnostics",dataset=data.provenance,comparison_sha256=digest(a.comparison),
                    outside_tolerance=outside,
                    structural=structural(facts),first_signal=dict(date=str(first),holdings=holdings),
                    tag_mixing=tag_mixing(data),timelines=timelines(data,data.features(CHECKED[0],CHECKED[1])),variants=variants)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x") as f: json.dump(report,f,indent=1,allow_nan=False)
    print(json.dumps(report["structural"],indent=1))

if __name__=="__main__": main()
