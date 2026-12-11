"""Point-in-time market capitalisation of the factor-discovery phase (fd-08).

MCAP(s) = shares(basis) x share splits in (basis, s] x raw close(s)

- raw close: the close as it traded. Yahoo closes are split adjusted up to today; the other
  sources are raw unless their own series shows no jump at a split (checked event by event).
- shares: dei:EntityCommonStockSharesOutstanding (basis: cover date), else the weighted average
  diluted shares of the latest quarter (basis: the date of the filing, which restates earlier
  splits), flagged. Every fact is visible only when its available date is before s.
- reliability: MCAP at the date of the latest dei:EntityPublicFloat divided by the float must be
  within [0.5, 5].
"""
import bisect
import math

SHARES = "EntityCommonStockSharesOutstanding"
WEIGHTED = "WeightedAverageNumberOfDilutedSharesOutstanding"
FLOAT = "EntityPublicFloat"
MAX_AGE_DAYS = 200
FLOAT_MAX_AGE_DAYS = 800
FLOAT_RATIO = (0.5, 5.0)
PLAUSIBLE = (2e8, 1e13)  # of an S&P 500 member; outside it the share count has a wrong scale
BIG = math.log(1.2) - 1e-9  # a split this large moves the price beyond an ordinary day
SIMPLE_TOLERANCE = 0.0015


def split_events(detail):
    """[(date, ratio, source of the previous row, that row is already adjusted)] of one security.

    detail {session: (close, volume, stock_splits, source)}.
    """
    out, previous = [], None
    for d in sorted(detail):
        close, _, ratio, source = detail[d]
        if ratio is not None and ratio > 0 and ratio not in (0, 1) and previous is not None:
            before, before_source = previous
            adjusted = before_source == "yahoo"
            if not adjusted and before and close and abs(math.log(ratio)) >= BIG:
                jump = math.log(before / close)
                adjusted = abs(jump) < abs(jump - math.log(ratio))
            out.append((d, ratio, before_source, adjusted))
        previous = (close, source)
    return out


def raw_close(detail, events, d):
    """The close of session d as it traded, or None."""
    row = detail.get(d)
    if row is None or row[0] is None or not row[0] > 0:
        return None
    close, source = row[0], row[3]
    for day, ratio, before_source, adjusted in events:
        if day > d and (source == "yahoo" or (adjusted and before_source == source)):
            close *= ratio
    return close


def is_share_split(ratio):
    """A real split or reverse split: large and a simple fraction (2, 3:2, 4:3, 1:8, ...).

    Providers also record spin-off price adjustments as splits (1.046, 1.281, 2.202); those leave
    the share count unchanged.
    """
    x = ratio if ratio > 1 else 1 / ratio
    if math.log(x) < BIG:
        return False
    return any(abs(x * q / round(x * q) - 1) <= SIMPLE_TOLERANCE for q in (1, 2, 3, 4))


def share_factor(events, after, until):
    """Factor of the share count between two dates; None when it cannot be known.

    A large downward ratio that is not a simple fraction is a reverse split combined with a
    distribution: the share count changed by an unknown factor.
    """
    factor = 1.0
    for day, ratio, _, _ in events:
        if not after < day <= until:
            continue
        if is_share_split(ratio):
            factor *= ratio
        elif ratio < 1 and -math.log(ratio) >= BIG:
            return None
    return factor


def latest_values(records, s):
    """{(period start, period end): (value, available)} of the filings visible at s.

    records: (available, end, start, value) sorted by available date.
    """
    out = {}
    for available, end, start, value in records:
        if available >= s:
            break
        if end <= s and value is not None and value > 0:
            out[(start, end)] = (value, available)
    return out


def cover_basis(events, values, end, value, available):
    """The date whose splits the cover count of date end already includes."""
    previous = [e for e in values if e < end]
    basis = end
    if previous:
        change = math.log(value / values[max(previous)][0])
        for day, ratio, _, _ in events:
            if end < day <= available and is_share_split(ratio) and abs(change - math.log(ratio)) < abs(change):
                basis = day
    return basis


