"""sp500hist-v1: prices only, 1995-2012, for the historical check of the price factors.

    python -m validation.pit_build_hist

Every sp500-data label that was a member between 1996 and 2012, including the dated ones. No
fundamentals, no CIK, sector UNKNOWN. Halts and settlements follow the rules of pit_build. Nothing
after 2012-12-31 is written, so a membership that ends later stays open. QQQ starts in 1999: the
manifest declares SPY as the only complete benchmark. event_evidence flags the data sensitivities:
final_return (every settlement and series that ends unsettled, none was verified) and
delisting_return (a series that ends on a member after losing more than 80% from its high of the
last 252 sessions; value -30%, Shumway 1997). permnos comes from sp500-data crsp_permnos.csv and is
not a verified identity. Local use only (crsp rows of uncertain licence). No network.
"""
import argparse
import bisect
import collections
import datetime as dt
import json
from pathlib import Path

import duckdb

from backtesting.run import git_state, require_clean
from ingestion import security_master as sm
from ingestion.normalize import digest
from validation import pit_build as pb
from validation.pit_data import BENCHMARKS

SNAPSHOT = "sp500hist-v1"
START, END = dt.date(1995, 1, 3), dt.date(2012, 12, 31)
FIRST_MEMBER = dt.date(1996, 1, 1)
FALL, FALL_SESSIONS, DELISTING_RETURN = -0.80, 252, -0.30
COMPLETE = ("SPY",)
SCHEMAS = {**{k: pb.SCHEMA[k] for k in ("securities", "membership_events", "sector_events", "fundamental_facts",
                                        "trading_events")},
           **{k: pb.FD_SCHEMA[k] for k in ("price_detail", "event_evidence", "permnos")}}


def clip(intervals, end=END):
    """Intervals as known at end: later starts do not exist yet, later removals are not known."""
    return [(a, b if b is not None and b <= end else None) for a, b in intervals if a <= end]


def delisting_flags(days, intervals, prices):
    """(last session, fall) when the series ends on a member after a fall beyond FALL; else None."""
    if not prices:
        return None
    last = max(prices)
    if last >= days[-1] or not any(a <= last and (b is None or last < b) for a, b in intervals):
        return None
    i = bisect.bisect_right(days, last)
    high = max(prices[d] for d in days[max(0, i - FALL_SESSIONS - 1):i] if d in prices)
    fall = prices[last] / high - 1
    return (last, fall) if fall < FALL else None


def event_rows(settlements, prices, flagged, last_session):
    """settlements {label: session}; flagged {label: session} of the delisting sensitivity."""
    rows = []
    for label in sorted(prices):
        if label in BENCHMARKS:
            continue
        day = settlements.get(label)
        if day:
            rows.append((label, day, "settlement", f"settlement:{label}:{day}", "unverified", "final_return", None, None))
        elif prices[label] and max(prices[label]) < last_session:
            day = max(prices[label])
            rows.append((label, day, "series_end_unsettled", f"series_end:{label}:{day}", "unverified",
                         "final_return", None, None))
        if label in flagged:
            day = flagged[label]
            rows.append((label, day, "series_end_after_fall", f"fall:{label}:{day}", "unverified",
                         "delisting_return", DELISTING_RETURN, None))
    return rows


