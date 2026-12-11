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
# Editorial description of the frozen definitions, not an investment ranking.
DESCRIPTIONS={
    "S01": {
        "objective": "Identify companies with improving operating cash generation.",
        "calculation": "Change in trailing four-quarter operating cash flow versus the previous four quarters, divided by prior assets; global rank. Historical portfolio: five names, FF5 sector cap, semiannual.",
        "limitation": "A cyclical recovery or working-capital release can inflate growth. Identical company signal to S03 and S11.",
        "role": "Complementary growth signal",
        "priority": 5
    },
    "S02": {
        "objective": "Find improving cash generation accompanied by positive price momentum.",
        "calculation": "70% CFO Growth percentile + 30% 12–1-month momentum percentile. Historical portfolio: five names, FF5 sector cap, semiannual.",
        "limitation": "Momentum may reflect expectations already priced in; not a valuation measure. Same company signal as S06.",
        "role": "Core growth and momentum signal",
        "priority": 4
    },
    "S03": {
        "objective": "Use the CFO Growth signal with more frequent historical portfolio reviews.",
        "calculation": "Same company signal as S01; five names, FF5 sector cap, quarterly historical rebalancing.",
        "limitation": "No distinct company-level information beyond S01; higher frequency did not validate the signal.",
        "role": "Duplicate signal; reference only",
        "priority": 8
    },
    "S04": {
        "objective": "Combine growth, momentum, profitability and equal-factor perspectives through four independent sleeves.",
        "calculation": "Historical portfolio uses S01, S06, S07 and S10 sleeves. Company comparison uses their four rank percentiles' equal mean, not a portfolio score.",
        "limitation": "Overlaps its constituent strategies; averaging signals cannot reproduce sleeve performance.",
        "role": "Composite cross-check",
        "priority": 7
    },
    "S05": {
        "objective": "Identify companies that rank highly across several signal families.",
        "calculation": "Top-five votes across CFO Growth, CFO Blend, Profitability and Equal Factors, plus half their mean percentile. Comparable value is the global rank of this native score.",
        "limitation": "Correlated rankings can amplify the same information. Historical consensus did not validate a predictive advantage.",
        "role": "Consensus cross-check",
        "priority": 9
    },
    "S06": {
        "objective": "Use cash-flow growth and momentum in a more frequently reviewed historical portfolio.",
        "calculation": "Same 70/30 company signal as S02; five names, quarterly, without its sector cap.",
        "limitation": "Same company signal as S02; different historical allocation and calendar are not independent evidence about a company.",
        "role": "Duplicate of S02; reference only",
        "priority": 6
    },
    "S07": {
        "objective": "Assess operating profitability relative to the assets employed by the business.",
        "calculation": "Operating income divided by average assets; percentile blended 50/50 between the global and FF5 sector ranks when the sector has at least three eligible companies.",
        "limitation": "Asset intensity and accounting differences affect comparability. Profitability does not establish a fair purchase price.",
        "role": "Core business profitability",
        "priority": 1
    },
    "S08": {
        "objective": "Inspect the relationship between operating cash flow and reported net income.",
        "calculation": "(Operating cash flow minus net income) / average assets, ranked in the v6 eligible universe without the volatility requirement.",
        "limitation": "A high value may reflect working capital, noncash charges or negative earnings; not a guarantee of sustainable free cash flow.",
        "role": "Core earnings/cash quality proxy",
        "priority": 2
    },
    "S09": {
        "objective": "Balance business quality, earnings yield and profit growth to assess quality relative to price.",
        "calculation": "QARP4: 40% ROIC proxy rank + 30% earnings yield rank + 30% net income change / prior assets rank, on the QARP eligible universe.",
        "limitation": "Market-cap and invested-capital estimates can be incomplete. No forward fair value or margin-of-safety estimate; historical portfolio was refuted.",
        "role": "Core valuation context",
        "priority": 3
    },
    "S10": {
        "objective": "Combine multiple fundamental and momentum dimensions in one broad reference.",
        "calculation": "Equal mean of four blocks: profitability/ROIC; cash quality/CFO growth; revenue growth; 12–1-month momentum. Historical portfolio used a retention rule.",
        "limitation": "Equal weights are not empirically justified; overlaps most other signals. Company score does not capture holdings retention.",
        "role": "Broad composite cross-check",
        "priority": 10
    },
    "S11": {
        "objective": "Reduce dependence on a single historical entry calendar for the CFO Growth portfolio.",
        "calculation": "Six initially equal staggered S01 sleeves. Company comparison uses only the underlying CFO Growth rank.",
        "limitation": "Calendar diversification is a portfolio feature, not a new company signal; no additional fundamental information.",
        "role": "Duplicate signal; calendar reference",
        "priority": 11
    }
}
# Optional, deliberately not the default: prioritize distinct business
# characteristics rather than duplicate historical portfolio variants.
PRESETS["fundamental_review"]={
    "S01":.10,"S02":.20,"S03":0,"S04":0,"S05":0,"S06":0,
    "S07":.25,"S08":.25,"S09":.20,"S10":0,"S11":0,
}
PRESET_NOTES={
    "family_balanced":"Equal weight per seven native families; split duplicate signals.",
    "equal_strategies":"Equal weight across eleven strategies; duplicates receive extra combined weight.",
    "fundamental_review":"Subjective decision-support profile: profitability 25%, cash quality 25%, QARP4 20%, CFO blend 20%, CFO growth 10%. Not fitted to returns.",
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
