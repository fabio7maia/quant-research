"""Reconstruct local source snapshots; never publish downloaded files automatically.
Python 3.10+, standard library only. Review DATA_LICENSES.md first.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.request
from urllib.parse import quote
from ingestion import sec
from ingestion.disk import ensure_disk

COHORT = "DLTR MA EXPE NRG GL YUM ZBH WY JBL AON A BBWI PM PEG APH FAST SYK FSLR MKC TSN HAS CRM MMM DG BEN NBR PNR EBAY GE WU VIAV CAG OKE GIS".split()
BASE = "https://github.com/Johnbrick123/sp500-data/releases/download/data/"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
INDEX = "https://raw.githubusercontent.com/fja05680/dow-sp500-100-years/master/"
def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def read_json(path):
    """Read a JSON document, gzip-compressed when the name ends in .gz."""
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(path.read_text(encoding="utf-8"))

def epoch(s):
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp())

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--source", required=True, choices=["sec", "yahoo", "indices", "sp500", "french", "alpaca"], action="append")
    p.add_argument("--start", default="2009-01-01")
    p.add_argument("--end-exclusive", required=True)
    p.add_argument("--symbols", nargs="+", default=COHORT+["SPY", "QQQ"])
    p.add_argument("--accept-source-terms", action="store_true", required=True)
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", a.snapshot):
        p.error("Use a safe snapshot identifier")
    agent_sec = None
    if "sec" in a.source:
        try: agent_sec = sec.user_agent()
        except ValueError as ex: p.error(str(ex))
    if "alpaca" in a.source:
        p.error("Alpaca is restricted; see ingestion/README.md for the authorized local retrieval protocol")
    root = Path("data/raw") / a.snapshot
    root.mkdir(parents=True, exist_ok=False)
    manifest = {"snapshot_id": a.snapshot, "created_at": utc(), "status": "reconstructed", "files": []}
    def save():
        (root/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    save()
    def fetch(source, url, path, agent="QuantResearch/1.0"):
        dest=root/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp=dest.with_suffix(dest.suffix+".partial")
        h=hashlib.sha256(); size=0
        ensure_disk(dest)
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":agent}), timeout=120) as r, tmp.open("wb") as f:
            while True:
                b=r.read(1024*1024)
                if not b: break
                ensure_disk(tmp, len(b))
                f.write(b); h.update(b); size+=len(b)
            expected=r.headers.get("Content-Length")
            if expected and size!=int(expected):
                raise IOError("Incomplete download: "+url)
        tmp.rename(dest)
        manifest["files"].append({"source_id":source,"url":url,"path":str(path),"sha256":h.hexdigest(),"bytes":size,"retrieved_at":utc(),"redistribution":"pending_review"})
        save()
        print(path,size,flush=True)
        return dest
    if "sec" in a.source:
        def fetch_sec(source, url, path):
            entry=sec.fetch(root,(source,url,str(path)),agent_sec)
            manifest["files"].append(entry); save()
            print(path,entry["bytes"],flush=True)
            return root/path
        f=fetch_sec("sec-tickers","https://www.sec.gov/files/company_tickers.json",Path("sec/tickers.json.gz"))
        mapping={x["ticker"]:x["cik_str"] for x in read_json(f).values()}
        for s in a.symbols:
            if s in ("SPY","QQQ","DIA"): continue
            if s not in mapping: raise ValueError("No current ticker mapping: "+s)
            cik=f"{mapping[s]:010d}"
            for typ,url in [("facts",f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"),("submissions",f"https://data.sec.gov/submissions/CIK{cik}.json")]:
                fetch_sec("sec-"+typ,url,Path("sec")/f"{cik}-{typ}.json.gz")
    if "yahoo" in a.source:
        for s in a.symbols:
            if not re.fullmatch(r"[A-Za-z0-9.^=-]+",s): raise ValueError("Invalid symbol")
            url=f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s,safe='')}?period1={epoch(a.start)}&period2={epoch(a.end_exclusive)}&interval=1d&events=split"
            fetch("yahoo-chart",url,Path("yahoo")/(s+".json"),"Mozilla/5.0")
            time.sleep(.25)
    if "indices" in a.source:
        for name in ["DJA.csv","SP500.csv"]: fetch("historical-indices",INDEX+name,Path("indices")/name)
    if "sp500" in a.source:
        for name in ["prices.parquet","membership_intervals.parquet","no_trade_days.csv","exit_gaps.csv"]: fetch("sp500-history",BASE+name,Path("sp500")/name)
    if "french" in a.source:
        for name in ["Siccodes5.zip","Siccodes12.zip","6_Portfolios_2x3_CSV.zip","6_Portfolios_ME_OP_2x3_CSV.zip","6_Portfolios_ME_INV_2x3_CSV.zip","6_Portfolios_ME_Prior_12_2_CSV.zip","F-F_Research_Data_5_Factors_2x3_CSV.zip"]: fetch("french-library",FRENCH+name,Path("french")/name)
    print("Reconstructed snapshot; verify coverage, schemas and data rights before use.")
if __name__=="__main__":
    main()
