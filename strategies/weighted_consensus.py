"""Frozen Phase 3 signal/selection rules. No fitting and no orders."""
from collections import Counter
from itertools import product
import math
import statistics as st

SIGNALS = ("CFOBlend", "CashQuality", "Profitability", "QARP4", "CFOGrowth")
WEIGHTS = {
    "original": (50/96, 20/96, 10/96, 8/96, 8/96),
    "equal": (.20, .20, .20, .20, .20),
    "balanced": (.30, .20, .20, .20, .10),
    "quality_value": (.25, .20, .25, .25, .05),
}
GRID = tuple(tuple(x/20 for x in (*p, 20-sum(p)))
             for p in product(range(2, 8), repeat=4) if 1 <= 20-sum(p) <= 4)
assert len(GRID) == 551
STRATEGIES = ("RWC01", "RWC02", "RWC03", "RWC04")
# Only the four frozen portfolio variants. The grid is a sensitivity, not a search for returns.
EPS = 1e-12


def dot(values, weights):
    return sum(a*b for a, b in zip(values, weights))


def consensus(values):
    if len(values) != 5 or any(not math.isfinite(x) or not 0 <= x <= 1 for x in values):
        raise ValueError("Five finite scores in [0,1] required")
    scores = [dot(values, w) for w in GRID]
    return {
        "signals": dict(zip(SIGNALS, values)),
        **{k: dot(values, w) for k, w in WEIGHTS.items()},
        "min": min(scores), "max": max(scores), "mean": st.mean(scores),
        "median": st.median(scores), "sd": st.pstdev(scores),
        **{f"stability{int(t*100)}": sum(x + EPS >= t for x in scores)/len(scores)
           for t in (.80, .85, .90)},
    }


def eligible(row, strategy):
    if strategy not in STRATEGIES:
        raise ValueError("Unknown strategy")
    if row.get("status") != "complete":
        return False
    if strategy == "RWC01":
        return row["equal"] + EPS >= .80
    if strategy == "RWC02":
        return row["equal"] + EPS >= .85
    return (row["balanced"] + EPS >= .85
            and (strategy != "RWC04" or row["stability85"] + EPS >= .95))


def target(rows, strategy, excluded=()):
    """5% of total NAV per accepted name; FF12 cap 4 names; no cash redistribution."""
    candidates = sorted((t for t, r in rows.items()
                         if t not in excluded and eligible(r, strategy)
                         and r.get("sector") not in (None, "UNKNOWN")),
                        key=lambda t: (-rows[t]["balanced"], t))
    sectors = Counter()
    result = {}
    for t in candidates:
        sector = rows[t]["sector"]
        if sectors[sector] >= 4:
            continue
        result[t] = .05
        sectors[sector] += 1
        if len(result) == 20:
            break
    if len(result) < 20:
        result["SPY"] = (20-len(result))/20
    return result


def signal_rows(v7, v6, qarp_scores, sectors, prices):
    """Keep the original ranks on each original eligibility universe.
    Use their intersection for complete scores; don't re-rank the intersection.
    Missing factors are explicit, not zeros. Include incomplete active members.
    """
    r7, r6 = v7["ranks"], v6["ranks"]
    out = {}
    for t in sorted(sectors):
        cfo = r7["CFOGrowth"].get(t)
        mom = r7["M12"].get(t)
        values = (None if cfo is None or mom is None else .7*cfo+.3*mom,
                  r6["CashQuality"].get(t), r7["Profitability"].get(t),
                  qarp_scores.get(t), cfo)
        row = dict(status="incomplete", sector=sectors[t], adjusted_price=prices.get(t),
                   signals=dict(zip(SIGNALS, values)))
        if all(x is not None for x in values):
            row.update(consensus(values), status="complete")
        row["eligible"] = {s: eligible(row, s) and row["sector"] not in (None, "UNKNOWN")
                           for s in STRATEGIES}
        out[t] = row
    return out
