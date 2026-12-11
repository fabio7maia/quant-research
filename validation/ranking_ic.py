"""Predictive ranking tests: Spearman IC, ICIR and quintiles by signal cohort.

A cohort is the signal before the first session of a quarter. The forward return runs from that
session's close to the first session at least h months later (dossier definition), without costs.
Every scored name is counted: a settlement before the end uses the settlement value; a series
without a price at the end uses its last price after entry; a name without an entry price is
counted and left out. Annual January cohorts with a 12 month horizon do not overlap and are the
basis of inference; quarterly 3 month cohorts do not overlap either.
"""
import bisect
import calendar
import collections
import datetime as dt
import math
import statistics as st


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        for k in order[i:j]:
            out[k] = (i + j - 1) / 2
        i = j
    return out


def spearman(x, y):
    """Pearson correlation of average ranks; None when one side is constant or too short."""
    if len(x) != len(y) or len(x) < 3:
        return None
    a, b = average_ranks(x), average_ranks(y)
    if len(set(a)) < 2 or len(set(b)) < 2:
        return None
    return st.correlation(a, b)


def add_months(d, months):
    year, month = divmod(d.month - 1 + months, 12)
    year, month = d.year + year, month + 1
    return dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def forward_return(days, prices, terminal, entry, horizon):
    """(return, status) from the close of entry; status counts how the end value was found."""
    end = bisect.bisect_left(days, add_months(entry, horizon))
    if end == len(days):
        return None, "horizon_beyond_data"
    end = days[end]
    start = prices.get(entry)
    if start is None:
        return None, "no_entry_price"
    if terminal and entry < terminal[0] <= end:
        return terminal[1] / start - 1, "settlement"
    if end in prices:
        return prices[end] / start - 1, "priced"
    seen = [d for d in prices if entry <= d < end]
    return prices[max(seen)] / start - 1, "last_price"


def quintiles(scores, returns):
    """Mean return per quintile (0 = best score), ticker on ties: floor(5 * index / n)."""
    order = sorted(scores, key=lambda t: (-scores[t], t))
    buckets = collections.defaultdict(list)
    for i, t in enumerate(order):
        buckets[5 * i // len(order)].append(returns[t])
    return [st.mean(buckets[q]) if buckets[q] else None for q in range(5)], order


def cohort(scores, returns, top=5):
    """IC, quintiles and top group of one cohort; names without a return are not scored."""
    scored = {t: s for t, s in scores.items() if t in returns}
    if len(scored) < 5:
        return None
    names = sorted(scored)
    buckets, order = quintiles(scored, returns)
    universe = st.mean(returns[t] for t in names)
    return dict(names=len(names), ic=spearman([scored[t] for t in names], [returns[t] for t in names]),
                quintiles=buckets, universe=universe,
                top_quintile_minus_universe=buckets[0] - universe,
                top_minus_universe=st.mean(returns[t] for t in order[:top]) - universe)


def mean_t(values):
    """Mean, standard deviation, ratio (ICIR for an IC series) and t-statistic."""
    n = len(values)
    if n < 2:
        return dict(n=n, mean=values[0] if values else None, sd=None, ratio=None, t=None)
    mean, sd = st.mean(values), st.stdev(values)
    return dict(n=n, mean=mean, sd=sd, ratio=mean / sd if sd else None,
                t=mean / sd * math.sqrt(n) if sd else None)


def summarize(cohorts):
    """cohorts: list of cohort() results."""
    if not cohorts:
        return None
    ics = [c["ic"] for c in cohorts if c["ic"] is not None]
    return dict(
        cohorts=len(cohorts), mean_names=st.mean(c["names"] for c in cohorts), ic=mean_t(ics),
        ic_positive_share=sum(v > 0 for v in ics) / len(ics) if ics else None,
        quintile_return_pct=[100 * st.mean(c["quintiles"][q] for c in cohorts) for q in range(5)],
        universe_return_pct=100 * st.mean(c["universe"] for c in cohorts),
        top_quintile_minus_universe_pp=mean_t([100 * c["top_quintile_minus_universe"] for c in cohorts]),
        top5_minus_universe_pp=mean_t([100 * c["top_minus_universe"] for c in cohorts]))
