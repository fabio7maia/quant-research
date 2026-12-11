"""Individual factor evaluation of the factor-discovery phase (plan fd-09 / fd-11).

    python -m validation.factor_eval --stage factors   # only with a frozen, committed protocol

Computes forward returns, cohort statistics, the multiple testing families, the promotion gates,
the data sensitivities and the GO/HOLD/STOP decision, all driven by the frozen protocol JSON
(validation.fd_protocol). Portfolios and composites other than the descriptive CFO/momentum
blends are not part of this module.

INPUT INTERFACE (for the panel implementer)

1. Panels: factors.panel.read(panel_dir, feature_set=...) -> {(security_id, signal_date): row}.
   signal_date is a datetime.date: the last session of a month; row is {feature: value}.
   * feature_set "fd-v1" (panel) and "fdhist-v1" (panel_hist), from the paths in the protocol's
     data_paths. read() checks the panel's own manifest, as it does today.
   * A row is required for every member of the dataset at every signal date of the period, even
     when every factor is missing (a missing row is an error, never a silent drop).
   * Factor keys are the plan names: MOM_12_1 MOM_6_1 RESMOM_12_1 CFO_GROWTH REV_GROWTH
     ASSET_GROWTH GP_A OP_A ACCRUALS EBIT_EV FCF_YIELD BM SUE LOW_VOL (primary), MOM_3M
     MOM_IND_REL MOM_PERSIST ROIC EP LOW_BETA (secondary); SIZE DV63 LEVERAGE (controls, unused
     here). A missing value is an absent key (None dropped), never 0 or NaN. Values are raw, as
     the plan's formulas write them (LOW_VOL and LOW_BETA already negated); the registered sign
     is applied here, so ASSET_GROWTH and ACCRUALS are NOT negated.
   * fd-v1 rows must also hold, never null: mcap_unreliable (bool), mcap_fallback (bool: shares
     from the weighted diluted fallback), debt_assumed_zero (bool), sector_ff5 and sector_ff12
     (str). The sector is the last non-FALLBACK sector_events row effective on or before s and
     known strictly before s, else "UNKNOWN"; it is checked against PITData here.
     Financials keep their rows (this module excludes them). Other keys are ignored.
   * fdhist-v1 rows need the price factor keys only.
2. Variant panels. Sensitivities that change prices (protocol "changes_prices": df_void,
   dxc_frc_void, f17_yahoo) change price factors too: data/derived/panel-fd-v1-<variant id> must
   be a complete fd-v1 panel computed on factor_eval.adjust(data, variant)[0] (securities not
   named by the variant may be copied from the base panel).
3. Datasets: validation.pit_data.PITData (or any object with days, P, terminal, halts, S, prior,
   verified_ids, manifest, member(t, d), exclusion(t, d)) for sp500pit-v4 and sp500hist-v1.
   Prices are total return units; terminal {id: (settlement session, value)}.

Coverage (fd-08): universe_cohorts() and coverage_rule() give the U_EVAL intersection without
reading any return.
"""
import argparse
import bisect
import collections
import datetime as dt
import itertools
import json
import math
from pathlib import Path
import statistics as st

import duckdb

from factors.engine import ranks as percentile_ranks
from ingestion import security_master as sm
from ingestion.disk import ensure_disk
from ingestion.normalize import digest
from validation import fd_protocol, fd_registry, ranking_ic
from validation.inference import benjamini_hochberg, holm, inverse
from validation.pit_data import BENCHMARKS, FALLBACK, PITData

UNKNOWN = "UNKNOWN"
FINANCIAL = "Money"
FLAGS = ("mcap_unreliable", "mcap_fallback", "debt_assumed_zero")
SECTORS = ("sector_ff5", "sector_ff12")
OUT = Path("results/factor-discovery/factors")
CACHE = Path("derived/fd-forward-v1")  # under the data root


def day(text):
    return dt.date.fromisoformat(text)


# ---------------------------------------------------------------- data sensitivities

class View:
    """A dataset with some prices or terminal values replaced; the original is never changed."""

    def __init__(self, data):
        self.days, self.halts, self.S, self.prior = data.days, data.halts, data.S, data.prior
        self.verified_ids, self.manifest = data.verified_ids, data.manifest
        self.manifest_hash = getattr(data, "manifest_hash", None)
        self.member, self.exclusion = data.member, data.exclusion
        self.P, self.terminal = dict(data.P), dict(data.terminal)


def last_quote(prices, d):
    """The last quoted session on or before d."""
    known = [x for x in prices if x <= d]
    if not known:
        raise ValueError("No quote on or before " + str(d))
    return max(known)


def set_day_return(view, label, d, value):
    """Rescale the series from d on so that the return of d equals value."""
    prices = view.P.get(label, {})
    before = [x for x in prices if x < d]
    if d not in prices or not before:
        raise ValueError(f"Sensitivity event not in the data: {label} {d}")
    factor = prices[max(before)] * (1 + value) / prices[d]
    view.P[label] = {x: v * factor if x >= d else v for x, v in prices.items()}
    if label in view.terminal and view.terminal[label][0] >= d:
        view.terminal[label] = (view.terminal[label][0], view.terminal[label][1] * factor)


def terminal_of(view, label):
    if label not in view.terminal:
        raise ValueError("Sensitivity names a security without a settlement: " + label)
    return view.terminal[label]


