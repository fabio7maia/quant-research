"""Yahoo versus sp500-data daily total returns around corporate actions (finding F17).

Local data only. Writes two tables with differences and no prices: every corporate-action date
and every day on which the two sources differ by more than 0.5 pp, plus one line per name.
Run: python -m validation.corporate_actions
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import math
from pathlib import Path

import duckdb

from ingestion.normalize import COHORT, verified

START = dt.date(2013, 1, 2)
GAP = 0.005  # daily return difference treated as a disagreement
EVENT_FIELDS = ["ticker", "date", "events", "difference_pp"]
NAME_FIELDS = ["ticker", "sessions_compared", "days_over_0_5pp", "max_abs_difference_pp", "cumulative_gap_pct",
               "sessions_only_yahoo", "sessions_only_sp500"]


def compare(yahoo, other, events, start=START):
    """yahoo/other: {ticker: {date: adjusted close}}; events: {(ticker, date): {kind}}.

    difference = Yahoo return minus sp500-data return, in percentage points, both measured
    from the previous session present in both. cumulative_gap is the ratio of the two
    total returns over the common sessions from start, minus one.
    """
    rows, names = [], []
    for t in sorted(yahoo.keys() | other.keys()):
        a, b = yahoo.get(t, {}), other.get(t, {})
        common = sorted(a.keys() & b.keys())
        i = bisect.bisect_left(common, start)
        diffs = {}
        for previous, day in zip(common[max(i - 1, 0):], common[max(i, 1):]):
            diffs[day] = (a[day] / a[previous]) - (b[day] / b[previous])
        window = common[i:]
        gap = (a[window[-1]] / a[window[0]]) / (b[window[-1]] / b[window[0]]) - 1 if window else None
        for day in sorted(set(d for d, v in diffs.items() if abs(v) > GAP) | {d for x, d in events if x == t and d >= start}):
            rows.append(dict(ticker=t, date=day, events="|".join(sorted(events.get((t, day), ()))) or "none_recorded",
                             difference_pp=round(diffs[day] * 100, 4) if day in diffs else None))
        names.append(dict(
            ticker=t, sessions_compared=len(window), days_over_0_5pp=sum(abs(v) > GAP for v in diffs.values()),
            max_abs_difference_pp=round(max(map(abs, diffs.values())) * 100, 4) if diffs else None,
            cumulative_gap_pct=None if gap is None or not math.isfinite(gap) else round(gap * 100, 4),
            sessions_only_yahoo=sum(d >= start for d in a.keys() - b.keys()),
            sessions_only_sp500=sum(d >= start for d in b.keys() - a.keys())))
    return rows, names


def load(data_root, tickers=COHORT, start=START):
    data_root = Path(data_root)
    for snapshot in ("market34-v2", "sp500-v1"):
        verified(data_root / "raw" / snapshot)
    yahoo_dir, sp_dir = data_root / "normalized/market34-v2", data_root / "normalized/sp500-v1"
    con = duckdb.connect()
    names = list(tickers)
    yahoo, other, events = collections.defaultdict(dict), collections.defaultdict(dict), collections.defaultdict(set)
    for t, d, v in con.execute("SELECT symbol, session_date, adjusted_close FROM read_parquet(?) WHERE adjusted_close > 0 "
                               "AND list_contains(?, symbol)", [str(yahoo_dir / "daily_prices_yahoo.parquet"), names]).fetchall():
        yahoo[t][d] = v
    last = max(d for days in yahoo.values() for d in days)
    for t, d, v, split in con.execute(
            "SELECT ticker, CAST(date AS DATE), adj_close, stock_splits FROM read_parquet(?) WHERE adj_close > 0 "
            "AND CAST(date AS DATE) <= ? AND list_contains(?, ticker)",
            [str(sp_dir / "daily_prices_sp500.parquet"), last, names]).fetchall():
        other[t][d] = v
        if split not in (None, 0, 1):
            events[(t, d)].add("split_sp500")
    for t, d, kind in con.execute("SELECT symbol, effective_date, action_type FROM read_parquet(?) WHERE list_contains(?, symbol)",
                                  [str(yahoo_dir / "corporate_actions_yahoo.parquet"), names]).fetchall():
        events[(t, d)].add(kind.rstrip("s") + "_yahoo")
    con.close()
    repo = data_root / "raw/sp500-v1/sp500-repo"
    for name, column, kind in (("spinoffs.csv", "ex_date", "spinoff"), ("corporate_action_overrides.csv", "date", "override_sp500")):
        with (repo / name).open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                day = dt.date.fromisoformat(r[column])
                if r["ticker"] in tickers and day <= last:
                    events[(r["ticker"], day)].add(kind)
    return yahoo, other, events


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("results/independent-audit/coverage"))
    a = p.parse_args()
    rows, names = compare(*load(a.data_root))
    write(a.out / "corporate_actions_u34_events.csv", EVENT_FIELDS, rows)
    write(a.out / "corporate_actions_u34_names.csv", NAME_FIELDS, names)
    print(len(rows), "dates;", len(names), "names")


if __name__ == "__main__":
    main()
