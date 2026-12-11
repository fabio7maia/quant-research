"""Run frozen legacy candidates from verified local core data.

Single window: --start/--end. Frozen audit protocol: --periods protocol, which runs
every configuration the protocol and the reported checkpoints need and writes a
run manifest. Refuses a dirty tree unless --allow-dirty.
"""
import argparse
import csv
import datetime as dt
import gzip
import json
from pathlib import Path
import platform
import re
import statistics as st
import subprocess
import duckdb
from factors.engine import Data, PROFILES, SIC, TAGS
from ingestion.normalize import COHORT, digest
from strategies.ranking import ELIGIBILITY, SPECS, SUPPORTED
from backtesting.engine import run, metrics, extended, annual_returns
from validation.parity import BASE_FEE, CHECKPOINTS, ENSEMBLES, resolve

PROTOCOL=Path("results/independent-audit/frozen/protocol-v2.json")
SOURCES=("factors/engine.py","strategies/ranking.py","backtesting/engine.py","backtesting/run.py","validation/parity.py")
WINDOWS={"R":("2013-01-01","2025-12-31"),"Y26N":("2026-01-01","2026-11-30"),"Y26R":("2026-01-01",None),
         "C":("2013-01-01",None),"2013-2016":("2013-01-01","2016-12-31"),"2017-2020":("2017-01-01","2020-12-31"),
         "2021-2025":("2021-01-01","2025-12-31")}
COST_IDS=("S01","S02","S03","S04","S05","S06","S10","S11")
PHASE_SPECS=(SPECS["S01"],SPECS["S02"],("CFOBlend","PO1",5,6))
WARNINGS=["Original inputs not retained; reconstructed data only.",
          "Same-day filing date, future execution availability and current SIC/ticker mapping reproduce known parity limitations.",
          "Approximate fee sizing; adjusted close is not an executable raw price. No independent validation."]

def git_state(root="."):
    try:
        commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
        dirty=bool(subprocess.check_output(["git","-C",str(root),"status","--porcelain"],text=True,stderr=subprocess.DEVNULL).strip())
    except (OSError,subprocess.CalledProcessError):
        return None,True
    return commit,dirty

def require_clean(commit,dirty,allow):
    """Returns True when the run is non-reproducible; refuses it unless allowed."""
    if (dirty or commit is None) and not allow:
        raise SystemExit("Refusing to run on a dirty or unversioned tree; commit first or pass --allow-dirty")
    return dirty or commit is None

def protocol_keys(checkpoints):
    """(spec, profile, fee, phase, window) of every run needed."""
    keys=set()
    def add(name,window,fee=BASE_FEE,phase=0,profile=None):
        spec=name if not isinstance(name,str) or name in ENSEMBLES else SPECS[name]
        keys.add((spec,profile or ELIGIBILITY.get(name,"v7") if isinstance(name,str) else profile or "v7",fee,phase,window))
    for window in WINDOWS:
        for name in SUPPORTED: add(name,window)
    for name in COST_IDS:
        for fee in (0.,.001,.0025,.005): add(name,"R",fee)
    for spec in PHASE_SPECS:
        for phase in range(6): add(spec,"R",phase=phase)
    for name in ("S06","S07","EqualWeight"):
        for window in ("R","Y26N","2013-2016","2017-2020","2021-2025"): add(name,window,profile="v6")
    add("S08","R",profile="v7")
    for row in checkpoints: keys.update(resolve(row)[0])
    # Excess returns need both benchmarks on every window used.
    for window in {k[4] for k in keys}:
        add("SPY",window); add("QQQ",window)
    return sorted(keys,key=str)

def slug(key):
    spec,profile,fee,phase,window=key
    name=spec if isinstance(spec,str) else "-".join(str(x) for x in spec)
    return re.sub(r"[^A-Za-z0-9._-]","_",f"{name}__{profile}__fee{fee}__p{phase}__{window}")

def label(spec):
    if isinstance(spec,str): return spec
    return next((k for k,v in SPECS.items() if v==spec),"{0}/{1}/N{2}/{3}M".format(*spec))

