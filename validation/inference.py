"""Statistics of the audit's inference phase (protocol section 9), stdlib only.

Pure functions: no data access. Holm and the centred circular block bootstrap are those already
used by validation.independent.
"""
import math
from operator import itemgetter
import random
import statistics as st

from validation.independent import centered_test, holm  # noqa: F401  (part of this module's interface)

NORMAL = st.NormalDist()
EULER = 0.5772156649015329


def benjamini_hochberg(pvalues):
    """Step-up adjusted p-values (false discovery rate) for a declared family {name: p}."""
    n = len(pvalues)
    out, running = {}, 1.0
    for rank, (k, p) in reversed(list(enumerate(sorted(pvalues.items(), key=lambda x: (x[1], x[0])), 1))):
        if not 0 <= p <= 1:
            raise ValueError("Invalid p-value")
        running = min(running, p * n / rank)
        out[k] = running
    return out


# ---------------------------------------------------------------- search-space tests

def stationary_blocks(n, trials, mean_block, seed):
    """Per replication the (starts, ends) of circular blocks of geometric length summing to n."""
    if n < 2 or trials < 1 or mean_block < 1:
        raise ValueError("Invalid bootstrap parameters")
    rng = random.Random(seed)
    keep = math.log(1 - 1 / mean_block) if mean_block > 1 else None
    out = []
    for _ in range(trials):
        # A leading empty block keeps itemgetter returning tuples.
        starts, ends, total = [0], [0], 0
        while total < n:
            start = rng.randrange(n)
            length = 1 if keep is None else 1 + int(math.log(1 - rng.random()) / keep)
            length = min(length, n - total)
            starts.append(start)
            ends.append(start + length)
            total += length
        out.append((itemgetter(*starts), itemgetter(*ends)))
    return out


def superior_ability(differences, trials=5000, mean_block=21, seed=0):
    """White's Reality Check and Hansen's SPA test that no model beats the benchmark.

    differences {model: [performance minus benchmark per period]}, all aligned. Statistic: mean
    difference; stationary bootstrap. SPA is studentised by the bootstrap standard deviation and
    reported with Hansen's lower, consistent and upper recentring.
    """
    names = sorted(differences)
    if not names:
        raise ValueError("No models")
    n = len(differences[names[0]])
    if any(len(differences[k]) != n for k in names):
        raise ValueError("Unaligned models")
    blocks = stationary_blocks(n, trials, mean_block, seed)
    root = math.sqrt(n)
    means = {k: math.fsum(differences[k]) / n for k in names}
    boot, omega = {}, {}
    for k in names:
        prefix = [0.0]
        for v in differences[k] * 2:
            prefix.append(prefix[-1] + v)
        boot[k] = [(sum(ends(prefix)) - sum(starts(prefix))) / n for starts, ends in blocks]
        omega[k] = root * math.sqrt(math.fsum((x - means[k]) ** 2 for x in boot[k]) / trials)

    def p_value(statistic, resampled):
        return (1 + sum(x >= statistic - 1e-12 for x in resampled)) / (trials + 1)

    reality = root * max(means.values())
    reality_boot = [root * max(boot[k][b] - means[k] for k in names) for b in range(trials)]
    # A model identical to the benchmark has no variance and cannot be studentised.
    used = [k for k in names if omega[k] > 1e-15]
    if not used:
        raise ValueError("Every model equals the benchmark")
    spa = max(0.0, max(root * means[k] / omega[k] for k in used))
    cut = math.sqrt(2 * math.log(math.log(n))) if n > 15 else 0.0
    centres = {"lower": {k: max(0.0, means[k]) for k in used},
               "consistent": {k: means[k] if means[k] >= -cut * omega[k] / root else 0.0 for k in used},
               "upper": {k: means[k] for k in used}}
    spa_p = {}
    for variant, centre in centres.items():
        resampled = [max(0.0, max(root * (boot[k][b] - centre[k]) / omega[k] for k in used)) for b in range(trials)]
        spa_p[variant] = p_value(spa, resampled)
    best = max(used, key=lambda k: (means[k] / omega[k], k))
    best_mean = max(names, key=lambda k: (means[k], k))
    return dict(models=len(names), observations=n, trials=trials, mean_block=mean_block, seed=seed,
                models_with_positive_mean=sum(v > 0 for v in means.values()),
                reality_check=dict(statistic=reality, p=p_value(reality, reality_boot), best=best_mean),
                spa=dict(statistic=spa, p_lower=spa_p["lower"], p_consistent=spa_p["consistent"],
                         p_upper=spa_p["upper"], best=best))


