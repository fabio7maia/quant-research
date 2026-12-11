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

Feature sets. "audit-v1" (default) is the panel above. "fd-v1" and "fdhist-v1" are the factor
discovery panels (formulas in factors.library and factors.market_cap): one row per member and
month-end signal date, facts visible when available < s (strict accepted_lt).

    python -m factors.panel --pit data/pit/sp500pit-v4 --out data/derived/panel-fd-v1 --feature-set fd-v1
    python -m factors.panel --pit data/pit/sp500pit-v4 --out data/derived/panel-fd-v1-df_void \
        --feature-set fd-v1 --variant df_void
    python -m factors.panel --pit data/pit/sp500hist-v1 --out data/derived/panel-fdhist-v1 --feature-set fdhist-v1

--variant names a protocol sensitivity that changes prices; the whole panel is then computed on
validation.factor_eval.adjust(data, variant).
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

from factors import library, market_cap
from factors.engine import CFO_FALLBACK, KEYS, TAGS, feature, primary_first
from ingestion import security_master as sm
from ingestion.disk import ensure_disk
from ingestion.normalize import digest, literal
from validation.pit_data import verify_manifest

MODES = ("legacy_filed_le", "filed_lt", "accepted_lt", "accepted_lt_fallback")
FEATURES = KEYS + ["vol"]
FIRST_EXECUTION = dt.date(2011, 7, 1)  # includes the pre-2013 probe

PRICE_FACTORS = ("MOM_12_1", "MOM_6_1", "RESMOM_12_1", "LOW_VOL", "MOM_3M", "MOM_IND_REL", "MOM_PERSIST",
                 "LOW_BETA")
FD_FACTORS = ("MOM_12_1", "MOM_6_1", "RESMOM_12_1", "CFO_GROWTH", "REV_GROWTH", "ASSET_GROWTH", "GP_A", "OP_A",
              "ACCRUALS", "EBIT_EV", "FCF_YIELD", "BM", "SUE", "LOW_VOL",  # primary
              "MOM_3M", "MOM_IND_REL", "MOM_PERSIST", "ROIC", "EP", "LOW_BETA",  # secondary
              "SIZE", "DV63", "LEVERAGE")  # controls
FD_EXTRA = (("mcap_unreliable", "BOOLEAN"), ("mcap_fallback", "BOOLEAN"), ("debt_assumed_zero", "BOOLEAN"),
            ("capex_assumed_zero", "BOOLEAN"), ("sector_ff5", "VARCHAR"), ("sector_ff12", "VARCHAR"),
            ("ttm_source", "VARCHAR"), ("revenue_source", "VARCHAR"), ("mcap_flag", "VARCHAR"), ("mcap_float_ratio", "DOUBLE"),
            ("debt_flag", "VARCHAR"))
# first: first signal month end of the panel.
FEATURE_SETS = {
    "audit-v1": dict(factors=tuple(FEATURES), extra=(), first=None),
    "fd-v1": dict(factors=FD_FACTORS, extra=FD_EXTRA, first=dt.date(2012, 12, 1)),
    "fdhist-v1": dict(factors=(*PRICE_FACTORS, "DV63"), extra=(), first=dt.date(1996, 12, 1)),
}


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


def load_detail(pit_dir):
    """{id: {session: (close, volume, stock_splits, source)}} of the price_detail table."""
    con = duckdb.connect()
    out = collections.defaultdict(dict)
    cursor = con.execute("SELECT security_id,session_date,close,volume,stock_splits,source FROM read_parquet(?)",
                         [str(Path(pit_dir) / "price_detail.parquet")])
    while batch := cursor.fetchmany(100_000):
        for t, d, *row in batch:
            out[t][d] = tuple(row)
    con.close()
    return dict(out)


def load_facts(pit_dir):
    """{id: {tag: [(available, end, start, value)]}} of the fundamental_facts_fd table."""
    con = duckdb.connect()
    out = {}
    cursor = con.execute("SELECT security_id,tag,available_date,period_end,period_start,value "
                         "FROM read_parquet(?) WHERE unit IN ('USD','shares') ORDER BY ALL",
                         [str(Path(pit_dir) / "fundamental_facts_fd.parquet")])
    while batch := cursor.fetchmany(100_000):
        for t, tag, *record in batch:
            out.setdefault(t, {}).setdefault(tag, []).append(tuple(record))
    con.close()
    return out


