"""Read-only company research using the existing PIT ranks, never an order or recommendation.

Build once on authorized local data, then compare explicitly selected tickers offline.
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
import shutil
import statistics as st
import subprocess
import tempfile
from research_api import strategy_summary as ss

VERSION = 1
NOTICE = ("Descriptive research only. Historical strategy validation was unsuccessful. "
          "Scores are not return forecasts, probabilities, buy/sell signals or orders.")
AXES = ("CFOBlend", "CashQuality", "Profitability", "QARP4", "CFOGrowth")
PRESETS = {"original": [50/96,20/96,10/96,8/96,8/96], "equal": [.2]*5,
           "balanced": [.3,.2,.2,.2,.1], "quality_value": [.25,.2,.25,.25,.05]}
METHODS = {
    "S01": ("CFOGrowth",), "S02": ("CFOBlend",), "S03": ("CFOGrowth",),
    "S04": ("CFOGrowth","CFOBlend","Profitability","EqualFactors"),
    "S05": ("Consensus",), "S06": ("CFOBlend",), "S07": ("Profitability",),
    "S08": ("CashQuality",), "S09": ("QARP4",), "S10": ("EqualFactors",),
    "S11": ("CFOGrowth",),
}
RAW_LABELS = {
    "Profitability": "Operating income / average assets",
    "ROIC": "ROIC proxy (legacy)",
    "CashQuality": "(Operating cash flow - net income) / average assets",
    "CFOGrowth": "Change in trailing operating cash flow / prior assets",
    "RevenueGrowth": "Annual revenue growth",
    "M12": "12–1 month price momentum",
    "vol": "Annualized 63-session volatility (floor 5%)",
    "QARP_ROIC": "QARP ROIC proxy", "QARP_EY": "Earnings yield",
    "QARP_FCFY": "Free cash flow yield", "QARP_EBIT_EV": "EBIT / enterprise value",
    "QARP_Growth": "Net income change / prior assets",
}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, default=str, allow_nan=False, indent=2)+"\n",
                          encoding="utf-8")


def weights_normalized(values):
    if len(values)!=len(AXES) or any(not math.isfinite(x) or x<0 for x in values) or sum(values)<=0:
        raise ValueError("Five finite nonnegative weights with positive sum required")
    total=sum(values)
    if not math.isfinite(total):
        raise ValueError("Nonfinite sum")
    return [x/total for x in values]


def weighted_score(signals, weights):
    w=weights_normalized(weights)
    values=[signals.get(k) for k in AXES]
    if any(v is None or not math.isfinite(v) or not 0<=v<=1 for v in values):
        return None
    return sum(a*b for a,b in zip(values,w))


def order_ranks(scores):
    ordered=sorted(scores,key=lambda t:(-scores[t],t))
    # Use average tie rank for a descriptive percentile; keep native ordinal
    # rank unchanged for display of original deterministic order.
    result={}
    i=0;n=len(ordered)
    while i<n:
        j=i+1
        while j<n and scores[ordered[j]]==scores[ordered[i]]:
            j+=1
        p=1-(i+j-1)/(2*(n-1)) if n>1 else None
        for k in range(i,j):
            t=ordered[k]
            result[t]={"score":scores[t],"rank":k+1,"universe_size":n,"rank_percentile":p}
        i=j
    return result


def method_matrix(t, rankings):
    result={}
    for k,modes in METHODS.items():
        components={m:rankings[m].get(t) for m in modes}
        composite=k in ("S04","S11")
        result[k]=dict(components=components,
                       kind="portfolio_components" if composite else "single_signal",
                       score=None if composite else (components[modes[0]] or {}).get("score"),
                       note=("Independent sleeves; no company-level portfolio score" if composite else
                             "Raw consensus votes + half average rank, not 0–1" if k=="S05" else
                             "Native historical signal; not a target or recommendation"))
    return result


def risk_metrics(data,t,i):
    p=data.P.get(t,{})
    days=data.days
    def ret(n):
        if i<n or days[i] not in p or days[i-n] not in p or (t,days[i]) in data.halts or (t,days[i-n]) in data.halts:
            return None
        return p[days[i]]/p[days[i-n]]-1
    out={f"return_{n}d":ret(n) for n in (21,63,126,252)}
    out.update(volatility_252d=None, beta_spy_252d=None, max_drawdown_252d=None)
    if i>=252 and all(d in p and d in data.P["SPY"] and (t,d) not in data.halts for d in days[i-252:i+1]):
        prices=[p[d] for d in days[i-252:i+1]]
        spy=[data.P["SPY"][d] for d in days[i-252:i+1]]
        a=[y/x-1 for x,y in zip(prices,prices[1:])]
        b=[y/x-1 for x,y in zip(spy,spy[1:])]
        peak=prices[0]; dd=0.
        for value in prices:
            peak=max(peak,value);dd=min(dd,value/peak-1)
        out.update(volatility_252d=st.stdev(a)*math.sqrt(252),
                   beta_spy_252d=st.covariance(a,b)/st.variance(b) if st.variance(b)>0 else None,
                   max_drawdown_252d=dd)
    return out


def snapshot(dataset,i,names,raw_close=None,include_risk=False):
    from strategies import qarp
    from strategies.ranking import score
    from strategies.weighted_consensus import signal_rows
    from validation.weighted_consensus import sector
    d=dataset.days[i]; data=dataset.data
    v7=dataset.signal(dataset.ids,i,"v7");v6=dataset.signal(dataset.ids,i,"v6")
    q=dataset.qarp_signal(dataset.ids,i)
    qs=qarp.scores(q["features"],"QARP4")
    rankings={m:order_ranks(score(v7,m)) for m in
              ("CFOGrowth","CFOBlend","Profitability","EqualFactors","Consensus")}
    rankings["CashQuality"]=order_ranks(score(v6,"CashQuality"))
    rankings["QARP4"]=order_ranks(qs)
    sectors={t:sector(data,t,d) for t in dataset.ids if data.member(t,d) and not data.exclusion(t,d)}
    rows=signal_rows(v7,v6,qs,sectors,{t:data.P.get(t,{}).get(d) for t in sectors})
    output={}
    for t,r in rows.items():
        raw={**dataset.panel.get((t,d),{}),
             **{"QARP_"+k:v for k,v in q["features"].get(t,{}).items()}}
        # Never pass the frozen eligibility flags into the descriptive interface.
        r.pop("eligible",None)
        r.update(security_id=t,ticker=names.get(t,{}).get("base_ticker") or t,
                 company=names.get(t,{}).get("issuer_name") or t,
                 methods=method_matrix(t,rankings),raw_factors=raw,
                 eligibility={"v7":v7["status"].get(t),"v6":v6["status"].get(t),
                              "qarp":"eligible" if t in qs else "unavailable"},
                 price_close_usd=(raw_close or {}).get(t))
        if include_risk:
            r["risk"]=risk_metrics(data,t,i)
        output[t]=r
    return dict(signal_date=str(d),coverage=dict(active=len(rows),complete=sum(r["status"]=="complete" for r in rows.values()),
                v7=len(v7["blocks"]),v6=len(v6["blocks"]),qarp=len(qs),
                unknown_sector=sum(r["sector"]=="UNKNOWN" for r in rows.values())),rows=output)


def build(root, out, workers):
    from validation import weighted_consensus as rwc
    from backtesting.run_corrected import Dataset
    import duckdb
    root,out=Path(root),Path(out)
    if out.exists():
        raise FileExistsError("Refusing to overwrite "+str(out))
    if shutil.disk_usage(root).free<1024**3:
        raise ValueError("Require at least 1 GiB free")
    if subprocess.run(["git","diff","--quiet","HEAD","--","backtesting","factors","ingestion",
                       "strategies","validation","research_api/stock_research.py"]).returncode:
        raise ValueError("Commit or restore research code before building cache")
    pins=rwc.pins(root)
    code=rwc.code_fingerprint()
    # The source snapshot must exist; do not rebuild or download it implicitly.
    with Path("results/independent-audit/coverage/dataset-v3/security_master.csv").open(newline="",encoding="utf-8") as f:
        names={r["label"]:r for r in csv.DictReader(f)}
    names_path=Path("results/independent-audit/coverage/dataset-v3/security_master.csv")
    name_hash=sha(names_path)
    audit_path=Path("results/independent-audit/summary.json")
    audit_hash=sha(audit_path)
    audit=json.loads(audit_path.read_text())["strategies"]
    evidence={k:{x:audit[k].get(x) for x in ("name","final_verdict","corrected_status","excess_ew_pp")}
              for k in METHODS}
    cohort=set(json.loads((root/"runs/legacy-s09/cohort.json").read_text())["cohort"])
    dataset=Dataset(root,rwc.SPEC,cohort,workers)
    latest=len(dataset.days)-1
    con=duckdb.connect()
    try:
        close=dict(con.execute("SELECT security_id,close FROM read_parquet(?) WHERE session_date=?",
               [str(root/"pit"/rwc.SPEC[0]/"price_detail.parquet"),dataset.days[-1]]).fetchall())
    finally:
        con.close()
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stock-build-",dir=out.parent) as tmp:
        stage=Path(tmp)/"cache";stage.mkdir()
        entries=[]
        indices=sorted({i for i in dataset.indices if dataset.days[i+1]>=dt.date(2013,1,1)}|{latest})
        for i in indices:
            snap=snapshot(dataset,i,names,close if i==latest else None,i==latest)
            path=stage/(snap["signal_date"]+".json.gz")
            with gzip.open(path,"wt",encoding="utf-8") as f:
                json.dump(snap,f,ensure_ascii=False,allow_nan=False)
            entries.append(dict(date=snap["signal_date"],file=path.name,sha256=sha(path)))
            if len(entries)%12==0 or i==latest:
                print("Built",snap["signal_date"],len(entries),"/",len(indices),flush=True)
        if pins!=rwc.pins(root) or code!=rwc.code_fingerprint() or sha(names_path)!=name_hash or sha(audit_path)!=audit_hash:
            raise ValueError("Source changed during cache build")
        dump(stage/"manifest.json",dict(version=VERSION,notice=NOTICE,dates=entries,latest=str(dataset.days[-1]),
             dataset=rwc.SPEC[0],source_pins=pins,code=code,engine_sha256=sha(__file__),
             commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
             identity_sha256=name_hash,audit_sha256=audit_hash,evidence=evidence))
        stage.rename(out)
    return out


def load_snapshot(cache,entry):
    path=Path(cache)/entry["file"]
    if path.name!=entry["file"] or path.resolve().parent!=Path(cache).resolve() or sha(path)!=entry["sha256"]:
        raise ValueError("Cache integrity failure")
    with gzip.open(path,"rt",encoding="utf-8") as f:
        snap=json.load(f)
    if snap["signal_date"]!=entry["date"]:
        raise ValueError("Snapshot date mismatch")
    return snap


def restore_rank_percentiles(rows):
    """Recover tie-aware percentiles from the full cached universe, not requested names.

    Legacy v1 cache rows contain the native score and rank for every available
    method. Only repair a component when its declared universe is complete.
    """
    sources=collections.defaultdict(dict)
    for t,r in rows.items():
        for method in r.get("methods",{}).values():
            for mode,c in method.get("components",{}).items():
                if c is not None:
                    sources[mode][t]=c
    repaired={}
    for mode,group in sources.items():
        if all(c.get("universe_size")==len(group) and isinstance(c.get("score"),(int,float))
               and math.isfinite(c["score"]) for c in group.values()):
            repaired[mode]=order_ranks({t:c["score"] for t,c in group.items()})
    for t,r in rows.items():
        for method in r.get("methods",{}).values():
            for mode,c in method.get("components",{}).items():
                if c is not None and mode in repaired:
                    c["rank_percentile"]=repaired[mode][t]["rank_percentile"]


def resolve(rows,ticker):
    ticker=ticker.strip().upper()
    exact=[t for t,r in rows.items() if r["ticker"].upper()==ticker or t.upper()==ticker]
    if len(exact)!=1:
        return None, "ambiguous" if exact else "not_in_snapshot"
    return exact[0],None


def changes(history):
    # Compare consecutive available month-end snapshots; missing values remain missing.
    if len(history)<2 or history[-1]["row"] is None or history[-2]["row"] is None:
        return {}
    a,b=history[-2]["row"],history[-1]["row"]
    result={}
    for key in RAW_LABELS:
        x=a["raw_factors"].get(key);y=b["raw_factors"].get(key)
        if x is not None and y is not None:
            result[key]={"previous":x,"latest":y,"delta":y-x}
    return result


def validate_request(body):
    if not isinstance(body,dict) or set(body)-{"tickers","history_months"}:
        raise ValueError("Invalid request")
    tickers=body.get("tickers"); history=body.get("history_months",60)
    if (not isinstance(tickers,list) or not 1<=len(tickers)<=10
            or any(not isinstance(t,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,40}",t.strip()) for t in tickers)
            or type(history) is not int or not 1<=history<=168):
        raise ValueError("Invalid tickers or history")
    return [t.strip().upper() for t in tickers],history


def audit_evidence(manifest, path=None):
    """Use only the original audit artifact, pinned to the cache when available."""
    path=Path(path) if path is not None else Path(__file__).resolve().parents[1]/"results/independent-audit/summary.json"
    if not path.is_file():
        return dict(status="unavailable",reason="Audit source unavailable",strategies={},ranking=[])
    digest=sha(path)
    if manifest.get("audit_sha256") and manifest["audit_sha256"]!=digest:
        return dict(status="unavailable",reason="Audit source differs from cache pin",strategies={},ranking=[])
    obj=json.loads(path.read_text())
    if obj.get("status")!="audit_final_summary":
        raise ValueError("Unexpected audit evidence format")
    evidence={}
    for k in ss.IDS:
        v=obj["strategies"][k];scores=v["scores"]
        evidence[k]=dict(verdict=v["corrected_status"],research_potential=scores["research_potential"],
                         robustness=scores["robustness"],excess_ew_pp=v["excess_ew_pp"]["U_PIT"],
                         max_drawdown_pct=v["score_inputs"]["max_drawdown_pct"])
    ranking=sorted(evidence,key=lambda k:(-evidence[k]["research_potential"],k))
    return dict(status="available",as_of=obj["end"],universe=obj["score_universe"],
                source="results/independent-audit/summary.json",sha256=digest,strategies=evidence,
                ranking=ranking,notice="Historical audit rubric and annualized excess versus equal-weight comparator, not SPY or predictive confidence. No strategy validated.")


def report(cache,tickers,history_months=60,strategy_weights=None):
    tickers,history_months=validate_request({"tickers":tickers,"history_months":history_months})
    weights=ss.normalize_weights(strategy_weights)
    cache=Path(cache);m=json.loads((cache/"manifest.json").read_text())
    if m["version"]!=VERSION or not 1<=history_months<=168 or not 1<=len(tickers)<=10:
        raise ValueError("Require 1–10 tickers, 1–168 history months and matching cache version")
    entries=m["dates"]
    if not entries or entries[-1]["date"]!=m["latest"]:
        raise ValueError("Invalid cache dates")
    snap=load_snapshot(cache,entries[-1]);ids={};unknown={}
    restore_rank_percentiles(snap["rows"])
    for ticker in tickers:
        t,reason=resolve(snap["rows"],ticker)
        if t is None:
            unknown[ticker]=reason
        else:
            ids[t]=snap["rows"][t]
    histories={t:[] for t in ids}
    for entry in entries[-history_months:]:
        old=snap if entry==entries[-1] else load_snapshot(cache,entry)
        for t in ids:
            r=old["rows"].get(t)
            # Do not backfill excluded/nonmember periods or infer historical ticker aliases.
            histories[t].append(dict(date=entry["date"],row=None if r is None else
                {k:r.get(k) for k in ("status","signals","balanced","equal","original","quality_value","stability85","raw_factors","adjusted_price")}))
    return dict(schema_version=VERSION,notice=NOTICE,as_of=m["latest"],dataset=m["dataset"],
                source_commit=m["commit"],coverage=snap["coverage"],requested=tickers,unavailable=unknown,
                axes=AXES,presets=PRESETS,raw_labels=RAW_LABELS,evidence=m["evidence"],
                strategy_summary=dict(ids=ss.IDS,labels=ss.LABELS,presets=ss.PRESETS,
                                      descriptions=ss.DESCRIPTIONS,preset_notes=ss.PRESET_NOTES,
                                      historical_evidence=audit_evidence(m),
                                      weights=weights,notice=ss.NOTICE,
                                      scale="global_rank_percentile_0_1",
                                      ties="Average tie rank; reconstructed from full legacy cache when complete, otherwise ordinal rank fallback."),
                companies=[dict(**r,history=histories[t],changes=changes(histories[t]),
                                strategy_summary=ss.summarize(r.get("methods",{}),weights))
                           for t,r in ids.items()],
                limitations=["Snapshot only; not live quotes. Current active PIT universe only.",
                             "Percentiles use original v6/v7/QARP eligibility universes, not selected tickers.",
                             "S04 and S11 are sleeves, not individual-company scores.",
                             "Factor proxies are not audited financial statements. Changes compare consecutive available snapshots.",
                             "The last observation may be an intra-month snapshot.",
                             "Original strategies not validated; RWC selection and execution abandoned."])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("--data-root",default="data");b.add_argument("--cache",default="data/stock-research/v1")
    b.add_argument("--workers",type=int,default=2);b.add_argument("--authorized-local-use",action="store_true")
    c=sub.add_parser("compare");c.add_argument("tickers",nargs="+");c.add_argument("--cache",default="data/stock-research/v1")
    c.add_argument("--history",type=int,default=60);c.add_argument("--out",required=True)
    c.add_argument("--strategy-weights",help="JSON object of all eleven S01–S11 weights")
    a=parser.parse_args()
    if a.command=="build":
        if not a.authorized_local_use or a.workers<1:
            parser.error("Review DATA_LICENSES.md, confirm --authorized-local-use, and use positive workers")
        print(build(a.data_root,a.cache,a.workers))
    else:
        from research_api.stock_report import render
        path=Path(a.out)
        if path.exists():
            raise FileExistsError("Refusing to overwrite "+str(path))
        result=report(a.cache,a.tickers,a.history,json.loads(a.strategy_weights) if a.strategy_weights else None)
        path.mkdir(parents=True)
        dump(path/"report.json",result)
        (path/"report.html").write_text(render(result),encoding="utf-8")
        print(path/"report.html")


if __name__=="__main__":
    main()
