"""Run frozen parity candidates from verified local core data."""
import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
from factors.engine import Data
from strategies.ranking import SUPPORTED
from backtesting.engine import run, metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True)
    p.add_argument("--strategy",choices=SUPPORTED+["all"],default="all")
    p.add_argument("--start",type=dt.date.fromisoformat,default=dt.date(2013,1,1))
    p.add_argument("--end",type=dt.date.fromisoformat,default=dt.date(2025,12,31))
    p.add_argument("--fee",type=float,default=.001)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not 0<=a.fee<=.01 or a.end<=a.start or a.start<dt.date(2013,1,1):
        p.error("Invalid parity date range or fee")
    if Path(a.dataset).name!=a.dataset or a.dataset in (".",".."):
        p.error("Invalid dataset ID")
    root=Path("data")
    data=Data(root/"raw"/a.dataset,root/"normalized"/a.dataset,root/"validation"/(a.dataset+".json"))
    if a.end>data.days[-1] or a.start<data.days[0]:
        p.error("Requested period outside available benchmark coverage")
    signals=data.signals(a.start,a.end)
    a.out.mkdir(parents=True,exist_ok=False)
    checkpoints={}
    with open("results/reported-checkpoints.csv") as f:
        checkpoints={r["strategy"]:r for r in csv.DictReader(f) if r["period"]=="2013-2025"}
    ids=SUPPORTED if a.strategy=="all" else [a.strategy]
    summary={}
    def write(path,obj):
        path.write_text(json.dumps(obj,default=str,indent=2,allow_nan=False)+"\n")
    for k in ids:
        result=run(data,signals,k,a.start,a.end,a.fee)
        m=metrics(result)
        if a.start==dt.date(2013,1,1) and a.end==dt.date(2025,12,31) and a.fee==.001 and k in checkpoints:
            ref=checkpoints[k]
            m["reported_cagr_pct"]=float(ref["cagr_pct"])
            m["cagr_delta_pp"]=m["cagr_pct"]-m["reported_cagr_pct"]
            m["drawdown_delta_pp"]=m["max_drawdown_pct"]-float(ref["max_drawdown_pct"])
            m["sharpe_delta"]=m["sharpe"]-float(ref["sharpe"])
        summary[k]=m
        dest=a.out/k; dest.mkdir()
        write(dest/"metrics.json",m)
        write(dest/"fills.json",result["fills"])
        write(dest/"decisions.json",result["decisions"])
        write(dest/"nav.json",result["nav"])
    write(a.out/"signals.json",{str(d):v for d,v in signals.items()})
    sources=["factors/engine.py","strategies/ranking.py","backtesting/engine.py","backtesting/run.py"]
    try: commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError): commit=None
    write(a.out/"run.json",dict(status="completed_exploratory_parity",dataset=data.provenance,
          start=a.start,end=a.end,fee=a.fee,commit=commit,
          source_hashes={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sources},
          eligibility=[len(x["blocks"]) for x in signals.values()],strategies=summary,
          warnings=["Original inputs not retained; reconstructed data only.",
                    "Same-day filing date, future execution availability and current SIC/ticker mapping reproduce known parity limitations.",
                    "Approximate fee sizing; adjusted close is not an executable raw price. No independent validation."]))
    print(json.dumps(summary,indent=2,allow_nan=False))
if __name__=="__main__": main()