def fd_rows(t, data, detail, facts, signals, month_ends, accounting):
    """Rows of one security at the signal dates on which it is a member.

    data: PITData (or an adjusted view of its prices), facts: factors.library.Facts, signals:
    [(index, date)]. data.F holds the audit facts of factors.engine (B1 and S4).
    """
    from validation.factor_eval import pit_sector

    days, p, spy = data.days, data.P.get(t, {}), data.P["SPY"]
    events = market_cap.split_events(detail)
    out = []
    for i, s in signals:
        if not data.member(t, s):
            continue
        z = library.price_factors(p, spy, days, i, month_ends)
        row = dict(security_id=t, signal_date=s, **z)
        dv = market_cap.dollar_volume(detail, days, i)
        if dv is not None:
            row["DV63"] = dv
        if accounting:
            cap = market_cap.market_cap(facts.by_tag, detail, events, days, i) if s in p else dict(
                mcap=None, unreliable=False, fallback=False, flag="no_close", ratio=None)
            values, extras = library.accounting_factors(facts, s, cap["mcap"])
            row.update(values)
            records = {k: [r for r in v if r[0] < s] for k, v in data.F.get(t, {}).items()}
            if records:
                records["cfo"] = primary_first(records["cfo"])
                engine = feature(records, p, days, i)
                for name, key in (("CFO_GROWTH", "CFOGrowth"), ("ROIC", "ROIC")):
                    if key in engine:
                        row[name] = engine[key]
            ff5, ff12 = pit_sector(data, t, s)
            row.update(extras, sector_ff5=ff5, sector_ff12=ff12, mcap_unreliable=cap["unreliable"],
                       mcap_fallback=cap["fallback"], mcap_flag=cap["flag"], mcap_float_ratio=cap["ratio"])
        out.append(row)
    return out


def _fd_security(t):
    s = _STATE
    return fd_rows(t, s["data"], s["detail"].get(t, {}), library.Facts(s["facts"].get(t, {})), s["signals"],
                   s["month_ends"], s["accounting"])


def cross_section(data, rows, signals):
    """MOM_IND_REL on the rows {(id, date): row}, with the U_PIT median of each date."""
    from validation import factor_eval

    flagged = {k: dict(v, mcap_unreliable=False, mcap_fallback=False, debt_assumed_zero=False)
               for k, v in rows.items()}
    by_date = collections.defaultdict(dict)
    for (t, d), row in rows.items():
        by_date[d][t] = row
    for cohort in factor_eval.universe_cohorts(data, flagged, signals):
        library.relative_momentum(by_date[cohort["signal"]], cohort["names"])


def variant_spec(name, root="."):
    """The protocol sensitivity that changes prices, from the registered design."""
    from validation import fd_protocol

    events = fd_protocol.f17_events(root, fd_protocol.design()["f17_events_expected"])
    found = [v for v in fd_protocol.sensitivities(events) if v["id"] == name and v.get("changes_prices")]
    if not found:
        raise ValueError("Not a sensitivity that changes prices: " + name)
    return found[0]