def ended_series(view):
    """{id: last quoted session} of the series that stop before the data does."""
    out = {}
    for t, prices in view.P.items():
        if t not in BENCHMARKS and prices and max(prices) < view.days[-1]:
            out[t] = max(prices)
    return out


def adjust(data, variant):
    """(data view, universe options) of one sensitivity; variant None is the base."""
    options = dict(exclude_labels=frozenset(), exclude_flag=None, current_sector=False, changed=0)
    if variant is None:
        return data, options
    view, kind = View(data), variant["kind"]
    if kind in ("void_day", "day_return"):
        for event in variant["events"]:
            set_day_return(view, event[0], day(event[1]), 0.0 if kind == "void_day" else event[2])
        options["changed"] = len(variant["events"])
    elif kind == "settlement_zero":
        for label in variant["labels"]:
            view.terminal[label] = (terminal_of(view, label)[0], 0.0)
        options["changed"] = len(variant["labels"])
    elif kind == "terminal_return":
        skip = set(variant["verified"]) | set(variant["excluded_labels"])
        for t, (d, _) in data.terminal.items():
            if t not in skip:
                view.terminal[t] = (d, view.P[t][last_quote(view.P[t], d)] * (1 + variant["value"]))
                options["changed"] += 1
        for t, last in ended_series(view).items():
            if t not in skip and t not in data.terminal:
                following = view.days[bisect.bisect_right(view.days, last)]
                view.terminal[t] = (following, view.P[t][last] * (1 + variant["value"]))
                options["changed"] += 1
    elif kind == "contingent":
        for label, right in variant["rights"].items():
            d, value = terminal_of(view, label)
            view.terminal[label] = (d, value * (1 + right["contingent_usd"] / right["cash_usd"]))
        options["changed"] = len(variant["rights"])
    elif kind == "hist_delisting":
        for t, last in ended_series(view).items():
            quotes = [view.P[t][d] for d in sorted(view.P[t])][-variant["sessions"]:]
            if view.member(t, last) and quotes[-1] / max(quotes) - 1 < -variant["drop"]:
                d = view.terminal[t][0] if t in view.terminal else view.days[bisect.bisect_right(view.days, last)]
                view.terminal[t] = (d, quotes[-1] * (1 + variant["value"]))
                options["changed"] += 1
    elif kind == "current_sector":
        options["current_sector"] = True
    elif kind == "exclude":
        options["exclude_labels"] = frozenset(variant["labels"])
    elif kind == "exclude_flag":
        if variant["flag"] not in FLAGS:
            raise ValueError("Unknown flag: " + variant["flag"])
        options["exclude_flag"] = variant["flag"]
    else:
        raise ValueError("Unknown sensitivity kind: " + kind)
    return view, options


# ---------------------------------------------------------------- universes

def signal_dates(data, first, last=None):
    """[(index, date)] of the last session of every month with a next session."""
    days = data.days
    return [(i, d) for i, d in enumerate(days[:-1])
            if (days[i + 1].year, days[i + 1].month) != (d.year, d.month)
            and d >= first and (last is None or d <= last)]


def period_signals(data, protocol, sample):
    p = protocol["periods"]["historical" if sample == "hist" else "exploratory"]
    return signal_dates(data, day(p["first_signal"]), day(p["last_signal"]) if sample == "hist" else None)


def pit_sector(data, t, s, with_fallback=False):
    known = [r for r in data.S.get(t, ()) if r[0] <= s and r[1] < s and (with_fallback or r[0] != FALLBACK)]
    return (known[-1][2], known[-1][3]) if known else (UNKNOWN, UNKNOWN)


def universe_cohorts(data, panel, signals, options=None, hist=False):
    """U_PIT of every signal date with its panel row, and a count of every member left out."""
    options = options or adjust(data, None)[1]
    if not hist and data.verified_ids is None:
        raise ValueError("The primary dataset must carry verified identities")
    out = []
    for i, s in signals:
        names, excluded, replaced = {}, collections.Counter(), 0
        for t in sorted(data.prior):
            if not data.member(t, s):
                continue
            if data.exclusion(t, s):
                reason = "duplicate_class"
            elif t in options["exclude_labels"]:
                reason = "variant_excluded"
            elif not hist and t not in data.verified_ids:
                reason = "unverified_identity"
            elif t in data.terminal and data.terminal[t][0] <= s:
                reason = "terminal"
            elif s not in data.P.get(t, {}) or (t, s) in data.halts:
                reason = "no_price_or_halt"
            else:
                reason = None
            if reason:
                excluded[reason] += 1
                continue
            if (t, s) not in panel:
                raise ValueError(f"Panel has no row for member {t} at {s}")
            row = panel[(t, s)]
            if not hist:
                absent = [k for k in FLAGS + SECTORS if k not in row]
                if absent:
                    raise ValueError(f"Panel row {t} {s} lacks {', '.join(absent)}")
                if (row["sector_ff5"], row["sector_ff12"]) != pit_sector(data, t, s):
                    raise ValueError(f"Panel sector is not the point-in-time sector: {t} {s}")
                if options["exclude_flag"] and row[options["exclude_flag"]]:
                    excluded["variant_excluded_flag"] += 1
                    continue
                if options["current_sector"] and row["sector_ff12"] == UNKNOWN:
                    ff5, ff12 = pit_sector(data, t, s, with_fallback=True)
                    replaced += ff12 != UNKNOWN
                    row = dict(row, sector_ff5=ff5, sector_ff12=ff12)
            names[t] = dict(row, prior=data.prior[t])
        affected = replaced + excluded["variant_excluded"] + excluded["variant_excluded_flag"]
        out.append(dict(i=i, signal=s, entry=data.days[i + 1], names=names, excluded=excluded, affected=affected))
    return out


