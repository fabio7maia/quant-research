"""Phase 10: search-space inference, walk-forward, factor regressions and ranking tests.

    python -m validation.inference_run

Protocol v3 section 9 on dataset v3. Strategy and control series are the base runs of Phase 9
(verified by checksum); the 144-configuration grid, the yearly folds and the ranking cohorts are
computed here with the same engines and signals. Nothing is fitted or tuned. Trades are not kept;
daily grid NAV stays in data/runs, Git gets aggregates. No network.

Choices the protocol leaves open, fixed before the first run of this module (all corrected
results had already been seen):
- Grid: CFOBlend, CFOGrowth, Profitability, EqualFactors x PO1-PO6 x {N5 every 1, 3, 6, 12
  months; N10 and N15 quarterly}. "EqualWeight" for the search-space tests is the quarterly one.
- Search-space statistic: mean daily log excess over R. SPA recentring "consistent" is the
  headline; lower and upper are reported.
- Primary p-values at both frozen blocks (21 and 63 sessions). "Holm p < 0.05" needs both, as
  the refutation rule does. The family is corrected U_PIT S01-S11; legacy and U_UNSEEN families
  are secondary.
- Deflated Sharpe: the trial variance is that of the 144 grid of the same engine and universe
  (U34 for legacy, U_PIT for corrected; S09 has no grid of its own). 144 is the documented grid,
  200 the protocol's estimate with ensembles and calendar phases; both are lower bounds.
- Folds: each year restarts the capital with the frozen rules; 2026 is partial.
- Selection walk-forward: the trailing window is the three calendar years before the year; the
  pick earns that year; a change of pick costs 0.10% of the traded weight.
- Ranking cohorts: signals of January, April, July and October 2013-2025, horizons 3 and 12 months.
- Regressions: monthly returns of the continuous run minus RF on Mkt-RF, SMB, HML, RMW, CMA and
  Mom, up to the last published factor month; Newey-West lag 6.
"""
import argparse
import collections
import datetime as dt
import gzip
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import statistics as st
import time

import duckdb

from backtesting import run_corrected as rc
from backtesting.run import PROTOCOL, git_state, require_clean, write_json
from ingestion.normalize import digest
from strategies import qarp
from strategies.ranking import score
from validation import inference as inf
from validation import ranking_ic as ric
from validation import robustness_audit as ra

SELECTORS = ("CFOBlend", "CFOGrowth", "Profitability", "EqualFactors")
ALLOCATIONS = ("PO1", "PO2", "PO3", "PO4", "PO5", "PO6")
SHAPES = ((5, 1), (5, 3), (5, 6), (5, 12), (10, 3), (15, 3))
GRID = {f"{s}/{a}/N{n}/{f}M": (s, a, n, f) for s in SELECTORS for a in ALLOCATIONS for n, f in SHAPES}
GRID_CONTEXTS = (("legacy", "U34"), ("corrected", "U_PIT"))
# Grid cells that are also legacy strategies: a consistency check with the Phase 9 base runs.
SAME_AS = {"S01": "CFOGrowth/PO5/N5/6M", "S02": "CFOBlend/PO5/N5/6M", "S03": "CFOGrowth/PO5/N5/3M",
           "S06": "CFOBlend/PO1/N5/3M", "S07": "Profitability/PO1/N5/3M", "S10": "EqualFactors/PO6/N5/3M"}
RANKED = ra.RANKED
# family name: (context of each strategy)
FAMILIES = {"legacy/U34": lambda s: ("legacy", "U150" if s == "S09" else "U34"),
            "corrected/U_PIT": lambda s: ("corrected", "U_PIT"),
            "corrected/U_UNSEEN": lambda s: ("corrected", "U_UNSEEN")}
PRIMARY = "corrected/U_PIT"
SEED = ra.MASTER_SEED
TRIALS = 5000
BLOCKS = (21, 63)
SEARCH_BLOCK = 21
DSR_TRIALS = (144, 200)
FEE = ra.FEE
FOLD_YEARS = tuple(range(2016, 2027))
SELECTION_YEARS = tuple(range(2016, 2027))
FACTORS = ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom")
HORIZONS = (3, 12)
SOURCES = ("validation/inference_run.py", "validation/inference.py", "validation/ranking_ic.py",
           "validation/independent.py", "validation/robustness_audit.py", "strategies/ranking.py",
           "strategies/qarp.py", "backtesting/engine.py", "backtesting/corrected.py", "backtesting/run_corrected.py",
           "factors/engine.py", "validation/pit_data.py", "validation/parity.py", "backtesting/run.py")
