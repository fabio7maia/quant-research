"""Cached factor panel of the audit: one feature row per security, signal date and availability mode.

Factor values come from factors.engine.feature itself; this module only selects which facts
are visible and spreads the work over processes by security.

Modes (s is the signal date):
- legacy_filed_le: facts with filed <= s;
- filed_lt: facts with filed < s;
- accepted_lt: facts whose availability date (acceptance date, America/New_York) is < s;
- accepted_lt_fallback: the same with the operating cash flow fallback of protocol v3.
The first three read the primary tags only (the legacy formula inputs).

Build (no network): python -m factors.panel --pit data/pit/sp500pit-v1 --out data/derived/panel-sp500pit-v1
"""
import argparse
import collections
import datetime as dt
import json
import multiprocessing
import os
from pathlib import Path
import time

import duckdb

from factors.engine import CFO_FALLBACK, KEYS, TAGS, feature, primary_first
from ingestion.normalize import digest, literal
from validation.pit_data import verify_manifest

MODES = ("legacy_filed_le", "filed_lt", "accepted_lt", "accepted_lt_fallback")
FEATURES = KEYS + ["vol"]
FIRST_EXECUTION = dt.date(2011, 7, 1)  # includes the pre-2013 probe


def visible(records, date, mode):
    """records are (date, end, start, priority, value) sorted by date."""
    if mode == "legacy_filed_le":
        return records  # feature() itself stops at filed > s
    out = {k: [r for r in v if r[0] < date] for k, v in records.items()}
    if mode == "accepted_lt_fallback":
        out["cfo"] = primary_first(out["cfo"])
    return out


def compute(records, prices, days, indices, mode):
    """{signal date: features}. records must be dated by filing date for the filed modes."""
    return {days[i]: feature(visible(records, days[i], mode), prices, days, i) for i in indices}


def signal_indices(days, first=FIRST_EXECUTION, latest=True):
    """Index of the session before the first session of each month, plus the last close."""
    out = [i - 1 for i in range(1, len(days)) if days[i] >= first and days[i - 1].month != days[i].month]
    if latest and (not out or out[-1] != len(days) - 1):
        out.append(len(days) - 1)
    return out


def sort_records(records):
    for v in records.values():
        v.sort(key=lambda x: (x[0], x[1], x[2] or dt.date.min, x[3], x[4]))
    return records


def load(pit_dir):
    """Sessions, prices, facts under both datings and raw membership of a PIT dataset."""
    pit_dir = Path(pit_dir)
    verify_manifest(pit_dir)
    con = duckdb.connect()

    def rows(table, sql):
        return con.execute(sql.format(q="read_parquet(?)"), [str(pit_dir / (table + ".parquet"))]).fetchall()

    days = [r[0] for r in rows("sessions", "SELECT session_date FROM {q} ORDER BY 1")]
    tagmap = {tag: (k, i) for k, tags in TAGS.items() for i, tag in enumerate(tags)}
    facts = {}
    for t, tag, s, e, available, filed, value in rows("fundamental_facts",
            "SELECT security_id,tag,period_start,period_end,available_date,filed_date,value FROM {q}"):
        mine = facts.setdefault(t, tuple({x: [] for x in TAGS} for _ in range(3)))
        if tag == CFO_FALLBACK:
            mine[2]["cfo"].append((available, e, s, 1, value))
            continue
        k, priority = tagmap[tag]
        mine[0][k].append((filed, e, s, priority, value))
        mine[1][k].append((available, e, s, priority, value))
    prices = collections.defaultdict(dict)
    for t, d, v in rows("prices", "SELECT security_id,session_date,total_return_close FROM {q}"):
        prices[t][d] = v
    intervals = collections.defaultdict(list)
    for t, e, active in rows("membership_events",
                             "SELECT security_id,effective_date,active FROM {q} ORDER BY 1,2"):
        if active:
            intervals[t].append([e, None])
        else:
            intervals[t][-1][1] = e
    con.close()
    return days, dict(prices), facts, dict(intervals)