def known_non_financial(row):
    return row["sector_ff12"] not in (UNKNOWN, FINANCIAL)


def in_u_eval(row, factors, required):
    return (known_non_financial(row) and not row["mcap_unreliable"]
            and all(factors[k]["name"] in row for k in required))


def in_universe(row, fid, universe, protocol):
    factors = protocol["factors"]
    meta = factors[fid]
    if meta["name"] not in row:
        return False
    if universe == "HIST":
        return meta["kind"] == "price"
    if universe == "U_PIT_ALL":
        if meta["kind"] != "price":
            raise ValueError("U_PIT_ALL is for price factors")
        return True
    required = protocol["universes"]["required_factors"]
    if universe == "U_UNSEEN":
        return not row["prior"] and in_universe(row, fid, primary_universe(fid, protocol), protocol)
    if universe == "U_EVAL":
        return in_u_eval(row, factors, required)
    if universe == "U_OWN":
        return meta["kind"] == "price" or (known_non_financial(row)
                                          and not (meta["uses_mcap"] and row["mcap_unreliable"]))
    raise ValueError("Unknown universe: " + universe)


def primary_universe(fid, protocol):
    f = protocol["factors"][fid]
    return "U_OWN" if f["role"] == "primary" and fid not in protocol["universes"]["required_factors"] else "U_EVAL"


def coverage_rule(cohorts, factors, candidates, minimum=250):
    """The pre-freeze U_EVAL intersection: drop the least covered factor until the mean size is enough."""
    required = list(candidates)
    base = [[row for row in c["names"].values() if known_non_financial(row) and not row["mcap_unreliable"]]
            for c in cohorts]
    coverage = {k: st.mean(sum(factors[k]["name"] in r for r in rows) for rows in base) for k in required}
    history = []
    while required:
        size = st.mean(sum(all(factors[k]["name"] in r for k in required) for r in rows) for rows in base)
        history.append(dict(factors=len(required), mean_u_eval=size))
        if size >= minimum:
            break
        worst = min(required, key=lambda k: (coverage[k], k))
        history[-1]["dropped"] = worst
        required.remove(worst)
    return dict(required_factors=required, dropped_factors=[k for k in candidates if k not in required],
                coverage=coverage, history=history)


# ---------------------------------------------------------------- forward returns

def require_guard(frozen, data):
    """Technical guard: returns of non-synthetic data are only computed under a frozen protocol."""
    if data.manifest.get("kind") != "synthetic" and not isinstance(frozen, fd_protocol.Frozen):
        raise fd_protocol.NotFrozen("Refusing to compute forward returns without a frozen protocol")


def horizon_end(days, entry, horizon, period):
    """End session of a cohort, or None when the data or the period does not cover the horizon."""
    end = bisect.bisect_left(days, ranking_ic.add_months(entry, horizon))
    if end == len(days):
        return None
    end = days[end]
    if "horizon_end_before" in period and not end < day(period["horizon_end_before"]):
        return None
    if "horizon_end_on_or_before" in period and not end <= day(period["horizon_end_on_or_before"]):
        return None
    return end


def forward_table(data, cohorts, horizons, period, frozen=None, cache_dir=None, key=None):
    """{(id, entry, horizon): (return or None, status)} for every U_PIT name; optionally cached."""
    require_guard(frozen, data)
    path = None
    if cache_dir is not None:
        path = Path(cache_dir) / (fd_registry.canonical_sha(key) + ".parquet")
        if path.exists():
            if digest(path) != path.with_suffix(".sha256").read_text().strip():
                raise ValueError("Forward return cache integrity failure: " + str(path))
            con = duckdb.connect()
            rows = con.execute("SELECT security_id, entry_date, horizon, ret, status FROM read_parquet(?)",
                               [str(path)]).fetchall()
            con.close()
            return {(t, e, h): (r, status) for t, e, h, r, status in rows}
    out = {}
    for c in cohorts:
        for h in horizons:
            if horizon_end(data.days, c["entry"], h, period) is None:
                continue
            for t in c["names"]:
                out[(t, c["entry"], h)] = ranking_ic.forward_return(
                    data.days, data.P.get(t, {}), data.terminal.get(t), c["entry"], h)
    if path is not None:
        ensure_disk(path, 50 * 1024**2)
        path.parent.mkdir(parents=True, exist_ok=True)
        schema = [("security_id", "VARCHAR"), ("entry_date", "DATE"), ("horizon", "INTEGER"), ("ret", "DOUBLE"),
                  ("status", "VARCHAR")]
        sm.parquet(path, schema, [dict(security_id=t, entry_date=e, horizon=h, ret=r, status=status)
                                  for (t, e, h), (r, status) in sorted(out.items())])
        path.with_suffix(".sha256").write_text(digest(path) + "\n")
    return out


# ---------------------------------------------------------------- cells