# ---------------------------------------------------------------- deflated Sharpe ratio

def sharpe(returns):
    """Per-period (not annualised) Sharpe ratio, zero risk-free rate."""
    return st.mean(returns) / st.stdev(returns)


def shape(returns):
    """(skewness, kurtosis) of the returns; a normal distribution has (0, 3)."""
    mean = st.mean(returns)
    m2, m3, m4 = (math.fsum((x - mean) ** k for x in returns) / len(returns) for k in (2, 3, 4))
    return m3 / m2 ** 1.5, m4 / m2 ** 2


def expected_max_sharpe(variance, trials):
    """Expected largest Sharpe ratio of `trials` skill-less strategies whose ratios have this variance."""
    if trials < 2:
        return 0.0
    return math.sqrt(variance) * ((1 - EULER) * NORMAL.inv_cdf(1 - 1 / trials)
                                  + EULER * NORMAL.inv_cdf(1 - 1 / (trials * math.e)))


def probabilistic_sharpe(observed, benchmark, observations, skew, kurtosis):
    """P(true Sharpe > benchmark), Bailey and Lopez de Prado; per-period ratios."""
    scale = math.sqrt(1 - skew * observed + (kurtosis - 1) / 4 * observed ** 2)
    return NORMAL.cdf((observed - benchmark) * math.sqrt(observations - 1) / scale)


def deflated_sharpe(returns, variance, trials):
    observed = sharpe(returns)
    skew, kurtosis = shape(returns)
    benchmark = expected_max_sharpe(variance, trials)
    return dict(trials=trials, expected_max_sharpe_annualised=benchmark * math.sqrt(252),
                dsr=probabilistic_sharpe(observed, benchmark, len(returns), skew, kurtosis))


# ---------------------------------------------------------------- regression

def inverse(matrix):
    """Gauss-Jordan inverse with partial pivoting."""
    n = len(matrix)
    rows = [list(r) + [float(i == j) for j in range(n)] for i, r in enumerate(matrix)]
    for c in range(n):
        pivot = max(range(c, n), key=lambda i: abs(rows[i][c]))
        if abs(rows[pivot][c]) < 1e-14:
            raise ValueError("Singular design matrix")
        rows[c], rows[pivot] = rows[pivot], rows[c]
        scale = rows[c][c]
        rows[c] = [v / scale for v in rows[c]]
        for i in range(n):
            if i != c:
                factor = rows[i][c]
                rows[i] = [a - factor * b for a, b in zip(rows[i], rows[c])]
    return [r[n:] for r in rows]


def newey_west(y, factors, lags=6):
    """OLS with intercept and Newey-West (Bartlett) errors, no small-sample correction.

    factors [(name, series)]. Coefficient 0 is the intercept ("alpha").
    """
    n = len(y)
    x = [[1.0] + [series[t] for _, series in factors] for t in range(n)]
    k = len(factors) + 1
    if any(len(series) != n for _, series in factors) or n <= k + lags:
        raise ValueError("Unaligned or too short regression")
    cross = inverse([[math.fsum(r[i] * r[j] for r in x) for j in range(k)] for i in range(k)])
    moments = [math.fsum(r[i] * v for r, v in zip(x, y)) for i in range(k)]
    beta = [math.fsum(cross[i][j] * moments[j] for j in range(k)) for i in range(k)]
    residual = [v - math.fsum(b * a for b, a in zip(beta, r)) for r, v in zip(x, y)]
    score = [[a * u for a in r] for r, u in zip(x, residual)]
    meat = [[math.fsum(s[i] * s[j] for s in score) for j in range(k)] for i in range(k)]
    for lag in range(1, lags + 1):
        weight = 1 - lag / (lags + 1)
        gamma = [[math.fsum(score[t][i] * score[t - lag][j] for t in range(lag, n)) for j in range(k)]
                 for i in range(k)]
        for i in range(k):
            for j in range(k):
                meat[i][j] += weight * (gamma[i][j] + gamma[j][i])
    half = [[math.fsum(cross[i][a] * meat[a][j] for a in range(k)) for j in range(k)] for i in range(k)]
    se = [math.sqrt(max(0.0, math.fsum(half[i][a] * cross[a][i] for a in range(k)))) for i in range(k)]
    mean = st.mean(y)
    total = math.fsum((v - mean) ** 2 for v in y)
    names = ["alpha"] + [name for name, _ in factors]
    return dict(observations=n, lags=lags,
                r_squared=1 - math.fsum(u * u for u in residual) / total if total else None,
                coefficients={name: dict(value=b, se=s, t=b / s if s else None,
                                         p=2 * (1 - NORMAL.cdf(abs(b / s))) if s else None)
                              for name, b, s in zip(names, beta, se)})


