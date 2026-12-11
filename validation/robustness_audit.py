"""Phase 9: robustness and random portfolios of the audit (protocol v3, dataset v3).

    python -m validation.robustness_audit

Contexts: the legacy engine on U34 (S09: U150) and the corrected engine on U34, U_PIT, U_UNSEEN
(S09 also on U150). validation.robustness stays the small legacy CLI of the research API; this
module reuses its primitives. Nothing is fitted or selected: every scenario is listed, a failed
run is listed with its error. Trades, NAV and per-trial metrics stay in data/runs; only
aggregates are written to results/. No network.

Choices the protocol leaves open, fixed before the first run of this module:
- Windows: R is the part of the continuous run C up to 2025-12-31 (the engines are causal, so it
  equals a run that stops there), Y26C its 2026 part, Y26R a run that restarts the capital.
- Slippage is an extra proportional cost on traded notional on top of the 0.10% fee.
- A scenario's equal weight control follows the scenario's calendar and cost; SPY and QQQ pay
  the scenario's cost. N changes every ranked sleeve; frequency and phase change every sleeve of
  S04 and do not apply to S11, whose topology is its calendar.
- Contributors are the largest gross profits over R of the base run. "original" keeps the factor
  percentiles of the full eligible set; "reranked" recomputes them without the excluded names.
  The equal weight control is not changed by a contributor exclusion.
- Random portfolios: a uniform ranking per signal and sleeve with the strategy's own allocation,
  positions, calendar and fee. A percentile is the share of trials at or below the strategy.
  Percentiles with zero fee are a diagnostic, because random rankings trade more.
- Regimes are the v6 SPY regimes at the close before each quarter.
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
import time
import traceback

import duckdb

from backtesting import corrected, engine
from backtesting import run_corrected as rc
from backtesting.run import PROTOCOL, git_state, require_clean, write_json
from factors.engine import Data, components
from ingestion.normalize import digest
from strategies import qarp
from strategies.ranking import SPECS
from validation import qarp_replication as qr
from validation.metrics import contributions
from validation.pit_data import PITData
from validation.robustness import daily_log, distribution, paired_bootstrap, random_planner, stable_seed, exclude
from validation.parity import CHECKPOINTS

MASTER_SEED = 20261210
TRIALS = 1000
BOOTSTRAP_TRIALS = 5000
BLOCKS = (21, 63)
FEE = 0.001
INITIAL = 10000.0
START = dt.date(2013, 1, 1)
R_END = dt.date(2025, 12, 31)
RESET = dt.date(2026, 1, 1)
WINDOWS = ("R", "C", "Y26C", "Y26R")
FIELDS = ("cagr_pct", "max_drawdown_pct", "sharpe", "annual_turnover", "final_nav")
RANKED = rc.RANKED
CONTEXTS = (("legacy", "U34"), ("legacy", "U150"), ("corrected", "U34"), ("corrected", "U150"),
            ("corrected", "U_PIT"), ("corrected", "U_UNSEEN"))
# name, group, fee, positions, frequency, phase (None keeps the strategy's own value)
SCENARIOS = (
    [("base", "base", FEE, None, None, None)]
    + [(f"fee_{label}", "cost", fee, None, None, None) for label, fee in (("0", 0.0), ("25", 0.0025), ("50", 0.005))]
    + [(f"slip_{bps}bps", "slippage", round(FEE + bps / 10000, 6), None, None, None) for bps in (5, 10, 25)]
    + [(f"N{n}", "positions", FEE, n, None, None) for n in (5, 10, 15, 20)]
    + [(f"every_{f}m", "frequency", FEE, None, f, 0) for f in (1, 3, 6, 12)]
    + [(f"quarterly_phase_{p}", "phase", FEE, None, 3, p) for p in range(3)]
    + [(f"semiannual_phase_{p}", "phase", FEE, None, 6, p) for p in range(6)])
STRESS = (("2015-08 to 2016-02", "2015-07-31", "2016-02-29"), ("2018-10 to 2018-12", "2018-09-30", "2018-12-31"),
          ("2020-02-19 to 2020-03-23", "2020-02-19", "2020-03-23"), ("2022", "2021-12-31", "2022-12-31"))
NAMED = {"MRNA": "one-day +177% on 2026-08-19", "DF": "2013-05-24 move classed suspect"}
SOURCES = ("validation/robustness_audit.py", "validation/robustness.py", "backtesting/engine.py",
           "backtesting/corrected.py", "backtesting/run_corrected.py", "strategies/ranking.py", "strategies/qarp.py",
           "factors/engine.py", "validation/pit_data.py", "validation/qarp_replication.py", "validation/metrics.py")
_STATE = {}
_CACHE = {}


# ---------------------------------------------------------------- strategies

def strategies_of(context):
    if context == ("legacy", "U34"):
        return [s for s in RANKED if s != "S09"]
    if context[1] == "U150":
        return ["S09"]
    return list(RANKED)


def family(strategy):
    return "qarp" if strategy == "S09" else rc.profile_of(strategy)


def parts(strategy, n=None, freq=None, phase=None):
    """((spec, phase), ...) of the sleeves of a scenario; None when it does not apply."""
    if strategy == "S11" and freq is not None:
        return None
    base = [(("QARP4", "PO1", n or 10, 3), 0)] if strategy == "S09" else rc.legs(strategy, n)
    if freq is None:
        return tuple(base)
    return tuple(((spec[0], spec[1], spec[2], freq), phase) for spec, _ in base)


def control_parts(strategy, freq=None, phase=None):
    """The matched equal weight of a scenario: the strategy's calendar, or the scenario's."""
    mode = "EqualWeight" if strategy == "S09" else "Universe"
    if strategy == "S11":
        return tuple(((mode, "PO1", 0, 6), p) for p in range(6))
    own = 6 if strategy in ("S01", "S02") else 3
    return (((mode, "PO1", 0, freq or own), phase or 0),)


def control_family(strategy):
    return "qarp" if strategy == "S09" else "v7"


def benchmark_parts(name):
    return ((SPECS[name], 0),)


def run_key(context, fam, legs, fee=FEE, drop=(), variant=None):
    return (context, fam, legs, fee, tuple(sorted(drop)), variant)


# ---------------------------------------------------------------- signals

def rerank(signals, drop, profile, g12_of, g5=None):
    """Recompute the factor percentiles without the excluded names. g5: fixed groups (legacy)."""
    out = {}
    for d, s in signals.items():
        rows = {t: z for t, z in s["features"].items() if t not in drop}
        if not rows:
            raise ValueError("Exclusion exhausts eligible universe")
        groups5 = g5 if g5 is not None else s["g5"]
        el, ranks, blocks = components(rows, groups5, g12_of(s["signal_date"], rows), profile)
        row = dict(s, features=el, ranks=ranks, blocks=blocks)
        if g5 is None:
            row["g5"] = {t: groups5[t] for t in el}
        out[d] = row
    return out


def qarp_planner(date, signal, mode, allocation, n, held, g5):
    """qarp.planner; names in signal["drop"] are skipped after scoring the full set."""
    drop = signal.get("drop")
    if not drop:
        return qarp.planner(date, signal, mode, allocation, n, held, g5)
    features = signal["features"]
    if mode == "EqualWeight":
        names = [t for t in features if t not in drop]
        return {t: 1 / len(names) for t in names}
    scores = qarp.scores(features, mode)
    order = [t for t in sorted(scores, key=lambda t: (-scores[t], t)) if t not in drop]
    return {t: 1 / n for t in order[:n]}


class Context:
    """Market data and monthly signals of one engine and universe."""
    def __init__(self, engine_name, universe, data, signals):
        self.engine, self.universe, self.data, self.by_family = engine_name, universe, data, signals

    def g12(self, signal_date, names):
        if self.engine == "legacy":
            return self.data.G12
        return {t: PITData.state(self.data.S[t], signal_date)[3] for t in names}

    def signals(self, fam, drop=(), variant=None):
        base = self.by_family[fam]
        if not drop:
            return base
        key = (self.engine, self.universe, fam, drop, variant)
        if key not in _CACHE:
            names = set(drop)
            if fam == "qarp":
                if variant == "original":
                    _CACHE[key] = {d: dict(s, drop=names) for d, s in base.items()}
                else:
                    _CACHE[key] = {}
                    for d, s in base.items():
                        rows = {t: z for t, z in s["features"].items() if t not in names}
                        _CACHE[key][d] = dict(s, features=rows, blocks=rows)
            elif variant == "original":
                _CACHE[key] = exclude(base, names)
            else:
                g5 = self.data.G5 if self.engine == "legacy" else None
                _CACHE[key] = rerank(base, names, fam, self.g12, g5)
        return _CACHE[key]

    def simulate(self, signals, fam, legs, start, end, fee, planners=None):
        signals = {d: s for d, s in signals.items() if start <= d <= end}
        sleeves = []
        for i, (spec, phase) in enumerate(legs):
            planner = planners[i] if planners else None
            capital = INITIAL / len(legs)
            if fam == "qarp":
                options = {} if self.engine == "legacy" else dict(exec_filter=False, unfilled=True, exact_fee=True,
                                                                  known_exits=True)
                r = engine.simulate(self.data, signals, start, end, spec, fee, capital, phase,
                                    planner=planner or qarp_planner, **options)
            else:
                simulate = engine.simulate if self.engine == "legacy" else corrected.simulate
                r = simulate(self.data, signals, start, end, spec, fee, capital, phase, planner=planner)
            sleeves.append(r)
        return sleeves[0] if len(sleeves) == 1 else engine.combine(sleeves, INITIAL)


# ---------------------------------------------------------------- windows and metrics

def slices(continuous, reset):
    """{window: result} of a continuous run and a 2026 reset run."""
    nav = [r for r in continuous["nav"] if r["date"] <= R_END]
    fills = [f for f in continuous["fills"] if f["date"] <= R_END]
    before = nav[-1]["nav"]
    after = [r for r in continuous["nav"] if r["date"] > R_END]
    shared = dict(missing_position_days=0, forced_exits=0)
    return {"R": dict(shared, nav=nav, fills=fills, initial=continuous["initial"]),
            "C": continuous,
            "Y26C": dict(shared, nav=after, fills=[f for f in continuous["fills"] if f["date"] > R_END], initial=before),
            "Y26R": reset}


def metric_row(result):
    m = engine.metrics(result)
    return [m[k] for k in FIELDS]


def run_windows(context, signals, fam, legs, fee, planners=None):
    end = context.data.days[-1]
    return slices(context.simulate(signals, fam, legs, START, end, fee, planners),
                  context.simulate(signals, fam, legs, RESET, end, fee, planners))


def _run(key):
    """One deterministic run: metrics per window, NAV series and R contributions."""
    context_key, fam, legs, fee, drop, variant = key
    try:
        context = _STATE["contexts"][context_key]
        found = run_windows(context, context.signals(fam, drop, variant), fam, legs, fee)
        return key, dict(
            metrics={w: metric_row(r) for w, r in found.items()},
            nav={w: (r["initial"], [(x["date"], x["nav"]) for x in r["nav"]]) for w, r in found.items() if w != "Y26C"},
            contributions=contributions(found["R"]), error=None)
    except Exception:  # reported in the aggregate, never skipped silently
        return key, dict(error=traceback.format_exc(limit=3))


def planners_for(context_key, strategy, trial, sleeves):
    engine_name, universe = context_key
    return [random_planner(stable_seed(MASTER_SEED, engine_name, universe, strategy, "random", trial, i))
            for i in range(sleeves)]


def trial_row(context, context_key, strategy, trial):
    """One random portfolio: {window: [metrics]} plus CAGR without fees."""
    legs, fam = parts(strategy), family(strategy)
    signals = context.signals(fam)
    out = {w: metric_row(r) for w, r in
           run_windows(context, signals, fam, legs, FEE, planners_for(context_key, strategy, trial, len(legs))).items()}
    free = run_windows(context, signals, fam, legs, 0.0, planners_for(context_key, strategy, trial, len(legs)))
    out["zero_fee_cagr"] = {w: engine.metrics(free[w])["cagr_pct"] for w in WINDOWS}
    out["trial"] = trial
    return out


def _random(task):
    context_key, strategy, first, last = task
    started = time.monotonic()
    rows, errors = [], []
    for trial in range(first, last):
        try:
            rows.append(trial_row(_STATE["contexts"][context_key], context_key, strategy, trial))
        except Exception:
            errors.append(dict(trial=trial, error=traceback.format_exc(limit=3)))
    return task, rows, errors, time.monotonic() - started


def series(pair):
    initial, nav = pair
    return dict(initial=initial, nav=[dict(date=d, nav=v) for d, v in nav])


def _bootstrap(task):
    name, candidate, benchmark, block, seed, trials = task
    r = paired_bootstrap(series(candidate), series(benchmark), trials, block, seed, difference=True)
    return name, r


# ---------------------------------------------------------------- regimes

def regime(prices, days, i):
    """v6 regime at the close of session i: Bull, Bear, Recovery or Sideways."""
    closes = [prices[d] for d in days[i - 199:i + 1]]
    last, fast, slow = closes[-1], st.mean(closes[-50:]), st.mean(closes)
    if last > fast and last > slow:
        returns = [b / a - 1 for a, b in zip(closes[-64:], closes[-63:])]
        if st.stdev(returns) * math.sqrt(252) <= 0.20:
            return "Bull"
    if last <= fast and last <= slow:
        return "Bear"
    if last <= slow and last > fast:
        return "Recovery"
    return "Sideways"


def quarter_regimes(prices, days):
    """{(year, quarter): regime} for every quarter from 2013."""
    out = {}
    for i in range(1, len(days)):
        d = days[i]
        key = (d.year, (d.month - 1) // 3 + 1)
        if d >= START and key not in out:
            out[key] = regime(prices, days, i - 1)
    return out


def by_regime(nav_pair, labels):
    """{regime: (sum of daily log returns, sessions)} over R."""
    initial, nav = nav_pair
    out = collections.defaultdict(lambda: [0.0, 0])
    previous = initial
    for d, v in nav:
        if d <= R_END:
            cell = out[labels[(d.year, (d.month - 1) // 3 + 1)]]
            cell[0] += math.log(v / previous)
            cell[1] += 1
        previous = v
    return out


def stress_window(nav_pair, base, end):
    """Return and maximum drawdown from the last close at or before base to the last at or before end."""
    values = [v for d, v in nav_pair[1] if d <= end]
    start = sum(d <= base for d, _ in nav_pair[1]) - 1
    values = values[start:]
    peak, drawdown = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        drawdown = min(drawdown, v / peak - 1)
    return [100 * (values[-1] / values[0] - 1), 100 * drawdown]


# ---------------------------------------------------------------- inputs

def load_contexts(data_root, workers):
    data_root = Path(data_root)
    cohort = json.loads((data_root / "runs/legacy-s09/cohort.json").read_text())
    out, inputs = {}, {}

    legacy = Data(data_root / "raw/core34-v2", data_root / "normalized/core34-v2", data_root / "validation/core34-v2.json")
    end = legacy.days[-1]
    features = legacy.features(START, end)
    out[("legacy", "U34")] = Context("legacy", "U34", legacy,
                                     {p: legacy.rank(features, p) for p in ("v7", "v6")})
    market, records, _, _, s09_inputs = qr.load(data_root, cohort)
    out[("legacy", "U150")] = Context("legacy", "U150", market, {"qarp": qr.signals(market, records, end)})
    inputs.update(core34=legacy.provenance, s09=s09_inputs)

    s09_cohort = set(cohort["cohort"])
    datasets = {"all": rc.Dataset(data_root, rc.VARIANTS["corrected"], s09_cohort, workers),
                "U34": rc.Dataset(data_root, rc.COHORT34, s09_cohort, workers)}
    for engine_name, universe in CONTEXTS:
        if engine_name != "corrected":
            continue
        dataset = datasets["U34" if universe == "U34" else "all"]
        ids = rc.universe_ids(dataset, universe)
        # U150 serves S09 only; v7 is still needed for the SPY and QQQ runs.
        signals = {p: dataset.signals(ids, p) for p in (("v7",) if universe == "U150" else ("v7", "v6"))}
        signals["qarp"] = dataset.qarp_signals(ids)
        out[(engine_name, universe)] = Context(engine_name, universe, dataset.data, signals)
        inputs.update(dataset.manifests)
    # Histories start on different days; the sessions every window uses must be the same.
    if len({tuple(d for d in c.data.days if d >= START) for c in out.values()}) != 1:
        raise ValueError("Datasets have different sessions")
    return out, inputs


def committed(results_root):
    """{(context, strategy, window): CAGR} of the committed base runs, for the consistency check."""
    results_root = Path(results_root)
    out = {}
    core = json.loads((results_root / "legacy/core34-v2.json").read_text())["window_results"]
    for strategy, windows in core.items():
        for w in WINDOWS:
            if w in windows:
                out[(("legacy", "U34"), strategy, w)] = windows[w]["cagr_pct"]
    s09 = json.loads((results_root / "legacy/s09.json").read_text())["window_results"]
    for w in WINDOWS:
        if w in s09["QARP4/N10/3M"]:
            out[(("legacy", "U150"), "S09", w)] = s09["QARP4/N10/3M"][w]["cagr_pct"]
    universes = json.loads((results_root / "corrected/results.json").read_text())["universes"]
    for context in CONTEXTS:
        if context[0] == "corrected":
            for strategy in strategies_of(context):
                for w in WINDOWS:
                    out[(context, strategy, w)] = universes[context[1]][strategy][w]["metrics"]["cagr_pct"]
    return out


def reported_excess(path=CHECKPOINTS):
    """Dossier CAGR of each strategy minus its Universe or Equal Weight control, 2013-2025."""
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["metric"] == "cagr_pct" and r["window"] == "2013-2025"
                and (r["table"] == "V.1" or (r["table"] == "qarp-results" and r["positions"] in ("", "10")
                                             and r["rebalance"] != "1/7"))]
    value = {(r["table"], r["strategy"]): float(r["value"]) for r in rows}
    out = {s: value[("V.1", s)] - value[("V.1", "EqualWeight")] for s in RANKED if s != "S09"}
    qarp_rows = {s.split("/")[0]: v for (table, s), v in value.items() if table == "qarp-results"}
    out["S09"] = qarp_rows["S09"] - qarp_rows["EqualWeight"]
    return out


# ---------------------------------------------------------------- plan of runs

def scenario_keys(context, strategy, scenario):
    """{role: run key} of one scenario, or None when it does not apply."""
    _, _, fee, n, freq, phase = scenario
    legs = parts(strategy, n, freq, phase)
    if legs is None:
        return None
    return {"strategy": run_key(context, family(strategy), legs, fee),
            "EW": run_key(context, control_family(strategy), control_parts(strategy, freq, phase), fee),
            "SPY": run_key(context, "v7" if context != ("legacy", "U150") else "qarp", benchmark_parts("SPY"), fee),
            "QQQ": run_key(context, "v7" if context != ("legacy", "U150") else "qarp", benchmark_parts("QQQ"), fee)}


def pooled(pool, function, tasks, label):
    started = time.monotonic()
    out = list(pool.imap_unordered(function, tasks, chunksize=1))
    seconds = round(time.monotonic() - started, 1)
    print(f"{label}: {len(tasks)} tasks in {seconds}s", flush=True)
    return out, dict(batch=label, tasks=len(tasks), seconds=seconds)


def rounded(value, digits=4):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v, digits) for v in value]
    return value


def percentile(values, observed):
    return sum(v <= observed for v in values) / len(values)


def summarize_random(rows, candidate, control, zero_candidate):
    """Distributions and percentiles of one strategy and universe."""
    out = {}
    for w in WINDOWS:
        cell = dict(trials=len(rows))
        for i, field in enumerate(FIELDS[:4]):
            values = [r[w][i] for r in rows]
            d = distribution(values)
            cell[field] = dict(candidate=candidate[w][i], percentile=percentile(values, candidate[w][i]),
                               mean=d["mean"], p025=d["p025"], median=d["median"], p975=d["p975"])
        excess = [r[w][0] - control[w][0] for r in rows]
        d = distribution(excess)
        cell["excess_vs_ew_pp"] = dict(candidate=candidate[w][0] - control[w][0],
                                       fraction_trials_positive=sum(v > 0 for v in excess) / len(excess),
                                       mean=d["mean"], p025=d["p025"], median=d["median"], p975=d["p975"])
        free = [r["zero_fee_cagr"][w] for r in rows]
        cell["zero_fee_cagr_pct"] = dict(candidate=zero_candidate[w][0],
                                         percentile=percentile(free, zero_candidate[w][0]))
        out[w] = cell
    return out


def distinct_share(rows, window):
    """Share of distinct (sleeves, fee) configurations of a strategy with excess over EW above 0."""
    seen = {row["config"]: row["metrics"][window][0] - row["control"][window][0] > 0 for row in rows}
    return sum(seen.values()) / len(seen), len(seen)


def run(data_root, results_root, out, report_dir, commit, non_reproducible, workers=None, trials=TRIALS,
        bootstrap_trials=BOOTSTRAP_TRIALS):
    data_root, results_root, out, report_dir = map(Path, (data_root, results_root, out, report_dir))
    if report_dir.exists():
        raise FileExistsError("Refusing to overwrite " + str(report_dir))
    workers = workers or max(1, (os.cpu_count() or 5) - 4)
    started = time.monotonic()
    contexts, inputs = load_contexts(data_root, workers)
    runtime = [dict(batch="load", tasks=len(contexts), seconds=round(time.monotonic() - started, 1))]
    out.mkdir(parents=True, exist_ok=False)
    _STATE.update(contexts=contexts)
    failures = []

    plan_of = {(c, s, sc[0]): scenario_keys(c, s, sc) for c in CONTEXTS for s in strategies_of(c) for sc in SCENARIOS}
    done = {}
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        def execute(keys, label):
            todo = sorted(set(keys) - set(done), key=repr)
            found, info = pooled(pool, _run, todo, label)
            runtime.append(info)
            for key, value in found:
                done[key] = value
                if value["error"]:
                    failures.append(dict(run=repr(key), error=value["error"]))

        execute([k for keys in plan_of.values() if keys for k in keys.values()], "scenarios")

        # Exclusions need the contributors of the base runs.
        exclusion_plan = {}
        for context in CONTEXTS:
            ctx = contexts[context]
            for strategy in strategies_of(context):
                base = plan_of[(context, strategy, "base")]["strategy"]
                if done[base]["error"]:
                    continue
                pnl = done[base]["contributions"]
                ordered = sorted(pnl, key=lambda t: (-pnl[t], t))
                for n in (1, 3, 5):
                    for variant in ("original", "reranked"):
                        exclusion_plan[(context, strategy, f"top{n}", variant)] = run_key(
                            context, family(strategy), parts(strategy), FEE, ordered[:n], variant)
            for name in NAMED:
                fams = [f for f, signals in ctx.by_family.items()
                        if any(name in s["blocks"] for s in signals.values())]
                if not fams:
                    continue
                for strategy in strategies_of(context):
                    base = done[plan_of[(context, strategy, "base")]["strategy"]]
                    if family(strategy) not in fams or base["error"]:
                        continue
                    for variant in ("original", "reranked"):
                        # MRNA: S02 only; DF: the strategies that held it.
                        if name == "MRNA" and strategy == "S02" or name == "DF" and name in base["contributions"]:
                            exclusion_plan[(context, strategy, name, variant)] = run_key(
                                context, family(strategy), parts(strategy), FEE, (name,), variant)
                    if name == "DF":
                        exclusion_plan[(context, strategy, name, "control")] = run_key(
                            context, control_family(strategy), control_parts(strategy), FEE, (name,), "original")
        execute(exclusion_plan.values(), "exclusions")

        # Random portfolios.
        chunk = max(1, min(25, trials))
        random_tasks = [(c, s, i, min(i + chunk, trials)) for c in CONTEXTS for s in strategies_of(c)
                        for i in range(0, trials, chunk)]
        found, info = pooled(pool, _random, random_tasks, "random portfolios")
        runtime.append(info)
        random_rows = collections.defaultdict(list)
        seconds = collections.Counter()
        for (context, strategy, first, last), rows, errors, elapsed in found:
            random_rows[(context, strategy)] += rows
            seconds[(context, strategy)] += elapsed
            failures += [dict(run=f"random {context} {strategy} trial {e['trial']}", error=e["error"]) for e in errors]
        for key in random_rows:
            random_rows[key].sort(key=lambda r: r["trial"])
        # The same seed must give the same metrics, in another process and order.
        sample = [(c, s) for c, s in (random_rows) if s in ("S01", "S04", "S09", "S10", "S11")]
        for context, strategy in sorted(sample):
            again = trial_row(contexts[context], context, strategy, trials - 1)
            if again != random_rows[(context, strategy)][-1]:
                raise ValueError(f"Random trial is not reproducible: {context} {strategy}")

        # Paired block bootstraps of the base runs.
        boot_tasks = []
        def candidates(context, strategy):
            keys = plan_of[(context, strategy, "base")]
            yield "base", keys["strategy"]
            for variant in ("original", "reranked"):
                key = exclusion_plan.get((context, strategy, "MRNA", variant))
                if key and strategy == "S02":
                    yield "without_MRNA_" + variant, key
        for context in CONTEXTS:
            for strategy in strategies_of(context):
                keys = plan_of[(context, strategy, "base")]
                for label, key in candidates(context, strategy):
                    for benchmark in ("SPY", "QQQ", "EW"):
                        for w in ("R", "C", "Y26R"):
                            if done[key]["error"] or done[keys[benchmark]]["error"]:
                                continue
                            for block in BLOCKS:
                                seed = stable_seed(MASTER_SEED, context, strategy, benchmark, w, block)
                                boot_tasks.append(((context, strategy, label, benchmark, w, block),
                                                   done[key]["nav"][w], done[keys[benchmark]]["nav"][w], block, seed,
                                                   bootstrap_trials))
        found, info = pooled(pool, _bootstrap, boot_tasks, "bootstraps")
        runtime.append(info)
        boots = dict(found)

    return write_reports(contexts, inputs, plan_of, done, exclusion_plan, random_rows, seconds, boots, failures,
                         runtime, results_root, out, report_dir, commit, non_reproducible, workers, trials,
                         bootstrap_trials)


# ---------------------------------------------------------------- reports

def label_of(context):
    return "/".join(context)


def write_reports(contexts, inputs, plan_of, done, exclusion_plan, random_rows, seconds, boots, failures, runtime,
                  results_root, out, report_dir, commit, non_reproducible, workers, trials, bootstrap_trials):
    def metrics_of(key):
        return None if key is None or done[key]["error"] else done[key]["metrics"]

    # Consistency with the committed base runs.
    reference = committed(results_root)
    compared = 0
    for (context, strategy, w), value in reference.items():
        keys = plan_of.get((context, strategy, "base"))
        if keys is None:  # controls of the legacy file
            continue
        mine = metrics_of(keys["strategy"])
        if mine is None:
            continue
        if not math.isclose(mine[w][0], value, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(f"Base run differs from the committed result: {context} {strategy} {w}")
        compared += 1

    scenarios, scenario_rows = collections.defaultdict(dict), collections.defaultdict(list)
    for (context, strategy, name), keys in plan_of.items():
        if keys is None:
            scenarios[label_of(context)].setdefault(strategy, {})[name] = "not_applicable"
            continue
        row = {role: metrics_of(key) for role, key in keys.items()}
        if any(v is None for v in row.values()):
            scenarios[label_of(context)].setdefault(strategy, {})[name] = "failed"
            continue
        scenarios[label_of(context)].setdefault(strategy, {})[name] = {
            w: row["strategy"][w][:4] + [row["strategy"][w][0] - row[b][w][0] for b in ("EW", "SPY", "QQQ")]
            for w in WINDOWS}
        scenario_rows[(context, strategy)].append(dict(
            config=(keys["strategy"][2], keys["strategy"][3]), metrics=row["strategy"],
            control=row["EW"]))

    random_report = collections.defaultdict(dict)
    for (context, strategy), rows in random_rows.items():
        keys = plan_of[(context, strategy, "base")]
        free = plan_of[(context, strategy, "fee_0")]["strategy"]
        cell = summarize_random(rows, metrics_of(keys["strategy"]), metrics_of(keys["EW"]), metrics_of(free))
        extra = {}
        for variant in ("original", "reranked"):
            key = exclusion_plan.get((context, strategy, "MRNA", variant))
            if key and strategy == "S02" and metrics_of(key):
                extra[variant] = {w: percentile([r[w][0] for r in rows], metrics_of(key)[w][0]) for w in WINDOWS}
        if extra:
            cell["cagr_percentile_without_MRNA"] = extra
        random_report[label_of(context)][strategy] = cell

    bootstrap_report = collections.defaultdict(dict)
    for (context, strategy, label, benchmark, w, block), r in boots.items():
        target = bootstrap_report[label_of(context)].setdefault(strategy, {}).setdefault(label, {})
        target.setdefault(benchmark, {}).setdefault(w, {})[str(block)] = dict(
            geometric_relative_pct=[r["observed_annualized_geometric_relative_pct"], r["interval"]["p025"],
                                    r["interval"]["p975"]],
            cagr_difference_pp=[r["observed_cagr_difference_pp"], r["cagr_difference_pp"]["p025"],
                                r["cagr_difference_pp"]["p975"]],
            fraction_positive=r["fraction_positive"])

    exclusion_report = collections.defaultdict(dict)
    for (context, strategy, label, variant), key in exclusion_plan.items():
        target = exclusion_report[label_of(context)].setdefault(strategy, {}).setdefault(label, {})
        found = metrics_of(key)
        if found is None:
            target[variant] = "failed"
            continue
        control = metrics_of(plan_of[(context, strategy, "base")]["EW"])
        if variant == "control":
            target[variant] = {w: found[w][:3] for w in WINDOWS}
        else:
            target[variant] = {w: found[w][:3] + [found[w][0] - control[w][0]] for w in WINDOWS}
            target["excluded"] = list(key[4])

    regimes, labels_by_engine = {}, {}
    for context in CONTEXTS:
        data = contexts[context].data
        labels = quarter_regimes(data.P["SPY"], data.days)
        count = collections.Counter(v for (year, _), v in labels.items() if year <= R_END.year)
        labels_by_engine.setdefault(context[0], dict(quarters_R=dict(count), quarters={
            f"{y}Q{q}": v for (y, q), v in labels.items()}))
        for strategy in strategies_of(context):
            keys = plan_of[(context, strategy, "base")]
            if any(metrics_of(k) is None for k in keys.values()):
                continue
            splits = {role: by_regime(done[key]["nav"]["C"], labels) for role, key in keys.items()}
            cell = {}
            for name, (total, n) in splits["strategy"].items():
                cell[name] = dict(sessions=n, annualised_pct=100 * math.expm1(total * 252 / n), **{
                    f"relative_{b}_pct": 100 * math.expm1((total - splits[b][name][0]) * 252 / n)
                    for b in ("EW", "SPY", "QQQ")})
            stress = {}
            for name, base, end in STRESS:
                base, end = dt.date.fromisoformat(base), dt.date.fromisoformat(end)
                stress[name] = {role: stress_window(done[key]["nav"]["C"], base, end) for role, key in keys.items()}
            regimes.setdefault(label_of(context), {})[strategy] = dict(regimes=cell, stress=stress)

    excess = reported_excess()
    summary = collections.defaultdict(dict)
    for context in CONTEXTS:
        for strategy in strategies_of(context):
            rows = scenario_rows.get((context, strategy))
            if not rows or (context, strategy) not in random_rows:
                continue
            keys = plan_of[(context, strategy, "base")]
            cell = {}
            for w in ("R", "C"):
                share, count = distinct_share(rows, w)
                cell[w] = dict(share_scenarios_excess_ew_positive=share, scenarios=count)
            mine, control = metrics_of(keys["strategy"]), metrics_of(keys["EW"])
            stressed = scenarios[label_of(context)][strategy]["fee_25"]
            top5 = exclusion_report[label_of(context)][strategy]["top5"]
            random_cell = random_report[label_of(context)][strategy]
            cell["R"].update(
                excess_ew_pp=mine["R"][0] - control["R"][0], excess_ew_pp_at_025_fee=stressed["R"][4],
                economically_relevant=stressed["R"][4] >= 2,
                random_cagr_percentile=random_cell["R"]["cagr_pct"]["percentile"],
                excess_ew_pp_without_top5={v: top5[v]["R"][3] for v in ("original", "reranked")},
                reported_excess_ew_pp=excess[strategy])
            boot = bootstrap_report[label_of(context)][strategy]["base"]["EW"]["R"]
            point = mine["R"][0] - control["R"][0]
            cell["R"]["refutation_inputs"] = dict(
                half_reported_excess_pp=excess[strategy] / 2,
                upper_cagr_difference_below_half={b: boot[str(b)]["cagr_difference_pp"][2] < excess[strategy] / 2
                                                  for b in BLOCKS},
                upper_geometric_relative_below_half={b: boot[str(b)]["geometric_relative_pct"][2] < excess[strategy] / 2
                                                     for b in BLOCKS},
                point_not_positive_and_percentile_below_075=point <= 0
                and random_cell["R"]["cagr_pct"]["percentile"] < 0.75)
            summary[label_of(context)][strategy] = cell

    write_json(out / "random_trials.json.gz",
               {f"{label_of(c)}/{s}": rows for (c, s), rows in sorted(random_rows.items())}, True)
    write_json(out / "base_nav.json.gz", {
        f"{label_of(c)}/{s}/{role}": done[key]["nav"] for c in CONTEXTS for s in strategies_of(c)
        for role, key in plan_of[(c, s, "base")].items() if not done[key]["error"]}, True)
    artifacts = {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    checks = dict(deterministic_runs=len(done), failed=len(failures), base_windows_equal_committed=compared,
                  random_trials_per_strategy_and_universe={
                      f"{label_of(c)}/{s}": len(v) for (c, s), v in sorted(random_rows.items())})
    manifest = dict(status="completed_robustness" if not failures else "completed_with_failures", run_id=out.name,
                    commit=commit, non_reproducible=non_reproducible, protocol_sha256=digest(PROTOCOL), inputs=inputs,
                    python=platform.python_version(), duckdb=duckdb.__version__, workers=workers,
                    seeds=dict(master=MASTER_SEED, derivation="validation.robustness.stable_seed"),
                    trials=trials, bootstrap_trials=bootstrap_trials, source_hashes={p: digest(Path(p)) for p in SOURCES},
                    runtime=runtime, random_worker_seconds={f"{label_of(c)}/{s}": round(v, 1)
                                                            for (c, s), v in sorted(seconds.items())},
                    checks=checks, failures=failures, artifacts=artifacts)
    write_json(out / "run.json", manifest)
    head = dict(run_id=out.name, run_sha256=digest(out / "run.json"), commit=commit,
                non_reproducible=non_reproducible, protocol_sha256=manifest["protocol_sha256"],
                end=str(contexts[CONTEXTS[0]].data.days[-1]))
    report_dir.mkdir(parents=True)

    def save(name, content):
        with (report_dir / name).open("x", encoding="utf-8") as f:
            json.dump(rounded(dict(head, **content), 3), f, separators=(",", ":"), allow_nan=False, default=str)
            f.write("\n")

    save("summary.json", dict(checks=checks, failures=failures, runtime=runtime, results=summary))
    save("scenarios.json", dict(
        fields=list(FIELDS[:4]) + ["excess_ew_pp", "excess_spy_pp", "excess_qqq_pp"],
        scenarios={s[0]: dict(group=s[1], fee=s[2], positions=s[3], frequency_months=s[4], phase=s[5])
                   for s in SCENARIOS}, results=scenarios))
    save("random.json", dict(trials=trials, results=random_report))
    save("bootstrap.json", dict(trials=bootstrap_trials, triple="observed, p025, p975", results=bootstrap_report))
    save("exclusion.json", dict(fields="cagr_pct, max_drawdown_pct, sharpe, excess_ew_pp", named=NAMED,
                                results=exclusion_report))
    save("regimes.json", dict(labels=labels_by_engine, stress_fields="return_pct, max_drawdown_pct",
                              results=regimes))
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--results-root", type=Path, default=Path("results/independent-audit"))
    p.add_argument("--out", type=Path, default=Path("data/runs/robustness-v3"))
    p.add_argument("--report", type=Path, default=Path("results/independent-audit/robustness"))
    p.add_argument("--workers", type=int)
    p.add_argument("--trials", type=int, default=TRIALS)
    p.add_argument("--bootstrap-trials", type=int, default=BOOTSTRAP_TRIALS)
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    m = run(a.data_root, a.results_root, a.out, a.report, commit, require_clean(commit, dirty, a.allow_dirty),
            a.workers, a.trials, a.bootstrap_trials)
    print(json.dumps(dict(run_id=m["run_id"], status=m["status"], failed=m["checks"]["failed"],
                          runtime=m["runtime"]), indent=2))


if __name__ == "__main__":
    main()
