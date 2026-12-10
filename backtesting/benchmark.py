"""Reproduce SPY/QQQ using a verified price-only snapshot; never a stock strategy."""
import argparse
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
import duckdb
from ingestion.normalize import verified,digest
from backtesting.engine import run,metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True)
    p.add_argument("--start",type=dt.date.fromisoformat,default=dt.date(2013,1,1))
    p.add_argument("--end",type=dt.date.fromisoformat,default=dt.date(2025,12,31))
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if Path(a.dataset).name!=a.dataset or a.dataset in (".","..") or a.end<=a.start:
        p.error("Invalid dataset identifier or dates")
    raw=Path("data/raw")/a.dataset
    norm=Path("data/normalized")/a.dataset
    report=Path("data/validation")/(a.dataset+".json")
    rm,_=verified(raw)
    nm=json.loads((norm/"manifest.json").read_text())
    vr=json.loads(report.read_text())
    if (rm["snapshot_id"]!=a.dataset or nm["snapshot_id"]!=a.dataset or vr["snapshot_id"]!=a.dataset
        or nm["raw_manifest_sha256"]!=digest(raw/"manifest.json")
        or vr["normalized_manifest_sha256"]!=digest(norm/"manifest.json")
        or vr["status"] not in ("passed","passed_with_warnings") or vr["errors"]):
        raise ValueError("Invalid snapshot provenance or quality report")
    artifact=next(x for x in nm["artifacts"] if x["path"]=="daily_prices_yahoo.parquet")
    prices=norm/artifact["path"]
    if prices.stat().st_size!=artifact["bytes"] or digest(prices)!=artifact["sha256"]:
        raise ValueError("Price artifact integrity failure")
    P={"SPY":{},"QQQ":{}}
    con=duckdb.connect()
    try:
        for t,d,v in con.execute("SELECT symbol,session_date,adjusted_close FROM read_parquet(?) WHERE symbol IN ('SPY','QQQ') AND adjusted_close>0 AND isfinite(adjusted_close)",[str(prices)]).fetchall():
            if d in P[t]: raise ValueError("Duplicate benchmark session")
            P[t][d]=v
    finally: con.close()
    if set(P["SPY"])!=set(P["QQQ"]): raise ValueError("Benchmark sessions do not match")
    days=sorted(P["SPY"])
    if not days or a.start<days[0] or a.end>days[-1]:
        raise ValueError("Requested period outside available data")
    # Benchmarks enter on the first trading session of the requested window.
    entry=next(d for d in days if a.start<=d<=a.end)
    signals={entry:{"signal_date":days[days.index(entry)-1] if days.index(entry) else None,"blocks":{}}}
    data=SimpleNamespace(P=P,days=days,halts=set(),G5={},member=lambda t,d:True)
    runs={t:run(data,signals,t,a.start,a.end) for t in P}
    result={t:metrics(r) for t,r in runs.items()}
    curves={t:[{"date":row["date"],"nav":row["nav"]} for row in r["nav"]] for t,r in runs.items()}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x") as out:
        json.dump({"status":"benchmark_only","snapshot_id":a.dataset,"start":a.start,"end":a.end,
                   "raw_manifest_sha256":digest(raw/"manifest.json"),"normalized_manifest_sha256":digest(norm/"manifest.json"),
                   "validation_sha256":digest(report),"metrics":result,"curves":curves},out,default=str,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=="__main__":main()
