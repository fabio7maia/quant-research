"""Strict local independent-validation input contract, separate from parity.

No provider is inferred to satisfy this contract. The curator must supply
auditable historical identities, availability dates, terminal outcomes and
consistent total-return units. The manifest is verified before reading data.
"""
import collections
import datetime as dt
import json
import math
from pathlib import Path
import duckdb
from ingestion.normalize import digest
from factors.engine import TAGS, feature, components

TABLES = {
    "sessions": "session_date",
    "securities": "security_id, prior_research",
    "membership_events": "security_id, effective_date, known_date, active",
    "sector_events": "security_id, effective_date, known_date, ff5, ff12",
    "fundamental_facts": "security_id, tag, form, period_start, period_end, available_date, value",
    "prices": "security_id, session_date, total_return_close",
    "trading_events": "security_id, session_date, kind, settlement_value",
}
AUDITS=("identity","membership","sectors","fundamentals","prices","terminal_events","prior_exposure")
BENCHMARKS=("SPY","QQQ")

def verify_manifest(root):
    root=Path(root).resolve()
    mp=root/"manifest.json"
    m=json.loads(mp.read_text())
    if m.get("schema_version")!="independent-v1" or m.get("price_basis")!="total_return_units_usd":
        raise ValueError("Unsupported independent input contract")
    if m.get("kind") not in ("curated_historical","synthetic") or not m.get("snapshot_id"):
        raise ValueError("Missing snapshot identity/kind")
    audit=m.get("source_audit",{})
    if not all(isinstance(audit.get(k),str) and audit[k].strip() for k in AUDITS):
        raise ValueError("Missing source or prior exposure audit")
    expected={k+".parquet" for k in TABLES}
    names=[a["path"] for a in m["artifacts"]]
    if set(names)!=expected or len(names)!=len(expected):
        raise ValueError("Incorrect independent artifact set")
    for a in m["artifacts"]:
        p=root/a["path"]
        if not p.is_file() or not p.resolve().is_relative_to(root) or p.stat().st_size!=a["bytes"] or digest(p)!=a["sha256"]:
            raise ValueError("Independent artifact integrity failure: "+a["path"])
    return m,digest(mp)

def date(x):
    if type(x) is not dt.date: raise ValueError("Expected DATE, not timestamp or string")
    return x

def number(x,allow_zero=False):
    if not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) or x<0 or (not allow_zero and x==0):
        raise ValueError("Invalid price or settlement")
    return float(x)

