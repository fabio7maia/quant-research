"""Pre-registered factor formulas of the factor-discovery phase (fd-08), as pure functions.

Everything is read at the signal session i (date s = days[i]): prices up to s and facts whose
available date is before s. Notation and formulas: docs/plans/factor-discovery-and-sustainable-alpha.md
and validation.fd_protocol. A missing value is an absent key, never 0 or NaN.

- TTM of a flow: the last 4 quarters of factors.engine.quarters/chain, the latest one at most 180
  days old (8 quarters when the previous TTM is also needed); otherwise the latest annual value
  ending within 456 days. Concepts of one formula always share the same period end.
- Instant: the latest value with period end <= s and at most 200 days old.
- Revenue: tags in the order of REVENUE_TAGS (this phase only; factors.engine keeps its own order).
"""
import bisect
import math
import statistics as st

from factors.engine import CFO_FALLBACK, TAGS, annual, asof, chain, near, primary_first, quarters

# Total revenue first: for REITs, banks and others the contract revenue is only a part of it.
REVENUE_TAGS = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax")
# Concept: (tags in order, "primary" = a period with an earlier tag drops the later ones).
CONCEPTS = {
    "ni": (tuple(TAGS["ni"]), False),
    "cfo": ((TAGS["cfo"][0], CFO_FALLBACK), True),
    "revenue": (REVENUE_TAGS, False),
    **{tag: ((tag,), False) for tag in REVENUE_TAGS},  # one revenue tag alone
    "gross_profit": (("GrossProfit",), False),
    "cost": (("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"), True),
    "operating_income": (("OperatingIncomeLoss",), False),
    "capex": (("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"), True),
    "assets": (("Assets",), False),
    "cash": (tuple(TAGS["cash"]), False),
    "equity": (("StockholdersEquity",), False),
    "equity_with_minority": (("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",), False),
    "minority": (("MinorityInterest",), False),
    "preferred": (("PreferredStockValue",), False),
    "debt_total": (("LongTermDebt",), False),
    "debt_and_leases": (("LongTermDebtAndCapitalLeaseObligations",), False),
    "debt_noncurrent": (("LongTermDebtNoncurrent",), False),
    "debt_current": (("LongTermDebtCurrent", "DebtCurrent"), True),
    "short_borrowings": (("ShortTermBorrowings",), False),
}
# Companyfacts holds "Revenues = 0" next to the real figure of another revenue tag (ETN, DOW 2013-2014).
ZERO_IS_MISSING = {"revenue", *REVENUE_TAGS}
LONG_DEBT = ("debt_total", "debt_and_leases", "debt_noncurrent")
TTM_MAX_AGE_DAYS = 180
ANNUAL_MAX_AGE_DAYS = 456
INSTANT_MAX_AGE_DAYS = 200
SUE_MAX_AGE_DAYS = 135
MONTHS_BACK = 37  # R_1 is the month ending at s; the regression uses R_2..R_37
MIN_REGRESSION_MONTHS = 30


class Facts:
    """The facts of one security: {tag: [(available, end, start, value)]}."""

    def __init__(self, by_tag):
        self.by_tag = {tag: sorted(v, key=lambda x: (x[0], x[1], x[2] is not None, x[2] or x[1], x[3]))
                       for tag, v in by_tag.items()}
        self._records, self._cache = {}, {}

    def get(self, tag, default=()):
        return self.by_tag.get(tag, default)

    def records(self, concept):
        """Merged (available, end, start, priority, value) of the tags, sorted by availability."""
        if concept not in self._records:
            tags, _ = CONCEPTS[concept]
            rows = [(a, e, s, p, v) for p, tag in enumerate(tags) for a, e, s, v in self.by_tag.get(tag, ())
                    if v != 0 or concept not in ZERO_IS_MISSING]
            rows.sort(key=lambda x: (x[0], x[1], x[2] is not None, x[2] or x[1], x[3], x[4]))
            self._records[concept] = (rows, [r[0] for r in rows])
        return self._records[concept]

    def view(self, concept, s):
        """(observations {(start, end): value}, quarterly {end: value}, annual {end: value},
        instant {end: value}) of what is visible at s; cached until a new filing arrives."""
        rows, available = self.records(concept)
        k = bisect.bisect_left(available, s)
        key = (concept, k)
        if key not in self._cache:
            visible = rows[:k]
            if CONCEPTS[concept][1]:
                visible = primary_first(visible)
            # Every visible period ended on or before its availability, hence before s.
            observed = asof(visible, s)
            self._cache[key] = (observed, quarters(observed), annual(observed),
                                {e: v for (start, e), v in observed.items() if start is None})
        return self._cache[key]