def cohort_series(cohorts, forward, data, period, horizon, scorer, min_names, min_sector_names):
    """Per signal date results of one score; scorer(cohort) -> {id: signed score}."""
    series, statuses, counts = [], collections.Counter(), collections.Counter()
    for c in cohorts:
        if horizon_end(data.days, c["entry"], horizon, period) is None:
            counts["horizon_beyond_period"] += 1
            continue
        scores, returns = scorer(c), {}
        for t in scores:
            value, status = forward[(t, c["entry"], horizon)]
            statuses[status] += 1
            if value is not None:
                returns[t] = value
        scored = {t: scores[t] for t in returns}
        names = sorted(scored)
        ic = ranking_ic.spearman([scored[t] for t in names], [returns[t] for t in names]) \
            if len(names) >= min_names else None
        if ic is None:
            counts["too_few_names_or_constant"] += 1
            continue
        quintile = ranking_ic.buckets(scored, returns, 5)
        universe = st.mean(returns[t] for t in names)
        groups = collections.defaultdict(list)
        for t in names:
            groups[c["names"][t].get("sector_ff5", UNKNOWN)].append(t)
        sectors = {}
        for sector, members in groups.items():
            if sector != UNKNOWN and len(members) >= min_sector_names:
                value = ranking_ic.spearman([scored[t] for t in members], [returns[t] for t in members])
                if value is not None:
                    sectors[sector] = value
        series.append(dict(signal=c["signal"], entry=c["entry"], names=len(names), ic=ic, quintiles=quintile,
                           deciles=ranking_ic.buckets(scored, returns, 10), universe=universe,
                           q1_u=quintile[0] - universe, q1_q5=quintile[0] - quintile[4],
                           monotonicity=ranking_ic.monotonicity(quintile), sectors=sectors))
    return series, dict(statuses), dict(counts)


def monotonic_relation(series, trials, mean_block, seed):
    """Patton-Timmermann: smallest adjacent quintile difference and its bootstrap p (descriptive)."""
    rows = [r["quintiles"] for r in series if None not in r["quintiles"]]
    if len(rows) < 2 or not trials:
        return None
    differences = [[row[k] - row[k + 1] for row in rows] for k in range(4)]
    means = [st.mean(d) for d in differences]
    boot = [ranking_ic.bootstrap_means(d, trials, mean_block, seed) for d in differences]
    observed = min(means)
    exceed = sum(min(boot[k][b] - means[k] for k in range(4)) >= observed for b in range(trials))
    return dict(statistic=observed, p=(1 + exceed) / (trials + 1))


def cell_stats(series, horizon, protocol, two_sided, full=True, sample="exploratory"):
    """Aggregates of a cohort series. Every return is already in the direction of the score."""
    spec = protocol["statistics"]
    boot = spec["bootstrap"]
    if spec["p_reference"]["distribution"] != "student_t" or spec["hac"]["estimator"] != "hansen_hodrick":
        raise ValueError("Unknown HAC estimator or p-value reference distribution")
    trials = boot["trials"] if full else 0
    ics = [r["ic"] for r in series]
    ic = ranking_ic.ic_inference(ics, horizon, boot["mean_block"], trials, boot["seed"])

    def average(values):
        values = [v for v in values if v is not None]
        return st.mean(values) if values else None

    def pct(values):
        value = average(values)
        return None if value is None else 100 * value

    q1 = pct(r["q1_u"] for r in series)
    subperiods = []
    for first, last in protocol["periods"]["exploratory"]["subperiods"] if sample == "exploratory" else []:
        inside = [r["ic"] for r in series if day(first) <= r["signal"] <= day(last)]
        subperiods.append(dict(first=first, last=last, cohorts=len(inside), ic=average(inside)))
    sectors = collections.defaultdict(list)
    for r in series:
        for k, v in r["sectors"].items():
            sectors[k].append(v)
    sectors = {k: dict(cohorts=len(v), ic=st.mean(v)) for k, v in sorted(sectors.items())}
    spaced = [r["ic"] for r in series if (r["entry"].year * 12 + r["entry"].month - 1) % horizon == 0]
    return dict(
        horizon=horizon, cohorts=len(series), mean_names=average(r["names"] for r in series), ic=ic,
        p=ic["hac"]["p_two_sided" if two_sided else "p_one_sided"], two_sided=two_sided,
        quintile_return_pct=[pct(r["quintiles"][k] for r in series) for k in range(5)],
        decile_return_pct=[pct(r["deciles"][k] for r in series) for k in range(10)],
        universe_return_pct=pct(r["universe"] for r in series),
        q1_minus_universe_pp=q1,
        q1_excess_pp_year=None if q1 is None else q1 * 12 / horizon,
        q1_minus_q5_pp=pct(r["q1_q5"] for r in series),
        monotonicity=average(r["monotonicity"] for r in series),
        monotonic_relation=monotonic_relation(series, trials, boot["mean_block"], boot["seed"]),
        non_overlapping=ranking_ic.mean_t(spaced),
        subperiods=subperiods, sectors=sectors,
        sector_positive_share=sum(v["ic"] > 0 for v in sectors.values()) / len(sectors) if sectors else None,
        series=[[r["signal"].isoformat(), r["ic"]] for r in series])