class PITData:
    def __init__(self, root):
        root=Path(root)
        self.manifest,self.manifest_hash=verify_manifest(root)
        self.P=collections.defaultdict(dict)
        self.F=collections.defaultdict(lambda:{k:[] for k in TAGS})
        self.M=collections.defaultdict(list);self.S=collections.defaultdict(list)
        self.halts=set();self.terminal={};self.prior={}
        con=duckdb.connect()
        def rows(table):
            return con.execute("SELECT "+TABLES[table]+" FROM read_parquet(?)",[str(root/(table+".parquet"))]).fetchall()
        def idcheck(t):
            if t not in self.prior: raise ValueError("Unknown historical security ID: "+str(t))
        try:
            self.days=sorted(date(d) for (d,) in rows("sessions"))
            if not self.days or len(self.days)!=len(set(self.days)):
                raise ValueError("Empty or duplicate trading sessions")
            sessions=set(self.days)
            for t,prior in rows("securities"):
                if not isinstance(t,str) or not t or t in BENCHMARKS or t in self.prior or type(prior) is not bool:
                    raise ValueError("Invalid/duplicate security ID or unresolved prior exposure")
                self.prior[t]=prior
            if not self.prior: raise ValueError("Empty historical ledger")
            for t,e,k,active in rows("membership_events"):
                idcheck(t);e,k=date(e),date(k)
                if type(active) is not bool: raise ValueError("Missing membership state")
                self.M[t].append((e,k,active))
            for t,e,k,g5,g12 in rows("sector_events"):
                idcheck(t);e,k=date(e),date(k)
                if not isinstance(g5,str) or not g5 or not isinstance(g12,str) or not g12:
                    raise ValueError("Missing historical sector labels")
                self.S[t].append((e,k,g5,g12))
            for mapping in (self.M,self.S):
                for t,r in mapping.items():
                    r.sort()
                    if len({x[0] for x in r})!=len(r):
                        raise ValueError("Ambiguous same-effective-date historical events: "+t)
            if set(self.M)!=set(self.prior):
                raise ValueError("Membership ledger does not cover every security")
            for t,d,v in rows("prices"):
                if t not in BENCHMARKS: idcheck(t)
                d=date(d)
                if d not in sessions or d in self.P[t]:
                    raise ValueError("Duplicate or off-calendar quote")
                self.P[t][d]=number(v)
            for t in BENCHMARKS:
                if set(self.P[t])!=sessions: raise ValueError("Incomplete benchmark sessions: "+t)
            tagmap={tag:(k,i) for k,tags in TAGS.items() for i,tag in enumerate(tags)}
            seen={}
            for t,tag,form,s,e,a,v in rows("fundamental_facts"):
                idcheck(t)
                if tag not in tagmap or form not in ("10-K","10-Q","10-K/A","10-Q/A"):
                    raise ValueError("Unrecognized curated fact tag/form")
                e,a=date(e),date(a);s=date(s) if s is not None else None
                if a<e or (s is not None and s>e) or not isinstance(v,(int,float)) or not math.isfinite(v):
                    raise ValueError("Invalid fundamental period/availability/value")
                k,priority=tagmap[tag]
                if (k in ("asset","cl","cash"))!=(s is None):
                    raise ValueError("Wrong instant/duration fact")
                key=(t,k,a,e,s,priority)
                if key in seen:
                    if seen[key]!=v: raise ValueError("Conflicting same-availability fact: "+t)
                    continue
                seen[key]=v
                self.F[t][k].append((a,e,s,priority,float(v)))
            for r in self.F.values():
                for records in r.values():
                    records.sort(key=lambda x:(x[0],x[1],x[2] or dt.date.min,x[3],x[4]))
            events=set()
            for t,d,kind,v in rows("trading_events"):
                idcheck(t);d=date(d)
                if d not in sessions or (t,d) in events:
                    raise ValueError("Duplicate or off-calendar trading event")
                events.add((t,d))
                if kind=="HALT" and v is None: self.halts.add((t,d))
                elif kind=="SETTLEMENT" and t not in self.terminal:
                    self.terminal[t]=(d,number(v,allow_zero=True))
                else: raise ValueError("Invalid terminal/halt event")
            for t,(d,_) in self.terminal.items():
                if any(x>d for x in self.P[t]) or any(x[0]>d for x in self.M[t] if x[2]):
                    raise ValueError("Price or new membership after terminal event: "+t)
        finally: con.close()

    @staticmethod
    def state(records,d):
        # Both event effectiveness and disclosure must have occurred. Date-only
        # records use a strict cutoff to avoid same-day after-close disclosure.
        known=[r for r in records if r[0]<=d and r[1]<d]
        return known[-1] if known else None

    def member(self,t,d):
        r=self.state(self.M[t],d)
        return bool(r and r[2])

    def signals(self,ids,start,end,min_coverage=.8):
        out={}
        ids=sorted(set(ids))
        if not ids or not set(ids)<=set(self.prior): raise ValueError("Invalid cohort")
        for i,d in enumerate(self.days):
            if i==0 or d<start or d>end or self.days[i-1].month==d.month: continue
            s=self.days[i-1]
            active=[t for t in ids if self.member(t,s)]
            f={};g5={};g12={};reasons=collections.Counter()
            for t in active:
                if t in self.terminal and self.terminal[t][0]<=s:
                    reasons["terminal"]=reasons["terminal"]+1;continue
                if s not in self.P[t] or (t,s) in self.halts:
                    reasons["signal_price_or_halt"]+=1;continue
                sec=self.state(self.S[t],s)
                if sec is None: reasons["historical_sector_missing"]+=1;continue
                # Preserve research factor formulas, but no filing on signal
                # day is visible. No execution-day quote/membership is read.
                rr={k:[r for r in records if r[0]<s] for k,records in self.F[t].items()}
                f[t]=feature(rr,self.P[t],self.days,i-1);g5[t]=sec[2];g12[t]=sec[3]
            el,ranks,blocks=components(f,g5,g12)
            reasons["incomplete_factors"]+=len(f)-len(el)
            coverage=len(el)/len(active) if active else 0.
            if coverage<min_coverage or len(el)<5:
                raise ValueError(f"Insufficient eligible coverage on {d}: {len(el)}/{len(active)}; {dict(reasons)}")
            out[d]={"signal_date":s,"features":el,"ranks":ranks,"blocks":blocks,
                    "g5":{t:g5[t] for t in el},"coverage":{"active":len(active),"eligible":len(el),"ratio":coverage,"excluded":dict(reasons)}}
        if not out: raise ValueError("No monthly signals for fold")
        return out
