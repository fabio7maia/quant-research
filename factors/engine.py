"""Deterministic factor reconstruction for the v7/v8 parity experiment.

This intentionally preserves the original exploratory methodology. It is not
a corrected point-in-time security master or a validated investment model.
"""
import bisect
import collections
import datetime as dt
import json
import math
import statistics as st
from pathlib import Path
import duckdb
from ingestion.download import read_json
from ingestion.normalize import COHORT, digest, verified

TAGS = {
    "ni": ["NetIncomeLoss","ProfitLoss","NetIncomeLossAvailableToCommonStockholdersBasic"],
    "op": ["OperatingIncomeLoss"],
    "rev": ["RevenueFromContractWithCustomerExcludingAssessedTax","Revenues","SalesRevenueNet"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "asset": ["Assets"], "cl": ["LiabilitiesCurrent"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue","CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
}
# Protocol v3, corrected engine only: used for a period without a TAGS["cfo"] value. The legacy
# rule (and TAGS) is unchanged.
CFO_FALLBACK = "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"

def primary_first(records):
    """Drop fallback records (priority > 0) of the periods that also have a primary one."""
    primary = {(start, end) for _, end, start, priority, _ in records if priority == 0}
    return [r for r in records if r[3] == 0 or (r[2], r[1]) not in primary]

KEYS = ["Profitability","ROIC","CashQuality","CFOGrowth","RevenueGrowth","M12"]
# Eligibility profiles: v6 has no volatility rule (S08, protocol v2); v7 requires it.
PROFILES = {"v6": KEYS, "v7": KEYS + ["vol"]}
# Diagnostic interpretation variants applied while computing signals (never adopted).
FEATURE_VARIANTS = {"V1", "V2", "V3", "V4", "V8", "V10"}
# Frozen SIC labels from the v7/v8 research; not historical or newly inferred.
SIC = dict(zip(COHORT,[5331,7389,4700,4911,6311,5812,3842,6798,3672,6411,3826,5990,2111,4931,3678,5200,3841,3674,2090,2015,3944,7372,3841,5331,6282,1381,3550,7389,3600,7389,3674,2000,4923,2040]))

def ranks(v):
    order=sorted(v,key=lambda t:(v[t],t)); out={}; i=0
    while i<len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        for t in order[i:j]: out[t]=(i+j-1)/2/max(1,len(order)-1)
        i=j
    return out

def ordinal_ranks(v):
    order=sorted(v,key=lambda t:(v[t],t))
    return {t:i/max(1,len(order)-1) for i,t in enumerate(order)}

def asof(records, date, per_tag=False):
    out={}
    for filed,end,start,priority,value in records:
        if filed>date: break
        if end>date: continue
        key=(start,end)
        # Default: latest filing across tags. Variant V4: best tag first, then its latest filing.
        order=(-priority,filed) if per_tag else (filed,-priority)
        if key not in out or order>out[key][0]:
            out[key]=(order,value)
    return {k:x[1] for k,x in out.items()}

def annual(observations, extra_day=0):
    out={}
    for (s,e),v in observations.items():
        if s is not None and 320<=(e-s).days+extra_day<=390:
            diff=abs((e-s).days+extra_day-364)
            if e not in out or diff<out[e][0]: out[e]=(diff,v)
    return {e:v[1] for e,v in out.items()}

def quarters(observations):
    direct={}; derived={}
    for (s,e),v in observations.items():
        if s is None: continue
        dur=(e-s).days+1
        if 70<=dur<=110:
            if e not in direct or abs(dur-91)<direct[e][0]:
                direct[e]=(abs(dur-91),v)
        elif 150<=dur<=390:
            choices=[(e0,v0) for (s0,e0),v0 in observations.items() if s0==s and 70<=(e-e0).days<=110]
            if choices:
                e0,v0=min(choices,key=lambda a:abs((e-a[0]).days-91))
                if e not in derived or abs((e-e0).days-91)<derived[e][0]:
                    derived[e]=(abs((e-e0).days-91),v-v0)
    return {e:v[1] for e,v in {**derived,**direct}.items()}

def near(values,e):
    keys=[k for k in values if abs((k-e).days)<=10]
    return values[min(keys,key=lambda k:abs((k-e).days))] if keys else None

def chain(q,e,n):
    dates=[e]
    while len(dates)<n:
        p=[k for k in q if 70<=(dates[-1]-k).days<=110]
        if not p: return None
        dates.append(min(p,key=lambda x:abs((dates[-1]-x).days-91)))
    return dates

def feature(records,p,days,i,variants=frozenset()):
    d=days[i]; z={}
    a={k:asof(v,d,"V4" in variants) for k,v in records.items()}
    A={k:annual(v,int("V3" in variants)) for k,v in a.items() if k not in ("asset","cl","cash")}
    B={k:{e:v for (s,e),v in a[k].items() if s is None} for k in ("asset","cl","cash")}
    op=A["op"]
    if op:
        e=max(op); prev=[k for k in op if 320<=(e-k).days<=400]
        if prev and (d-e).days<=550:
            ep=max(prev)
            x,y=near(B["asset"],e),near(B["asset"],ep)
            cl,clp=near(B["cl"],e),near(B["cl"],ep)
            ca,cap=near(B["cash"],e),near(B["cash"],ep)
            if x and y and min(x,y)>0:
                av=(x+y)/2
                z["Profitability"]=op[e]/av
                if None not in (cl,clp,ca,cap):
                    ic=(x-cl-ca+y-clp-cap)/2
                    if ic>.05*av: z["ROIC"]=.79*op[e]/ic
                if e in A["cfo"] and e in A["ni"]:
                    z["CashQuality"]=(A["cfo"][e]-A["ni"][e])/av
            if e in A["rev"] and ep in A["rev"] and A["rev"][ep]>0:
                z["RevenueGrowth"]=A["rev"][e]/A["rev"][ep]-1
    q=quarters(a["cfo"])
    if q:
        e=max(q); dates=chain(q,e,8 if "V10" in variants else 9)
        if dates and (d-e).days<=180:
            y=near(B["asset"],dates[4])
            if y and y>0:
                z["CFOGrowth"]=(sum(q[x] for x in dates[:4])-sum(q[x] for x in dates[4:8]))/y
    if "V8" in variants:
        own=sorted(p); j=bisect.bisect_right(own,d)-1
        if j>=252: z["M12"]=p[own[j-21]]/p[own[j-252]]-1
    elif i>=252 and days[i-21] in p and days[i-252] in p:
        z["M12"]=p[days[i-21]]/p[days[i-252]]-1
    back=62 if "V2" in variants else 63
    if i>=back and all(dd in p for dd in days[i-back:i+1]):
        vv=[p[dd] for dd in days[i-back:i+1]]
        z["vol"]=max(.05,st.stdev([b/a-1 for a,b in zip(vv,vv[1:])])*math.sqrt(252))
    return {k:v for k,v in z.items() if math.isfinite(v)}

def components(rows,g5,g12,profile="v7",ranker=ranks):
    el={t:z for t,z in rows.items() if all(f in z for f in PROFILES[profile])}
    rr={k:ranker({t:z[k] for t,z in el.items()}) for k in KEYS}
    for k,gg,alpha in [("Profitability",g5,.5),("ROIC",g12,1)]:
        groups=collections.defaultdict(list)
        for t in el: groups[gg[t]].append(t)
        for ts in groups.values():
            if len(ts)>=3:
                local=ranker({t:el[t][k] for t in ts})
                for t in ts: rr[k][t]=(1-alpha)*rr[k][t]+alpha*local[t]
    blocks={t:[(rr["Profitability"][t]+rr["ROIC"][t])/2,
               (rr["CashQuality"][t]+rr["CFOGrowth"][t])/2,
               rr["RevenueGrowth"][t],rr["M12"][t]] for t in el}
    return el,rr,blocks

class Data:
    def __init__(self, raw, normalized, report):
        raw=Path(raw); normalized=Path(normalized); report=Path(report)
        rm,entries=verified(raw)
        nm=json.loads((normalized/"manifest.json").read_text())
        vr=json.loads(report.read_text())
        if nm["profile"]!="core" or vr["profile"]!="core" or vr["status"] not in ("passed","passed_with_warnings") or vr["errors"]:
            raise ValueError("A passing core validation report is required")
        if nm["snapshot_id"]!=rm["snapshot_id"] or vr["snapshot_id"]!=rm["snapshot_id"] or nm["raw_manifest_sha256"]!=digest(raw/"manifest.json") or vr["normalized_manifest_sha256"]!=digest(normalized/"manifest.json"):
            raise ValueError("Mismatched snapshot manifests/reports")
        for a in nm["artifacts"]:
            p=normalized/a["path"]
            if not p.resolve().is_relative_to(normalized.resolve()) or p.stat().st_size!=a["bytes"] or digest(p)!=a["sha256"]:
                raise ValueError("Normalized artifact integrity failure: "+a["path"])
        self.provenance={"snapshot_id":nm["snapshot_id"],"raw_manifest_sha256":nm["raw_manifest_sha256"],"normalized_manifest_sha256":vr["normalized_manifest_sha256"],"validation_sha256":digest(report),"validation_status":vr["status"]}
        tickers=entries.get("sec/tickers.json.gz") or entries["sec/tickers.json"]
        mapping={x["ticker"]:str(x["cik_str"]).zfill(10) for x in read_json(tickers).values()}
        by_cik=collections.defaultdict(list)
        for t in COHORT: by_cik[mapping[t]].append(t)
        self.P=collections.defaultdict(dict); self.M=collections.defaultdict(list)
        self.F={t:{k:[] for k in TAGS} for t in COHORT}
        self.halts=set()
        con=duckdb.connect()
        def table(n): return "read_parquet(?)",[str(normalized/(n+".parquet"))]
        def query(n,sql):
            q,args=table(n);return con.execute(sql.format(q=q),args).fetchall()
        try:
            for t,d,v in query("daily_prices_yahoo","SELECT symbol,session_date,adjusted_close FROM {q} WHERE adjusted_close>0 AND isfinite(adjusted_close)"):
                self.P[t][d]=v
            for t,s,e in query("universe_membership_sp500",'SELECT ticker,CAST(start AS DATE),CAST("end" AS DATE) FROM {q}'):
                self.M[t].append((s,e))
            self.halts=set(query("no_trade_days_sp500","SELECT ticker,CAST(date AS DATE) FROM {q}"))
            tagmap={tag:(k,i) for k,ts in TAGS.items() for i,tag in enumerate(ts)}
            names=",".join("'"+t+"'" for t in tagmap)
            for cik,tag,f,e,s,v in query("fundamental_facts_sec",f"""SELECT cik,tag,filed_date,period_end,period_start,value FROM {{q}} WHERE taxonomy='us-gaap' AND unit='USD' AND form IN ('10-K','10-Q','10-K/A','10-Q/A') AND tag IN ({names})"""):
                k,pri=tagmap[tag]
                if (k in ("asset","cl","cash")) != (s is None): continue
                if f is None or e is None or v is None or not math.isfinite(v): continue
                for t in by_cik[cik]: self.F[t][k].append((f,e,s,pri,v))
            for rr in self.F.values():
                for records in rr.values(): records.sort(key=lambda x:(x[0],x[1],x[2] or dt.date.min,x[3],x[4]))
            groups=query("sic_industry_ranges","SELECT taxonomy,group_code,sic_start,sic_end FROM {q}")
        finally: con.close()
        def group(t,tax): return next((g for ty,g,a,b in groups if ty==tax and a<=SIC[t]<=b),"Other")
        self.G5={t:group(t,"FF5") for t in COHORT}
        self.G12={t:group(t,"FF12") for t in COHORT}
        self.provenance["end_exclusive"]=rm.get("end_exclusive")
        self.days=sorted(set(self.P["SPY"])&set(self.P["QQQ"]))
        if not self.days: raise ValueError("No common benchmark sessions")

    def member(self,t,d):
        return any(s<=d and (e is None or d<e) for s,e in self.M[t])

    def features(self,start,end,variants=frozenset()):
        """Factor values per execution date, before any eligibility profile."""
        result={}
        for i,d in enumerate(self.days):
            if i==0 or d<start or d>end or self.days[i-1].month==d.month: continue
            s=self.days[i-1]
            rows={t:feature(self.F[t],self.P[t],self.days,i-1,variants) for t in COHORT
                  if self.member(t,s) and s in self.P[t] and d in self.P[t]
                  and (t,s) not in self.halts and (t,d) not in self.halts}
            result[d]=(s,rows)
        return result

    def rank(self,features,profile="v7",ranker=ranks):
        result={}
        for d,(s,rows) in features.items():
            el,rr,blocks=components(rows,self.G5,self.G12,profile,ranker)
            if not el: raise ValueError("No complete-case eligible stocks at "+str(d))
            result[d]={"signal_date":s,"features":el,"ranks":rr,"blocks":blocks}
        return result

    def signals(self,start,end,profile="v7"):
        return self.rank(self.features(start,end),profile)
