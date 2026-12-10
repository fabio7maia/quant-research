"""Resumable, local-only acquisition of the frozen common34 inputs.

Market-only snapshots can be collected separately and used as a seed for core.
No access-control workarounds: HTTP 401/403 stops acquisition immediately.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import urllib.error
import urllib.request
from urllib.parse import quote
from ingestion.download import COHORT, BASE, FRENCH, epoch, utc
from ingestion.normalize import digest, verified

def safe_id(s):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*",s):
        raise ValueError("Invalid snapshot ID")
    return s

def market_jobs():
    for t in COHORT+["SPY","QQQ"]:
        url=f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(t,safe='')}?period1={epoch('2009-01-01')}&period2={epoch('2026-12-01')}&interval=1d&events=split"
        yield ("yahoo-chart",url,f"yahoo/{t}.json")
    for name in ("membership_intervals.parquet","no_trade_days.csv","exit_gaps.csv"):
        yield ("sp500-history",BASE+name,"sp500/"+name)
    for name in ("Siccodes5.zip","Siccodes12.zip"):
        yield ("french-library",FRENCH+name,"french/"+name)

def sec_jobs(mapping):
    seen=set()
    for t in COHORT:
        cik=str(mapping[t]).zfill(10)
        if not re.fullmatch(r"\d{10}",cik): raise ValueError("Invalid CIK")
        if cik in seen: continue
        seen.add(cik)
        yield ("sec-facts",f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",f"sec/{cik}-facts.json")
        yield ("sec-submissions",f"https://data.sec.gov/submissions/CIK{cik}.json",f"sec/{cik}-submissions.json")

TICKERS=("sec-tickers","https://www.sec.gov/files/company_tickers.json","sec/tickers.json")

def atomic_json(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)

def check_file(root,entry):
    p=root/entry["path"]
    if not p.resolve().is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError("Unsafe or missing staged file: "+entry["path"])
    if p.stat().st_size!=entry["bytes"] or digest(p)!=entry["sha256"]:
        raise ValueError("Staged data integrity failure: "+entry["path"])

def download(root,job,agent):
    source,url,name=job
    p=root/name; p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".partial")
    # Staged partial bytes are not eligible data; restart the individual file.
    if tmp.exists(): tmp.unlink()
    if p.exists(): raise ValueError("Unmanifested staged file: "+name)
    h=hashlib.sha256(); size=0
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":agent}),timeout=120) as r,tmp.open("xb") as f:
            while True:
                b=r.read(1024*1024)
                if not b: break
                f.write(b); h.update(b); size+=len(b)
            expected=r.headers.get("Content-Length")
            if expected and size!=int(expected): raise IOError("Truncated response")
        if not size: raise IOError("Empty response")
        tmp.rename(p)
    except BaseException:
        if tmp.exists(): tmp.unlink()
        raise
    return dict(source_id=source,url=url,path=name,sha256=h.hexdigest(),bytes=size,
                retrieved_at=utc(),redistribution="pending_review")

def acquire(snapshot,profile="core",seed=None,sec_agent=None,data_root=Path("data"),fetch=download):
    safe_id(snapshot)
    if profile not in ("core","market"): raise ValueError("Invalid profile")
    if profile=="core" and not sec_agent: raise ValueError("Set SEC_USER_AGENT to actual organization and contact")
    if seed and profile!="core": raise ValueError("Seed is only for core acquisition")
    if seed: safe_id(seed)
    data_root=Path(data_root)
    raw=data_root/"raw"/snapshot
    stage=data_root/"staging"/snapshot
    lock=stage.with_name(stage.name+".lock")
    stage.parent.mkdir(parents=True,exist_ok=True)
    lock.mkdir()  # single writer; remove stale lock only after confirming process stopped
    try:
        if raw.exists(): raise FileExistsError("Frozen snapshot already exists: "+snapshot)
        stage.mkdir(exist_ok=True)
        mp=stage/"manifest.json"
        if mp.exists():
            m=json.loads(mp.read_text())
            if (m.get("snapshot_id"),m.get("profile"),m.get("seed_market"))!=(snapshot,profile,seed):
                raise ValueError("Resume requires identical snapshot/profile/seed")
        else:
            m=dict(snapshot_id=snapshot,profile=profile,seed_market=seed,created_at=utc(),
                   status="acquiring",files=[])
            atomic_json(mp,m)
        entries={}
        for e in m["files"]:
            if e["path"] in entries: raise ValueError("Duplicate staged entry")
            check_file(stage,e); entries[e["path"]]=e
        def register(e):
            check_file(stage,e)
            entries[e["path"]]=e
            m["files"]=sorted(entries.values(),key=lambda x:x["path"])
            atomic_json(mp,m)
        market=list(market_jobs())
        if seed:
            sm,se=verified(data_root/"raw"/seed)
            if sm.get("profile")!="market": raise ValueError("Seed must be a frozen market snapshot")
            indexed={e["path"]:e for e in sm["files"]}
            for source,url,name in market:
                e=indexed[name]
                if (e["source_id"],e["url"])!=(source,url): raise ValueError("Seed source mismatch: "+name)
                if name in entries:
                    if entries[name]["sha256"]!=e["sha256"]: raise ValueError("Seed changed: "+name)
                    continue
                target=stage/name; target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists(): raise ValueError("Unmanifested staged seed file")
                shutil.copyfile(se[name],target)
                register(dict(e,seed_snapshot=seed))
        def get(job):
            source,url,name=job
            if name in entries:
                e=entries[name]
                if (e["source_id"],e["url"])!=(source,url): raise ValueError("Source changed: "+name)
                return stage/name
            agent=sec_agent if source.startswith("sec-") else "Mozilla/5.0" if source=="yahoo-chart" else "QuantResearch/1.0"
            if source.startswith("sec-"): time.sleep(.25)
            for attempt in range(3):
                try:
                    e=fetch(stage,job,agent); register(e); print(name,e["bytes"],flush=True); break
                except urllib.error.HTTPError as ex:
                    if ex.code in (401,403) or ex.code not in (429,500,502,503,504) or attempt==2:
                        raise
                    retry=ex.headers.get("Retry-After","") if ex.headers else ""
                    # Stop rather than violate a long Retry-After or an HTTP-date instruction.
                    if retry and (not retry.isdigit() or int(retry)>120): raise
                    time.sleep(max(2**(attempt+1),int(retry) if retry else 0))
                except (urllib.error.URLError,TimeoutError) as ex:
                    if attempt==2: raise
                    time.sleep(2**(attempt+1))
            return stage/name
        for job in market: get(job)
        expected={j[2] for j in market}
        if profile=="core":
            tickerfile=get(TICKERS); expected.add(TICKERS[2])
            mapping={x["ticker"]:x["cik_str"] for x in json.loads(tickerfile.read_text()).values()}
            for job in sec_jobs(mapping): get(job); expected.add(job[2])
        if set(entries)!=expected: raise ValueError("Unexpected or missing staged files")
        actual={p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()}
        if actual!=expected|{"manifest.json"}: raise ValueError("Unmanifested files remain in staging")
        m["status"]="reconstructed"
        m["completed_at"]=utc()
        atomic_json(mp,m)
        verified(stage)
        raw.parent.mkdir(parents=True,exist_ok=True)
        stage.rename(raw)
        return m
    finally:
        lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",required=True)
    p.add_argument("--profile",choices=["core","market"],default="core")
    p.add_argument("--seed-market")
    p.add_argument("--accept-source-terms",action="store_true",required=True)
    a=p.parse_args()
    m=acquire(a.snapshot,a.profile,a.seed_market,os.environ.get("SEC_USER_AGENT"))
    print(json.dumps({"snapshot_id":m["snapshot_id"],"profile":m["profile"],"files":len(m["files"]),"bytes":sum(x["bytes"] for x in m["files"])},indent=2))
if __name__=="__main__": main()
