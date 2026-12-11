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
from factors.engine import TAGS, PROFILES, CFO_FALLBACK, feature, components, primary_first

TABLES = {
    "sessions": "session_date",
    "securities": "security_id, prior_research",
    "membership_events": "security_id, effective_date, known_date, active",
    "sector_events": "security_id, effective_date, known_date, ff5, ff12",
    "fundamental_facts": "security_id, tag, form, period_start, period_end, available_date, value",
    "prices": "security_id, session_date, total_return_close",
    "trading_events": "security_id, session_date, kind, settlement_value",
}
# Side tables of the audit universe build; used for coverage records when present.
OPTIONAL_TABLES = {
    "identity": "security_id, cik, status",
    "annual_reports": "security_id, available_date",
    "exclusions": "security_id, start_date, end_date, reason",
    # Factor discovery side tables (validation.pit_build --fd-facts and pit_build_hist); PITData ignores them.
    "fundamental_facts_fd": "security_id, taxonomy, tag, unit, form, period_start, period_end, available_date, value, filed_date",
    "price_detail": "security_id, session_date, close, volume, stock_splits, source",
    "event_evidence": "security_id, session_date, category, event_id, status, sensitivity, sensitivity_value, source_url",
    "permnos": "security_id, permno",
}
AUDITS=("identity","membership","sectors","fundamentals","prices","terminal_events","prior_exposure")
BENCHMARKS=("SPY","QQQ")
# Effective date of a sector label that is not point-in-time (current SIC used as fallback).
FALLBACK=dt.date(1900,1,1)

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
    benchmarks=m.get("benchmarks",list(BENCHMARKS))
    if "SPY" not in benchmarks or not set(benchmarks)<=set(BENCHMARKS):
        raise ValueError("Invalid benchmark declaration")
    expected={k+".parquet" for k in TABLES}
    names=[a["path"] for a in m["artifacts"]]
    optional={k+".parquet" for k in OPTIONAL_TABLES}
    if not expected<=set(names) or not set(names)<=expected|optional or len(names)!=len(set(names)):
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
    def __init__(self, root, cfo_fallback=False):
        """cfo_fallback: the protocol v3 corrected rule; without it fallback facts are ignored."""
        self.cfo_fallback=cfo_fallback
        root=Path(root)
        self.manifest,self.manifest_hash=verify_manifest(root)
        self.P=collections.defaultdict(dict)
        self.F=collections.defaultdict(lambda:{k:[] for k in TAGS})
        self.M=collections.defaultdict(list);self.S=collections.defaultdict(list)
        self.halts=set();self.terminal={};self.prior={}
        con=duckdb.connect()
        def rows(table):
            columns={**TABLES,**OPTIONAL_TABLES}[table]
            return con.execute("SELECT "+columns+" FROM read_parquet(?)",[str(root/(table+".parquet"))]).fetchall()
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
            # A dataset that starts before a benchmark exists declares the complete ones (SPY always).
            for t in self.manifest.get("benchmarks",BENCHMARKS):
                if set(self.P[t])!=sessions: raise ValueError("Incomplete benchmark sessions: "+t)
            tagmap={tag:(k,i) for k,tags in TAGS.items() for i,tag in enumerate(tags)}
            seen={}
            for t,tag,form,s,e,a,v in rows("fundamental_facts"):
                idcheck(t)
                if (tag not in tagmap and tag!=CFO_FALLBACK) or form not in ("10-K","10-Q","10-K/A","10-Q/A"):
                    raise ValueError("Unrecognized curated fact tag/form")
                e,a=date(e),date(a);s=date(s) if s is not None else None
                if a<e or (s is not None and s>e) or not isinstance(v,(int,float)) or not math.isfinite(v):
                    raise ValueError("Invalid fundamental period/availability/value")
                k,priority=tagmap.get(tag,("cfo",1))
                if (k in ("asset","cl","cash"))!=(s is None):
                    raise ValueError("Wrong instant/duration fact")
                key=(t,k,a,e,s,priority)
                if key in seen:
                    if seen[key]!=v: raise ValueError("Conflicting same-availability fact: "+t)
                    continue
                seen[key]=v
                if tag==CFO_FALLBACK and not cfo_fallback: continue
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
            declared={a["path"][:-len(".parquet")] for a in self.manifest["artifacts"]}
            self.verified_ids=None;self.annual=None;self.excluded=collections.defaultdict(list)
            if "identity" in declared:
                self.verified_ids=set()
                for t,cik,status in rows("identity"):
                    idcheck(t)
                    if cik: self.verified_ids.add(t)
            if "annual_reports" in declared:
                self.annual={}
                for t,a in rows("annual_reports"):
                    idcheck(t);a=date(a)
                    if t not in self.annual or a<self.annual[t]: self.annual[t]=a
            if "exclusions" in declared:
                for t,a,b,reason in rows("exclusions"):
                    idcheck(t)
                    self.excluded[t].append((date(a),None if b is None else date(b),reason))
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

    def exclusion(self,t,d):
        return next((r for a,b,r in self.excluded.get(t,()) if a<=d and (b is None or d<b)),None)

    def price_window(self,t,i):
        """Prices at s, s-21, s-252 and every session s-63..s (the M12 and volatility inputs)."""
        p=self.P.get(t,{})
        return i>=252 and all(self.days[j] in p for j in (i-21,i-252)) and all(d in p for d in self.days[i-63:i+1])

    def data_covered(self,t,i):
        """Protocol coverage of one member-date: verified CIK, price window and a 10-K before s."""
        if self.verified_ids is None or self.annual is None: return None
        return t in self.verified_ids and self.price_window(t,i) and t in self.annual and self.annual[t]<self.days[i]

    def features(self,t,i):
        s=self.days[i]
        rr={k:[r for r in records if r[0]<s] for k,records in self.F[t].items()}
        if self.cfo_fallback: rr["cfo"]=primary_first(rr["cfo"])
        return feature(rr,self.P[t],self.days,i)

    def signal(self,ids,i,profile="v7",min_coverage=None,min_names=5,panel=None):
        """Signal at the close of session i. Every active member gets a status; nothing is dropped.

        Only information at s is read. A date with fewer than min_names eligible is flagged,
        not rejected: the strategy keeps cash for the unfilled slots.
        """
        s=self.days[i]
        f={};g5={};g12={};status={};active=[];duplicates=[];covered=[];fallback=0
        for t in ids:
            if not self.member(t,s): continue
            if self.exclusion(t,s):
                duplicates.append(t);continue
            active.append(t)
            if self.data_covered(t,i): covered.append(t)
            if t in self.terminal and self.terminal[t][0]<=s: status[t]="terminal";continue
            if self.verified_ids is not None and t not in self.verified_ids: status[t]="unverified_identity";continue
            if s not in self.P.get(t,{}) or (t,s) in self.halts: status[t]="signal_price_or_halt";continue
            sec=self.state(self.S.get(t,[]),s)
            if sec is None: status[t]="historical_sector_missing";continue
            fallback+=sec[0]==FALLBACK
            # Preserve research factor formulas, but no filing on signal day is
            # visible. No execution-day quote or membership is read.
            f[t]=self.features(t,i) if panel is None else panel[(t,s)]
            g5[t]=sec[2];g12[t]=sec[3]
        el,ranks,blocks=components(f,g5,g12,profile)
        for t in f:
            status[t]="eligible" if t in el else "missing:"+"+".join(k for k in PROFILES[profile] if k not in f[t])
        reasons=collections.Counter("incomplete_factors" if v.startswith("missing:") else v
                                    for v in status.values() if v!="eligible")
        ratio=len(el)/len(active) if active else 0.
        coverage={"active":len(active),"eligible":len(el),"ratio":ratio,"excluded":dict(reasons),
                  "data_covered":len(covered) if self.annual is not None and self.verified_ids is not None else None,
                  "duplicate_issuer_class":len(duplicates),"sector_fallback":fallback,
                  "below_min_names":len(el)<min_names,
                  "below_min_coverage":None if min_coverage is None else ratio<min_coverage}
        return {"signal_date":s,"features":el,"ranks":ranks,"blocks":blocks,"g5":{t:g5[t] for t in el},
                "coverage":coverage,"status":status,"covered":covered,"duplicates":duplicates}

    def signals(self,ids,start,end,min_coverage=None,profile="v7",min_names=5,panel=None):
        out={}
        ids=sorted(set(ids))
        if not ids or not set(ids)<=set(self.prior): raise ValueError("Invalid cohort")
        for i,d in enumerate(self.days):
            if i==0 or d<start or d>end or self.days[i-1].month==d.month: continue
            out[d]=self.signal(ids,i-1,profile,min_coverage,min_names,panel)
        if not out: raise ValueError("No monthly signals for fold")
        return out