class Sample:
    """Cohorts and forward returns of one dataset under one sensitivity."""

    def __init__(self, data, panel, protocol, variant=None, hist=False, frozen=None, cache_dir=None):
        name = "hist" if hist else "primary"
        mine = variant if variant and variant.get("sample", "primary") == name else None
        self.data, self.options = adjust(data, mine)
        self.hist, self.protocol = hist, protocol
        self.period = protocol["periods"]["historical" if hist else "exploratory"]
        signals = period_signals(self.data, protocol, name)
        self.cohorts = universe_cohorts(self.data, panel, signals, self.options, hist)
        # Price and terminal variants count events or securities; universe variants member-dates.
        self.options["changed"] += sum(c["affected"] for c in self.cohorts)
        horizons = [protocol["primary_horizon"]] if hist else (
            protocol["horizons_months"] if mine is None
            else sorted({protocol["primary_horizon"], *protocol["gates"]["consistency_horizons"]}))
        key = dict(manifest=self.data.manifest_hash, variant=mine, horizons=horizons, period=self.period,
                   code=frozen.code if frozen else None,
                   names=fd_registry.canonical_sha([[c["entry"], sorted(c["names"])] for c in self.cohorts]))
        self.forward = forward_table(self.data, self.cohorts, horizons, self.period, frozen, cache_dir, key)

    def cell(self, scorer, horizon, two_sided=False, full=True):
        spec = self.protocol["statistics"]
        series, statuses, counts = cohort_series(
            self.cohorts, self.forward, self.data, self.period, horizon, scorer,
            spec["min_names_per_cohort"], spec["min_names_per_sector"])
        out = cell_stats(series, horizon, self.protocol, two_sided, full, "hist" if self.hist else "exploratory")
        excluded = sum((c["excluded"] for c in self.cohorts), collections.Counter())
        out.update(forward_status=statuses, cohort_counts=counts,
                   excluded_member_dates=dict(sorted(excluded.items())))
        return out


def factor_scorer(fid, universe, direction, protocol):
    name = protocol["factors"][fid]["name"]

    def score(c):
        return {t: direction * row[name] for t, row in c["names"].items() if in_universe(row, fid, universe, protocol)}

    return score


def blend_scorer(weights, directions, protocol):
    """Weighted percentile ranks in U_EVAL of the names holding every component."""
    factors = protocol["factors"]
    required = protocol["universes"]["required_factors"]

    def score(c):
        rows = {t: r for t, r in c["names"].items()
                if in_u_eval(r, factors, required) and all(factors[k]["name"] in r for k in weights)}
        ranked = {k: percentile_ranks({t: directions[k] * r[factors[k]["name"]] for t, r in rows.items()})
                  for k in weights}
        return {t: sum(w * ranked[k][t] for k, w in weights.items()) for t in rows}

    return score


# ---------------------------------------------------------------- families, gates, decision

def family_adjust(pvalues):
    """{id: p, holm, bh}; a test without a p-value stays in the family with p = 1."""
    filled = {k: 1.0 if p is None else p for k, p in pvalues.items()}
    h, b = holm(filled), benjamini_hochberg(filled)
    return {k: dict(p=pvalues[k], holm=h[k], bh=b[k]) for k in pvalues}


def above(value, threshold):
    return value is not None and value > threshold


def at_least(value, threshold):
    return value is not None and value >= threshold


def gates(meta, values, protocol):
    """The nine promotion gates and the indication rule of one primary factor (pure).

    values: ic, p, bh (6M, signed so that the registered direction is positive), ic_consistency
    [3M, 12M], subperiod_ic [..], q1_excess_pp_year, unseen_ic, unseen_q1_excess_pp, hist_ic, promotable.
    """
    g, rule = protocol["gates"], protocol["decision"]["indication"]
    price = meta["kind"] == "price"
    positive = sum(above(v, 0) for v in values["subperiod_ic"])
    result = dict(
        g1_sign=above(values["ic"], 0),
        g2_bh=values["p"] is not None and values["bh"] <= g["bh_q"],
        g3_min_ic=at_least(values["ic"], g["min_ic"]),
        g4_horizons=all(above(v, 0) for v in values["ic_consistency"]),
        g5_subperiods=positive >= g["min_subperiods"],
        g6_q1_excess=at_least(values["q1_excess_pp_year"], g["min_q1_excess_pp_year"]),
        g7_unseen=above(values["unseen_ic"], 0),
        g8_hist=above(values["hist_ic"], 0) if price else None,
        g9_exposed=above(values["unseen_q1_excess_pp"], 0)
        if meta["previously_exposed"] and g["exposed_requires_positive_unseen_q1_excess"] else None)
    promoted = values["promotable"] and all(v is not False for v in result.values())
    indication = bool(
        values["promotable"] and above(values["ic"], 0) and values["ic"] >= rule["min_ic"]
        and values["p"] is not None and values["p"] <= rule["max_p"]
        and at_least(values["q1_excess_pp_year"], rule["min_q1_excess_pp_year"])
        and positive >= rule["min_subperiods"] and above(values["unseen_ic"], 0)
        and (not price or above(values["hist_ic"], 0)))
    return dict(gates=result, promoted=promoted, indication=indication,
                abandoned=not all(result[k] for k in g["abandoned_if_fails"]))


