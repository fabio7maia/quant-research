"""Phase 8: corrected evaluation of every strategy and control on every protocol universe.

    python -m backtesting.run_corrected

Rules: protocol v3 corrected rules on dataset v3 (see DATA_COVERAGE.md section 6). Signals come
from validation.pit_data.PITData with the cached factor panel, trades from backtesting.corrected
(S09 from backtesting.engine with the corrected toggles and its own QARP eligibility, as the
attribution ladder). Nothing is fitted; every run is listed, and a failed one is reported with
its error. Trades and daily NAV stay in data/runs; Git gets aggregates. No network.

Choices the protocol leaves open, fixed before the first run of this module:
- EqualWeight controls follow the calendar of the compared strategy: quarterly (EW-Q),
  semiannual January/July (EW-S, for S01 and S02), six phased sleeves (EW-E4, for S11);
  S09-EqualWeight holds the S09 eligible names.
- N sensitivity changes the position count of every ranked sleeve (S04 and S11 included).
- The pre-2013 probe uses the same datasets: they hold no name that left the index before
  2013-01-02, so it is survivorship biased and only a feasibility check.
- A held one-day move beyond +/-50% is "corroborated" when a second local Yahoo snapshot has
  the same return within 5 points; otherwise "suspect" when it reverses within one session, has
  no volume, coincides with a recorded split, matches a split ratio within 2% or has raw and
  adjusted returns more than 10 points apart without a dividend or split; otherwise
  "unverified". No data is changed.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import statistics as st
import traceback

import duckdb

from backtesting import corrected, engine
from backtesting.run import PROTOCOL, git_state, require_clean, write_json
from factors import panel
from factors.engine import KEYS, ordinal_ranks
from ingestion import successors
from ingestion.normalize import COHORT, digest
from strategies import qarp
from strategies.ranking import ELIGIBILITY, SPECS, plan, score
from validation import metrics as protocol_metrics
from validation.attribution import _qarp, close_series, parallel, s09_records
from validation.pit_build import hash_sample
from validation.pit_data import PITData

FEE = 0.001
INITIAL = 10000.0
SIGNALS_FROM = dt.date(2011, 7, 1)
WINDOWS = {"R": ("2013-01-01", "2025-12-31"), "Y26R": ("2026-01-01", None), "Y26N": ("2026-01-01", "2026-11-30"),
           "C": ("2013-01-01", None), "2013-2016": ("2013-01-01", "2016-12-31"),
           "2017-2020": ("2017-01-01", "2020-12-31"), "2021-2025": ("2021-01-01", "2025-12-31"),
           "probe": ("2011-07-01", "2012-12-31")}
WINDOW_LABELS = {"R": "already_studied", "Y26N": "already_studied", "Y26R": "partly_new", "Y26C": "partly_new",
                 "C": "partly_new", "2013-2016": "already_studied", "2017-2020": "already_studied",
                 "2021-2025": "already_studied", "probe": "probe"}
UNIVERSES = ("U34", "U150", "U_PIT", "U_UNSEEN", "U_SEEN")
HEADLINE = "U_PIT"
SIZES = (5, 10, 20, 30, 50)
SIZE_WINDOWS = ("R", "Y26R", "C", "2013-2016", "2017-2020", "2021-2025")
SUBPERIODS = ("2013-2016", "2017-2020", "2021-2025")
RANKED = ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11")
CONTROLS = ("EW-Q", "EW-S", "EW-E4", "S09-EW", "SPY", "QQQ")
STRATEGIES = RANKED + ("S08-v7",) + CONTROLS
MATCHED = {"S01": "EW-S", "S02": "EW-S", "S09": "S09-EW", "S11": "EW-E4"}
EW = {"EW-Q": ("Universe", "PO1", 0, 3), "EW-S": ("Universe", "PO1", 0, 6)}
S09_MODELS = {"S09": ("QARP4", 10), "S09-EW": ("EqualWeight", 0)}
# variant: (PIT dataset, panel, panel mode, cash flow fallback, security master, normalised facts)
VARIANTS = {
    "corrected": ("sp500pit-v3", "panel-sp500pit-v3", "accepted_lt_fallback", True,
                  "security-master-v3", "sec-universe-v2-r13"),
    "primary_tag_only": ("sp500pit-v3", "panel-sp500pit-v3", "accepted_lt", False,
                         "security-master-v3", "sec-universe-v2-r13"),
    "unlinked_v2": ("sp500pit-v1", "panel-sp500pit-v1", "accepted_lt", False,
                    "security-master-v1", "sec-universe-v1"),
}
COHORT34 = ("pit34-v3", "panel-pit34-v3", "accepted_lt_fallback", True, "security-master-v3", "sec-universe-v2-r13")
LADDER = Path("results/independent-audit/attribution/ladder-v3-d3.json")
BIG_MOVE = 0.5
SOURCES = ("backtesting/run_corrected.py", "backtesting/corrected.py", "backtesting/engine.py", "factors/engine.py",
           "factors/panel.py", "strategies/ranking.py", "strategies/qarp.py", "validation/pit_data.py",
           "validation/metrics.py", "validation/attribution.py")
DISCLAIMER = ("Research only. Hypothetical rankings and compositions of frozen rules at the last close of the data; "
              "not investment advice, not an order, not validated. Reconstructed data.")
_STATE = {}


# ---------------------------------------------------------------- inputs

class Dataset:
    """One PIT dataset with its panel, QARP factors and cached monthly signals."""
    def __init__(self, data_root, spec, s09_cohort, workers):
        data_root = Path(data_root)
        pit, panel_name, mode, fallback, master, facts = spec
        self.name, self.fallback = pit, fallback
        self.data = PITData(data_root / "pit" / pit, fallback)
        self.data.G5 = {}
        report = json.loads((data_root / "derived" / panel_name / "manifest.json").read_text())
        if report["pit_manifest_sha256"] != self.data.manifest_hash:
            raise ValueError("Panel was not built from " + pit)
        self.panel = panel.read(data_root / "derived" / panel_name, mode)
        self.ids = sorted(self.data.prior)
        self.days = self.data.days
        self.indices = [i - 1 for i in range(1, len(self.days))
                        if self.days[i] >= SIGNALS_FROM and self.days[i - 1].month != self.days[i].month]
        self.manifests = {f"pit/{pit}": self.data.manifest_hash,
                          f"derived/{panel_name}": digest(data_root / "derived" / panel_name / "manifest.json"),
                          f"normalized/{facts}": digest(data_root / "normalized" / facts / "manifest.json")}
        self._qarp(data_root, data_root / "pit" / pit, data_root / "derived" / master,
                   data_root / "normalized" / facts / "fundamental_facts_sec.parquet", s09_cohort, workers)

    def _qarp(self, data_root, pit_dir, derived, facts_path, s09_cohort, workers):
        con = duckdb.connect()
        ciks = {t: c for t, c in con.execute("SELECT security_id,cik FROM read_parquet(?)",
                                             [str(pit_dir / "identity.parquet")]).fetchall() if c}
        links = {}
        path = derived / "successor_links.parquet"  # absent in a protocol v2 security master
        if path.is_file():
            links = {s: (p, d) for s, p, d in con.execute(
                "SELECT successor_cik,predecessor_cik,succession_date FROM read_parquet(?)", [str(path)]).fetchall()}
        accepted = {(c, a): stamp.date() for c, a, stamp in con.execute(
            "SELECT cik,accession,acceptance_datetime_et FROM read_parquet(?)",
            [str(derived / "acceptance.parquet")]).fetchall()}
        chains = {t: successors.chain(c, links) for t, c in ciks.items()}
        records = s09_records(con, facts_path, chains, accepted, self.days, collections.Counter())
        con.close()
        closes, splits = close_series(data_root / "normalized/sp500-v1/daily_prices_sp500.parquet",
                                      self.ids, self.days)
        intervals = collections.defaultdict(list)
        for t, events in self.data.M.items():
            for effective, _, active in events:
                if active:
                    intervals[t].append([effective, None])
                else:
                    intervals[t][-1][1] = effective
        state = dict(facts=records, closes=closes, splits=splits, cohort=s09_cohort, intervals=dict(intervals),
                     days=self.days, indices=sorted({*self.indices, len(self.days) - 1}), avail="acc",
                     fallback=self.fallback)
        self.qarp = parallel(_qarp, self.ids, state, workers)

    def signal(self, ids, i, profile):
        return self.data.signal(ids, i, profile, panel=self.panel)

    def signals(self, ids, profile):
        return {self.days[i + 1]: self.signal(ids, i, profile) for i in self.indices}

    def qarp_signal(self, ids, i):
        """QARP eligibility at the close of session i, from information of that session."""
        data, s = self.data, self.days[i]
        chosen = {}
        for t in ids:
            if (not data.member(t, s) or data.exclusion(t, s) or s not in data.P.get(t, {})
                    or (t, s) in data.halts or (t in data.terminal and data.terminal[t][0] <= s)
                    or (data.verified_ids is not None and t not in data.verified_ids)):
                continue
            if s in self.qarp[t]:
                chosen[t] = self.qarp[t][s]
        return dict(signal_date=s, features=chosen, blocks=chosen)

    def qarp_signals(self, ids):
        return {self.days[i + 1]: self.qarp_signal(ids, i) for i in self.indices}


def universe_ids(dataset, universe):
    data = dataset.data
    if universe == "U34":
        return sorted(COHORT)
    if universe == "U150":
        intervals = {}
        for t, events in data.M.items():
            spans = []
            for effective, _, active in events:
                if active:
                    spans.append((effective, None))
                else:
                    spans[-1] = (spans[-1][0], effective)
            intervals[t] = spans
        return sorted(hash_sample(intervals))
    if universe == "U_PIT":
        return dataset.ids
    return [t for t in dataset.ids if data.prior[t] == (universe == "U_SEEN")]


def profile_of(strategy):
    return "v7" if strategy == "S08-v7" else ELIGIBILITY.get(strategy, "v7")


def family(strategy):
    return "qarp" if strategy in S09_MODELS else profile_of(strategy)


def legs(strategy, n=None):
    """[(spec, phase)] of the independent sleeves of a strategy; n overrides the position count."""
    def sized(spec):
        return spec if n is None or spec[0] in ("Universe", "SPY", "QQQ") else (spec[0], spec[1], n, spec[3])
    if strategy == "S04":
        return [(sized(SPECS[k]), 0) for k in ("S01", "S06", "S07", "S10")]
    if strategy == "S11":
        return [(sized(SPECS["S01"]), p) for p in range(6)]
    if strategy == "EW-E4":
        return [(EW["EW-S"], p) for p in range(6)]
    if strategy in EW:
        return [(EW[strategy], 0)]
    return [(sized(SPECS["S08" if strategy == "S08-v7" else strategy]), 0)]


def simulate(data, signals, strategy, start, end, n=None, fee=FEE):
    signals = {d: s for d, s in signals.items() if start <= d <= end}
    if strategy in S09_MODELS:
        model, positions = S09_MODELS[strategy]
        positions = positions if n is None or model == "EqualWeight" else n
        r = engine.simulate(data, signals, start, end, (model, "PO1", positions, 3), fee, planner=qarp.planner,
                            exec_filter=False, unfilled=True, exact_fee=True, known_exits=True)
        r["unfilled_orders"] = None
        return r
    parts = legs(strategy, n)
    sleeves = [corrected.simulate(data, signals, start, end, spec, fee, INITIAL / len(parts), phase)
               for spec, phase in parts]
    if len(sleeves) == 1:
        return sleeves[0]
    r = engine.combine(sleeves, INITIAL)
    r["unfilled_orders"] = sum(s["unfilled_orders"] for s in sleeves)
    return r


def segment(result, year):
    """The part of a continuous run from the close before the year, and the book at that close."""
    before = [r for r in result["nav"] if r["date"].year < year]
    nav = [r for r in result["nav"] if r["date"].year >= year]
    if not before or len(nav) < 2:
        raise ValueError("No segment")
    fills = [f for f in result["fills"] if f["date"].year >= year]
    exits = sum(f["reason"] in ("known_membership_exit", "membership_exit", "terminal_settlement") for f in fills)
    return (dict(nav=nav, fills=fills, initial=before[-1]["nav"], missing_position_days=result["missing_position_days"],
                 forced_exits=exits, unfilled_orders=result["unfilled_orders"]), before[-1]["book"])


def held_moves(data, result):
    """One-day price changes beyond the bound on names held at the previous close."""
    index = {d: i for i, d in enumerate(data.days)}
    out = []
    for before, row in zip(result["nav"], result["nav"][1:]):
        d = row["date"]
        for t, value in before["book"].items():
            if t in ("SPY", "QQQ"):
                continue
            terminal = data.terminal.get(t)
            settled = bool(terminal and terminal[0] == d)
            price = terminal[1] if settled else data.P[t].get(d)
            if price is None:
                continue
            j = index[d] - 1
            while j >= 0 and data.days[j] not in data.P[t]:
                j -= 1
            if j < 0:
                continue
            move = price / data.P[t][data.days[j]] - 1
            if abs(move) > BIG_MOVE:
                out.append(dict(label=t, date=d, previous_date=data.days[j], move_pct=100 * move,
                                settlement=settled, contribution_pp=100 * value / before["nav"] * move))
    return out


def sector_of(data):
    cache = {}

    def group(t, d):
        if t in ("SPY", "QQQ"):
            return "ETF"
        key = (t, d.year, d.month)
        if key not in cache:
            found = PITData.state(data.S.get(t, []), d)
            cache[key] = found[2] if found else "Unknown"
        return cache[key]
    return group


# ---------------------------------------------------------------- runs

def describe(data, result, benchmark, prior_book=None):
    m = protocol_metrics.summarize(result, benchmark, sector_of(data), prior_book)
    m["unfilled_orders"] = result["unfilled_orders"]
    return dict(metrics=m, annual_returns=engine.annual_returns(result))


def bounds(days, window):
    lo, hi = WINDOWS[window]
    return dt.date.fromisoformat(lo), dt.date.fromisoformat(hi) if hi else days[-1]


def _task(task):
    """(variant, universe, strategy, window, n): run, store the artifacts, return aggregates."""
    variant, universe, strategy, window, n = task
    name = "__".join([variant, universe, strategy, window] + ([f"N{n}"] if n else []))
    try:
        dataset = _STATE["datasets"]["cohort34" if universe == "U34" else variant]
        data = dataset.data
        start, end = bounds(dataset.days, window)
        signals = _STATE["signals"][(variant, universe, family(strategy))]
        result = simulate(data, signals, strategy, start, end, n)
        dest = _STATE["out"] / name
        dest.mkdir()
        write_json(dest / "nav.json.gz", [{k: r[k] for k in ("date", "nav", "cash", "turnover_notional", "fees")}
                                          for r in result["nav"]], True)
        for part in ("fills", "decisions"):
            write_json(dest / (part + ".json.gz"), result[part], True)
        out = {window: describe(data, result, _STATE["benchmark"].get(window))}
        extra = dict(book={t: v / result["nav"][-1]["nav"] for t, v in result["nav"][-1]["book"].items()})
        if window == "C":
            part, prior = segment(result, 2026)
            out["Y26C"] = describe(data, part, _STATE["benchmark"].get("Y26C"), prior)
        return task, dict(windows=out, moves=held_moves(data, result), error=None, **extra)
    except Exception:  # reported in the aggregate, never skipped silently
        return task, dict(windows={}, moves=[], book={}, error=traceback.format_exc(limit=3))


def tasks():
    out = []
    for universe in UNIVERSES:
        for strategy in STRATEGIES:
            if strategy in ("SPY", "QQQ") and universe != HEADLINE:
                continue
            out += [("corrected", universe, strategy, w, None) for w in WINDOWS]
    for strategy in RANKED:
        base = 10 if strategy == "S09" else 5
        out += [("corrected", HEADLINE, strategy, w, n) for n in SIZES if n != base for w in SIZE_WINDOWS]
    for variant in ("primary_tag_only", "unlinked_v2"):
        out += [(variant, HEADLINE, s, w, None) for s in STRATEGIES if s not in ("SPY", "QQQ") for w in WINDOWS]
    return out


def coverage(dataset, universe, family_signals):
    """Names the rules can score, per window, and protocol data coverage on R."""
    out = {}
    for window in ("probe", "R", "Y26R"):
        start, end = bounds(dataset.days, window)
        chosen = [s for d, s in family_signals.items() if start <= d <= end]
        counts = [len(s["blocks"]) for s in chosen]
        row = dict(signals=len(counts), mean_eligible=st.mean(counts), min_eligible=min(counts),
                   max_eligible=max(counts))
        if chosen and "coverage" in chosen[0]:
            active = sum(s["coverage"]["active"] for s in chosen)
            row["data_covered_share"] = sum(s["coverage"]["data_covered"] for s in chosen) / active if active else None
        out[window] = row
    return out


# ---------------------------------------------------------------- latest session

def ranking(signal, mode, count=20):
    scores = score(signal, mode)
    return [dict(rank=i + 1, ticker=t, factor_percentiles={k: round(signal["ranks"][k][t], 3) for k in KEYS})
            for i, t in enumerate(sorted(scores, key=lambda t: (-scores[t], t))[:count])]


def latest_session(dataset, universe):
    """Fresh rankings and compositions at the last close: tickers, ranks, weights, percentiles."""
    ids = universe_ids(dataset, universe)
    i = len(dataset.days) - 1
    signals = {p: dataset.signal(ids, i, p) for p in ("v7", "v6")}
    quarterly = dataset.qarp_signal(ids, i)
    out = {}
    for strategy in RANKED + ("S08-v7",):
        if strategy == "S09":
            scores = qarp.scores(quarterly["features"], "QARP4")
            percentiles = {k: ordinal_ranks({t: z[k] for t, z in quarterly["features"].items()})
                           for k in qarp.MODELS["QARP4"]}
            order = sorted(scores, key=lambda t: (-scores[t], t))
            out[strategy] = dict(
                eligible=len(scores),
                ranking=[dict(rank=n + 1, ticker=t, factor_percentiles={k: round(v[t], 3) for k, v in percentiles.items()})
                         for n, t in enumerate(order[:20])],
                composition={t: 0.1 for t in order[:10]})
            continue
        signal = signals[profile_of(strategy)]
        weights = collections.defaultdict(float)
        parts = legs(strategy)
        for (mode, allocation, n, _), _phase in parts:
            for t, w in plan(signal, mode, allocation, n, {}, signal["g5"]).items():
                weights[t] += w / len(parts)
        row = dict(eligible=len(signal["blocks"]),
                   composition={t: round(w, 4) for t, w in sorted(weights.items(), key=lambda x: (-x[1], x[0]))})
        if strategy not in ("S04", "S11"):
            row["ranking"] = ranking(signal, parts[0][0][0])
        out[strategy] = row
    return out


# ---------------------------------------------------------------- price data quality

SPLIT_RATIOS = (2, 3, 4, 5, 10, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 10)


def classify(event, rows, second):
    """rows: sp500-data {date: dict} of the name; second: {source: {date: adjusted close}}."""
    d, before = event["date"], event["previous_date"]
    move = event["move_pct"] / 100
    today, previous = rows.get(d), rows.get(before)
    checks = {}
    for name, series in sorted(second.items()):
        if d in series and before in series:
            checks[name] = 100 * (series[d] / series[before] - 1)
    flags = []
    if event["settlement"]:
        flags.append("settlement_value")
    following = sorted(x for x in rows if x > d)[:1]
    if following and previous and previous["adj_close"]:
        if abs(rows[following[0]]["adj_close"] / previous["adj_close"] - 1) < 0.2 * abs(move):
            flags.append("reverses_next_session")
    if today and not today["volume"]:
        flags.append("no_volume")
    if today and today["stock_splits"] not in (None, 0, 1):
        flags.append("split_recorded")
    if any(abs((1 + move) / k - 1) <= 0.02 for k in SPLIT_RATIOS):
        flags.append("split_like_ratio")
    if (today and previous and previous["close"] and not today["dividends"]
            and today["stock_splits"] in (None, 0, 1)
            and abs((today["close"] / previous["close"] - 1) - move) > 0.1 and not event["settlement"]):
        flags.append("raw_and_adjusted_differ")
    volume = None
    earlier = [rows[x]["volume"] for x in sorted(x for x in rows if x < d)[-20:] if rows[x]["volume"]]
    if today and today["volume"] and earlier:
        volume = today["volume"] / st.median(earlier)
    corroborated = any(abs(v - event["move_pct"]) <= 5 for v in checks.values())
    suspect = [f for f in flags if f != "settlement_value"]
    status = "corroborated" if corroborated else "suspect" if suspect else "unverified"
    return dict(status=status, flags=flags, source=today["source"] if today else None,
                previous_source=previous["source"] if previous else None,
                volume_vs_median_20=round(volume, 2) if volume else None,
                second_source_move_pct={k: round(v, 2) for k, v in checks.items()} or None)


def price_moves(data_root, events):
    """events {(label, date): event with the runs that held it}. Adds the classification."""
    labels = sorted({t for t, _ in events})
    con = duckdb.connect()
    rows = collections.defaultdict(dict)
    for t, d, close, adjusted, volume, dividends, splits, source in con.execute(
            "SELECT ticker,CAST(date AS DATE),close,adj_close,volume,dividends,stock_splits,source "
            "FROM read_parquet(?) WHERE list_contains(?,ticker) ORDER BY ticker,date",
            [str(Path(data_root) / "normalized/sp500-v1/daily_prices_sp500.parquet"), labels]).fetchall():
        rows[t][d] = dict(close=close, adj_close=adjusted, volume=volume, dividends=dividends,
                          stock_splits=splits, source=source)
    second = collections.defaultdict(lambda: collections.defaultdict(dict))
    for snapshot in ("market34-v2", "core34-v2"):
        path = Path(data_root) / "normalized" / snapshot / "daily_prices_yahoo.parquet"
        for t, d, v in con.execute("SELECT symbol,session_date,adjusted_close FROM read_parquet(?) "
                                   "WHERE list_contains(?,symbol)", [str(path), labels]).fetchall():
            second[t][snapshot][d] = v
    con.close()
    return [dict(events[key], **classify(events[key], rows[key[0]], second[key[0]])) for key in sorted(events)]


# ---------------------------------------------------------------- reporting

def provisional(results):
    """What the verdict rule can say before the Phase 9 and 10 inputs exist (U_PIT, window R)."""
    out = {}
    for strategy in RANKED:
        control = MATCHED.get(strategy, "EW-Q")

        def excess(universe, window):
            return (results[universe][strategy][window]["metrics"]["cagr_pct"]
                    - results[universe][control][window]["metrics"]["cagr_pct"])
        positive = sum(excess(HEADLINE, w) > 0 for w in SUBPERIODS)
        point, unseen = excess(HEADLINE, "R"), excess("U_UNSEEN", "R")
        out[strategy] = dict(
            matched_control=control, excess_cagr_pp_R=point, excess_cagr_pp_R_U_UNSEEN=unseen,
            positive_subperiods=positive,
            data_rule="passes" if results["coverage"][HEADLINE]["v7"]["R"]["data_covered_share"] >= 0.75
            else "inconclusive_for_data",
            supported_still_possible=positive >= 2 and unseen > 0,
            refuted_needs_random_percentile=point <= 0,
            status="provisional: bootstrap and random portfolios are Phase 9, Holm is Phase 10")
    return out


def check_ladder(results, path):
    """U_PIT (S09: U150) must equal the corrected configuration of the committed ladder."""
    ladder = json.loads(Path(path).read_text())["strategies"]
    names = {"EqualWeight": "EW-Q", "S09-EqualWeight": "S09-EW"}
    compared = 0
    for strategy, windows in ladder.items():
        mine = names.get(strategy, strategy)
        universe = "U150" if mine in S09_MODELS else HEADLINE
        for window, report in windows.items():
            for k in ("final_nav", "max_drawdown_pct", "sharpe"):
                value = results[universe][mine][window]["metrics"][k]
                if not math.isclose(value, report["corrected"][k], rel_tol=1e-9):
                    raise ValueError(f"Differs from the attribution ladder: {mine} {window} {k}")
            compared += 1
    return compared


def run(data_root, results_root, out, report_dir, commit, non_reproducible, workers=None):
    data_root, results_root, out, report_dir = map(Path, (data_root, results_root, out, report_dir))
    if report_dir.exists():
        raise FileExistsError("Refusing to overwrite " + str(report_dir))
    workers = workers or max(1, (os.cpu_count() or 5) - 4)
    s09_cohort = set(json.loads((data_root / "runs/legacy-s09/cohort.json").read_text())["cohort"])
    datasets = {name: Dataset(data_root, spec, s09_cohort, workers)
                for name, spec in dict(VARIANTS, cohort34=COHORT34).items()}
    if len({tuple(d.days) for d in datasets.values()}) != 1:
        raise ValueError("Datasets have different sessions")
    signals = {}
    for variant in VARIANTS:
        for universe in UNIVERSES if variant == "corrected" else (HEADLINE,):
            dataset = datasets["cohort34" if universe == "U34" else variant]
            ids = universe_ids(dataset, universe)
            for profile in ("v7", "v6"):
                signals[(variant, universe, profile)] = dataset.signals(ids, profile)
            signals[(variant, universe, "qarp")] = dataset.qarp_signals(ids)
        print("signals", variant, flush=True)
    head = datasets["corrected"]
    benchmark = {}
    for window in WINDOWS:
        start, end = bounds(head.days, window)
        result = simulate(head.data, signals[("corrected", HEADLINE, "v7")], "SPY", start, end)
        benchmark[window] = protocol_metrics.returns(result)
        if window == "C":
            benchmark["Y26C"] = protocol_metrics.returns(segment(result, 2026)[0])
    out.mkdir(parents=True, exist_ok=False)
    _STATE.update(datasets=datasets, signals=signals, benchmark=benchmark, out=out)
    todo = tasks()
    results = {u: collections.defaultdict(dict) for u in UNIVERSES}
    sizes = collections.defaultdict(lambda: collections.defaultdict(dict))
    variants = {v: collections.defaultdict(dict) for v in VARIANTS if v != "corrected"}
    holdings = collections.defaultdict(dict)
    events, failures = {}, []
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        for done, (task, found) in enumerate(pool.imap(_task, todo, chunksize=1), 1):
            variant, universe, strategy, window, n = task
            if found["error"]:
                failures.append(dict(variant=variant, universe=universe, strategy=strategy, window=window,
                                     positions=n, error=found["error"]))
                continue
            target = (sizes[strategy][str(n)] if n else
                      results[universe][strategy] if variant == "corrected" else variants[variant][strategy])
            target.update(found["windows"])
            if window == "C" and variant == "corrected" and not n:
                held = found["book"]
                holdings[universe][strategy] = (dict(names=len(held)) if strategy.startswith(("EW", "S09-EW")) else
                                                {t: round(w, 4) for t, w in sorted(held.items(), key=lambda x: (-x[1], x[0]))})
            for move in found["moves"]:
                event = events.setdefault((move["label"], move["date"]),
                                          dict({k: v for k, v in move.items() if k != "contribution_pp"}, held_in=[]))
                event["held_in"].append(dict(variant=variant, universe=universe, strategy=strategy, window=window,
                                             positions=n, contribution_pp=round(move["contribution_pp"], 3)))
            if done % 100 == 0:
                print(f"  {done}/{len(todo)}", flush=True)
    for strategy in ("SPY", "QQQ"):
        for universe in UNIVERSES:
            results[universe][strategy] = results[HEADLINE][strategy]
    cover = {u: {f: coverage(datasets["cohort34" if u == "U34" else "corrected"], u, signals[("corrected", u, f)])
                 for f in ("v7", "v6", "qarp")} for u in UNIVERSES}
    results = {u: dict(v) for u, v in results.items()}
    results["coverage"] = cover
    checks = dict(runs=len(todo), failed=len(failures))
    verdicts = None
    if not failures:
        checks["ladder_strategy_windows_equal"] = check_ladder(results, LADDER)
        verdicts = provisional(results)
    latest = {u: latest_session(datasets["cohort34" if u == "U34" else "corrected"], u) for u in UNIVERSES}
    moves = price_moves(data_root, events)
    write_json(out / "latest.json", latest)
    write_json(out / "price_moves.json.gz", moves, True)
    artifacts = {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    inputs = {k: v for d in datasets.values() for k, v in d.manifests.items()}
    manifest = dict(status="completed_corrected" if not failures else "completed_with_failures", run_id=out.name,
                    engine="corrected", engine_version="corrected-1.0", commit=commit,
                    non_reproducible=non_reproducible, protocol_sha256=digest(PROTOCOL), inputs=inputs,
                    python=platform.python_version(), duckdb=duckdb.__version__, end=head.days[-1], fee=FEE,
                    seeds="none: deterministic", windows={k: [v[0], v[1] or str(head.days[-1])] for k, v in WINDOWS.items()},
                    source_hashes={p: digest(Path(p)) for p in SOURCES}, checks=checks, failures=failures,
                    artifacts=artifacts)
    write_json(out / "run.json", manifest)
    head_info = dict(run_id=out.name, run_sha256=digest(out / "run.json"), commit=commit,
                     non_reproducible=non_reproducible, protocol_sha256=manifest["protocol_sha256"],
                     end=head.days[-1], fee=FEE)
    report_dir.mkdir(parents=True)

    def save(name, content):
        with (report_dir / name).open("x", encoding="utf-8") as f:
            json.dump(dict(head_info, **content), f, separators=(",", ":"), allow_nan=False, default=str)
            f.write("\n")
    save("results.json", dict(window_labels=WINDOW_LABELS, matched_control={s: MATCHED.get(s, "EW-Q") for s in RANKED},
                              inputs=inputs, checks=checks, failures=failures, coverage=cover,
                              provisional_status=verdicts,
                              universes={u: results[u] for u in UNIVERSES}))
    save("n_sensitivity.json", dict(universe=HEADLINE, results=sizes))
    save("sensitivities.json", dict(universe=HEADLINE, results=variants))
    # Public copy of the events: derived returns and ratios only, no price or volume.
    save("price_moves.json", dict(bound_pct=100 * BIG_MOVE, events=[
        dict({k: v for k, v in e.items() if k != "held_in"}, runs_held=len(e["held_in"]),
             max_abs_contribution_pp=max((x["contribution_pp"] for x in e["held_in"]), key=abs),
             universes=sorted({x["universe"] for x in e["held_in"]}),
             headline={f"{x['strategy']}/{x['window']}": x["contribution_pp"] for x in e["held_in"]
                       if x["variant"] == "corrected" and x["universe"] == HEADLINE
                       and x["positions"] is None and x["window"] in ("R", "Y26R", "C")})
        for e in moves]))
    save(f"latest-{head.days[-1]}.json", dict(disclaimer=DISCLAIMER, signal_date=head.days[-1], fresh=latest,
                                              continuous_run_holdings=holdings))
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--results-root", type=Path, default=Path("results/independent-audit"))
    p.add_argument("--out", type=Path, default=Path("data/runs/corrected-v3"))
    p.add_argument("--report", type=Path, default=Path("results/independent-audit/corrected"))
    p.add_argument("--workers", type=int)
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    m = run(a.data_root, a.results_root, a.out, a.report, commit, require_clean(commit, dirty, a.allow_dirty), a.workers)
    print(json.dumps(dict(run_id=m["run_id"], status=m["status"], checks=m["checks"]), indent=2))


if __name__ == "__main__":
    main()