def share_observations(facts, events, s):
    """(dei {cover date: (shares, basis)}, weighted {period end: (shares, basis)}, quarter ends)
    visible at s. A weighted average of a quarter is preferred to a longer period with the same end.
    """
    cover = {end: v for (start, end), v in latest_values(facts.get(SHARES, []), s).items() if start is None}
    dei = {end: (value, cover_basis(events, cover, end, value, available))
           for end, (value, available) in cover.items()}
    weighted, quarterly = {}, set()
    for (start, end), (value, available) in latest_values(facts.get(WEIGHTED, []), s).items():
        if start is None:
            continue
        days = (end - start).days + 1
        rank = (not 70 <= days <= 110, days)
        if not rank[0]:
            quarterly.add(end)
        if end not in weighted or rank < weighted[end][0]:
            weighted[end] = (rank, value, available)
    return dei, {end: (v, available) for end, (_, v, available) in weighted.items()}, quarterly


def current_shares(observations, s):
    """(shares, basis date, from the weighted fallback) or None."""
    dei, weighted, quarterly = observations
    recent = [e for e in dei if (s - e).days <= MAX_AGE_DAYS]
    if recent:
        return (*dei[max(recent)], False)
    recent = [e for e in weighted if (s - e).days <= MAX_AGE_DAYS]
    pool = [e for e in recent if e in quarterly] or recent
    return (*weighted[max(pool)], True) if pool else None


def adjusted_shares(events, value, basis, when):
    """The share count on the split basis of date when, or None."""
    if basis <= when:
        factor = share_factor(events, basis, when)
        return None if factor is None else value * factor
    factor = share_factor(events, when, basis)
    return None if factor is None else value / factor


def float_ratios(facts, detail, events, days, s, observations, current):
    """(MCAP at the date of the latest public float / float, the same with the shares used at s);
    None for a ratio that cannot be tested."""
    floats = {end: v for (start, end), (v, _) in latest_values(facts.get(FLOAT, []), s).items() if start is None}
    dates = [e for e in floats if (s - e).days <= FLOAT_MAX_AGE_DAYS]
    if not dates:
        return None, None
    when = max(dates)
    k = bisect.bisect_right(days, when)
    session = next((d for d in reversed(days[max(0, k - 5):k]) if d in detail), None)
    close = raw_close(detail, events, session) if session else None
    if close is None:
        return None, None

    def ratio(value, basis):
        count = adjusted_shares(events, value, basis, session)
        return None if count is None else count * close / floats[when]

    shares, basis, fallback = current
    values = observations[1 if fallback else 0]
    near = [e for e in values if abs((e - when).days) <= MAX_AGE_DAYS]
    then = ratio(*values[min(near, key=lambda e: (abs((e - when).days), e))]) if near else None
    return then, ratio(shares, basis)


def market_cap(facts, detail, events, days, i):
    """dict(mcap, unreliable, fallback, flag, ratio) at the close of session i.

    facts {tag: [(available, end, start, value)]}; mcap is None when missing or unreliable.
    """
    s = days[i]
    out = dict(mcap=None, unreliable=False, fallback=False, flag="no_shares", ratio=None)
    close = raw_close(detail, events, s)
    if close is None:
        return dict(out, flag="no_close")
    observations = share_observations(facts, events, s)
    current = current_shares(observations, s)
    if current is None:
        return out
    shares, basis, fallback = current
    out["fallback"] = fallback
    factor = share_factor(events, basis, s)
    if factor is None:
        return dict(out, unreliable=True, flag="unknown_share_change")
    then, now = float_ratios(facts, detail, events, days, s, observations, current)
    out["ratio"] = then
    for ratio in (then, now):
        if ratio is not None and not FLOAT_RATIO[0] <= ratio <= FLOAT_RATIO[1]:
            return dict(out, unreliable=True, flag="float_ratio", ratio=ratio)
    value = shares * factor * close
    if not PLAUSIBLE[0] <= value <= PLAUSIBLE[1]:
        return dict(out, unreliable=True, flag="implausible")
    out.update(mcap=value, flag="weighted_shares" if fallback else
               ("float_untested" if then is None and now is None else "ok"))
    return out


def dollar_volume(detail, days, i, sessions=63, minimum=50):
    """Median close x volume of the last sessions; the product does not depend on the split basis."""
    values = []
    for d in days[max(0, i - sessions + 1):i + 1]:
        row = detail.get(d)
        if row and row[0] is not None and row[1] is not None:
            values.append(row[0] * row[1])
    if len(values) < minimum:
        return None
    values.sort()
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