ROW_ID = ("table", "strategy", "label", "window", "metric", "rebalance", "fee_pct", "dossier_line")
_STATE = {}


def label(context):
    return "/".join(context)


def log_returns(initial, nav):
    values = [initial] + [v for _, v in nav]
    return [math.log(b / a) for a, b in zip(values, values[1:])]


def simple_returns(initial, nav):
    values = [initial] + [v for _, v in nav]
    return [b / a - 1 for a, b in zip(values, values[1:])]


def aligned(a, b):
    if [d for d, _ in a] != [d for d, _ in b]:
        raise ValueError("Unaligned series")


# ---------------------------------------------------------------- inputs

def base_runs(results_root, run_dir):
    """Phase 9 base series {(context, strategy, role): {window: (initial, [(date, value)])}}."""
    committed = json.loads((Path(results_root) / "robustness/summary.json").read_text())
    run_dir = Path(run_dir)
    if digest(run_dir / "run.json") != committed["run_sha256"]:
        raise ValueError("Local robustness run is not the committed one")
    manifest = json.loads((run_dir / "run.json").read_text())
    if digest(run_dir / "base_nav.json.gz") != manifest["artifacts"]["base_nav.json.gz"]:
        raise ValueError("Base NAV integrity failure")
    with gzip.open(run_dir / "base_nav.json.gz", "rt") as f:
        raw = json.load(f)
    out = {}
    for key, windows in raw.items():
        engine_name, universe, strategy, role = key.split("/")
        out[((engine_name, universe), strategy, role)] = {
            w: (initial, [(dt.date.fromisoformat(d), v) for d, v in nav]) for w, (initial, nav) in windows.items()}
    return out, dict(run_id=committed["run_id"], run_sha256=committed["run_sha256"])


def factor_months(data_root):
    """{(year, month): {series: decimal return}} of the French factor files."""
    path = Path(data_root) / "normalized/sp500-v1/academic_monthly_returns.parquet"
    con = duckdb.connect()
    rows = con.execute("SELECT month,series,return_decimal FROM read_parquet(?) WHERE weighting='factor'",
                       [str(path)]).fetchall()
    con.close()
    out = collections.defaultdict(dict)
    for month, series, value in rows:
        if value is not None:
            out[(month.year, month.month)][series.strip()] = value
    return dict(out), digest(path)


# ---------------------------------------------------------------- grid

def grid_run(task):
    context_key, name = task
    context = _STATE["contexts"][context_key]
    end = context.data.days[-1]
    result = context.simulate(context.signals("v7"), "v7", ((GRID[name], 0),), ra.START, end, FEE)
    weights = {}
    for row in result["nav"]:
        weights.setdefault(row["date"].year, {t: v / row["nav"] for t, v in row["book"].items()})
    return task, dict(initial=result["initial"], nav=[(r["date"], r["nav"]) for r in result["nav"]], weights=weights)


def until(curve, last=ra.R_END):
    return curve["initial"], [(d, v) for d, v in curve["nav"] if d <= last]


def cell_metrics(initial, nav):
    returns = simple_returns(initial, nav)
    years = (nav[-1][0] - nav[0][0]).days / 365.25
    peak, drawdown = initial, 0.0
    for _, v in nav:
        peak = max(peak, v)
        drawdown = min(drawdown, v / peak - 1)
    return dict(cagr_pct=100 * ((nav[-1][1] / initial) ** (1 / years) - 1), max_drawdown_pct=100 * drawdown,
                sharpe=inf.sharpe(returns) * math.sqrt(252))


def search_task(task):
    context, benchmark = task
    curves, series = _STATE["grid"][context], _STATE["base"][(context, "S03", benchmark)]["R"]
    other = log_returns(*series)
    differences = {}
    for name, curve in curves.items():
        initial, nav = until(curve)
        aligned(nav, series[1])
        differences[name] = [a - b for a, b in zip(log_returns(initial, nav), other)]
    result = inf.superior_ability(differences, TRIALS, SEARCH_BLOCK,
                                  ra.stable_seed(SEED, context, benchmark, "spa"))
    return task, result


# ---------------------------------------------------------------- multiplicity, deflated Sharpe