def monthly_returns(initial, nav):
    """{(year, month): return} from a daily [(date, value)] series that starts at initial."""
    ends = {}
    for d, v in nav:
        ends[(d.year, d.month)] = v
    out, previous = {}, initial
    for month in sorted(ends):
        out[month] = ends[month] / previous - 1
        previous = ends[month]
    return out


# ---------------------------------------------------------------- selection walk-forward

def window_values(curve, first_year, last_year):
    """Daily values from the close before first_year (or the initial capital) to the end of last_year."""
    nav = curve["nav"]
    before = [v for d, v in nav if d.year < first_year]
    start = before[-1] if before else curve["initial"]
    inside = [(d, v) for d, v in nav if first_year <= d.year <= last_year]
    first = [d for d, _ in nav if d.year < first_year]
    return start, (first[-1] if first else nav[0][0]), inside


def trailing(curve, year, metric, years=3):
    """CAGR or daily Sharpe of the `years` calendar years before `year`, known at its start."""
    start, since, inside = window_values(curve, year - years, year - 1)
    if metric == "cagr":
        return (inside[-1][1] / start) ** (365.25 / (inside[-1][0] - since).days) - 1
    values = [start] + [v for _, v in inside]
    return sharpe([b / a - 1 for a, b in zip(values, values[1:])])


def spans(days, years):
    """{year: sessions after its first session up to the first session of the next listed year}."""
    first = {y: next(d for d in days if d.year == y) for y in years}
    out = {}
    for i, y in enumerate(years):
        stop = first[years[i + 1]] if i + 1 < len(years) else None
        out[y] = [d for d in days if d > first[y] and (stop is None or d <= stop)
                  and (stop is not None or d.year == y)]
    return first, out


def chain(curves, choices, fee):
    """Out-of-sample series of the yearly choices {year: name}.

    The year's choice earns the returns after its first session (when every configuration
    rebalances in January). Entering, and switching to another choice, costs fee times the traded
    weight at that close. curves[name]: dict(initial, nav [(date, value)], weights {year: {name: w}}).
    """
    years = sorted(choices)
    days = [d for d, _ in curves[choices[years[0]]]["nav"]]
    first, inside = spans(days, years)

    def cost(y, held):
        target = curves[choices[y]]["weights"][y]
        return fee * sum(abs(target.get(t, 0) - held.get(t, 0)) for t in set(target) | set(held))

    value = 1 - cost(years[0], {})
    out = [(first[years[0]], value)]
    for position, y in enumerate(years):
        curve = curves[choices[y]]
        index = {d: i for i, (d, _) in enumerate(curve["nav"])}
        for d in inside[y]:
            i = index[d]
            value *= curve["nav"][i][1] / curve["nav"][i - 1][1]
            out.append((d, value))
        following = years[position + 1] if position + 1 < len(years) else None
        if following and choices[following] != choices[y]:
            # At the first session of the next year the old holdings are traded into the new ones.
            value *= 1 - cost(following, curve["weights"][following])
            out[-1] = (out[-1][0], value)
    return out


def performance(series, initial=1.0):
    """CAGR, total return, maximum drawdown and Sharpe of [(date, value)] starting at its first date."""
    values = [v for _, v in series]
    years = (series[-1][0] - series[0][0]).days / 365.25
    returns = [b / a - 1 for a, b in zip(values, values[1:])]
    peak, drawdown = initial, 0.0
    for v in values:
        peak = max(peak, v)
        drawdown = min(drawdown, v / peak - 1)
    return dict(cagr_pct=100 * ((values[-1] / initial) ** (1 / years) - 1),
                total_return_pct=100 * (values[-1] / initial - 1), max_drawdown_pct=100 * drawdown,
                sharpe=sharpe(returns) * math.sqrt(252))