# ---------------------------------------------------------------- balance sheet and flows

def latest(values, s, max_age=INSTANT_MAX_AGE_DAYS):
    """The latest period end <= s within max_age days, or None."""
    ends = [e for e in values if e <= s and (s - e).days <= max_age]
    return max(ends) if ends else None


def instant(facts, concept, s, at=None):
    """The value at the latest end (or at the end `at`, within 10 days); None when missing."""
    values = facts.view(concept, s)[3]
    if at is not None:
        return near(values, at)
    e = latest(values, s)
    return None if e is None else values[e]


def year_before(values, e):
    for k in (365, 371, 364):
        value = near(values, e.fromordinal(e.toordinal() - k))
        if value is not None:
            return value
    return None


def assets_pair(facts, s):
    """(Assets at e, Assets a year before e) for the latest e; None when either is missing or <= 0."""
    values = facts.view("assets", s)[3]
    e = latest(values, s)
    if e is None:
        return None
    now, before = values[e], year_before(values, e)
    if before is None or now <= 0 or before <= 0:
        return None
    return now, before


def avg_assets(facts, s):
    pair = assets_pair(facts, s)
    return None if pair is None else (pair[0] + pair[1]) / 2


def aligned(series, dates):
    """The values of every series at the dates (10 day tolerance), or None."""
    out = [[near(values, d) for d in dates] for values in series]
    return None if any(v is None for row in out for v in row) else out


def ttm(facts, concepts, s, growth=False):
    """(TTM of every concept, previous TTM of every concept or None, "quarterly"|"annual", period end)
    or None."""
    views = [facts.view(c, s) for c in concepts]
    q = [v[1] for v in views]
    common = [e for e in q[0] if all(near(other, e) is not None for other in q[1:])]
    if common:
        e = max(common)
        if (s - e).days <= TTM_MAX_AGE_DAYS:
            dates = chain(q[0], e, 8 if growth else 4)
            values = aligned(q, dates) if dates else None
            if values:
                current = [math.fsum(v[:4]) for v in values]
                previous = [math.fsum(v[4:8]) for v in values] if growth else None
                return current, previous, "quarterly", e
    years = [v[2] for v in views]
    common = [e for e in years[0] if all(near(other, e) is not None for other in years[1:])
              and (s - e).days <= ANNUAL_MAX_AGE_DAYS]
    if not common:
        return None
    e = max(common)
    current = [near(values, e) for values in years]
    previous = None
    if growth:
        before = [k for k in years[0] if 320 <= (e - k).days <= 400]
        if not before:
            return None
        k = min(before, key=lambda x: abs((e - x).days - 364))
        previous = [near(values, k) for values in years]
        if any(v is None for v in previous):
            return None
    return current, previous, "annual", e


def revenue_growth(facts, s):
    """(TTM / previous TTM - 1, tag or "merged", "quarterly"|"annual") or None.

    Both TTM come from one tag, the first of REVENUE_TAGS that has them, so that two concepts are
    never compared. A tag whose TTM ends before that of the merged series has been replaced and does
    not count. Only without such a tag is the merged series used (a change of tag between the two
    years).
    """
    merged = ttm(facts, ["revenue"], s, True)
    for concept in (*REVENUE_TAGS, "revenue"):
        out = merged if concept == "revenue" else ttm(facts, [concept], s, True)
        if not out or out[1][0] <= 0:
            continue
        if merged and (merged[3] - out[3]).days > 10:
            continue
        return out[0][0] / out[1][0] - 1, "merged" if concept == "revenue" else concept, out[2]
    return None


def debt(facts, s):
    """(debt, source tag or "assumed_zero"). Long-term debt of the latest balance sheet that has any
    long-term tag, plus ShortTermBorrowings."""
    ends = [e for e in (latest(facts.view(c, s)[3], s) for c in LONG_DEBT) if e is not None]
    if not ends:
        long_term, source, at = 0.0, "assumed_zero", None
    else:
        at = max(ends)
        for source in LONG_DEBT:
            long_term = instant(facts, source, s, at)
            if long_term is not None:
                break
        if source == "debt_noncurrent":
            long_term += instant(facts, "debt_current", s, at) or 0.0
    short = instant(facts, "short_borrowings", s, at) or 0.0
    return long_term + short, source