def decide(base, variants, protocol, post_hoc=False):
    """GO / HOLD / STOP from {factor: {promoted, indication}} of the base and of every sensitivity."""
    members = protocol["families"][protocol["decision"]["family"]]["members"]
    mandatory = [v["id"] for v in protocol["sensitivities"]]
    missing = [v for v in mandatory if v not in variants]
    if missing:
        raise ValueError("Mandatory sensitivities not evaluated: " + ", ".join(missing))
    promoted = [f for f in members if base[f]["promoted"]]
    lost = {f: [v for v in mandatory if not variants[v][f]["promoted"]] for f in promoted}
    robust = [f for f in promoted if not lost[f]]
    indications = [f for f in members if base[f]["indication"]]
    families = sorted({protocol["factors"][f]["family"] for f in indications})
    if post_hoc:
        decision, promoted, robust = None, [], []
    elif robust:
        decision = "GO"
    elif promoted or len(families) >= protocol["decision"]["min_families"]:
        decision = "HOLD"
    else:
        decision = "STOP"
    return dict(decision=decision, post_hoc=post_hoc, promoted=promoted, robust_promoted=robust,
                fragile_promoted={f: v for f, v in lost.items() if v and not post_hoc},
                indications=indications, indication_families=families)


def evaluate_family(sample, hist, protocol, directions=None, full=False):
    """Gate inputs, family adjustment and gates of every primary factor under one sensitivity.

    directions None determines the direction of two-sided factors (base run only).
    """
    factors = protocol["factors"]
    primary = protocol["families"]["F_P"]["members"]
    horizon = protocol["primary_horizon"]
    rule = protocol["universes"]["dropped_factor_rule"]
    if rule not in ("u_own_not_promotable", "u_own_primary"):
        raise ValueError("Unknown dropped factor rule: " + rule)
    fixed = directions is not None
    directions = dict(directions or {})
    values, cells = {}, {}
    for fid in primary:
        meta = factors[fid]
        two_sided = meta["sign"] == 0
        universe = primary_universe(fid, protocol)

        def cell(where, h, source=sample, with_bootstrap=full):
            label = f"{fid}|{where}|{h}"
            cells[label] = source.cell(factor_scorer(fid, where, directions[fid], protocol), h, two_sided,
                                       with_bootstrap)
            return cells[label]

        if not fixed:
            directions[fid] = meta["sign"] or 1
        main = cell(universe, horizon)
        if two_sided and not fixed and above(-(main["ic"]["mean"] or 0), 0):
            directions[fid] = -1
            main = cell(universe, horizon)
        consistency = [cell(universe, h) for h in protocol["gates"]["consistency_horizons"]]
        unseen = cell("U_UNSEEN", horizon)
        past = cell("HIST", horizon, hist) if meta["kind"] == "price" else None
        values[fid] = dict(
            ic=main["ic"]["mean"], p=main["p"], direction=directions[fid], universe=universe,
            ic_consistency=[c["ic"]["mean"] for c in consistency],
            subperiod_ic=[s["ic"] for s in main["subperiods"]],
            q1_excess_pp_year=main["q1_excess_pp_year"],
            unseen_ic=unseen["ic"]["mean"], unseen_q1_excess_pp=unseen["q1_minus_universe_pp"],
            hist_ic=past["ic"]["mean"] if past else None,
            promotable=universe == "U_EVAL" or rule == "u_own_primary")
    # A factor that may not be promoted must not loosen the correction of the others.
    family = family_adjust({f: values[f]["p"] if values[f]["promotable"] else None for f in primary})
    for fid in primary:
        values[fid].update(holm=family[fid]["holm"], bh=family[fid]["bh"])
        values[fid].update(gates(factors[fid], values[fid], protocol))
        values[fid]["strong"] = values[fid]["promotable"] and values[fid]["holm"] <= protocol["families"]["F_P"]["holm_alpha"]
        values[fid]["promising"] = values[fid]["promotable"] and values[fid]["bh"] <= protocol["families"]["F_P"]["bh_q"]
    return values, cells, directions


# ---------------------------------------------------------------- redundancy and Fama-MacBeth

def regression(y, columns):
    """OLS coefficients with intercept of one cross section."""
    x = [[1.0] + [c[i] for c in columns] for i in range(len(y))]
    k = len(columns) + 1
    cross = inverse([[math.fsum(r[a] * r[b] for r in x) for b in range(k)] for a in range(k)])
    moments = [math.fsum(r[a] * v for r, v in zip(x, y)) for a in range(k)]
    return [math.fsum(cross[a][b] * moments[b] for b in range(k)) for a in range(k)]


def fama_macbeth(sample, ids, directions, horizon):
    """Per cohort regression of the return on percentile ranks in U_EVAL; HAC t of the mean slopes."""
    protocol = sample.protocol
    factors, required = protocol["factors"], protocol["universes"]["required_factors"]
    slopes = [[] for _ in ids]
    for c in sample.cohorts:
        if horizon_end(sample.data.days, c["entry"], horizon, sample.period) is None:
            continue
        rows = {t: r for t, r in c["names"].items()
                if in_u_eval(r, factors, required) and all(factors[k]["name"] in r for k in ids)
                and sample.forward[(t, c["entry"], horizon)][0] is not None}
        if len(rows) < protocol["statistics"]["min_names_per_cohort"]:
            continue
        names = sorted(rows)
        ranked = [percentile_ranks({t: directions[k] * rows[t][factors[k]["name"]] for t in names}) for k in ids]
        try:
            beta = regression([sample.forward[(t, c["entry"], horizon)][0] for t in names],
                              [[r[t] for t in names] for r in ranked])
        except ValueError:  # collinear ranks
            continue
        for values, b in zip(slopes, beta[1:]):
            values.append(b)
    return dict(factors=ids, horizon=horizon, cohorts=len(slopes[0]),
                slopes={k: dict(mean_pp=100 * st.mean(v) if v else None, **ranking_ic.hac_mean(v, horizon))
                        for k, v in zip(ids, slopes)})