def centred_task(task):
    family, strategy, block = task
    context = FAMILIES[family](strategy)
    mine, control = (_STATE["base"][(context, strategy, role)]["R"] for role in ("strategy", "EW"))
    aligned(mine[1], control[1])
    excess = [a - b for a, b in zip(log_returns(*mine), log_returns(*control))]
    return task, inf.centered_test([excess], TRIALS, block, ra.stable_seed(SEED, context, strategy, "holm", block))


def multiplicity(tests):
    out = {}
    for family in FAMILIES:
        cell = {s: dict(matched_control=rc.MATCHED.get(s, "EW-Q"),
                        annualised_log_excess_pct=tests[(family, s, BLOCKS[0])]["observed_annualized_geometric_relative_pct"])
                for s in RANKED}
        for block in BLOCKS:
            raw = {s: tests[(family, s, block)]["p_raw"] for s in RANKED}
            holm, bh = inf.holm(raw), inf.benjamini_hochberg(raw)
            for s in RANKED:
                cell[s][f"block_{block}"] = dict(p_raw=raw[s], p_holm=holm[s], p_bh=bh[s])
        for s in RANKED:
            cell[s]["holm_below_0_05_both_blocks"] = all(cell[s][f"block_{b}"]["p_holm"] < 0.05 for b in BLOCKS)
        out[family] = dict(primary=family == PRIMARY, strategies=cell)
    return out


def supported_inputs(results_root, tests):
    """The four conditions of the protocol's "supported" status on U_PIT, window R."""
    results_root = Path(results_root)
    universes = json.loads((results_root / "corrected/results.json").read_text())["universes"]
    robustness = json.loads((results_root / "robustness/summary.json").read_text())["results"][PRIMARY]
    out = {}
    for s in RANKED:
        control = rc.MATCHED.get(s, "EW-Q")

        def excess(universe, window):
            return (universes[universe][s][window]["metrics"]["cagr_pct"]
                    - universes[universe][control][window]["metrics"]["cagr_pct"])
        row = dict(holm_below_0_05=tests[PRIMARY]["strategies"][s]["holm_below_0_05_both_blocks"],
                   random_percentile=robustness[s]["R"]["random_cagr_percentile"],
                   positive_subperiods=sum(excess("U_PIT", w) > 0 for w in rc.SUBPERIODS),
                   excess_cagr_pp_U_UNSEEN=excess("U_UNSEEN", "R"))
        row["supported_condition_met"] = (row["holm_below_0_05"] and row["random_percentile"] >= 0.95
                                          and row["positive_subperiods"] >= 2 and row["excess_cagr_pp_U_UNSEEN"] > 0)
        out[s] = row
    return out


def deflated(base, grid):
    out = {}
    for context in GRID_CONTEXTS:
        family = label(context)
        quarterly = base[(context, "S03", "EW")]["R"]
        sharpes = {"total": [], "active_vs_ew": []}
        for curve in grid[context].values():
            initial, nav = until(curve)
            mine = simple_returns(initial, nav)
            sharpes["total"].append(inf.sharpe(mine))
            sharpes["active_vs_ew"].append(inf.sharpe([a - b for a, b in zip(mine, simple_returns(*quarterly))]))
        variance = {k: st.variance(v) for k, v in sharpes.items()}
        rows = {}
        for s in RANKED:
            where = FAMILIES[family](s)
            mine = simple_returns(*base[(where, s, "strategy")]["R"])
            control = simple_returns(*base[(where, s, "EW")]["R"])
            row = {}
            for kind, series in (("total", mine), ("active_vs_ew", [a - b for a, b in zip(mine, control)])):
                skew, kurtosis = inf.shape(series)
                row[kind] = dict(sharpe_annualised=inf.sharpe(series) * math.sqrt(252), skew=skew, kurtosis=kurtosis,
                                 psr_vs_zero=inf.probabilistic_sharpe(inf.sharpe(series), 0.0, len(series), skew, kurtosis),
                                 trials={str(n): inf.deflated_sharpe(series, variance[kind], n) for n in DSR_TRIALS})
            rows[s] = row
        out[family] = dict(grid_sharpe_sd_annualised={k: math.sqrt(v * 252) for k, v in variance.items()},
                           grid_sharpe_max_annualised={k: max(v) * math.sqrt(252) for k, v in sharpes.items()},
                           strategies=rows)
    return out


# ---------------------------------------------------------------- walk-forward