def equity(facts, s):
    """StockholdersEquity of the latest balance sheet, else the total with minority minus minority."""
    own, total = (facts.view(c, s)[3] for c in ("equity", "equity_with_minority"))
    e_own, e_total = latest(own, s), latest(total, s)
    if e_own is not None and (e_total is None or (e_total - e_own).days <= 10):
        return own[e_own]
    if e_total is None:
        return None
    return total[e_total] - (instant(facts, "minority", s, e_total) or 0.0)


def sue(facts, s):
    """Seasonal difference of quarterly net income over the sd of the 8 previous ones (>= 6)."""
    q = facts.view("ni", s)[1]
    if not q:
        return None
    e = max(q)
    if (s - e).days > SUE_MAX_AGE_DAYS:
        return None

    def difference(t):
        before = near(q, t.fromordinal(t.toordinal() - 365))
        return None if before is None else q[t] - before

    current = difference(e)
    if current is None:
        return None
    history, used = [], {e}
    for k in range(1, 9):
        target = e.toordinal() - round(k * 91.31)
        found = [t for t in q if abs(t.toordinal() - target) <= 20 and t not in used]
        if not found:
            continue
        t = min(found, key=lambda x: abs(x.toordinal() - target))
        used.add(t)
        value = difference(t)
        if value is not None:
            history.append(value)
    if len(history) < 6:
        return None
    sd = st.stdev(history)
    return current / sd if sd > 0 else None


def accounting_factors(facts, s, mcap=None):
    """(factor values, extras) at s. mcap None: the factors that need it are missing.

    extras: ttm_source ("quarterly"|"annual"|"mixed"|None), revenue_source (the tag of REV_GROWTH,
    "merged" or None), debt_assumed_zero, debt_flag, capex_assumed_zero. B1 (CFO_GROWTH) and S4 (ROIC) come from factors.engine.feature.
    """
    z, sources = {}, set()

    def flows(concepts, growth=False):
        out = ttm(facts, concepts, s, growth)
        if out:
            sources.add(out[2])
        return out

    avg = avg_assets(facts, s)
    pair = assets_pair(facts, s)
    if pair:
        z["ASSET_GROWTH"] = pair[0] / pair[1] - 1

    growth = revenue_growth(facts, s)
    revenue_source = None
    if growth:
        z["REV_GROWTH"], revenue_source = growth[0], growth[1]
        sources.add(growth[2])

    gross = flows(["gross_profit"])
    if gross:
        gross = gross[0][0]
    else:
        both = flows(["revenue", "cost"])
        gross = both[0][0] - both[0][1] if both else None
    operating = flows(["operating_income"])
    income = flows(["ni"])
    accrual = flows(["ni", "cfo"])
    if avg:
        if gross is not None:
            z["GP_A"] = gross / avg
        if operating:
            z["OP_A"] = operating[0][0] / avg
        if accrual:
            z["ACCRUALS"] = (accrual[0][0] - accrual[0][1]) / avg

    total_debt, debt_source = debt(facts, s)
    assets_now = instant(facts, "assets", s)
    # Only a company with a balance sheet and no long-term tag counts as "assumed zero".
    assumed = debt_source == "assumed_zero" and assets_now is not None
    if assets_now and assets_now > 0:
        z["LEVERAGE"] = total_debt / assets_now

    capex_recent = any(e is not None and (s - e).days <= ANNUAL_MAX_AGE_DAYS
                       for _, e in facts.view("capex", s)[0])
    capex_zero = False
    if capex_recent:
        free = flows(["cfo", "capex"])
        free = free[0][0] - free[0][1] if free else None
    else:
        free = flows(["cfo"])
        free = free[0][0] if free else None
        capex_zero = free is not None

    if mcap:
        z["SIZE"] = math.log(mcap)
        if free is not None:
            z["FCF_YIELD"] = free / mcap
        if income:
            z["EP"] = income[0][0] / mcap
        book = equity(facts, s)
        if book is not None and book > 0:
            z["BM"] = book / mcap
        cash = instant(facts, "cash", s)
        if operating and cash is not None:
            value = (mcap + total_debt + (instant(facts, "preferred", s) or 0.0)
                     + (instant(facts, "minority", s) or 0.0) - cash)
            if value > 0:
                z["EBIT_EV"] = operating[0][0] / value

    surprise = sue(facts, s)
    if surprise is not None:
        z["SUE"] = surprise
    source = None if not sources else sources.pop() if len(sources) == 1 else "mixed"
    return (clean(z), dict(ttm_source=source, revenue_source=revenue_source, debt_assumed_zero=assumed, debt_flag=debt_source,
                           capex_assumed_zero=capex_zero))


