"""Phase 7: attribution ladder from the legacy engine to the corrected rules (protocol v3).

    python -m validation.attribution

A configuration is the set of ladder steps applied to the legacy rules (A0 is the empty set).
Every configuration runs the same factor formulas, ranking and simulator; a step changes one
input or one rule. Three passes: cumulative in the frozen order, one at a time from A0 and
cumulative in reverse order. S09 has its own ladder on its 150-name universe.

Definitions the protocol leaves open, fixed before the first run of this module:
- A step is one switch, so every step is defined from A0 on its own: a universe step uses
  Yahoo prices for the frozen 34 names (as A0) and sp500-data for the others, which have no
  Yahoo series, until A1 is applied.
- A universe step (A8, A9) brings the security master identity, its duplicate share class
  rule and the facts, membership, halts and settlements of the PIT dataset. Until A5, names
  outside the frozen cohort use their current SIC.
- A4 is the corrected signal rule (membership disclosed before the signal date, price and no
  halt at it, no execution-day information) and leaves an untradable order in cash.
- A9 and A8 are two levels of one universe setting; A9 contains A8.
- The A1 spin-off part (corporate actions) is A0 with the Yahoo returns of the spin-off dates
  replaced by sp500-data returns.
Trades and daily NAV stay in data/runs; only aggregates are written to results/. No network.
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform

import duckdb

from backtesting import corrected, engine
from backtesting.run import PROTOCOL, git_state, require_clean, write_json
from factors import panel
from factors.engine import CFO_FALLBACK, KEYS, TAGS, Data, components, feature, primary_first
from ingestion import successors
from ingestion.normalize import COHORT, digest
from strategies import qarp
from strategies.ranking import ELIGIBILITY, SPECS, plan
from validation import qarp_replication as qr
from validation.pit_build import hash_sample, next_session
from validation.pit_data import FALLBACK, PITData

STEPS = tuple(f"A{i}" for i in range(1, 12))
S09_STEPS = tuple(s for s in STEPS if s != "A9")
SPIN = "A1spin"
STEP_LABELS = {
    "A1": "sp500-data adj_close instead of Yahoo", "A2": "filed < s", "A3": "acceptance-time rule",
    "A4": "signal-date-only eligibility", "A5": "point-in-time SIC", "A6": "exact fees",
    "A7": "known exits and settlements", "A8": "universe U150 complete", "A9": "universe U_PIT",
    "A10": "v3 identity overrides and successor linking", "A11": "operating cash flow fallback tag"}
CATEGORIES = {
    "data_coverage": ("A1", "A10"), "availability_timing": ("A2", "A3"), "rebalancing_eligibility": ("A4",),
    "sector_formula_inputs": ("A5", "A11"), "costs": ("A6",), "corporate_actions_delisting": ("A7",),
    "company_selection": ("A8", "A9")}
DELTAS = ("cagr_pct", "total_return_pct", "max_drawdown_pct", "sharpe", "final_nav")
STRATEGIES = ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S10", "S11", "EqualWeight", "SPY", "QQQ")
BENCHMARKS = ("SPY", "QQQ")
WINDOWS = {"R": ("2013-01-01", "2025-12-31"), "Y26N": ("2026-01-01", "2026-11-30"), "Y26R": ("2026-01-01", None)}
FEE = 0.001
FIRST = dt.date(2013, 1, 1)
# Steps that change what a signal contains; the others only change how it is traded.
SIGNAL_STEPS = frozenset({SPIN, "A1", "A2", "A3", "A4", "A5", "A8", "A9", "A10", "A11"})
S09_MODELS = {"S09": ("QARP4", 10), "S09-EqualWeight": ("EqualWeight", 0)}
# Datasets of the linked identity (A10, A11). Versions share the protocol v3 rules; "v3" adds the
# predecessor documents downloaded after the first ladder run, which used LINKED version "v2".
LINKED = dict(pit="v3", derived="security-master-v3", facts="sec-universe-v2-r13",
              master="coverage/dataset-v3/security_master.csv")
SOURCES = ("validation/attribution.py", "backtesting/engine.py", "backtesting/corrected.py", "factors/engine.py",
           "strategies/ranking.py", "strategies/qarp.py", "validation/qarp_replication.py", "validation/pit_data.py")
DEVIATIONS = [
    "Data reconstructed; the original inputs were not retained.",
    "Operating cash flow fallback (A11): continuing operations excludes discontinued operating cash flow; of 4202 "
    "periods filled only by the fallback tag, 900 also report discontinued operating cash flow. Kept as frozen; the "
    "primary_tag_only sensitivity is the A10 cumulative configuration.",
    "A3 dates legacy facts by the acceptance date of the PIT build, or the next session after filing.",
]


def config(*steps):
    return frozenset(steps)


def name_of(cfg):
    return "+".join(sorted(cfg, key=lambda s: (s != SPIN, int(s[1:]) if s != SPIN else 0))) or "A0"


def configurations(steps, spin=True):
    """Every distinct configuration of the three passes."""
    out = {config()}
    for k in range(1, len(steps) + 1):
        out.add(config(*steps[:k]))
        out.add(config(*steps[-k:]))
        out.add(config(steps[k - 1]))
    if spin:
        out.add(config(SPIN))
    return sorted(out, key=lambda c: (len(c), name_of(c)))


def passes(values, steps):
    """Deltas of the three passes, interactions and categories.

    values {configuration: {metric: number}}. A category is the sum of its steps; the A1 spin-off
    part moves from data coverage to corporate actions in the passes that start from A0.
    """
    base, final = values[config()], values[config(*steps)]

    def delta(a, b):
        return {k: values[b][k] - values[a][k] for k in DELTAS}

    total = delta(config(), config(*steps))
    cumulative = {s: delta(config(*steps[:i]), config(*steps[:i + 1])) for i, s in enumerate(steps)}
    one = {s: delta(config(), config(s)) for s in steps}
    backwards = steps[::-1]
    reverse = {s: delta(config(*backwards[:i]), config(*backwards[:i + 1])) for i, s in enumerate(backwards)}
    interactions = {k: total[k] - sum(d[k] for d in one.values()) for k in DELTAS}
    spin = delta(config(), config(SPIN)) if config(SPIN) in values else None

    def categories(deltas, split):
        out = {c: {k: sum(deltas[s][k] for s in members if s in deltas) for k in DELTAS}
               for c, members in CATEGORIES.items()}
        if split and spin:
            for k in DELTAS:
                out["data_coverage"][k] -= spin[k]
                out["corporate_actions_delisting"][k] += spin[k]
        return out

    grouped = {"cumulative": categories(cumulative, True), "one_at_a_time": categories(one, True),
               "reverse": categories(reverse, False)}
    share = {c: None if abs(total["cagr_pct"]) < 1e-9 else 100 * v["cagr_pct"] / total["cagr_pct"]
             for c, v in grouped["cumulative"].items()}
    return dict(legacy=base, corrected=final, total=total, cumulative=cumulative, one_at_a_time=one,
                reverse=reverse, interactions=interactions, categories=grouped, category_share_pct=share,
                spin_off_part_of_a1=spin)


def jaccard(a, b):
    """Mean overlap of holdings over the rebalances both runs have; (value, count)."""
    keys = sorted(set(a) & set(b))
    if not keys:
        return None, 0
    scores = [len(a[k] & b[k]) / len(a[k] | b[k]) if a[k] | b[k] else 1.0 for k in keys]
    return sum(scores) / len(scores), len(keys)


def holdings(decisions):
    return {(d["date"], d.get("sleeve", 0)): set(d["shares"]) for d in decisions}


def visible(records, date, strict, fallback):
    """Facts known at the signal date: dated before it (strict) or up to it."""
    cut = bisect.bisect_left if strict else bisect.bisect_right
    out = {k: v[:cut(v, date, key=lambda r: r[0])] for k, v in records.items()}
    if fallback:
        out["cfo"] = primary_first(out["cfo"])
    return out


def dated(facts, avail, fallback):
    """feature() records from (filed, available, end, start, priority, value, is_fallback) rows.

    The record date is the filing date, or the acceptance based availability date for A3.
    """
    out = {}
    for k, rows in facts.items():
        mine = [(r[1] if avail == "acc" else r[0], r[2], r[3], r[4], r[5]) for r in rows if fallback or not r[6]]
        mine.sort(key=lambda x: (x[0], x[1], x[2] or dt.date.min, x[3], x[4]))
        out[k] = mine
    return out


def availability(cfg):
    return "acc" if "A3" in cfg else "lt" if "A2" in cfg else "le"


def split_adjusted(series, day, ratio):
    """Whether the close series is already adjusted for a split: no jump of the split size."""
    before = max((d for d in series if d < day), default=None)
    if before is None or day not in series:
        return True
    jump = math.log(series[day] / series[before])
    return abs(jump) <= abs(jump + math.log(ratio))


def spin_off_series(yahoo, sp500, events):
    """Yahoo series with the return of each (ticker, date) event replaced by the sp500-data one."""
    out = {t: dict(v) for t, v in yahoo.items()}
    for t, day in sorted(events):
        before = max((d for d in yahoo[t] if d < day), default=None)
        if before is None or day not in yahoo[t] or day not in sp500[t] or before not in sp500[t]:
            continue
        factor = (sp500[t][day] / sp500[t][before]) / (yahoo[t][day] / yahoo[t][before])
        for d in out[t]:
            if d >= day:
                out[t][d] *= factor
    return out


class Market:
    """Prices, membership, halts and settlements in the shape backtesting.engine reads."""
    def __init__(self, days, prices, intervals, halts, terminal, g5=None):
        self.days, self.P, self.M, self.halts, self.terminal = days, prices, intervals, halts, terminal
        self.G5 = g5 or {}

    def member(self, t, d):
        return any(a <= d and (b is None or d < b) for a, b in self.M.get(t, ()))

    def disclosed_member(self, t, s):
        """Corrected membership: an addition is known only after its date."""
        return any(a < s and (b is None or s < b) for a, b in self.M.get(t, ()))


class Universe:
    """One PIT dataset: corrected inputs of its securities."""
    def __init__(self, root):
        self.pit = PITData(root)
        con = duckdb.connect()
        self.facts = collections.defaultdict(lambda: {k: [] for k in TAGS})
        tagmap = {tag: (k, i) for k, tags in TAGS.items() for i, tag in enumerate(tags)}
        for t, tag, start, end, available, filed, value in con.execute(
                "SELECT security_id,tag,period_start,period_end,available_date,filed_date,value FROM read_parquet(?)",
                [str(Path(root) / "fundamental_facts.parquet")]).fetchall():
            fallback = tag == CFO_FALLBACK
            k, priority = ("cfo", 1) if fallback else tagmap[tag]
            self.facts[t][k].append((filed, available, end, start, priority, value, fallback))
        con.close()
        self.intervals = {}
        for t, events in self.pit.M.items():
            spans = []
            for effective, _, active in events:
                if active:
                    spans.append([effective, None])
                else:
                    spans[-1][1] = effective
            self.intervals[t] = [tuple(x) for x in spans]

    def sector(self, t, s, point_in_time):
        """(ff5, ff12) at s, or the current SIC; None when unknown."""
        events = self.pit.S.get(t, [])
        if point_in_time:
            found = PITData.state(events, s)
        else:
            found = next((x for x in events if x[0] == FALLBACK), events[-1] if events else None)
        return found and (found[2], found[3])


_WORK = {}


def _features(label):
    records = dated(_WORK["facts"][label], _WORK["avail"], _WORK["fallback"])
    prices, days = _WORK["prices"].get(label, {}), _WORK["days"]
    intervals = _WORK["intervals"].get(label, [])
    out = {}
    for i in _WORK["indices"]:
        s = days[i]
        if not any(a <= s and (b is None or s <= b) for a, b in intervals) or s not in prices:
            continue
        out[s] = feature(visible(records, s, _WORK["avail"] != "le", _WORK["fallback"]), prices, days, i)
    return label, out


def parallel(worker, labels, state, workers):
    _WORK.clear()
    _WORK.update(state)
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        out = dict(pool.map(worker, labels, chunksize=2))
    _WORK.clear()
    return out


class Ladder:
    """Inputs and cached signals of the S01-S11 ladder."""
    def __init__(self, data_root, results_root, workers=None):
        data_root, results_root = Path(data_root), Path(results_root)
        self.workers = workers or max(1, (os.cpu_count() or 5) - 4)
        self.legacy = Data(data_root / "raw/core34-v2", data_root / "normalized/core34-v2",
                           data_root / "validation/core34-v2.json")
        self.days = self.legacy.days
        self.indices = [i - 1 for i in range(1, len(self.days))
                        if self.days[i] >= FIRST and self.days[i - 1].month != self.days[i].month]
        pit = data_root / "pit"
        self.sets = {"v1": Universe(pit / "sp500pit-v1"), "v2": Universe(pit / ("sp500pit-" + LINKED["pit"]))}
        self.cohort_sets = {"v1": Universe(pit / "pit34-v1"), "v2": Universe(pit / ("pit34-" + LINKED["pit"]))}
        for u in (*self.sets.values(), *self.cohort_sets.values()):
            if u.pit.days != self.days:
                raise ValueError("PIT sessions differ from the legacy calendar")
        if not set(BENCHMARKS) <= set(self.legacy.P):
            raise ValueError("Missing benchmarks")
        cohort34 = self.cohort_sets["v2"]
        if any(cohort34.pit.terminal.get(t) for t in COHORT) or any(
                self.sets[v].pit.terminal.get(t) for v in self.sets for t in COHORT):
            raise ValueError("A cohort settlement would mix price units with Yahoo")
        v1 = self.cohort_sets["v1"]
        if any(sorted(r for r in cohort34.facts[t][k] if not r[6]) != sorted(v1.facts[t][k])
               for t in COHORT for k in TAGS):
            raise ValueError("v3 identity changes the cohort facts; A10 on U34 is not implemented")
        self.cohort_facts, self.availability_counts = self._cohort_facts(cohort34)
        sp500 = {t: self.sets["v1"].pit.P[t] for t in (*COHORT, *BENCHMARKS)}
        yahoo = {t: self.legacy.P[t] for t in (*COHORT, *BENCHMARKS)}
        with (results_root / "coverage/corporate_actions_u34_events.csv").open(newline="", encoding="utf-8") as f:
            self.spin_events = {(r["ticker"], dt.date.fromisoformat(r["date"]))
                                for r in csv.DictReader(f) if "spinoff" in r["events"]}
        self.prices = {"yahoo": yahoo, "spin": spin_off_series(yahoo, sp500, self.spin_events), "sp500": sp500}
        self.u150 = hash_sample(self.sets["v1"].intervals)
        self.cache = {}
        self.signal_cache = {}

    def _cohort_facts(self, cohort34):
        """Legacy facts with an availability date added, plus the fallback rows of protocol v3."""
        available = {}
        for t in COHORT:
            for k, rows in cohort34.facts[t].items():
                for filed, avail, end, start, priority, _, fallback in rows:
                    if not fallback:
                        key = (t, k, priority, start, end, filed)
                        available[key] = min(avail, available.get(key, avail))
        out, counts = {}, collections.Counter()
        for t in COHORT:
            out[t] = {}
            for k, records in self.legacy.F[t].items():
                mine = []
                for filed, end, start, priority, value in records:
                    avail = available.get((t, k, priority, start, end, filed))
                    counts["matched" if avail else "next_session"] += 1
                    mine.append((filed, avail or next_session(self.days, filed), end, start, priority, value, False))
                out[t][k] = mine + [r for r in cohort34.facts[t][k] if r[6]]
        return out, dict(counts)

    # ---- settings of a configuration

    @staticmethod
    def universe(cfg):
        return "U_PIT" if "A9" in cfg else "U150" if "A8" in cfg else "U34"

    def dataset(self, cfg):
        return "u34" if self.universe(cfg) == "U34" else "v2" if "A10" in cfg else "v1"

    @staticmethod
    def source(cfg):
        return "sp500" if "A1" in cfg else "spin" if SPIN in cfg else "yahoo"

    def labels(self, cfg):
        u = self.universe(cfg)
        if u == "U34":
            return list(COHORT)
        return list(self.u150) if u == "U150" else sorted(self.sets["v1"].pit.prior)

    def price_series(self, cfg):
        """{label or benchmark: series}: the cohort and benchmarks follow the configured source."""
        chosen = self.prices[self.source(cfg)]
        if self.universe(cfg) == "U34":
            return chosen
        pit = self.sets[self.dataset(cfg)].pit
        return {**{t: pit.P.get(t, {}) for t in self.labels(cfg)}, **chosen}

    def features(self, cfg):
        """{label: {signal date: factors}} of the configuration, computed once per input set."""
        dataset, avail, fallback, source = self.dataset(cfg), availability(cfg), "A11" in cfg, self.source(cfg)
        out = {}
        groups = collections.defaultdict(list)
        for t in self.labels(cfg):
            own = source if t in COHORT else "sp500"
            groups[(dataset, avail, fallback, own)].append(t)
        for key, labels in groups.items():
            done = self.cache.setdefault(key, {})
            missing = [t for t in labels if t not in done]
            if missing:
                if key[0] == "u34":
                    facts, intervals = self.cohort_facts, self.legacy.M
                    prices = self.prices[key[3]]
                else:
                    facts, intervals = self.sets[key[0]].facts, self.sets[key[0]].intervals
                    prices = self.prices[key[3]] if key[3] != "sp500" else self.sets[key[0]].pit.P
                state = dict(facts={t: facts[t] for t in missing}, prices=prices, intervals=intervals,
                             days=self.days, indices=self.indices, avail=key[1], fallback=key[2])
                done.update(parallel(_features, missing, state, self.workers))
            out.update({t: done[t] for t in labels})
        return out

    def market(self, cfg):
        if self.universe(cfg) == "U34":
            cohort = self.cohort_sets["v1"]
            return Market(self.days, self.price_series(cfg), self.legacy.M, self.legacy.halts,
                          cohort.pit.terminal, self.legacy.G5)
        u = self.sets[self.dataset(cfg)]
        return Market(self.days, self.price_series(cfg), u.intervals, u.pit.halts | self.legacy.halts,
                      u.pit.terminal)

    def signals(self, cfg, profile):
        key = (cfg & SIGNAL_STEPS, profile)
        if key in self.signal_cache:
            return self.signal_cache[key]
        market, features, labels = self.market(cfg), self.features(cfg), self.labels(cfg)
        wide = self.universe(cfg) != "U34"
        u = self.sets[self.dataset(cfg)] if wide else self.cohort_sets["v1"]
        out = {}
        for i in self.indices:
            s, d = self.days[i], self.days[i + 1]
            rows, g5, g12 = {}, {}, {}
            for t in labels:
                prices = market.P.get(t, {})
                if "A4" in cfg:
                    if not market.disclosed_member(t, s) or s not in prices or (t, s) in market.halts:
                        continue
                    terminal = market.terminal.get(t)
                    if terminal and terminal[0] <= s:
                        continue
                elif not (market.member(t, s) and s in prices and d in prices
                          and (t, s) not in market.halts and (t, d) not in market.halts):
                    continue
                if wide and (t not in u.pit.verified_ids or u.pit.exclusion(t, s)):
                    continue
                if "A5" in cfg:
                    sector = u.sector(t, s, True)
                elif t in COHORT:
                    sector = (self.legacy.G5[t], self.legacy.G12[t])
                else:
                    sector = u.sector(t, s, False)
                if not sector:
                    continue
                rows[t] = features[t].get(s, {})
                g5[t], g12[t] = sector
            el, ranks, blocks = components(rows, g5, g12, profile)
            if not el:
                raise ValueError("No complete-case eligible stocks at " + str(d))
            out[d] = dict(signal_date=s, features=el, ranks=ranks, blocks=blocks, g5={t: g5[t] for t in el})
        self.signal_cache[key] = out
        return out

    # ---- runs

    def run(self, cfg, strategy, window):
        lo, hi = WINDOWS[window]
        start, stop = dt.date.fromisoformat(lo), dt.date.fromisoformat(hi) if hi else self.days[-1]
        signals = {d: s for d, s in self.signals(cfg, ELIGIBILITY.get(strategy, "v7")).items()
                   if start <= d <= stop}
        return engine.run(
            self.market(cfg), signals, strategy, start, stop, FEE, planner=planner,
            exec_filter="A4" not in cfg, unfilled="A4" in cfg, exact_fee="A6" in cfg, known_exits="A7" in cfg)

    def check_final_engine(self, results):
        """The last step is the corrected engine itself: same final NAV from backtesting.corrected."""
        compared = 0
        final = config(*STEPS)
        for strategy in STRATEGIES:
            for window, (lo, hi) in WINDOWS.items():
                start, stop = dt.date.fromisoformat(lo), dt.date.fromisoformat(hi) if hi else self.days[-1]
                signals = {d: x for d, x in self.signals(final, ELIGIBILITY.get(strategy, "v7")).items()
                           if start <= d <= stop}
                other = corrected.run(self.market(final), signals, strategy, start, stop, FEE)
                mine = results[strategy][window]["corrected"]["final_nav"]
                if not math.isclose(other["nav"][-1]["nav"], mine, rel_tol=1e-9):
                    raise ValueError(f"Final ladder step differs from the corrected engine: {strategy} {window}")
                compared += 1
        return compared

    def check_final_signals(self):
        """The final configuration selects what PITData selects with the v3 panel."""
        features = panel.read(Path("data/derived/panel-sp500pit-" + LINKED["pit"]), "accepted_lt_fallback")
        pit = PITData(Path("data/pit/sp500pit-" + LINKED["pit"]), cfo_fallback=True)
        ids = sorted(pit.prior)
        dates = 0
        for profile in ("v7", "v6"):
            mine = self.signals(config(*STEPS), profile)
            for i in self.indices:
                other = pit.signal(ids, i, profile, panel=features)
                found = mine[self.days[i + 1]]
                if found["blocks"] != other["blocks"] or found["g5"] != other["g5"]:
                    raise ValueError("Final ladder signal differs from PITData at " + str(self.days[i]))
                dates += 1
        return dates


def planner(date, signal, mode, allocation, n, held, g5):
    return plan(signal, mode, allocation, n, held, signal["g5"])


# ---------------------------------------------------------------- S09

QARP_TAGS = {tag: (k, i) for k, names in qarp.TAGS.items() for i, tag in enumerate(names)}
FALLBACK_PRIORITY = len(qarp.TAGS["cfo"])


def _qarp(label):
    """{signal date: (factors or None)} of one label."""
    rows = _WORK["facts"].get(label) or {k: [] for k in qarp.TAGS}
    records = dated(rows, _WORK["avail"], _WORK["fallback"])
    days, closes = _WORK["days"], _WORK["closes"].get(label, {})
    splits = _WORK["splits"].get(label, {})
    adjusted = {d for d, r in splits.items() if label in _WORK["cohort"] or split_adjusted(closes, d, r)}
    out = {}
    for i in _WORK["indices"]:
        s = days[i]
        if not any(a <= s and (b is None or s <= b) for a, b in _WORK["intervals"].get(label, [])) or s not in closes:
            continue
        # A split after the signal only applies to a close already adjusted for it.
        known = {d: r for d, r in splits.items() if d <= s or d in adjusted}
        z = qarp.factors(visible(records, s, _WORK["avail"] != "le", _WORK["fallback"]), s, closes[s], known)
        if z is not None:
            out[s] = z
    return label, out


def s09_records(con, path, chains, accepted, days, counts):
    """QARP facts {label: {group: rows}} of each label across its registrant chain."""
    by_cik = collections.defaultdict(list)
    for t, chain in chains.items():
        for cik, lower, upper in chain:
            by_cik[cik].append((t, lower, upper))
    out = {t: {k: [] for k in qarp.TAGS} for t in chains}
    for cik, tag, start, end, filed, accession, value in con.execute(
            "SELECT cik,tag,period_start,period_end,filed_date,accession,value FROM read_parquet(?) "
            "WHERE list_contains(?,tag) AND list_contains(?,cik) AND form IN ('10-K','10-Q','10-K/A','10-Q/A') "
            "AND unit IN ('USD','shares') AND isfinite(value) ORDER BY ALL",
            [str(path), [*QARP_TAGS, CFO_FALLBACK], sorted(by_cik)]).fetchall():
        fallback = tag == CFO_FALLBACK
        k, priority = ("cfo", FALLBACK_PRIORITY) if fallback else QARP_TAGS[tag]
        if (k in qarp.FLOWS) != (start is not None):
            continue
        avail = accepted.get((cik, accession))
        counts["accepted" if avail else "next_session"] += 1
        avail = avail or next_session(days, filed)
        for t, lower, upper in by_cik[cik]:
            if successors.inside(avail, lower, upper):
                # primary_first() treats priority 0 as primary and the rest as fallback.
                out[t][k].append((filed, avail, end, start, priority, value, fallback))
    return out


def close_series(path, labels, sessions):
    """All-source close and split ratios ({label: {session: value}}) of the sp500-data prices."""
    sessions = set(sessions)
    closes, splits = {t: {} for t in labels}, {t: {} for t in labels}
    con = duckdb.connect()
    for t, d, close, ratio in con.execute(
            "SELECT ticker,CAST(date AS DATE),close,stock_splits FROM read_parquet(?) "
            "WHERE list_contains(?,ticker) ORDER BY ticker,date", [str(path), sorted(labels)]).fetchall():
        if d not in sessions:
            continue
        if close is not None and close > 0 and math.isfinite(close):
            closes[t][d] = close
        if ratio is not None and ratio > 0 and ratio != 1:
            splits[t][d] = ratio
    con.close()
    return closes, splits


class S09Ladder:
    def __init__(self, data_root, results_root, universes, indices, cohort_run, workers):
        data_root, results_root = Path(data_root), Path(results_root)
        self.sets, self.indices, self.workers = universes, indices, workers
        self.cohort = json.loads((Path(cohort_run) / "cohort.json").read_text())
        self.market0, _, _, _, self.datasets = qr.load(data_root, self.cohort)
        # The yahoo rows start before the PIT calendar; no signal or window reads those sessions.
        first = universes["v1"].pit.days[0]
        self.market0.days = self.days = [d for d in self.market0.days if d >= first]
        if self.days != universes["v1"].pit.days:
            raise ValueError("S09 sessions differ from the PIT calendar")
        self.sample = self.cohort["sample"]
        self.links = {}
        derived = data_root / "derived" / LINKED["derived"]
        con = duckdb.connect()
        for successor, predecessor, day in con.execute(
                "SELECT successor_cik,predecessor_cik,succession_date FROM read_parquet(?)",
                [str(derived / "successor_links.parquet")]).fetchall():
            self.links[successor] = (predecessor, day)
        accepted = {(c, a): stamp.date() for c, a, stamp in con.execute(
            "SELECT cik,accession,acceptance_datetime_et FROM read_parquet(?)",
            [str(derived / "acceptance.parquet")]).fetchall()}
        masters = {"v1": results_root / "coverage/security_master_v1.csv",
                   "v2": results_root / LINKED["master"]}
        snapshots = {"v1": "sec-universe-v1", "v2": LINKED["facts"]}
        self.facts, self.counts = {}, collections.Counter()
        for version, path in masters.items():
            with path.open(newline="", encoding="utf-8") as f:
                master = {r["label"]: r["cik"] for r in csv.DictReader(f) if r["status"].startswith("verified")}
            links = self.links if version == "v2" else {}
            facts_path = data_root / "normalized" / snapshots[version] / "fundamental_facts_sec.parquet"
            # "cohort": current ticker identity (until A8); "wide": the security master.
            for kind, ciks in (("cohort", self.cohort["cohort"]), ("wide", master)):
                chains = {t: successors.chain(ciks[t], links) for t in self.sample if t in ciks}
                self.facts[(kind, version)] = s09_records(con, facts_path, chains, accepted, self.days, self.counts)
        con.close()
        self._prices(data_root)
        self.cache = {}
        self.signal_cache = {}

    def _prices(self, data_root):
        """All-source adjusted close, close and splits of the 150 labels outside the S09 cohort."""
        self.closes = dict(self.market0.C)
        self.splits = dict(self.market0.splits)
        others = sorted(set(self.sample) - set(self.cohort["cohort"]))
        closes, splits = close_series(Path(data_root) / "normalized/sp500-v1/daily_prices_sp500.parquet",
                                      others, self.days)
        self.closes.update(closes)
        self.splits.update(splits)

    def labels(self, cfg):
        return sorted(self.sample) if "A8" in cfg else sorted(self.cohort["cohort"])

    def market(self, cfg):
        u = self.sets["v2" if "A10" in cfg else "v1"]
        if "A8" not in cfg:
            # A1 (every sp500-data source) adds no price: the cohort has no gap in the yahoo rows.
            return Market(self.days, self.market0.P, self.market0.M, self.market0.halts, u.pit.terminal)
        cohort = set(self.cohort["cohort"])
        prices = {t: self.market0.P[t] if t in cohort else u.pit.P.get(t, {}) for t in self.sample}
        prices.update({t: self.market0.P[t] for t in BENCHMARKS})
        return Market(self.days, prices, u.intervals, u.pit.halts | self.market0.halts, u.pit.terminal)

    def features(self, cfg):
        version = "v2" if "A10" in cfg else "v1"
        kind = "wide" if "A8" in cfg else "cohort"
        key = (kind, version, availability(cfg), "A11" in cfg)
        if key not in self.cache:
            market = self.market(cfg)
            state = dict(facts=self.facts[(kind, version)], closes=self.closes, splits=self.splits,
                         cohort=set(self.cohort["cohort"]), intervals=market.M, days=self.days,
                         indices=self.indices, avail=key[2], fallback=key[3])
            self.cache[key] = parallel(_qarp, self.labels(cfg), state, self.workers)
        return self.cache[key]

    def signals(self, cfg):
        key = cfg & SIGNAL_STEPS
        if key in self.signal_cache:
            return self.signal_cache[key]
        market, features = self.market(cfg), self.features(cfg)
        u = self.sets["v2" if "A10" in cfg else "v1"]
        out = {}
        for i in self.indices:
            s, d = self.days[i], self.days[i + 1]
            chosen = {}
            for t in self.labels(cfg):
                prices = market.P.get(t, {})
                if "A4" in cfg:
                    terminal = market.terminal.get(t)
                    if (not market.disclosed_member(t, s) or s not in prices or (t, s) in market.halts
                            or (terminal and terminal[0] <= s)):
                        continue
                elif not (market.member(t, s) and s in prices and d in prices
                          and (t, s) not in market.halts and (t, d) not in market.halts):
                    continue
                if "A8" in cfg and (t not in u.pit.verified_ids or u.pit.exclusion(t, s)):
                    continue
                if s in features[t]:
                    chosen[t] = features[t][s]
            out[d] = dict(signal_date=s, features=chosen, blocks=chosen)
        self.signal_cache[key] = out
        return out

    def run(self, cfg, strategy, window):
        model, n = S09_MODELS[strategy]
        lo, hi = WINDOWS[window]
        start, stop = dt.date.fromisoformat(lo), dt.date.fromisoformat(hi) if hi else self.days[-1]
        signals = {d: s for d, s in self.signals(cfg).items() if start <= d <= stop}
        return engine.simulate(
            self.market(cfg), signals, start, stop, (model, "PO1", n, 3), FEE, planner=qarp.planner,
            exec_filter="A4" not in cfg, unfilled="A4" in cfg, exact_fee="A6" in cfg, known_exits="A7" in cfg)


# ---------------------------------------------------------------- S09 gap diagnostic

def annual_ebit_ciks(path):
    """CIKs with an annual OperatingIncomeLoss of a 10-K filed by 2013-01-01."""
    con = duckdb.connect()
    found = {r[0] for r in con.execute(
        "SELECT DISTINCT cik FROM read_parquet(?) WHERE taxonomy='us-gaap' AND tag='OperatingIncomeLoss' "
        "AND unit='USD' AND form IN ('10-K','10-K/A') AND period_end-period_start BETWEEN 320 AND 390 "
        "AND filed_date<=?", [str(path), qr.EBIT_CUTOFF]).fetchall()}
    con.close()
    return found


def s09_annual_filter(data_root, cohort_run, checkpoints):
    """Diagnostic only: the "annual operating data" reading of the cohort filter.

    Dossier line 465 states the filter of the preceding 34-name experiment as annual data; line
    380, which the replication follows, asks for any OperatingIncomeLoss. Never adopted.
    """
    data_root = Path(data_root)
    cohort = json.loads((Path(cohort_run) / "cohort.json").read_text())
    annual = annual_ebit_ciks(data_root / "normalized" / qr.FACTS_SNAPSHOT / "fundamental_facts_sec.parquet")
    removed = sorted(t for t, c in cohort["cohort"].items() if c not in annual)
    narrow = dict(cohort, cohort={t: c for t, c in cohort["cohort"].items() if c in annual})
    market, records, _, _, _ = qr.load(data_root, narrow)
    all_signals = qr.signals(market, records, market.days[-1])
    results = {k: dict(metrics=engine.metrics(qr.run_one(market, all_signals, k[0], k[1], k[2], k[3])))
               for k in qr.configurations()}
    counts = qr.structural(narrow, all_signals)
    rows = qr.parity_rows(checkpoints, results, counts)
    return dict(removed=removed, structural=counts,
                row_counts=dict(sorted(collections.Counter(r["status"] for r in rows).items())),
                s09_R=results[("QARP4", 10, 3, "R")]["metrics"],
                s09_verdict=qr.verdict(results, rows, [])["status"],
                rows=[{k: r[k] for k in ("table", "strategy", "window", "metric", "positions", "rebalance",
                                         "reference", "actual", "status")} for r in rows])


# ---------------------------------------------------------------- reporting

# Dossier tables of the headline results, in order of preference; v6 rows only apply to v6 eligibility.
REPORTED_TABLES = ("V.1", "v8-results", "v8-subperiods", "v6-results", "v6-subperiods")


def reported(checkpoints, strategy, window):
    """Dossier values of one strategy and window: {metric: value}."""
    if strategy.startswith("S09"):
        tables, name = ("qarp-results", "qarp-subperiods"), "S09" if strategy == "S09" else "EqualWeight"
    else:
        tables = tuple(t for t in REPORTED_TABLES if not t.startswith("v6") or strategy == "S08")
        name = strategy
    out = {}
    for table in tables:
        for row in checkpoints:
            if row["table"] != table or row["strategy"] != name or row["window"] != (
                    "2013-2025" if window == "R" else window):
                continue
            metric = {"final_nav_usd": "final_nav", "return_pct": "total_return_pct"}.get(row["metric"], row["metric"])
            if metric in ("cagr_pct", "max_drawdown_pct", "sharpe", "final_nav", "total_return_pct"):
                out.setdefault(metric, float(row["value"]))
    return out


def compute(ladder, strategies, steps, spin, out):
    """Run every configuration; returns {strategy: {window: report}}."""
    results = {}
    configs = configurations(steps, spin)
    metrics, held = {}, {}
    for cfg in configs:
        for strategy in strategies:
            for window in WINDOWS:
                result = ladder.run(cfg, strategy, window)
                dest = out / strategy / f"{name_of(cfg)}__{window}"
                dest.mkdir(parents=True)
                write_json(dest / "nav.json.gz", [{k: r[k] for k in ("date", "nav", "cash", "turnover_notional",
                                                                     "fees")} for r in result["nav"]], True)
                for part in ("fills", "decisions"):
                    write_json(dest / (part + ".json.gz"), result[part], True)
                metrics[(cfg, strategy, window)] = engine.metrics(result)
                held[(cfg, strategy, window)] = holdings(result["decisions"])
        print("done", name_of(cfg), flush=True)
    for strategy in strategies:
        results[strategy] = {}
        for window in WINDOWS:
            values = {cfg: metrics[(cfg, strategy, window)] for cfg in configs}
            report = passes(values, steps)
            overlap = {}
            for i, step in enumerate(steps):
                current = held[(config(*steps[:i + 1]), strategy, window)]
                previous = held[(config(*steps[:i]), strategy, window)]
                overlap[step] = dict(previous=jaccard(current, previous)[0],
                                     a0=jaccard(current, held[(config(), strategy, window)])[0],
                                     rebalances=jaccard(current, previous)[1])
            report["jaccard"] = overlap
            report["configurations"] = {name_of(cfg): v for cfg, v in values.items()}
            results[strategy][window] = report
    return results


def check_legacy(results, run_path, s09_path):
    """A0 must be the committed legacy runs."""
    legacy = json.loads(Path(run_path).read_text())["results"]
    checked = 0
    for r in legacy:
        if (r["strategy"] in results and r["window"] in WINDOWS and r["fee"] == FEE and r["phase"] == 0
                and r["profile"] == ELIGIBILITY.get(r["strategy"], "v7")):
            mine = results[r["strategy"]][r["window"]]["legacy"]
            for k in ("final_nav", "cagr_pct", "max_drawdown_pct", "sharpe"):
                if not math.isclose(mine[k], r["metrics"][k], rel_tol=1e-9, abs_tol=1e-9):
                    raise ValueError(f"A0 does not reproduce the legacy run: {r['strategy']} {r['window']} {k}")
            checked += 1
    s09 = json.loads(Path(s09_path).read_text())["window_results"]
    for strategy, key in (("S09", "QARP4/N10/3M"), ("S09-EqualWeight", "EqualWeight/N0/3M")):
        for window in WINDOWS:
            for k in ("final_nav", "cagr_pct", "max_drawdown_pct", "sharpe"):
                if not math.isclose(results[strategy][window]["legacy"][k], s09[key][window][k], rel_tol=1e-9):
                    raise ValueError(f"A0 does not reproduce the S09 run: {strategy} {window} {k}")
            checked += 1
    if checked != len(WINDOWS) * len(results):
        raise ValueError(f"Only {checked} legacy results were compared")
    return checked


def run(data_root, results_root, out, report_path, commit, non_reproducible):
    data_root, results_root, out, report_path = map(Path, (data_root, results_root, out, report_path))
    if report_path.exists():
        raise FileExistsError("Refusing to overwrite " + str(report_path))
    checkpoints_path = results_root / "frozen/checkpoints-v1.csv"
    with checkpoints_path.open(newline="", encoding="utf-8") as f:
        checkpoints = list(csv.DictReader(f))
    ladder = Ladder(data_root, results_root)
    out.mkdir(parents=True, exist_ok=False)
    results = compute(ladder, STRATEGIES, STEPS, True, out)
    cohort_run = data_root / "runs/legacy-s09"
    s09 = S09Ladder(data_root, results_root, ladder.sets, ladder.indices, cohort_run, ladder.workers)
    if sorted(s09.sample) != sorted(ladder.u150):
        raise ValueError("U150 differs from the S09 sample")
    results.update(compute(s09, tuple(S09_MODELS), S09_STEPS, False, out))
    checks = dict(a0_legacy_results_reproduced=check_legacy(
        results, data_root / "runs/legacy-core34-v2/run.json", results_root / "legacy/s09.json"),
        final_signal_dates_equal_pitdata=ladder.check_final_signals(),
        final_results_equal_corrected_engine=ladder.check_final_engine(results))
    for strategy, windows in results.items():
        for window, report in windows.items():
            found = reported(checkpoints, strategy, window)
            report["reported"] = found
            report["a0_minus_reported"] = {k: report["legacy"][k] - v for k, v in found.items()}
    diagnostic = s09_annual_filter(data_root, cohort_run, checkpoints)
    artifacts = {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    inputs = {p.as_posix(): digest(p) for p in (
        data_root / "pit/sp500pit-v1/manifest.json", data_root / "pit" / ("sp500pit-" + LINKED["pit"]) / "manifest.json",
        data_root / "pit/pit34-v1/manifest.json", data_root / "pit" / ("pit34-" + LINKED["pit"]) / "manifest.json",
        data_root / "derived" / LINKED["derived"] / "acceptance.parquet",
        data_root / "derived" / LINKED["derived"] / "successor_links.parquet",
        data_root / "runs/legacy-core34-v2/run.json", data_root / "runs/legacy-s09/cohort.json",
        results_root / "coverage/corporate_actions_u34_events.csv")}
    manifest = dict(status="completed_attribution", run_id=out.name, engine="legacy+corrected",
                    engine_version="attribution-1.0", commit=commit, non_reproducible=non_reproducible,
                    protocol_sha256=digest(PROTOCOL), checkpoints_sha256=digest(checkpoints_path),
                    datasets=dict(ladder.legacy.provenance, **s09.datasets), inputs=inputs,
                    python=platform.python_version(), duckdb=duckdb.__version__,
                    windows={k: [v[0], v[1] or str(ladder.days[-1])] for k, v in WINDOWS.items()},
                    end=ladder.days[-1], fee=FEE, seeds="none: deterministic",
                    source_hashes={p: digest(Path(p)) for p in SOURCES}, deviations=DEVIATIONS,
                    checks=checks, artifacts=artifacts)
    write_json(out / "run.json", manifest)
    report = dict(status="attribution_ladder", run_id=out.name, run_sha256=digest(out / "run.json"),
                  commit=commit, non_reproducible=non_reproducible, protocol_sha256=manifest["protocol_sha256"],
                  inputs=inputs, steps=STEP_LABELS, categories=CATEGORIES, deviations=DEVIATIONS, checks=checks,
                  availability_of_legacy_facts=ladder.availability_counts, availability_of_s09_facts=dict(s09.counts),
                  spin_off_events=sorted((t, str(d)) for t, d in ladder.spin_events),
                  strategies=results, s09_annual_filter_diagnostic=diagnostic,
                  note="Corrected means configuration A11 (A9 and A11 for S01-S08, S10, S11; A8 and A11 for S09). "
                       "Data is reconstructed; no window is a holdout.")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("x", encoding="utf-8") as f:
        json.dump(report, f, separators=(",", ":"), allow_nan=False, default=str)
        f.write("\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--results-root", type=Path, default=Path("results/independent-audit"))
    p.add_argument("--out", type=Path, default=Path("data/runs/attribution-v3-d3"))
    p.add_argument("--report", type=Path, default=Path("results/independent-audit/attribution/ladder-v3-d3.json"))
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    r = run(a.data_root, a.results_root, a.out, a.report, commit, require_clean(commit, dirty, a.allow_dirty))
    print(json.dumps(dict(run_id=r["run_id"], run_sha256=r["run_sha256"], checks=r["checks"]), indent=2))


if __name__ == "__main__":
    main()