def build_fd(pit_dir, out, feature_set, variant=None, workers=None):
    """variant: a sensitivity dict (kind, events) of the protocol, or None."""
    from validation import factor_eval
    from validation.pit_data import PITData

    pit_dir, out = Path(pit_dir), Path(out)
    if out.exists():
        raise FileExistsError("Refusing to overwrite " + str(out))
    spec = FEATURE_SETS[feature_set]
    accounting = feature_set == "fd-v1"
    if variant and not accounting:
        raise ValueError("Only the fd-v1 panel has variants")
    ensure_disk(out, 10**9)
    started = time.monotonic()
    data = PITData(pit_dir, cfo_fallback=True)
    changed = 0
    if variant:
        view, options = factor_eval.adjust(data, variant)
        view.F, view.S, changed = data.F, data.S, options["changed"]
        data = view
    signals = factor_eval.signal_dates(data, spec["first"])
    _STATE.update(data=data, detail=load_detail(pit_dir), facts=load_facts(pit_dir) if accounting else {},
                  signals=signals, month_ends=library.month_end_indices(data.days), accounting=accounting)
    workers = workers or max(1, min(8, (os.cpu_count() or 5) - 4))
    rows = {}
    ids = sorted(data.prior)
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        for part in pool.imap(_fd_security, ids, chunksize=4):
            for r in part:
                rows[(r["security_id"], r["signal_date"])] = r
    _STATE.clear()
    if accounting:
        cross_section(data, rows, signals)

    schema = [("security_id", "VARCHAR"), ("signal_date", "DATE"), *((k, "DOUBLE") for k in spec["factors"]),
              *spec["extra"]]
    columns = [c for c, _ in schema]
    unknown = {k for r in rows.values() for k in r} - set(columns)
    if unknown:
        raise ValueError("Columns outside the feature set: " + ", ".join(sorted(unknown)))
    out.mkdir(parents=True)
    sm.parquet(out / "panel.parquet", schema, ({c: rows[k].get(c) for c in columns} for k in sorted(rows)), threads=1)
    code = Path(__file__).parent
    report = dict(feature_set=feature_set, mode="accepted_lt", variant=variant, changed_events=changed,
                  rows=len(rows), securities=len({t for t, _ in rows}), signal_dates=len(signals),
                  first_signal=signals[0][1].isoformat(), last_signal=signals[-1][1].isoformat(),
                  pit_manifest_sha256=digest(pit_dir / "manifest.json"),
                  code={n: digest(code / n) for n in ("engine.py", "library.py", "market_cap.py", "panel.py")},
                  sha256=digest(out / "panel.parquet"))
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    return dict(report, workers=workers, seconds=round(time.monotonic() - started, 1))


def read_fd(panel_dir, feature_set):
    """{(security_id, signal date): {feature: value}}; a missing value is an absent key."""
    panel_dir = Path(panel_dir)
    report = json.loads((panel_dir / "manifest.json").read_text())
    if report.get("feature_set") != feature_set:
        raise ValueError(f"Panel {panel_dir} is not a {feature_set} panel")
    if digest(panel_dir / "panel.parquet") != report["sha256"]:
        raise ValueError("Panel integrity failure")
    con = duckdb.connect()
    cursor = con.execute("SELECT * FROM read_parquet(?)", [str(panel_dir / "panel.parquet")])
    columns = [c[0] for c in cursor.description]
    out = {}
    for values in cursor.fetchall():
        row = dict(zip(columns, values))
        t, d = row.pop("security_id"), row.pop("signal_date")
        out[(t, d)] = {k: v for k, v in row.items() if v is not None}
    con.close()
    return out


def build(pit_dir, out, workers=None, feature_set="audit-v1", variant=None):
    if feature_set not in FEATURE_SETS:
        raise ValueError("Unknown feature set: " + feature_set)
    if feature_set != "audit-v1":
        return build_fd(pit_dir, out, feature_set, variant, workers)
    if variant:
        raise ValueError("The audit panel has no variants")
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


def read(panel_dir, mode="accepted_lt_fallback", feature_set="audit-v1"):
    """{(security_id, signal date): features} in the shape PITData.signals accepts.

    mode applies to the audit panel only; the fd panels hold accepted_lt rows.
    """
    if feature_set not in FEATURE_SETS:
        raise ValueError("Unknown feature set: " + feature_set)
    if feature_set != "audit-v1":
        return read_fd(panel_dir, feature_set)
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
    p.add_argument("--feature-set", choices=sorted(FEATURE_SETS), default="audit-v1")
    p.add_argument("--variant", help="protocol sensitivity that changes prices (fd-v1 only)")
    a = p.parse_args()
    variant = variant_spec(a.variant) if a.variant else None
    print(json.dumps(build(a.pit, a.out, a.workers, a.feature_set, variant), indent=2))


if __name__ == "__main__":
    main()
