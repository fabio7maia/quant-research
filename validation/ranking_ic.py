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
import functools
import math
import statistics as st

from validation.inference import newey_west, stationary_blocks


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


# ---------------------------------------------------------------- factor evaluation (plan fd-09)

def buckets(scores, returns, k):
    """Mean return of k score buckets (0 = best), ticker on ties: floor(k * index / n)."""
    if k < 2 or not scores:
        raise ValueError("Invalid buckets")
    order = sorted(scores, key=lambda t: (-scores[t], t))
    groups = [[] for _ in range(k)]
    for i, t in enumerate(order):
        groups[k * i // len(order)].append(returns[t])
    return [st.mean(g) if g else None for g in groups]


def monotonicity(means):
    """Spearman between bucket position and mean return; +1 when every better bucket earns more."""
    present = [(-i, v) for i, v in enumerate(means) if v is not None]
    return spearman([a for a, _ in present], [v for _, v in present])


@functools.lru_cache(maxsize=64)
def _blocks(n, trials, mean_block, seed):
    return stationary_blocks(n, trials, mean_block, seed)


def bootstrap_means(series, trials, mean_block, seed):
    """Stationary bootstrap replications of the mean (circular blocks, geometric length)."""
    n = len(series)
    prefix = [0.0]
    for v in list(series) * 2:
        prefix.append(prefix[-1] + v)
    return [(sum(ends(prefix)) - sum(starts(prefix))) / n for starts, ends in _blocks(n, trials, mean_block, seed)]


def percentile_interval(values, level=0.95):
    x = sorted(values)

    def at(p):
        position = p * (len(x) - 1)
        low = math.floor(position)
        high = min(low + 1, len(x) - 1)
        return x[low] + (position - low) * (x[high] - x[low])

    return [at((1 - level) / 2), at((1 + level) / 2)]


def _beta_fraction(a, b, x):
    """Continued fraction of the incomplete beta function (modified Lentz)."""
    tiny = 1e-300

    def bounded(v):
        return v if abs(v) > tiny else tiny

    c, d = 1.0, 1 / bounded(1 - (a + b) * x / (a + 1))
    out = d
    for m in range(1, 500):
        for term in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                     -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 / bounded(1 + term * d)
            c = bounded(1 + term / c)
            out *= d * c
        if abs(d * c - 1) < 1e-15:
            return out
    raise ArithmeticError("Incomplete beta did not converge")


def incomplete_beta(a, b, x):
    """Regularized incomplete beta function I_x(a, b)."""
    if not 0 <= x <= 1 or a <= 0 or b <= 0:
        raise ValueError("Invalid incomplete beta arguments")
    if x in (0, 1):
        return float(x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return front * _beta_fraction(a, b, x) / a
    return 1 - front * _beta_fraction(b, a, 1 - x) / b


def student_t_sf(t, df):
    """P(T > t) for a Student t variable with df degrees of freedom."""
    if df <= 0:
        raise ValueError("Degrees of freedom must be positive")
    tail = 0.5 * incomplete_beta(df / 2, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1 - tail


def hac_df(cohorts, horizon):
    """Pre-registered degrees of freedom: independent horizons in the monthly cohorts, less one."""
    return max(1, cohorts // horizon - 1)


def hansen_hodrick_variance(series, lags):
    """Variance of the mean with a uniform kernel; may be zero or negative."""
    n = len(series)
    mean = math.fsum(series) / n
    e = [v - mean for v in series]
    total = math.fsum(v * v for v in e)
    for lag in range(1, lags + 1):
        total += 2 * math.fsum(a * b for a, b in zip(e[lag:], e))
    return total / n ** 2


def hac_mean(series, horizon):
    """HAC t of the mean of monthly cohorts with overlapping horizon-month returns.

    Hansen-Hodrick (uniform kernel, horizon - 1 lags). When that variance is not positive,
    Newey-West (Bartlett) with 2 * horizon lags; "estimator" and "lags" say which was used.
    The p-values refer to a Student t with hac_df(len(series), horizon) degrees of freedom and
    are None when the series is too short or without variance. p_one_sided tests mean > 0, so
    the series must already carry the pre-registered sign.
    """
    n = len(series)
    df = hac_df(n, horizon)
    out = dict(estimator="hansen_hodrick", lags=horizon - 1, df=df, t=None, se=None, p_one_sided=None,
               p_two_sided=None)
    if n <= horizon or max(series) - min(series) < 1e-12:
        return out
    mean = math.fsum(series) / n
    variance = hansen_hodrick_variance(series, horizon - 1)
    # Rounding must not turn a variance that cancels exactly into a tiny positive one.
    if variance > 1e-12 * math.fsum((v - mean) ** 2 for v in series) / n ** 2:
        se = math.sqrt(variance)
    else:
        out.update(estimator="newey_west", lags=2 * horizon)
        if n <= 1 + 2 * horizon:
            return out
        se = newey_west(list(series), [], lags=2 * horizon)["coefficients"]["alpha"]["se"]
        if not se:
            return out
    t = mean / se
    out.update(t=t, se=se, p_two_sided=2 * student_t_sf(abs(t), df), p_one_sided=student_t_sf(t, df))
    return out


def ic_inference(ics, horizon, mean_block=12, trials=10000, seed=0):
    """Mean, ICIR, share positive, HAC t (hac_mean) and bootstrap interval of cohort ICs."""
    n = len(ics)
    base = mean_t(ics)
    return dict(n=n, mean=base["mean"], sd=base["sd"], icir=base["ratio"],
                positive_share=sum(v > 0 for v in ics) / n if n else None,
                hac=hac_mean(ics, horizon),
                ci95=percentile_interval(bootstrap_means(ics, trials, mean_block, seed)) if trials and n >= 2 else None)