def coverage(data,signals):
    """Eligibility on the 2013-01..2026-11 monthly signals and cohort-level gaps."""
    counts=[len(s["blocks"]) for d,s in signals.items() if dt.date(2013,1,1)<=d<=dt.date(2026,11,30)]
    return dict(signals=len(counts),mean_eligible_v7=st.mean(counts),min_eligible_v7=min(counts),max_eligible_v7=max(counts),
                cohort_without_fundamentals=[t for t in COHORT if not any(data.F[t].values())],
                cohort_without_prices=[t for t in COHORT if not data.P.get(t)])

def window_signals(signals,start,end):
    return {d:s for d,s in signals.items() if start<=d<=end}

def segment(result,year):
    """Metrics of one calendar year onwards inside a continuous run, from the prior close."""
    before=[r for r in result["nav"] if r["date"].year<year]
    nav=[r for r in result["nav"] if r["date"].year>=year]
    if not before or len(nav)<2: return None
    fills=[f for f in result["fills"] if f["date"].year>=year]
    return dict(nav=nav,fills=fills,initial=before[-1]["nav"],
                missing_position_days=result["missing_position_days"],forced_exits=sum(f["reason"]=="membership_exit" for f in fills))

def write_json(path,obj,compress=False):
    text=json.dumps(obj,default=str,indent=None if compress else 2,allow_nan=False)+"\n"
    if compress:
        with path.open("xb") as f, gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as gz: gz.write(text.encode())
    else:
        with path.open("x") as f: f.write(text)

def describe(result,g5):
    return dict(metrics=dict(metrics(result),**extended(result,g5)),annual_returns=annual_returns(result))

