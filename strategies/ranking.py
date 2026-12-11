"""Frozen candidate ranking, allocation and ensemble definitions."""
import collections
import statistics as st
from factors.engine import ranks

SPECS={
    "S01":("CFOGrowth","PO5",5,6),
    "S02":("CFOBlend","PO5",5,6),
    "S03":("CFOGrowth","PO5",5,3),
    "S05":("Consensus","PO1",5,3),
    "S06":("CFOBlend","PO1",5,3),
    "S07":("Profitability","PO1",5,3),
    "S08":("CashQuality","PO1",5,3),
    "S10":("EqualFactors","PO6",5,3),
    "SPY":("SPY","PO1",1,3),
    "QQQ":("QQQ","PO1",1,3),
    "EqualWeight":("Universe","PO1",0,3),
}
SUPPORTED=list(SPECS)+["S04","S11"]
# Eligibility profile per strategy; everything else uses v7 (protocol v2).
ELIGIBILITY={"S08":"v6"}

def score(signal,mode,n=5,ranker=ranks):
    raw=signal["ranks"]; blocks=signal["blocks"]
    if mode=="CFOBlend":
        return {t:.7*raw["CFOGrowth"][t]+.3*raw["M12"][t] for t in blocks}
    if mode=="EqualFactors":
        return {t:st.mean(v) for t,v in blocks.items()}
    if mode=="Consensus":
        rr=[ranker(score(signal,k,n)) for k in ("CFOGrowth","CFOBlend","Profitability","EqualFactors")]
        avg={t:st.mean(r[t] for r in rr) for t in blocks}
        votes=collections.Counter(t for r in rr for t in sorted(r,key=lambda t:(-r[t],t))[:n])
        return {t:votes[t]+avg[t]/2 for t in avg}
    return raw[mode]

def plan(signal,mode,allocation,n,held,g5,ranker=ranks):
    if mode in ("SPY","QQQ"): return {mode:1.}
    if mode=="Universe":
        return {t:1/len(signal["blocks"]) for t in signal["blocks"]}
    s=score(signal,mode,n,ranker)
    order=sorted(s,key=lambda t:(-s[t],t))
    if allocation=="PO6":
        keep=[t for t in order[:n+5] if t in held]
        selected=(keep+[t for t in order if t not in keep])[:n]
    elif allocation=="PO5":
        selected=[]; count=collections.Counter(); cap=max(1,int(.4*n))
        for t in order:
            if count[g5[t]]<cap:
                selected.append(t); count[g5[t]]+=1
            if len(selected)==n: break
    elif allocation in ("PO1","PO2","PO3","PO4"): selected=order[:n]
    else: raise ValueError("Unsupported allocation")
    if allocation in ("PO2","PO3","PO4"):
        # Dossier v7: raw weight max(0.01, score), 1/vol63 or their product, normalised over the
        # selected names.
        raw={t:(max(.01,s[t]) if allocation!="PO3" else 1.)/(signal["features"][t]["vol"] if allocation!="PO2" else 1.)
             for t in selected}
        total=sum(raw.values())
        return {t:v/total for t,v in raw.items()}
    return {t:1/n for t in selected}