def fold_keys(context, strategy):
    keys = ra.scenario_keys(context, strategy, ra.SCENARIOS[0])
    return {role: keys[role] for role in ("strategy", "EW", "SPY")}


def fold_run(task):
    key, year = task
    context_key, fam, legs, fee, _, _ = key
    context = _STATE["contexts"][context_key]
    start = dt.date(year, 1, 1)
    end = min(dt.date(year, 12, 31), context.data.days[-1])
    result = context.simulate(context.signals(fam), fam, legs, start, end, fee)
    return task, 100 * (result["nav"][-1]["nav"] / result["initial"] - 1)


def fold_report(plan, returns):
    out = {}
    for family in ("legacy/U34", PRIMARY):
        cell = {}
        for s in RANKED:
            keys = plan[(family, s)]
            years = {str(y): {role: returns[(key, y)] for role, key in keys.items()} for y in FOLD_YEARS}
            full = [years[str(y)] for y in FOLD_YEARS if y <= 2025]
            cell[s] = dict(
                years=years,
                full_years=len(full),
                beats_ew=sum(r["strategy"] > r["EW"] for r in full),
                beats_spy=sum(r["strategy"] > r["SPY"] for r in full),
                mean_excess_ew_pp=st.mean(r["strategy"] - r["EW"] for r in full),
                median_excess_ew_pp=st.median(r["strategy"] - r["EW"] for r in full),
                partial_2026_excess_ew_pp=years["2026"]["strategy"] - years["2026"]["EW"])
        out[family] = cell
    return out


def benchmark_curve(series):
    initial, nav = series
    return dict(initial=initial, nav=nav, weights={d.year: {"index": 1.0} for d, _ in nav})


def selection_report(grid, base):
    out = {}
    for context in GRID_CONTEXTS:
        curves = dict(grid[context])
        controls = {role: benchmark_curve(base[(context, "S03", role)]["C"]) for role in ("EW", "SPY", "QQQ")}
        curves.update(controls)

        def both(series):
            return {"2016-2025": inf.performance([x for x in series if x[0] <= ra.R_END]),
                    "2016-END": inf.performance(series)}

        def constant(name):
            return inf.chain(curves, {y: name for y in SELECTION_YEARS}, FEE)

        constants = {name: constant(name) for name in grid[context]}
        oos = {name: both(series) for name, series in constants.items()}
        yearly = {y: {} for y in SELECTION_YEARS}
        for name, series in constants.items():
            values = dict(series)
            days = [d for d, _ in series]
            first, inside = inf.spans(days, list(SELECTION_YEARS))
            for y in SELECTION_YEARS:
                yearly[y][name] = values[inside[y][-1]] / values[first[y]] - 1
        full = {name: cell_metrics(*until(curve)) for name, curve in grid[context].items()}
        cell = dict(controls={role: both(constant(role)) for role in controls})
        distribution = [oos[name]["2016-2025"]["cagr_pct"] for name in grid[context]]
        cell["grid_oos_2016_2025_cagr_pct"] = dict(min=min(distribution), median=st.median(distribution),
                                                   max=max(distribution))
        for metric, full_key in (("cagr", "cagr_pct"), ("sharpe", "sharpe")):
            choices, detail = {}, {}
            for y in SELECTION_YEARS:
                past = {name: inf.trailing(curve, y, metric) for name, curve in grid[context].items()}
                pick = min(past, key=lambda k: (-past[k], k))
                choices[y] = pick
                following = yearly[y]
                detail[str(y)] = dict(
                    pick=pick,
                    next_year_return_pct=100 * following[pick],
                    next_year_percentile=sum(v <= following[pick] for v in following.values()) / len(following),
                    spearman_trailing_vs_next=ric.spearman([past[k] for k in grid[context]],
                                                           [following[k] for k in grid[context]]))
            performance = both(inf.chain(curves, choices, FEE))
            winner = min(full, key=lambda k: (-full[k][full_key], k))
            complete = [detail[str(y)] for y in SELECTION_YEARS if y <= 2025]
            cell[metric] = dict(
                choices=detail, switches=sum(choices[y] != choices[y - 1] for y in SELECTION_YEARS[1:]),
                walk_forward=performance,
                walk_forward_percentile_among_constant_configs=sum(
                    v <= performance["2016-2025"]["cagr_pct"] for v in distribution) / len(distribution),
                mean_next_year_percentile=st.mean(x["next_year_percentile"] for x in complete),
                mean_spearman_trailing_vs_next=st.mean(x["spearman_trailing_vs_next"] for x in complete),
                in_sample_winner=dict(name=winner, in_sample_2013_2025=full[winner], same_span=oos[winner]))
        out[label(context)] = cell
    return out


