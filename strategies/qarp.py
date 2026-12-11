"""QARP family of the dossier (S09 = QARP4): legacy factors, eligibility and ranking.

Rules of dossier sections 11-12 and IV, reproduced with their approximations (facts filed on
the signal date, current identity). Pure functions: no data access here.
"""
from factors.engine import annual, asof, near, ordinal_ranks

# Tags in order of preference. Flows are annual; the others are balance-sheet instants.
TAGS = {
    "ebit": ["OperatingIncomeLoss"],
    "ni": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "asset": ["Assets"],
    "cl": ["LiabilitiesCurrent"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "debt_noncurrent": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligationsNoncurrent"],
    "debt_current": ["DebtCurrent", "LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    "debt_short": ["ShortTermBorrowings", "ShortTermDebtCurrent"],
    "debt_total": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligations"],
    "shares": ["EntityCommonStockSharesOutstanding"],
}
FLOWS = ("ebit", "ni", "cfo", "capex")
MODELS = {
    "ROIC": {"ROIC": 1.0},
    "QARP1": {"ROIC": 0.5, "EY": 0.5},
    "QARP2": {"ROIC": 0.5, "FCFY": 0.5},
    "QARP3": {"ROIC": 0.5, "EBIT_EV": 0.5},
    "QARP4": {"ROIC": 0.4, "EY": 0.3, "Growth": 0.3},
}
MAX_AGE_DAYS = 550
PRIOR_YEAR_DAYS = (320, 400)
MIN_INVESTED_SHARE = 0.05
TAX_FACTOR = 0.79


def visible(records, date):
    """{group: {(start, end): value}} filed by the signal date."""
    return {k: asof(v, date) for k, v in records.items()}


def instants(observations):
    return {end: v for (start, end), v in observations.items() if start is None}


def fiscal_years(flows, date):
    """(latest fiscal end at most 550 days old, the one 320-400 days before it), or None."""
    ebit = flows["ebit"]
    if not ebit:
        return None
    end = max(ebit)
    previous = [k for k in ebit if PRIOR_YEAR_DAYS[0] <= (end - k).days <= PRIOR_YEAR_DAYS[1]]
    if not previous or (date - end).days > MAX_AGE_DAYS:
        return None
    return end, max(previous)


def invested(balances, end, previous):
    """Assets, and average invested capital A - CL - C of two year ends; None when incomplete."""
    values = [near(balances[k], d) for d in (end, previous) for k in ("asset", "cl", "cash")]
    if any(v is None for v in values):
        return None
    a0, cl0, c0, a1, cl1, c1 = values
    return a0, a1, c0, (a0 + a1) / 2, (a0 - cl0 - c0 + a1 - cl1 - c1) / 2


def debt(balances, end):
    """Total debt by the dossier hierarchy; None when no long-term debt is observable."""
    short = near(balances["debt_short"], end)
    noncurrent = near(balances["debt_noncurrent"], end)
    if noncurrent is not None:
        current = near(balances["debt_current"], end)
        return noncurrent + (current if current is not None else short or 0.0)
    total = near(balances["debt_total"], end)
    return None if total is None else total + (short or 0.0)


def market_cap(shares, close, splits, date):
    """Split-adjusted close at the signal date times reported shares put on the same basis.

    shares {end: value} filed by the date; splits {session: ratio}: every ratio after the share
    date applies, because the close is adjusted for all splits of the dataset.
    """
    if not shares or close is None:
        return None
    end = max(shares)
    if (date - end).days > MAX_AGE_DAYS:
        return None
    count = shares[end]
    for day, ratio in splits.items():
        if day > end:
            count *= ratio
    cap = close * count
    return cap if cap > 0 else None


def parts(records, date):
    seen = visible(records, date)
    flows = {k: annual(seen[k]) for k in FLOWS}
    balances = {k: instants(seen[k]) for k in TAGS if k not in FLOWS}
    return flows, balances


def roic(records, date):
    """ROIC proxy alone (the dossier counts its eligibility separately)."""
    flows, balances = parts(records, date)
    years = fiscal_years(flows, date)
    capital = years and invested(balances, *years)
    if not capital or capital[4] <= MIN_INVESTED_SHARE * capital[3]:
        return None
    return TAX_FACTOR * flows["ebit"][years[0]] / capital[4]


def factors(records, date, close, splits):
    """Factor values of one name, or None when the family filter is not met."""
    flows, balances = parts(records, date)
    years = fiscal_years(flows, date)
    if not years:
        return None
    end, previous = years
    if any(end not in flows[k] for k in ("ni", "cfo", "capex")) or previous not in flows["ni"]:
        return None
    capital = invested(balances, end, previous)
    total_debt = debt(balances, end)
    cap = market_cap(balances["shares"], close, splits, date)
    if capital is None or total_debt is None or cap is None:
        return None
    a0, a1, cash, average_assets, average_capital = capital
    value = cap + total_debt - cash
    if value <= 0 or a1 <= 0 or average_capital <= MIN_INVESTED_SHARE * average_assets:
        return None
    ebit, ni = flows["ebit"][end], flows["ni"][end]
    return {"ROIC": TAX_FACTOR * ebit / average_capital,
            "EY": ni / cap,
            "FCFY": (flows["cfo"][end] - flows["capex"][end]) / cap,
            "EBIT_EV": ebit / value,
            "Growth": (ni - flows["ni"][previous]) / a1}


def scores(features, model, ranker=ordinal_ranks):
    ranks = {k: ranker({t: z[k] for t, z in features.items()}) for k in MODELS[model]}
    return {t: sum(w * ranks[k][t] for k, w in MODELS[model].items()) for t in features}


def planner(date, signal, mode, allocation, n, held, g5):
    """Weights for backtesting.engine.simulate: top n by score, ticker on ties, 1/n each."""
    if mode in ("SPY", "QQQ"):
        return {mode: 1.0}
    features = signal["features"]
    if mode == "EqualWeight":
        return {t: 1 / len(features) for t in features}
    s = scores(features, mode)
    return {t: 1 / n for t in sorted(s, key=lambda t: (-s[t], t))[:n]}