def correlation(a, b):
    if len(a) < 3 or len(set(a)) < 2 or len(set(b)) < 2:
        return None
    return st.correlation(a, b)


def redundancy(sample, cells, directions, protocol):
    factors, required = protocol["factors"], protocol["universes"]["required_factors"]
    primary = protocol["families"]["F_P"]["members"]
    horizon = protocol["primary_horizon"]
    pairs = []
    for a, b in itertools.combinations(primary, 2):
        values = []
        for c in sample.cohorts:
            rows = [r for r in c["names"].values() if in_u_eval(r, factors, required)
                    and factors[a]["name"] in r and factors[b]["name"] in r]
            value = ranking_ic.spearman([directions[a] * r[factors[a]["name"]] for r in rows],
                                        [directions[b] * r[factors[b]["name"]] for r in rows])
            if value is not None:
                values.append(value)
        x, y = (dict(cells[f"{k}|{primary_universe(k, protocol)}|{horizon}"]["series"]) for k in (a, b))
        common = sorted(set(x) & set(y))
        pairs.append(dict(
            a=a, b=b, mean_spearman=st.mean(values) if values else None,
            ic_series_correlation=correlation([x[d] for d in common], [y[d] for d in common]),
            fama_macbeth=fama_macbeth(sample, [a, b], directions, horizon)))
    return pairs


def cfo_momentum(sample, cells, directions, protocol):
    """Descriptive only: does CFO growth add to momentum? Never enters the decision."""
    spec = protocol["cfo_momentum"]
    horizon = spec["horizon"]
    momentum = spec["factors"][0]
    base = dict(sample.cell(factor_scorer(momentum, "U_EVAL", directions[momentum], protocol), horizon)["series"])
    blends = {}
    for name, weights in spec["blends"].items():
        cell = cells[f"{name}|U_EVAL|{horizon}"]
        diff = [v - base[d] for d, v in cell["series"] if d in base]
        blends[name] = dict(weights=weights, ic=cell["ic"], q1_excess_pp_year=cell["q1_excess_pp_year"],
                            ic_minus_momentum=ranking_ic.ic_inference(
                                diff, horizon, protocol["statistics"]["bootstrap"]["mean_block"],
                                protocol["statistics"]["bootstrap"]["trials"],
                                protocol["statistics"]["bootstrap"]["seed"]) if diff else None)
    return dict(role=spec["role"], blends=blends,
                fama_macbeth=fama_macbeth(sample, spec["factors"], directions, horizon))


# ---------------------------------------------------------------- the whole stage

def check_panel(panel, protocol, hist=False):
    present = set()
    for row in panel.values():
        present.update(row)
    absent = [f["name"] for f in protocol["factors"].values()
              if f["name"] not in present and (not hist or (f["role"] == "primary" and f["kind"] == "price"))]
    if absent:
        raise ValueError("Panel never has a value for: " + ", ".join(absent))


def evaluate(data, panel, hist_data, hist_panel, protocol, variant_panels, frozen=None, cache_dir=None,
             log=lambda text: None):
    """Everything of fd-11 for one frozen protocol; no file is written but the forward cache."""
    require_guard(frozen, data)
    require_guard(frozen, hist_data)
    check_panel(panel, protocol)
    check_panel(hist_panel, protocol, hist=True)
    needed = [v["id"] for v in protocol["sensitivities"] if v.get("changes_prices")]
    missing = [v for v in needed if v not in variant_panels]
    if missing:
        raise ValueError("Missing variant panels: " + ", ".join(missing))
    log("base")
    sample = Sample(data, panel, protocol, frozen=frozen, cache_dir=cache_dir)
    hist = Sample(hist_data, hist_panel, protocol, hist=True, frozen=frozen, cache_dir=cache_dir)
    base, cells, directions = evaluate_family(sample, hist, protocol, full=True)
    secondary = protocol["families"]["F_S"]["members"]
    for fid in list(secondary) + list(protocol["cfo_momentum"]["blends"]):
        directions.setdefault(fid, protocol["factors"].get(fid, {}).get("sign", 1))
    for c in protocol["cells"]:
        if c["id"] in cells:
            continue
        fid = c["factor"]
        if fid in protocol["cfo_momentum"]["blends"]:
            scorer, two_sided = blend_scorer(protocol["cfo_momentum"]["blends"][fid], directions, protocol), False
        else:
            two_sided = protocol["factors"][fid]["sign"] == 0
            scorer = factor_scorer(fid, c["universe"], directions[fid], protocol)
        cells[c["id"]] = (hist if c["universe"] == "HIST" else sample).cell(scorer, c["horizon"], two_sided)
    declared = {c["id"] for c in protocol["cells"]}
    cells = {k: v for k, v in cells.items() if k in declared}
    horizon = protocol["primary_horizon"]
    family_s = family_adjust({f: cells[f"{f}|U_EVAL|{horizon}"]["p"] for f in secondary})
    for fid in secondary:
        family_s[fid].update(ic=cells[f"{fid}|U_EVAL|{horizon}"]["ic"]["mean"], promoted=False,
                             strong=family_s[fid]["holm"] <= protocol["families"]["F_S"]["holm_alpha"],
                             promising=family_s[fid]["bh"] <= protocol["families"]["F_S"]["bh_q"])
    variants, changed = {}, {}
    for variant in protocol["sensitivities"]:
        log(variant["id"])
        in_hist = variant.get("sample") == "hist"
        mine = sample if in_hist else Sample(data, variant_panels.get(variant["id"], panel), protocol, variant,
                                             frozen=frozen, cache_dir=cache_dir)
        past = Sample(hist_data, hist_panel, protocol, variant, hist=True, frozen=frozen,
                      cache_dir=cache_dir) if in_hist else hist
        variants[variant["id"]] = evaluate_family(mine, past, protocol, directions)[0]
        changed[variant["id"]] = (past if in_hist else mine).options["changed"]
    log("redundancy")
    decision = decide(base, variants, protocol, bool(frozen and frozen.post_hoc))
    decision.update(factors=base, sensitivities=variants, sensitivity_changes=changed)
    return dict(primary=dict(factors=base), secondary=dict(factors=family_s), cells=dict(cells=cells),
                redundancy=dict(pairs=redundancy(sample, cells, directions, protocol),
                                cfo_momentum=cfo_momentum(sample, cells, directions, protocol)),
                decision=decision)