# ---------------------------------------------------------------- ranking tests

def signal_scores(context, selector):
    """{execution date: {name: score}}."""
    if selector == "QARP4":
        return {d: qarp.scores(s["features"], "QARP4") for d, s in context.by_family["qarp"].items()}
    signals = context.by_family["v6" if selector == "CashQuality" else "v7"]
    return {d: score(s, selector) for d, s in signals.items()}


def ranking_report(contexts):
    factor_selectors = ("CFOGrowth", "CFOBlend", "Profitability", "EqualFactors", "Consensus", "CashQuality")
    plans = {("legacy", "U34"): factor_selectors, ("legacy", "U150"): ("QARP4",),
             ("corrected", "U_PIT"): factor_selectors + ("QARP4",),
             ("corrected", "U_UNSEEN"): factor_selectors + ("QARP4",)}
    out = {}
    for context_key, selectors in plans.items():
        context = contexts[context_key]
        data, terminal = context.data, getattr(context.data, "terminal", {})
        cache = {}
        for selector in selectors:
            scores = signal_scores(context, selector)
            entries = sorted(d for d in scores if d.month in (1, 4, 7, 10) and 2013 <= d.year <= 2025)
            cell = {}
            for horizon in HORIZONS:
                found, status = {}, collections.Counter()
                for entry in entries:
                    returns = {}
                    for t in scores[entry]:
                        key = (t, entry, horizon)
                        if key not in cache:
                            cache[key] = ric.forward_return(data.days, data.P.get(t, {}), terminal.get(t), entry, horizon)
                        value, how = cache[key]
                        status[how] += 1
                        if value is not None:
                            returns[t] = value
                    result = ric.cohort(scores[entry], returns)
                    if result:
                        found[entry] = result
                    else:
                        status["cohort_too_small"] += 1
                row = dict(entries=len(entries), name_status=dict(sorted(status.items())),
                           quarterly=ric.summarize(list(found.values())))
                if horizon == 12:
                    row["annual_january"] = ric.summarize([c for d, c in found.items() if d.month == 1])
                cell[f"{horizon}M"] = row
            out.setdefault(label(context_key), {})[selector] = cell
    return out


# ---------------------------------------------------------------- regressions

def regression_report(base, factors):
    last = max(m for m, v in factors.items() if all(f in v for f in FACTORS + ("RF",)))
    windows = {"R": lambda m: m <= (2025, 12), "to_last_factor_month": lambda m: m <= last}
    out = {}
    for family in ("legacy/U34", PRIMARY, "corrected/U_UNSEEN"):
        where = FAMILIES[family]
        series = {s: (base[(where(s), s, "strategy")]["C"], base[(where(s), s, "EW")]["C"]) for s in RANKED}
        anchor = where("S03")
        for name, role in (("EW-Q", "EW"), ("SPY", "SPY"), ("QQQ", "QQQ")):
            series[name] = (base[(anchor, "S03", role)]["C"], None)
        rows = {}
        for name, (mine, control) in series.items():
            returns = inf.monthly_returns(*mine)
            matched = inf.monthly_returns(*control) if control else None
            cell = {}
            for window, keep in windows.items():
                months = sorted(m for m in returns if keep(m) and m >= (2013, 1))
                if any(m not in factors for m in months):
                    raise ValueError("Missing factor month")
                x = [(f, [factors[m][f] for m in months]) for f in FACTORS]
                fit = inf.newey_west([returns[m] - factors[m]["RF"] for m in months], x)
                row = dict(first="%d-%02d" % months[0], last="%d-%02d" % months[-1], months=len(months),
                           r_squared=fit["r_squared"], alpha_annualised_pct=1200 * fit["coefficients"]["alpha"]["value"],
                           alpha_t=fit["coefficients"]["alpha"]["t"], alpha_p=fit["coefficients"]["alpha"]["p"],
                           betas={f: fit["coefficients"][f]["value"] for f in FACTORS},
                           beta_t={f: fit["coefficients"][f]["t"] for f in FACTORS})
                if matched:
                    active = inf.newey_west([returns[m] - matched[m] for m in months], x)
                    row["active_vs_ew"] = dict(
                        alpha_annualised_pct=1200 * active["coefficients"]["alpha"]["value"],
                        alpha_t=active["coefficients"]["alpha"]["t"], r_squared=active["r_squared"],
                        betas={f: active["coefficients"][f]["value"] for f in FACTORS})
                cell[window] = row
            rows[name] = cell
        out[family] = rows
    return out, "%d-%02d" % last