def run_protocol(data,out,commit,non_reproducible,checkpoints_path=CHECKPOINTS):
    end=data.days[-1]
    expected=data.provenance.get("end_exclusive")
    if expected and end!=dt.date.fromisoformat(expected)-dt.timedelta(days=1):
        raise ValueError("Benchmark sessions do not end at the snapshot END")
    with checkpoints_path.open(newline="",encoding="utf-8") as f: checkpoints=list(csv.DictReader(f))
    features=data.features(dt.date(2013,1,1),end)
    signals={p:data.rank(features,p) for p in PROFILES}
    out.mkdir(parents=True,exist_ok=False)
    for p,s in signals.items(): write_json(out/f"signals_{p}.json.gz",{str(d):v for d,v in s.items()},True)
    results=[]; continuous={}
    for key in protocol_keys(checkpoints):
        spec,profile,fee,phase,window=key
        lo,hi=WINDOWS[window]
        start,stop=dt.date.fromisoformat(lo),dt.date.fromisoformat(hi) if hi else end
        result=run(data,window_signals(signals[profile],start,stop),spec,start,stop,fee,phase=phase)
        dest=out/slug(key); dest.mkdir()
        for name in ("nav","fills","decisions"): write_json(dest/(name+".json.gz"),result[name],True)
        entry=dict(strategy=label(spec),spec=spec,profile=profile,fee=fee,phase=phase,window=window,artifacts=slug(key))
        results.append(dict(entry,**describe(result,data.G5)))
        if window=="C":
            part=segment(result,2026)
            if part: results.append(dict(entry,window="Y26C",**describe(part,data.G5)))
    artifacts={p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    manifest=dict(status="completed_legacy_protocol",run_id=out.name,engine="legacy",engine_version="legacy-1.1",
        commit=commit,non_reproducible=non_reproducible,protocol_sha256=digest(PROTOCOL),
        datasets=data.provenance,python=platform.python_version(),duckdb=duckdb.__version__,
        windows={k:[v[0],v[1] or str(end)] for k,v in WINDOWS.items()},end=end,fee=BASE_FEE,seeds="none: deterministic",
        specs={k:SPECS[k] for k in SPECS},tags=TAGS,sic=SIC,
        source_hashes={p:digest(Path(p)) for p in SOURCES},coverage=coverage(data,signals["v7"]),
        deviations=["Data reconstructed; the original inputs were not retained.",
                    "S08 uses v6 eligibility (protocol v2)."],
        warnings=WARNINGS,results=results,artifacts=artifacts)
    write_json(out/"run.json",manifest)
    return manifest

def run_window(data,ids,start,end,fee,out,commit,non_reproducible):
    profiles=sorted({ELIGIBILITY.get(k,"v7") for k in ids}|{"v7"})
    features=data.features(start,end)
    signals={p:data.rank(features,p) for p in profiles}
    out.mkdir(parents=True,exist_ok=False)
    checkpoints={}
    with open("results/reported-checkpoints.csv") as f:
        checkpoints={r["strategy"]:r for r in csv.DictReader(f) if r["period"]=="2013-2025"}
    summary={}
    for k in ids:
        result=run(data,signals[ELIGIBILITY.get(k,"v7")],k,start,end,fee)
        m=metrics(result)
        if start==dt.date(2013,1,1) and end==dt.date(2025,12,31) and fee==.001 and k in checkpoints:
            ref=checkpoints[k]
            m["reported_cagr_pct"]=float(ref["cagr_pct"])
            m["cagr_delta_pp"]=m["cagr_pct"]-m["reported_cagr_pct"]
            m["drawdown_delta_pp"]=m["max_drawdown_pct"]-float(ref["max_drawdown_pct"])
            m["sharpe_delta"]=m["sharpe"]-float(ref["sharpe"])
        summary[k]=m
        dest=out/k; dest.mkdir()
        write_json(dest/"metrics.json",m)
        for name in ("fills","decisions","nav"): write_json(dest/(name+".json"),result[name])
    write_json(out/"signals.json",{str(d):v for d,v in signals["v7"].items()})
    if "v6" in signals: write_json(out/"signals_v6.json",{str(d):v for d,v in signals["v6"].items()})
    write_json(out/"run.json",dict(status="completed_exploratory_parity",dataset=data.provenance,
          start=start,end=end,fee=fee,commit=commit,non_reproducible=non_reproducible,
          source_hashes={p:digest(Path(p)) for p in SOURCES},
          eligibility=[len(x["blocks"]) for x in signals["v7"].values()],strategies=summary,warnings=WARNINGS))
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True)
    p.add_argument("--strategy",choices=SUPPORTED+["all"],default="all")
    p.add_argument("--periods",choices=["protocol"])
    p.add_argument("--start",type=dt.date.fromisoformat,default=dt.date(2013,1,1))
    p.add_argument("--end",type=dt.date.fromisoformat,default=dt.date(2025,12,31))
    p.add_argument("--fee",type=float,default=.001)
    p.add_argument("--allow-dirty",action="store_true",help="run anyway; the run is marked non-reproducible")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not 0<=a.fee<=.01 or a.end<=a.start or a.start<dt.date(2013,1,1):
        p.error("Invalid parity date range or fee")
    if a.periods and (a.strategy!="all" or a.fee!=.001):
        p.error("The protocol run covers every strategy and fee; do not pass --strategy or --fee")
    if Path(a.dataset).name!=a.dataset or a.dataset in (".",".."):
        p.error("Invalid dataset ID")
    commit,dirty=git_state()
    non_reproducible=require_clean(commit,dirty,a.allow_dirty)
    root=Path("data")
    data=Data(root/"raw"/a.dataset,root/"normalized"/a.dataset,root/"validation"/(a.dataset+".json"))
    if a.periods:
        manifest=run_protocol(data,a.out,commit,non_reproducible)
        print(json.dumps(dict(run_id=manifest["run_id"],results=len(manifest["results"]),coverage=manifest["coverage"],
                              run_sha256=digest(a.out/"run.json")),indent=2))
        return
    if a.end>data.days[-1] or a.start<data.days[0]:
        p.error("Requested period outside available benchmark coverage")
    ids=SUPPORTED if a.strategy=="all" else [a.strategy]
    summary=run_window(data,ids,a.start,a.end,a.fee,a.out,commit,non_reproducible)
    print(json.dumps(summary,indent=2,allow_nan=False))
if __name__=="__main__": main()