def build(data_root=Path("data"), state=None, out=None):
    data_root = Path(data_root)
    out = Path(out or data_root / "pit" / SNAPSHOT)
    if out.exists():
        raise FileExistsError("Refusing to overwrite " + str(out))
    sp = data_root / "normalized/sp500-v1"
    manifest = json.loads((sp / "manifest.json").read_text())
    for a in manifest["artifacts"]:
        if digest(sp / a["path"]) != a["sha256"]:
            raise ValueError("Normalized artifact integrity failure: " + a["path"])
    permno_path = data_root / "raw/sp500-v1/sp500-repo/crsp_permnos.csv"
    con = duckdb.connect()
    intervals = con.execute('SELECT ticker,CAST(start AS DATE),CAST("end" AS DATE) FROM read_parquet(?)',
                            [str(sp / "universe_membership_sp500.parquet")]).fetchall()
    latest = con.execute("SELECT CAST(max(date) AS DATE) FROM read_parquet(?)",
                         [str(sp / "daily_prices_sp500.parquet")]).fetchone()[0]
    universe = sm.load_universe(intervals, END, start=FIRST_MEMBER)
    # The ledger of previous research is the one of the audit datasets.
    ledger = pb.prior_ledger(sm.load_universe(intervals, latest))
    halts = con.execute("SELECT ticker,CAST(date AS DATE) FROM read_parquet(?)",
                        [str(sp / "no_trade_days_sp500.parquet")]).fetchall()
    gap_rows = con.execute("SELECT ticker,CAST(last_trade AS DATE),CAST(next_trade AS DATE) FROM read_parquet(?) "
                           "WHERE CAST(removed AS DATE) BETWEEN ? AND ?",
                           [str(sp / "exit_gaps_sp500.parquet"), START, END]).fetchall()
    con.close()

    prices_path = str(sp / "daily_prices_sp500.parquet")
    labels = sorted(universe)
    con = duckdb.connect()
    days = [r[0] for r in con.execute(
        "SELECT CAST(date AS DATE) FROM read_parquet(?) WHERE ticker='SPY' AND adj_close>0 "
        "AND CAST(date AS DATE) BETWEEN ? AND ? ORDER BY 1", [prices_path, START, END]).fetchall()]
    con.close()
    sessions = set(days)
    prices, details, _, off_calendar = pb.load_prices(
        prices_path, sessions, START, END, labels + list(BENCHMARKS), detail=True)
    halted = collections.defaultdict(set)
    for t, d in halts:
        if t in universe and d in sessions:
            halted[t].add(d)
    gaps = {t: (a, b) for t, a, b in gap_rows if t in universe}

    tables = {k: [] for k in SCHEMAS}
    kinds, sources, notes = collections.Counter(), collections.Counter(), {}
    settlements, flagged = {}, {}
    for label in labels:
        mine = clip(universe[label])
        series = prices.get(label, {})
        events, settlement, note = pb.trading_events(days, mine, series, halted[label], gaps.get(label))
        for d, kind in sorted(events.items()):
            tables["trading_events"].append((label, d, "HALT", None))
            kinds[kind] += 1
        if settlement:
            when, value, source = settlement
            tables["trading_events"].append((label, when, "SETTLEMENT", value))
            settlements[label] = when
            sources[source] += 1
            prices[label] = series = {d: v for d, v in series.items() if d <= when}
        if note:
            notes[label] = note
        fall = delisting_flags(days, mine, series)
        if fall:
            flagged[label] = fall[0]
        tables["securities"].append((label, label in ledger))
        tables["membership_events"] += pb.membership_rows(label, mine)
        tables["sector_events"].append((label, days[0], days[0], "UNKNOWN", "UNKNOWN"))
    tables["event_evidence"] = event_rows(settlements, prices, flagged, days[-1])
    permnos = {r["label"]: r["permno"] for r in pb.read_csv(permno_path)}
    tables["permnos"] = [(t, permnos[t]) for t in labels if t in permnos]

    artifacts = pb.write_tables(out, tables, SCHEMAS, days, prices, details)
    audit = dict(
        identity="sp500-data labels only; CRSP permnos where published, not verified; no CIK",
        membership="sp500-data membership_intervals, snapshot sp500-v1; labels, not permanent identifiers",
        sectors="none: UNKNOWN (no point-in-time SIC before 2009)",
        fundamentals="none: price factors only",
        prices="sp500-data adj_close, snapshot sp500-v1; local use only",
        terminal_events="sp500-data exit_gaps and no_trade_days; series ends settled at the last close",
        prior_exposure="61 original names and the 150 hash-sample labels of the dossier")
    inputs = [sp / "manifest.json", permno_path]
    (out / "manifest.json").write_text(json.dumps(dict(
        schema_version="independent-v1", price_basis="total_return_units_usd", kind="curated_historical",
        snapshot_id=SNAPSHOT, source_audit=audit, artifacts=artifacts, end=days[-1].isoformat(),
        benchmarks=list(COMPLETE),
        build=dict(state or {}, inputs={p.as_posix(): digest(p) for p in inputs})), indent=2) + "\n")
    report = dict(snapshot_id=SNAPSHOT, rows={k: len(v) for k, v in tables.items() if k != "price_detail"},
                  sessions=len(days), price_rows=sum(map(len, prices.values())), off_calendar_quotes=off_calendar,
                  labels_without_prices=[t for t in labels if not prices.get(t)],
                  halt_kinds=dict(sorted(kinds.items())), settlement_sources=dict(sorted(sources.items())),
                  delisting_flags=len(flagged), notes=notes,
                  sensitivities=dict(sorted(collections.Counter(r[5] for r in tables["event_evidence"]).items())),
                  prior_research_labels=sum(t in ledger for t in universe))
    (out / "build_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    state = dict(commit=commit, non_reproducible=require_clean(commit, dirty, a.allow_dirty),
                 duckdb_version=duckdb.__version__)
    r = build(a.data_root, state)
    print(json.dumps({k: v for k, v in r.items() if k not in ("notes", "labels_without_prices")}, indent=2))
    print("labels without prices", len(r["labels_without_prices"]), "notes", len(r["notes"]))


if __name__ == "__main__":
    main()
