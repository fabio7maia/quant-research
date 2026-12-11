"""Descriptive aggregation of existing company signal ranks, not portfolio returns."""
import math

IDS=tuple(f"S{i:02d}" for i in range(1,12))
LABELS={
    "S01":"CFO growth · sector cap · semiannual",
    "S02":"CFO blend · sector cap · semiannual",
    "S03":"CFO growth · sector cap · quarterly",
    "S04":"Four independent sleeves · descriptive component mean",
    "S05":"Consensus · vote and rank",
    "S06":"CFO blend · quarterly",
    "S07":"Profitability · sector adjusted",
    "S08":"Cash quality · v6",
    "S09":"QARP4 · quality, earnings yield, growth",
    "S10":"Equal factors · retention rule",
    "S11":"Staggered CFO growth · descriptive underlying signal",
}
# Seven distinct native signal families, each given equal initial importance.
# S04 overlaps four others; default zero avoids counting them again.
# S11 is the same CFO signal as S01/S03, not independent evidence.
PRESETS={
    "family_balanced":{"S01":1/21,"S02":1/14,"S03":1/21,"S04":0,
                       "S05":1/7,"S06":1/14,"S07":1/7,"S08":1/7,
                       "S09":1/7,"S10":1/7,"S11":1/21},
    "equal_strategies":dict.fromkeys(IDS,1/11),
}
NOTICE=("Relative rank comparison only. S04 is an equal mean of four component "
        "rank percentiles; S11 is the underlying CFO growth percentile. "
        "Neither represents portfolio performance. S05 is re-expressed as its "
        "rank percentile, not rescaled vote count. Signals overlap, especially "
        "S01/S03/S11 and S02/S06. No weights are fitted to returns.")


def normalize_weights(weights=None):
    if weights is None:
        weights=PRESETS["family_balanced"]
    if not isinstance(weights,dict) or set(weights)!=set(IDS):
        raise ValueError("Provide all eleven strategy weights")
    if any(type(w) not in (int,float) or not math.isfinite(w) or w<0 or w>1e6
           for w in weights.values()):
        raise ValueError("Weights must be finite nonnegative numbers <= 1000000")
    total=sum(weights.values())
    if total<=0:
        raise ValueError("At least one positive strategy weight required")
    return {k:weights[k]/total for k in IDS}


def rank_percentile(component):
    """Tie-aware rank percentile if available; legacy cache lacks tie rank."""
    if not component:
        return None
    n,r=component.get("universe_size"),component.get("rank")
    if type(n) is not int or n<2 or type(r) is not int or not 1<=r<=n:
        return None
    p=component.get("rank_percentile")
    if p is not None:
        return p if type(p) in (float,int) and math.isfinite(p) and 0<=p<=1 else None
    # Original v1 stored native score and unique ordinal rank. No peer ties
    # can be reconstructed from a single selected row. Use ordinal as labeled.
    return (n-r)/(n-1)


def strategy_scores(methods):
    out={}
    for k in IDS:
        method=methods.get(k,{})
        components=method.get("components",{})
        expected=4 if k=="S04" else 1
        values=[rank_percentile(c) for c in components.values()]
        out[k]=sum(values)/expected if len(values)==expected and all(v is not None for v in values) else None
    return out


def summarize(methods,weights=None):
    w=normalize_weights(weights)
    scores=strategy_scores(methods)
    contributions={k:0. if w[k]==0 else None if scores[k] is None else w[k]*scores[k] for k in IDS}
    missing=[k for k in IDS if w[k]>0 and scores[k] is None]
    return dict(scores=scores,contributions=contributions,
                coverage=sum(w[k] for k in IDS if scores[k] is not None),
                missing_weighted_strategies=missing,
                score=None if missing else sum(contributions.values()))