# ---------------------------------------------------------------- prices

def momentum(p, days, i, back, skip):
    """TR(i-skip)/TR(i-back)-1, or None."""
    if i < back or days[i - skip] not in p or days[i - back] not in p:
        return None
    return p[days[i - skip]] / p[days[i - back]] - 1


def month_end_indices(days):
    """Indices of the last session of every month that has a following session."""
    return [i for i in range(len(days) - 1) if (days[i + 1].year, days[i + 1].month) != (days[i].year, days[i].month)]


def monthly_points(days, i, month_ends, count=MONTHS_BACK + 1):
    """[i, the previous month ends...], newest first: point k-1 and k bound R_k."""
    month = (days[i].year, days[i].month)
    k = bisect.bisect_left(month_ends, i)
    while k and (days[month_ends[k - 1]].year, days[month_ends[k - 1]].month) == month:
        k -= 1
    return [i, *month_ends[max(0, k - count + 1):k][::-1]]


def monthly_returns(p, days, points):
    """{k: R_k}; a month without both quotes is missing."""
    out = {}
    for k in range(1, len(points)):
        a, b = days[points[k - 1]], days[points[k]]
        if a in p and b in p:
            out[k] = p[a] / p[b] - 1
    return out


def residual_momentum(own, market):
    """(RESMOM_12_1 or None, beta or None) from {k: monthly return} of the stock and of SPY."""
    ks = [k for k in range(2, MONTHS_BACK + 1) if k in own and k in market]
    if len(ks) < MIN_REGRESSION_MONTHS:
        return None, None
    x, y = [market[k] for k in ks], [own[k] for k in ks]
    mx, my = st.mean(x), st.mean(y)
    variance = math.fsum((a - mx) ** 2 for a in x)
    if variance <= 0:
        return None, None
    beta = math.fsum((a - mx) * (b - my) for a, b in zip(x, y)) / variance
    alpha = my - beta * mx
    recent = [k for k in range(2, 13) if k in own and k in market]
    if len(recent) < 11:
        return None, beta
    errors = [own[k] - alpha - beta * market[k] for k in recent]
    sd = st.stdev(errors)
    return (math.fsum(errors) / sd if sd > 1e-12 else None), beta


def low_volatility(p, days, i, sessions=252, minimum=240):
    """-sd(daily total returns of the last sessions) x sqrt(252), or None."""
    returns = []
    for j in range(max(1, i - sessions + 1), i + 1):
        a, b = days[j - 1], days[j]
        if a in p and b in p:
            returns.append(p[b] / p[a] - 1)
    return None if len(returns) < minimum else -st.stdev(returns) * math.sqrt(252)


def price_factors(p, spy, days, i, month_ends):
    """The price factors of one security; MOM_IND_REL needs the cross section (relative_momentum)."""
    z = {}
    if days[i] not in p:
        return z
    points = monthly_points(days, i, month_ends)
    own = monthly_returns(p, days, points)
    resmom, beta = residual_momentum(own, monthly_returns(spy, days, points))
    recent = [own[k] for k in range(2, 13) if k in own]
    z.update(MOM_12_1=momentum(p, days, i, 252, 21), MOM_6_1=momentum(p, days, i, 126, 21),
             MOM_3M=momentum(p, days, i, 63, 0), RESMOM_12_1=resmom,
             LOW_BETA=None if beta is None else -beta, LOW_VOL=low_volatility(p, days, i),
             MOM_PERSIST=sum(r > 0 for r in recent) / 11 if len(recent) == 11 else None)
    return clean(z)


def relative_momentum(rows, universe):
    """Set MOM_IND_REL = MOM_12_1 - FF12 median of MOM_12_1 in U_PIT on the rows of one date.

    rows {id: row} of one signal date (mutated), universe: the ids in U_PIT.
    """
    groups = {}
    for t in universe:
        row = rows[t]
        if row.get("sector_ff12", "UNKNOWN") != "UNKNOWN" and "MOM_12_1" in row:
            groups.setdefault(row["sector_ff12"], []).append(row["MOM_12_1"])
    medians = {k: st.median(v) for k, v in groups.items()}
    for row in rows.values():
        if row.get("sector_ff12") in medians and "MOM_12_1" in row:
            row["MOM_IND_REL"] = row["MOM_12_1"] - medians[row["sector_ff12"]]


def clean(z):
    return {k: float(v) for k, v in z.items() if v is not None and math.isfinite(v)}