_STATE = {}


def _security(t):
    days, prices, facts, intervals, indices = (_STATE[k] for k in ("days", "prices", "facts", "intervals", "indices"))
    # Signal dates from joining to leaving, both inclusive: a superset of every membership rule.
    mine = [i for i in indices if any(a <= days[i] and (b is None or days[i] <= b) for a, b in intervals.get(t, []))]
    if not mine:
        return []
    filed, available, fallback = facts.get(t) or tuple({x: [] for x in TAGS} for _ in range(3))
    out = []
    for mode in MODES:
        records = available if mode.startswith("accepted") else filed
        if mode == "accepted_lt_fallback":
            records = {k: available[k] + fallback[k] for k in TAGS}
        records = sort_records(records)
        for date, z in compute(records, prices.get(t, {}), days, mine, mode).items():
            out.append(dict(security_id=t, signal_date=date.isoformat(), mode=mode, **{k: z.get(k) for k in FEATURES}))
    return out


def build(pit_dir, out, workers=None):
    pit_dir, out = Path(pit_dir), Path(out)
    if out.exists():
        raise FileExistsError("Refusing to overwrite " + str(out))
    started = time.monotonic()
    days, prices, facts, intervals = load(pit_dir)
    _STATE.update(days=days, prices=prices, facts=facts, intervals=intervals, indices=signal_indices(days))
    workers = workers or max(1, (os.cpu_count() or 5) - 4)
    out.mkdir(parents=True)
    stage = out / "panel.ndjson"
    count = 0
    # fork shares the loaded data with the workers.
    with multiprocessing.get_context("fork").Pool(workers) as pool, stage.open("w", encoding="utf-8") as f:
        for rows in pool.imap(_security, sorted(intervals), chunksize=4):
            for r in rows:
                f.write(json.dumps(r, allow_nan=False) + "\n")
            count += len(rows)
    columns = {"security_id": "VARCHAR", "signal_date": "DATE", "mode": "VARCHAR", **{k: "DOUBLE" for k in FEATURES}}
    spec = "{" + ",".join(f"{literal(k)}:{literal(v)}" for k, v in columns.items()) + "}"
    con = duckdb.connect()
    con.execute(f"COPY (SELECT * FROM read_json({literal(stage)}, format='newline_delimited', columns={spec}) "
                f"ORDER BY security_id, mode, signal_date) TO {literal(out / 'panel.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()
    stage.unlink()
    report = dict(rows=count, securities=len(intervals), signal_dates=len(_STATE["indices"]), modes=list(MODES),
                  workers=workers, seconds=round(time.monotonic() - started, 1),
                  pit_manifest_sha256=digest(pit_dir / "manifest.json"), sha256=digest(out / "panel.parquet"))
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    _STATE.clear()
    return report


def read(panel_dir, mode="accepted_lt_fallback"):
    """{(security_id, signal date): features} in the shape PITData.signals accepts."""
    if mode not in MODES:
        raise ValueError("Unknown availability mode")
    panel_dir = Path(panel_dir)
    report = json.loads((panel_dir / "manifest.json").read_text())
    if digest(panel_dir / "panel.parquet") != report["sha256"]:
        raise ValueError("Panel integrity failure")
    con = duckdb.connect()
    rows = con.execute("SELECT security_id, signal_date, " + ",".join(f'"{k}"' for k in FEATURES)
                       + " FROM read_parquet(?) WHERE mode = ?", [str(panel_dir / "panel.parquet"), mode]).fetchall()
    con.close()
    return {(t, d): {k: v for k, v in zip(FEATURES, values) if v is not None} for t, d, *values in rows}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pit", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int)
    a = p.parse_args()
    print(json.dumps(build(a.pit, a.out, a.workers), indent=2))


if __name__ == "__main__":
    main()