# ---------------------------------------------------------------- parity of PO2-PO4

def parity_report(results_root, comparison_path):
    """The checkpoint rows that Phase 3 could not compute; every other row must be unchanged."""
    before = json.loads((Path(results_root) / "legacy/core34-v2.json").read_text())
    after = json.loads(Path(comparison_path).read_text())

    def identity(row):
        return tuple(row[k] for k in ROW_ID)
    old = {identity(r): r for r in before["rows"]}
    if len(old) != len(before["rows"]) or sorted(old) != sorted(identity(r) for r in after["rows"]):
        raise ValueError("Checkpoint rows differ from the committed comparison")
    new_rows, unchanged = [], 0
    for row in after["rows"]:
        previous = old[identity(row)]
        if previous.get("reason", "").startswith("allocation PO"):
            new_rows.append(row)
            continue
        same = previous["status"] == row["status"] and (
            "actual" not in row or math.isclose(row["actual"], previous["actual"], rel_tol=1e-9, abs_tol=1e-9))
        if not same:
            raise ValueError("A previously reported row changed: " + repr(identity(row)))
        unchanged += 1
    by_metric = {}
    for row in new_rows:
        if "delta" in row:
            by_metric.setdefault(row["metric"], []).append(abs(row["delta"]))
    return dict(parity_run_id=after["run_id"], parity_run_sha256=after["run_sha256"], parity_commit=after["commit"],
                unchanged_rows=unchanged, new_rows=len(new_rows),
                status_counts=dict(sorted(collections.Counter(r["status"] for r in new_rows).items())),
                max_abs_delta={k: max(v) for k, v in sorted(by_metric.items())}, rows=new_rows)


# ---------------------------------------------------------------- run

