"""Resumable, local-only acquisition of the frozen research inputs.

Profiles: market (common34 prices and index history), core (market plus SEC), sp500
(survivorship-free price panel, memberships, repository files and French data), sp500-names
(issuer names from the sp500-data release). The SEC universe downloads are in ingestion.sec_run.
Market-only snapshots can be collected separately and used as a seed for core.
No access-control workarounds: HTTP 401/403 stops acquisition immediately.
--end-exclusive is the day after the last session wanted (END).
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
from ingestion import sec
from ingestion.disk import ensure_disk
from ingestion.download import COHORT, BASE, FRENCH, epoch, read_json, utc
from ingestion.normalize import digest, verified

REPO="Johnbrick123/sp500-data"
RELEASE_FILES=("prices.parquet","membership_intervals.parquet","members.parquet","no_trade_days.csv",
               "exit_gaps.csv","renames.csv","recycled_tickers.csv","no_data_tickers.txt",
               "delisted_suffix_tickers.txt","dropped_placeholders.csv","verification_report.txt","nightly_guard.txt")
REPO_FILES=("spinoffs.csv","corporate_action_overrides.csv","crsp_permnos.csv","perma_ids.csv",
            "tiingo_aliases.csv","series_end.csv")
FACTOR_FILES=("Siccodes5.zip","Siccodes12.zip","F-F_Research_Data_5_Factors_2x3_CSV.zip","F-F_Momentum_Factor_CSV.zip")
# Issuer names published by sp500-data, used only to verify label-to-CIK mappings (Phase 4).
NAME_FILES=("wiki_changes.csv","perma_names_report.txt")
PROFILES=("core","market","sp500","sp500-names")

def safe_id(s):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*",s):
        raise ValueError("Invalid snapshot ID")
    return s

def market_jobs(end_exclusive):
    for t in COHORT+["SPY","QQQ"]:
        url=f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(t,safe='')}?period1={epoch('2009-01-01')}&period2={epoch(end_exclusive)}&interval=1d&events=split"
        yield ("yahoo-chart",url,f"yahoo/{t}.json")
    for name in ("membership_intervals.parquet","no_trade_days.csv","exit_gaps.csv"):
        yield ("sp500-history",BASE+name,"sp500/"+name)
    for name in ("Siccodes5.zip","Siccodes12.zip"):
        yield ("french-library",FRENCH+name,"french/"+name)

def sp500_meta_jobs():
    yield ("sp500-meta",f"https://api.github.com/repos/{REPO}/releases/tags/data","sp500-meta/release.json")
    yield ("sp500-meta",f"https://api.github.com/repos/{REPO}/commits/HEAD","sp500-meta/head.json")

def sp500_jobs(sha):
    if not re.fullmatch(r"[0-9a-f]{40}",sha): raise ValueError("Invalid repository SHA")
    for name in RELEASE_FILES:
        yield ("sp500-history",BASE+name,"sp500/"+name)
    for name in REPO_FILES:
        yield ("sp500-repo",f"https://raw.githubusercontent.com/{REPO}/{sha}/{name}","sp500-repo/"+name)
    for name in FACTOR_FILES:
        yield ("french-library",FRENCH+name,"french/"+name)

def names_jobs():
    for name in NAME_FILES:
        yield ("sp500-names",BASE+name,"sp500-names/"+name)

def sec_jobs(mapping):
    seen=set()
    for t in COHORT:
        cik=str(mapping[t]).zfill(10)
        if not re.fullmatch(r"\d{10}",cik): raise ValueError("Invalid CIK")
        if cik in seen: continue
        seen.add(cik)
        yield ("sec-facts",f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",f"sec/{cik}-facts.json.gz")
        yield ("sec-submissions",f"https://data.sec.gov/submissions/CIK{cik}.json",f"sec/{cik}-submissions.json.gz")

TICKERS=("sec-tickers","https://www.sec.gov/files/company_tickers.json","sec/tickers.json.gz")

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
    if source.startswith("sec-"): return sec.fetch(root,job,agent)
    p=root/name; p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".partial")
    # Staged partial bytes are not eligible data; restart the individual file.
    if tmp.exists(): tmp.unlink()
    if p.exists(): raise ValueError("Unmanifested staged file: "+name)
    h=hashlib.sha256(); size=0
    ensure_disk(p)
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":agent}),timeout=120) as r,tmp.open("xb") as f:
            while True:
                b=r.read(1024*1024)
                if not b: break
                ensure_disk(tmp,len(b))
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

class Staging:
    """Single-writer, resumable staging of one immutable snapshot.

    Files are manifested one by one as they arrive; the snapshot moves to data/raw only
    when complete, and a frozen snapshot is never written again.
    """
    def __init__(self,snapshot,identity,data_root=Path("data")):
        safe_id(snapshot)
        data_root=Path(data_root)
        self.snapshot=snapshot
        self.identity=dict(snapshot_id=snapshot,**identity)
        self.raw=data_root/"raw"/snapshot
        self.root=data_root/"staging"/snapshot
        self.lock=self.root.with_name(snapshot+".lock")
        self.entries={}

    def __enter__(self):
        self.root.parent.mkdir(parents=True,exist_ok=True)
        self.lock.mkdir()  # single writer; remove stale lock only after confirming process stopped
        try:
            if self.raw.exists(): raise FileExistsError("Frozen snapshot already exists: "+self.snapshot)
            self.root.mkdir(exist_ok=True)
            self.path=self.root/"manifest.json"
            if self.path.exists():
                m=json.loads(self.path.read_text())
                if any(m.get(k)!=v for k,v in self.identity.items()):
                    raise ValueError("Resume requires identical snapshot/profile/seed/end")
            else:
                m=dict(self.identity,created_at=utc(),status="acquiring",files=[])
                atomic_json(self.path,m)
            self.manifest=m
            for e in m["files"]:
                if e["path"] in self.entries: raise ValueError("Duplicate staged entry")
                check_file(self.root,e); self.entries[e["path"]]=e
        except BaseException:
            self.lock.rmdir()
            raise
        return self

    def __exit__(self,*exc):
        self.lock.rmdir()
        return False

    def note(self,**values):
        self.manifest.update(values); atomic_json(self.path,self.manifest)

    def register(self,e):
        check_file(self.root,e)
        self.entries[e["path"]]=e
        self.manifest["files"]=sorted(self.entries.values(),key=lambda x:x["path"])
        atomic_json(self.path,self.manifest)

    def freeze(self,expected):
        if set(self.entries)!=set(expected): raise ValueError("Unexpected or missing staged files")
        actual={p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()}
        if actual!=set(expected)|{"manifest.json"}: raise ValueError("Unmanifested files remain in staging")
        self.note(status="reconstructed",completed_at=utc())
        verified(self.root)
        self.raw.parent.mkdir(parents=True,exist_ok=True)
        self.root.rename(self.raw)
        return self.manifest

def acquire(snapshot,profile="core",seed=None,sec_agent=None,data_root=Path("data"),fetch=download,*,end_exclusive):
    safe_id(snapshot)
    if profile not in PROFILES: raise ValueError("Invalid profile")
    end_exclusive=dt.date.fromisoformat(end_exclusive).isoformat()
    if profile=="core" and not sec_agent: raise ValueError("Set SEC_USER_AGENT to actual organization and contact")
    if seed and profile!="core": raise ValueError("Seed is only for core acquisition")
    if seed: safe_id(seed)
    data_root=Path(data_root)
    with Staging(snapshot,dict(profile=profile,seed_market=seed,end_exclusive=end_exclusive),data_root) as s:
        stage,entries,register=s.root,s.entries,s.register
        market=list(market_jobs(end_exclusive)) if profile in ("core","market") else []
        if seed:
            sm,se=verified(data_root/"raw"/seed)
            if sm.get("profile")!="market": raise ValueError("Seed must be a frozen market snapshot")
            if sm.get("end_exclusive")!=end_exclusive: raise ValueError("Seed END differs")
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
            if source.startswith("sec-"):
                # The SEC client rate-limits and retries; a refusal is recorded and stops the run.
                try: e=fetch(stage,job,sec_agent)
                except sec.SecBlocked as ex:
                    s.note(blocked=dict(status=ex.status,at=ex.at,url=ex.url)); raise
                register(e); print(name,e["bytes"],flush=True)
                return stage/name
            agent="Mozilla/5.0" if source=="yahoo-chart" else "QuantResearch/1.0"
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
        if profile=="sp500":
            for job in sp500_meta_jobs(): get(job); expected.add(job[2])
            release=read_json(stage/"sp500-meta/release.json")
            sizes={a["name"]:a["size"] for a in release["assets"]}
            sha=read_json(stage/"sp500-meta/head.json")["sha"]
            for job in sp500_jobs(sha):
                get(job); expected.add(job[2])
                name=job[2].split("/",1)[1]
                if job[0]=="sp500-history" and entries[job[2]]["bytes"]!=sizes.get(name):
                    raise ValueError("Release asset changed during acquisition: "+name)
        if profile=="sp500-names":
            for job in names_jobs(): get(job); expected.add(job[2])
        if profile=="core":
            tickerfile=get(TICKERS); expected.add(TICKERS[2])
            mapping={x["ticker"]:x["cik_str"] for x in read_json(tickerfile).values()}
            for job in sec_jobs(mapping): get(job); expected.add(job[2])
        return s.freeze(expected)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",required=True)
    p.add_argument("--profile",choices=list(PROFILES),default="core")
    p.add_argument("--seed-market")
    p.add_argument("--end-exclusive",required=True,help="day after the last session wanted (YYYY-MM-DD)")
    p.add_argument("--accept-source-terms",action="store_true",required=True)
    a=p.parse_args()
    agent=sec.user_agent() if a.profile=="core" else None
    m=acquire(a.snapshot,a.profile,a.seed_market,agent,end_exclusive=a.end_exclusive)
    print(json.dumps({"snapshot_id":m["snapshot_id"],"profile":m["profile"],"files":len(m["files"]),"bytes":sum(x["bytes"] for x in m["files"])},indent=2))
if __name__=="__main__": main()
