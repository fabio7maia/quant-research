"""Phase 6: legacy replication of S09 (QARP4) and its controls on the 150-name hash sample.

    python -m validation.qarp_replication

Legacy rules (protocol, without the v3 corrected rules): current ticker table for identity,
filed <= signal date, prices of sp500-data rows with source yahoo, execution-day eligibility,
approximate fee sizing. Trades and daily NAV stay in data/runs; only aggregates are written
to results/. No network.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import math
from pathlib import Path
import platform
import statistics as st

import duckdb

from backtesting.engine import annual_returns, metrics, simulate
from backtesting.run import PROTOCOL, git_state, require_clean, write_json
from ingestion import security_master as sm
from ingestion.download import read_json
from ingestion.normalize import digest, verified
from strategies import qarp
from validation.parity import CHECKPOINTS, TOL, judge, sign
from validation.pit_build import hash_sample

FACTS_SNAPSHOT = "sec-universe-v1"
FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")
EBIT_CUTOFF = dt.date(2013, 1, 1)
FIRST = dt.date(2013, 1, 1)
# Last signal month of the reported counts (167 monthly signals).
CHECKPOINT_END = dt.date(2026, 11, 30)
WINDOWS = {"R": ("2013-01-01", "2025-12-31"), "Y26N": ("2026-01-01", "2026-11-30"), "Y26R": ("2026-01-01", None),
           "C": ("2013-01-01", None), "2013-2016": ("2013-01-01", "2016-12-31"),
           "2017-2020": ("2017-01-01", "2020-12-31"), "2021-2025": ("2021-01-01", "2025-12-31")}
BENCHMARKS = ("SPY", "QQQ")
CONTROLS = ["SPY", "QQQ", "EqualWeight", *qarp.MODELS]
# Dossier eligibility mean used by the data rule of the legacy verdict.
REPORTED_MEAN_ELIGIBLE = 45.4
SOURCES = ("strategies/qarp.py", "validation/qarp_replication.py", "backtesting/engine.py", "factors/engine.py")
DEVIATIONS = [
    "Data reconstructed; the original inputs were not retained.",
    "Current ticker table and company facts downloaded on 2026-12-11, not those of the original run.",
    "The dossier does not say whether QARP used execution-day eligibility; the protocol legacy rule is used.",
]


class Market:
    """Prices, membership and halts in the shape backtesting.engine.simulate reads."""
    def __init__(self, days, prices, closes, splits, intervals, halts):
        self.days, self.P, self.C, self.splits = days, prices, closes, splits
        self.M, self.halts, self.G5 = intervals, halts, {}

    def member(self, t, d):
        return any(a <= d and (b is None or d < b) for a, b in self.M.get(t, ()))


def cohort_selection(universe, tickers, early_ebit):
    """150 hash sample -> current CIK -> operating income filed by 2013-01-01."""
    sample = hash_sample(universe)
    mapped = {t: tickers[t.replace(".", "-")][0] for t in sample if t.replace(".", "-") in tickers}
    cohort = {t: c for t, c in mapped.items() if c in early_ebit}
    members = sum(sm.inside(dt.date(2013, 1, 2), v) for v in universe.values())
    return dict(members=members, sample=sample, mapped=mapped, cohort=dict(sorted(cohort.items())))


def signals(market, records, end):
    """Monthly signals from 2013: eligible names with their factors, and the ROIC count."""
    out = {}
    for i, d in enumerate(market.days):
        if i == 0 or d < FIRST or d > end or market.days[i - 1].month == d.month:
            continue
        s = market.days[i - 1]
        features, roic_count = {}, 0
        for t, facts in records.items():
            if not (market.member(t, s) and s in market.P[t] and d in market.P[t]
                    and (t, s) not in market.halts and (t, d) not in market.halts):
                continue
            roic_count += qarp.roic(facts, s) is not None
            z = qarp.factors(facts, s, market.C[t].get(s), market.splits.get(t, {}))
            if z is not None:
                features[t] = z
        out[d] = dict(signal_date=s, features=features, blocks=features, roic_eligible=roic_count)
    return out


def run_one(market, all_signals, model, n, months, window, fee=0.001):
    lo, hi = WINDOWS[window]
    start, stop = dt.date.fromisoformat(lo), dt.date.fromisoformat(hi) if hi else market.days[-1]
    chosen = {d: s for d, s in all_signals.items() if start <= d <= stop}
    return simulate(market, chosen, start, stop, (model, "PO1", n, months), fee, planner=qarp.planner)


def configurations():
    """(model, positions, months, window): every model on every window, plus the dossier sensitivity."""
    keys = []
    for model in CONTROLS:
        n = 1 if model in BENCHMARKS else 0 if model == "EqualWeight" else 10
        keys += [(model, n, 3, w) for w in WINDOWS]
    for model in qarp.MODELS:
        keys += [(model, n, months, "R") for n, months in ((10, 6), (20, 3), (20, 6))]
    return keys


def key_of(row):
    """Run key of one checkpoint row of the QARP tables."""
    name = row["strategy"].split("/")[0]
    model = "QARP4" if name == "S09" else name
    window = "R" if row["window"] == "2013-2025" else row["window"]
    n = 1 if model in BENCHMARKS else 0 if model == "EqualWeight" else int(row["positions"] or 10)
    return model, n, 6 if row["rebalance"] == "1/7" else 3, window


def structural(cohort, all_signals):
    counted = [s for d, s in all_signals.items() if d <= CHECKPOINT_END]
    eligible = [len(s["features"]) for s in counted]
    roic = [s["roic_eligible"] for s in counted]
    return {"members_2013": cohort["members"], "sample_selected": len(cohort["sample"]),
            "sample_mapped": len(cohort["mapped"]), "sample_ebit_history": len(cohort["cohort"]),
            "roic_eligible_min": min(roic), "roic_eligible_max": max(roic),
            "qarp_eligible_min": min(eligible), "qarp_eligible_max": max(eligible),
            "qarp_eligible_mean": st.mean(eligible), "qarp_monthly_signals": len(counted)}


def parity_rows(checkpoints, results, counts):
    out = []
    for row in checkpoints:
        independent = row["table"] == "structural" and row["universe"].startswith("independent150")
        if not (row["table"].startswith("qarp") or independent):
            continue
        entry = {k: row[k] for k in ("table", "strategy", "label", "window", "metric", "positions", "rebalance", "dossier_line")}
        entry["reference"] = float(row["value"])
        if independent:
            value = counts[row["metric"]]
            limit = 0.05 if row["metric"].endswith("mean") else 0
            entry.update(actual=value, delta=value - entry["reference"],
                         status="within_tolerance" if abs(value - entry["reference"]) <= limit else "divergence")
        else:
            found = results[key_of(row)]
            m = found["metrics"]
            value = m["total_return_pct"] if row["metric"] == "return_pct" else m[
                "final_nav" if row["metric"] == "final_nav_usd" else row["metric"]]
            delta, status = judge("cagr_pct" if row["metric"] == "return_pct" else row["metric"], entry["reference"], value)
            entry.update(actual=value, delta=delta, status=status)
        out.append(entry)
    return out


def data_reasons(mean_eligible, without_fundamentals, without_prices):
    """The protocol data rule applied to the S09 cohort and its reported mean eligibility."""
    reasons = []
    if abs(mean_eligible / REPORTED_MEAN_ELIGIBLE - 1) > 0.05:
        reasons.append("mean eligible names %.2f differs from 45.4 by more than 5%%" % mean_eligible)
    for names, label in ((without_fundamentals, "fundamentals"), (without_prices, "prices")):
        if names:
            reasons.append("no usable " + label + ": " + ", ".join(names))
    return reasons


def verdict(results, rows, reasons):
    """Legacy status of S09 on R: the frozen rules of the protocol."""
    main = {r["metric"]: r for r in rows if r["table"] == "qarp-results" and r["strategy"] == "S09"}
    reference = {(r["strategy"], r["metric"]): r["reference"] for r in rows if r["table"] == "qarp-results"}
    cagr, mdd, sharpe, nav = (main[k] for k in ("cagr_pct", "max_drawdown_pct", "sharpe", "final_nav_usd"))
    excess = {b: cagr["actual"] - results[(b, 1, 3, "R")]["metrics"]["cagr_pct"] for b in BENCHMARKS}
    reported = {b: cagr["reference"] - reference[(b, "cagr_pct")] for b in BENCHMARKS}
    if all(r["status"] == "within_tolerance" for r in (cagr, mdd, sharpe, nav)):
        status = "reproduced"
    elif (abs(cagr["delta"]) <= 1 and abs(mdd["delta"]) <= 3
          and all(sign(round(excess[b], 2)) == sign(round(reported[b], 2)) for b in BENCHMARKS)):
        status = "partially_reproduced"
    else:
        status = "inconclusive_for_data" if reasons else "not_reproduced"
    return dict(status=status, original={r["metric"]: r["reference"] for r in (cagr, mdd, sharpe, nav)},
                reproduced={r["metric"]: r["actual"] for r in (cagr, mdd, sharpe, nav)},
                delta={"cagr_pp": cagr["delta"], "max_drawdown_pp": mdd["delta"], "sharpe": sharpe["delta"],
                       "final_nav_relative_pct": nav["delta"]},
                excess_vs_spy_pp=excess["SPY"], excess_vs_qqq_pp=excess["QQQ"],
                reported_excess_vs_spy_pp=round(reported["SPY"], 2), reported_excess_vs_qqq_pp=round(reported["QQQ"], 2),
                data_rule=reasons)


# ---------------------------------------------------------------- local data

def checked(root):
    manifest = json.loads((root / "manifest.json").read_text())
    for a in manifest["artifacts"]:
        if digest(root / a["path"]) != a["sha256"]:
            raise ValueError("Normalized artifact integrity failure: " + a["path"])
    return manifest


def load(data_root, cohort=None):
    """(market, facts per cohort name, cohort selection, price gaps, dataset ids).

    A cohort already selected by an earlier run skips the SEC ticker table and its snapshot.
    """
    data_root = Path(data_root)
    sp, facts_root = data_root / "normalized/sp500-v1", data_root / "normalized" / FACTS_SNAPSHOT
    index = None if cohort else sm.latest(data_root, "sec-index")
    if index:
        verified(index)
    sp_manifest = checked(sp)
    checked(facts_root)
    local = sm.local_inputs(data_root)
    universe, end = local["universe"], local["end"]
    con = duckdb.connect()

    def rows(sql, path, params=()):
        return con.execute(sql, [str(path), *params]).fetchall()

    facts = facts_root / "fundamental_facts_sec.parquet"
    tags = {tag: (k, i) for k, names in qarp.TAGS.items() for i, tag in enumerate(names)}
    early = set() if cohort else {r[0] for r in rows("SELECT DISTINCT cik FROM read_parquet(?) WHERE taxonomy='us-gaap' AND "
                                "tag='OperatingIncomeLoss' AND unit='USD' AND list_contains(?,form) AND filed_date<=?",
                                facts, [list(FORMS), EBIT_CUTOFF])}
    cohort = cohort or cohort_selection(universe, sm.ticker_table(read_json(index / "sec/tickers.json.gz")), early)
    by_cik = collections.defaultdict(list)
    for t, cik in cohort["cohort"].items():
        by_cik[cik].append(t)
    records = {t: {k: [] for k in qarp.TAGS} for t in cohort["cohort"]}
    for cik, tag, start, stop, filed, value in rows(
            "SELECT cik,tag,period_start,period_end,filed_date,value FROM read_parquet(?) WHERE list_contains(?,tag) "
            "AND list_contains(?,cik) AND list_contains(?,form) AND unit IN ('USD','shares') AND isfinite(value) "
            "ORDER BY ALL", facts, [list(tags), sorted(by_cik), list(FORMS)]):
        k, priority = tags[tag]
        if (k in qarp.FLOWS) != (start is not None):
            continue
        for t in by_cik[cik]:
            records[t][k].append((filed, stop, start, priority, value))
    for groups in records.values():
        for v in groups.values():
            v.sort(key=lambda x: (x[0], x[1], x[2] or dt.date.min, x[3], x[4]))

    names = sorted(cohort["cohort"]) + list(BENCHMARKS)
    prices_path = sp / "daily_prices_sp500.parquet"
    prices = {t: {} for t in names}
    closes = {t: {} for t in names}
    splits = collections.defaultdict(dict)
    for t, d, close, adjusted, ratio in rows(
            "SELECT ticker,CAST(date AS DATE),close,adj_close,stock_splits FROM read_parquet(?) WHERE source='yahoo' "
            "AND list_contains(?,ticker) AND CAST(date AS DATE)<=? ORDER BY ticker,date", prices_path, [names, end]):
        if adjusted is not None and adjusted > 0 and math.isfinite(adjusted):
            prices[t][d] = adjusted
        if close is not None and close > 0 and math.isfinite(close):
            closes[t][d] = close
        if ratio is not None and ratio > 0 and ratio != 1:
            splits[t][d] = ratio
    days = sorted(set(prices["SPY"]) & set(prices["QQQ"]))
    if not days or days[-1] != end:
        raise ValueError("Benchmarks do not reach END")
    intervals = {t: universe[t] for t in cohort["cohort"]}
    halts = set(rows("SELECT ticker,CAST(date AS DATE) FROM read_parquet(?)", sp / "no_trade_days_sp500.parquet"))
    market = Market(days, prices, closes, dict(splits), intervals, halts)
    # Member sessions from 2013 without a yahoo price: other sources are excluded by the rule.
    gaps = {}
    for t in cohort["cohort"]:
        member = [d for d in days if d >= FIRST and market.member(t, d)]
        missing = sum(d not in prices[t] for d in member)
        if missing:
            gaps[t] = dict(member_sessions=len(member), without_yahoo_price=missing)
    con.close()
    datasets = dict(sp500="sp500-v1", sp500_manifest_sha256=digest(sp / "manifest.json"),
                    sp500_raw_manifest_sha256=sp_manifest["raw_manifest_sha256"], facts=FACTS_SNAPSHOT,
                    facts_manifest_sha256=digest(facts_root / "manifest.json"))
    if index:
        datasets.update(tickers=index.name, tickers_manifest_sha256=digest(index / "manifest.json"))
    return market, records, cohort, gaps, datasets


def run(data_root, out, report_path, commit, non_reproducible, checkpoints_path=CHECKPOINTS):
    out, report_path = Path(out), Path(report_path)
    if report_path.exists():
        raise FileExistsError("Refusing to overwrite " + str(report_path))
    market, records, cohort, gaps, datasets = load(data_root)
    end = market.days[-1]
    all_signals = signals(market, records, end)
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "signals.json.gz", {str(d): s for d, s in all_signals.items()}, True)
    write_json(out / "cohort.json", cohort)
    results = {}
    for key in configurations():
        model, n, months, window = key
        result = run_one(market, all_signals, model, n, months, window)
        dest = out / f"{model}__n{n}__{months}m__{window}"
        dest.mkdir()
        for name in ("nav", "fills", "decisions"):
            write_json(dest / (name + ".json.gz"), result[name], True)
        results[key] = dict(model=model, positions=n, months=months, window=window, metrics=metrics(result),
                            annual_returns=annual_returns(result))
    # Diagnostic V5 only (execution-day membership filter off); never adopted.
    lo, hi = (dt.date.fromisoformat(x) for x in WINDOWS["R"])
    v5 = metrics(simulate(market, {d: s for d, s in all_signals.items() if lo <= d <= hi}, lo, hi,
                          ("QARP4", "PO1", 10, 3), planner=qarp.planner, exec_filter=False))
    counts = structural(cohort, all_signals)
    with Path(checkpoints_path).open(newline="", encoding="utf-8") as f:
        rows = parity_rows(list(csv.DictReader(f)), results, counts)
    without_fundamentals = sorted(t for t, v in records.items() if not any(v.values()))
    without_prices = sorted(t for t in cohort["cohort"] if not market.P[t])
    reasons = data_reasons(counts["qarp_eligible_mean"], without_fundamentals, without_prices)
    artifacts = {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*")) if p.is_file()}
    manifest = dict(status="completed_legacy_qarp", run_id=out.name, engine="legacy", engine_version="legacy-qarp-1.0",
                    commit=commit, non_reproducible=non_reproducible, protocol_sha256=digest(PROTOCOL),
                    datasets=datasets, python=platform.python_version(), duckdb=duckdb.__version__,
                    windows={k: [v[0], v[1] or str(end)] for k, v in WINDOWS.items()}, end=end, fee=0.001,
                    seeds="none: deterministic", models=qarp.MODELS, tags=qarp.TAGS,
                    source_hashes={p: digest(Path(p)) for p in SOURCES}, coverage=counts, deviations=DEVIATIONS,
                    results=list(results.values()), artifacts=artifacts)
    write_json(out / "run.json", manifest)
    tally = collections.Counter(r["status"] for r in rows)
    report = dict(status="legacy_s09_comparison", run_id=manifest["run_id"], run_sha256=digest(out / "run.json"),
                  engine="legacy", commit=commit, non_reproducible=non_reproducible,
                  protocol_sha256=manifest["protocol_sha256"], reference_sha256=digest(Path(checkpoints_path)),
                  datasets=datasets, tolerances=TOL, deviations=DEVIATIONS, strategy=verdict(results, rows, reasons),
                  structural=counts, cohort=dict(names=sorted(cohort["cohort"]),
                                                 without_fundamentals=without_fundamentals,
                                                 without_prices=without_prices, yahoo_price_gaps=gaps),
                  variant_V5_execution_filter_off={k: v5[k] for k in ("final_nav", "cagr_pct", "max_drawdown_pct", "sharpe")},
                  window_results={f"{m}/N{n}/{months}M": {} for m, n, months, _ in results},
                  row_counts=dict(sorted(tally.items())), rows=rows,
                  note="Data is reconstructed, not the lost original. Tolerance agreement is not independent validation.")
    for (m, n, months, window), r in results.items():
        report["window_results"][f"{m}/N{n}/{months}M"][window] = {
            k: r["metrics"][k] for k in ("final_nav", "cagr_pct", "total_return_pct", "max_drawdown_pct", "sharpe",
                                         "annual_turnover", "total_fees", "mean_positions", "forced_exits",
                                         "missing_position_days", "sessions")}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("x") as f:
        json.dump(report, f, indent=1, allow_nan=False, default=str)
        f.write("\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("data/runs/legacy-s09"))
    p.add_argument("--report", type=Path, default=Path("results/independent-audit/legacy/s09.json"))
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    r = run(a.data_root, a.out, a.report, commit, require_clean(commit, dirty, a.allow_dirty))
    print(json.dumps(dict(run_id=r["run_id"], run_sha256=r["run_sha256"], strategy=r["strategy"],
                          structural=r["structural"], row_counts=r["row_counts"]), indent=2))


if __name__ == "__main__":
    main()