def run(data_root, results_root, base_dir, parity_path, out, report_dir, commit, non_reproducible, workers=None):
    data_root, results_root, out, report_dir = map(Path, (data_root, results_root, out, report_dir))
    if report_dir.exists():
        raise FileExistsError("Refusing to overwrite " + str(report_dir))
    workers = workers or max(1, (os.cpu_count() or 5) - 4)
    runtime, started = [], time.monotonic()

    def timed(batch):
        nonlocal started
        runtime.append(dict(batch=batch, seconds=round(time.monotonic() - started, 1)))
        print(batch, runtime[-1]["seconds"], flush=True)
        started = time.monotonic()

    base, base_identity = base_runs(results_root, base_dir)
    contexts, inputs = ra.load_contexts(data_root, workers)
    factors, factor_sha = factor_months(data_root)
    parity = parity_report(results_root, parity_path)
    out.mkdir(parents=True, exist_ok=False)
    _STATE.update(contexts=contexts, base=base)
    timed("load")

    plan = {(family, s): fold_keys(FAMILIES[family](s), s) for family in ("legacy/U34", PRIMARY) for s in RANKED}
    fold_tasks = sorted({(key, y) for keys in plan.values() for key in keys.values() for y in FOLD_YEARS}, key=repr)
    pool_of = multiprocessing.get_context("fork").Pool
    with pool_of(workers) as pool:
        grid = collections.defaultdict(dict)
        for (context, name), curve in pool.map(grid_run, [(c, n) for c in GRID_CONTEXTS for n in GRID], chunksize=1):
            grid[context][name] = curve
        timed("grid")
        folds = dict(pool.map(fold_run, fold_tasks, chunksize=4))
        timed("folds")
    grid = dict(grid)

    checked = 0
    for context in GRID_CONTEXTS:
        for strategy, name in SAME_AS.items():
            expected = base[(context, strategy, "strategy")]["C"][1]
            got = grid[context][name]["nav"]
            aligned(got, expected)
            if any(not math.isclose(a, b, rel_tol=1e-9) for (_, a), (_, b) in zip(got, expected)):
                raise ValueError(f"Grid differs from the Phase 9 base run: {context} {strategy}")
            checked += 1

    _STATE.update(grid=grid)
    with pool_of(workers) as pool:
        search = dict(pool.map(search_task, [(c, b) for c in GRID_CONTEXTS for b in ("SPY", "EW")], chunksize=1))
        timed("search_space_tests")
        tests = dict(pool.map(centred_task, [(f, s, b) for f in FAMILIES for s in RANKED for b in BLOCKS],
                              chunksize=1))
        timed("centred_bootstraps")

    holm = multiplicity(tests)
    reports = {
        "search_space.json": dict(
            window="R", trials=TRIALS, mean_block=SEARCH_BLOCK,
            results={label(c): {b: search[(c, b)] for b in ("SPY", "EW")} for c in GRID_CONTEXTS}),
        "grid.json": dict(window="R", fields="cagr_pct, max_drawdown_pct, sharpe", results={
            label(c): {n: list(cell_metrics(*until(curve)).values()) for n, curve in grid[c].items()}
            for c in GRID_CONTEXTS}),
        "multiplicity.json": dict(window="R", trials=TRIALS, blocks=list(BLOCKS), families=holm,
                                  supported_inputs=supported_inputs(results_root, holm)),
        "deflated_sharpe.json": dict(window="R", trials=list(DSR_TRIALS), results=deflated(base, grid)),
    }
    timed("multiplicity_and_deflated_sharpe")
    reports["walk_forward.json"] = dict(folds=fold_report(plan, folds), selection=selection_report(grid, base))
    timed("walk_forward")
    reports["ranking.json"] = dict(results=ranking_report(contexts))
    timed("ranking")
    regressions, last_month = regression_report(base, factors)
    reports["regressions.json"] = dict(lags=6, factors=list(FACTORS), last_factor_month=last_month,
                                       factor_file_sha256=factor_sha, results=regressions)
    reports["parity_po.json"] = parity
    timed("regressions")

    write_json(out / "grid_nav.json.gz", {f"{label(c)}/{n}": curve["nav"] for c in GRID_CONTEXTS
                                          for n, curve in grid[c].items()}, True)
    write_json(out / "folds.json.gz", [dict(run=repr(k), year=y, return_pct=v) for (k, y), v in folds.items()], True)
    artifacts = {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    checks = dict(grid_configurations=len(GRID), grid_runs=sum(map(len, grid.values())),
                  grid_cells_equal_base_runs=checked, fold_runs=len(folds), centred_tests=len(tests), failed=0)
    manifest = dict(status="completed_inference", run_id=out.name, commit=commit, non_reproducible=non_reproducible,
                    protocol_sha256=digest(PROTOCOL), inputs=inputs, base_runs=base_identity,
                    parity_run=dict(run_id=parity["parity_run_id"], run_sha256=parity["parity_run_sha256"]),
                    factor_file_sha256=factor_sha, python=platform.python_version(), duckdb=duckdb.__version__,
                    workers=workers, seeds=dict(master=SEED, derivation="validation.robustness.stable_seed"),
                    trials=TRIALS, source_hashes={p: digest(Path(p)) for p in SOURCES}, runtime=runtime,
                    checks=checks, artifacts=artifacts)
    write_json(out / "run.json", manifest)
    head = dict(run_id=out.name, run_sha256=digest(out / "run.json"), commit=commit,
                non_reproducible=non_reproducible, protocol_sha256=manifest["protocol_sha256"],
                end=str(contexts[("corrected", "U_PIT")].data.days[-1]))
    report_dir.mkdir(parents=True)
    for name, content in reports.items():
        with (report_dir / name).open("x", encoding="utf-8") as f:
            json.dump(ra.rounded(dict(head, **content), 6), f, separators=(",", ":"), allow_nan=False, default=str)
            f.write("\n")
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--results-root", type=Path, default=Path("results/independent-audit"))
    p.add_argument("--base-run", type=Path, default=Path("data/runs/robustness-v3"))
    p.add_argument("--parity", type=Path, default=Path("data/runs/legacy-core34-v2-p10/comparison.json"))
    p.add_argument("--out", type=Path, default=Path("data/runs/inference-v3"))
    p.add_argument("--report", type=Path, default=Path("results/independent-audit/inference"))
    p.add_argument("--workers", type=int)
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    m = run(a.data_root, a.results_root, a.base_run, a.parity, a.out, a.report, commit,
            require_clean(commit, dirty, a.allow_dirty), a.workers)
    print(json.dumps(dict(run_id=m["run_id"], checks=m["checks"], runtime=m["runtime"]), indent=2))


if __name__ == "__main__":
    main()
