"""Protocol metrics beyond backtesting.engine.metrics: risk, turnover, concentration, attribution.

Definitions are those of protocol section 8. A result is the dict of either engine: nav rows
(date, nav, cash, book, turnover_notional, fees), fills and the initial capital. For a segment
of a continuous run, prior_book is the book at the close before the segment.
"""
import collections
import math
import statistics as st

from backtesting.engine import metrics

NOT_A_TRADE = {"terminal_settlement"}


def returns(result):
    values = [r["nav"] for r in result["nav"]]
    return [values[0] / result["initial"] - 1] + [b / a - 1 for a, b in zip(values, values[1:])]


def sortino(r):
    downside = math.sqrt(st.mean([min(x, 0.0) ** 2 for x in r]))
    return st.mean(r) / downside * math.sqrt(252) if downside else None


def longest_drawdown(result):
    """Calendar days of the longest stretch below a running peak, and whether it is still open."""
    peak, since = result["initial"], result["nav"][0]["date"]
    longest, open_days, under = 0, 0, False
    for row in result["nav"]:
        if row["nav"] >= peak:
            if under:
                longest = max(longest, (row["date"] - since).days)
            peak, since, under = row["nav"], row["date"], False
        else:
            under = True
            open_days = (row["date"] - since).days
    if under:
        return max(longest, open_days), open_days >= longest
    return longest, False


def relative(r, b):
    """Beta, tracking error and information ratio of daily returns against a benchmark."""
    if len(r) != len(b):
        raise ValueError("Unaligned benchmark")
    mean_r, mean_b = st.mean(r), st.mean(b)
    variance = sum((x - mean_b) ** 2 for x in b)
    beta = sum((x - mean_r) * (y - mean_b) for x, y in zip(r, b)) / variance if variance else None
    active = [x - y for x, y in zip(r, b)]
    sd = st.stdev(active)
    return dict(beta=beta, tracking_error_pct=100 * sd * math.sqrt(252),
                information_ratio=st.mean(active) / sd * math.sqrt(252) if sd else None)


def contributions(result, prior_book=None):
    """Gross profit by name: change of its value plus sales minus purchases."""
    flows = collections.defaultdict(float)
    for f in result["fills"]:
        flows[f["symbol"]] += -f["notional"] if f["delta_shares"] > 0 else f["notional"]
    out = collections.defaultdict(float)
    for t, v in result["nav"][-1]["book"].items():
        out[t] += v
    for t, v in (prior_book or {}).items():
        out[t] -= v
    for t, v in flows.items():
        out[t] += v
    return dict(out)


def top_share(pnl, n=5):
    """Share of the gross profit (sum of the winners) made by the n largest winners."""
    gains = sorted((v for v in pnl.values() if v > 0), reverse=True)
    return 100 * sum(gains[:n]) / sum(gains) if gains else None


def concentration(result, group=None):
    """Mean and largest single weight, mean HHI and mean weight by sector group(label, date)."""
    largest, hhi = [], []
    groups = collections.Counter()
    for row in result["nav"]:
        weights = [v / row["nav"] for v in row["book"].values()]
        largest.append(max(weights, default=0.0))
        hhi.append(sum(w * w for w in weights))
        if group:
            for t, v in row["book"].items():
                groups[group(t, row["date"])] += v / row["nav"]
    n = len(result["nav"])
    return dict(mean_max_weight_pct=100 * st.mean(largest), max_weight_pct=100 * max(largest), mean_hhi=st.mean(hhi),
                ff5_mean_weight_pct={k: 100 * v / n for k, v in sorted(groups.items())} if group else None)


def summarize(result, benchmark_returns=None, group=None, prior_book=None):
    m = metrics(result)
    r = returns(result)
    nav = result["nav"]
    years = (nav[-1]["date"] - nav[0]["date"]).days / 365.25
    value = {row["date"]: row["nav"] for row in nav}
    traded = sum(f["notional"] / value[f["date"]] for f in result["fills"] if f["reason"] not in NOT_A_TRADE)
    pnl = contributions(result, prior_book)
    days, ongoing = longest_drawdown(result)
    m.update(sortino=sortino(r),
             calmar=m["cagr_pct"] / abs(m["max_drawdown_pct"]) if m["max_drawdown_pct"] else None,
             one_way_turnover=0.5 * traded / years, longest_drawdown_days=days, longest_drawdown_open=ongoing,
             top5_gross_profit_share_pct=top_share(pnl),
             top5_contributors=sorted(pnl, key=lambda t: (-pnl[t], t))[:5], **concentration(result, group))
    if benchmark_returns is not None:
        m.update(relative(r, benchmark_returns))
    return m