def register(root, results, protocol, header, files, forced):
    common = dict(protocol_sha=header["protocol_sha"], run_id=header["run_id"], state="done",
                  commit=header["commit"], forced_reason=forced)
    entries = []
    for c in protocol["cells"]:
        fid = c["factor"]
        role = protocol["factors"].get(fid, {}).get("role")
        entries.append(dict(common, kind="factor_cell", family={"primary": "F_P", "secondary": "F_S"}.get(role, "F_C"),
                            config=c, result_file=files["cells"][0], result_sha=files["cells"][1]))
    for v in protocol["sensitivities"]:
        entries.append(dict(common, kind="sensitivity", family="F_P", config=v,
                            result_file=files["decision"][0], result_sha=files["decision"][1]))
    fd_registry.append(root, entries, protocol["budgets"])


def run(root=".", data_root="data", force=None, log=print):
    """Stage "factors" on the frozen data, with registry and checkpoint."""
    root, data_root = Path(root), Path(data_root)
    frozen = fd_protocol.require_frozen(root, data_root)
    protocol = frozen.protocol
    config = dict(stage="factors", protocol_sha=frozen.sha, code=frozen.code, data=frozen.data)
    entries = fd_registry.load(root)
    if fd_registry.done(entries, fd_registry.canonical_sha(config)) and not force:
        raise SystemExit("This configuration is already done; --force REASON to run it again")
    planned = {fd_registry.canonical_sha(c) for c in protocol["cells"]}
    if len(fd_registry.used(entries, "factor_cell") | planned) > protocol["budgets"]["factor_cell"]:
        raise SystemExit("The factor cell budget would be exceeded")
    checkpoint = fd_registry.Checkpoint(data_root, config, frozen.sha, frozen.commit, frozen.data,
                                        protocol["seed"], force)
    header = dict(protocol_sha=frozen.sha, run_id=checkpoint.run_id, commit=frozen.commit, data=frozen.data)
    summary = dict(kind="factor_run", family="F_P", config=config, protocol_sha=frozen.sha,
                   run_id=checkpoint.run_id, commit=frozen.commit, forced_reason=force)
    try:
        from factors import panel as panels  # the fd feature sets arrive with the panel phase
        paths = protocol["data_paths"]
        data = PITData(data_root / paths["pit"], cfo_fallback=True)
        hist = PITData(data_root / paths["hist"], cfo_fallback=True)
        sets = protocol["panel_feature_sets"]
        panel = panels.read(data_root / paths["panel"], feature_set=sets["panel"])
        hist_panel = panels.read(data_root / paths["panel_hist"], feature_set=sets["panel_hist"])
        variant_panels = {k.split(":", 1)[1]: panels.read(data_root / v, feature_set=sets["panel"])
                          for k, v in paths.items() if k.startswith("panel:")}
        results = evaluate(data, panel, hist, hist_panel, protocol, variant_panels, frozen, data_root / CACHE, log)
        (root / OUT).mkdir(parents=True, exist_ok=True)
        files = {}
        for name, value in results.items():
            path = root / OUT / (name + ".json")
            path.write_text(json.dumps(dict(header, **value), indent=1, default=str, allow_nan=False) + "\n")
            files[name] = (str(OUT / path.name), digest(path))
        register(root, results, protocol, header, files, force)
        fd_registry.append(root, [dict(summary, state="done", result_file=files["decision"][0],
                                       result_sha=files["decision"][1])])
        checkpoint.write("done", results={k: v[1] for k, v in files.items()},
                         decision=results["decision"]["decision"])
    except BaseException as error:
        fd_registry.append(root, [dict(summary, state="failed")])
        checkpoint.write("failed", error=f"{type(error).__name__}: {error}")
        raise
    return results["decision"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stage", choices=["factors"], required=True)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--force", metavar="REASON")
    a = p.parse_args()
    decision = run(".", a.data_root, a.force)
    print(json.dumps({k: decision[k] for k in ("decision", "promoted", "robust_promoted", "indications")}, indent=2))


if __name__ == "__main__":
    main()
