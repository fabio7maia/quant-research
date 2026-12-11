"""Read-only, post-hoc audit of actual RWC full exits; no new backtest."""
import argparse
import bisect
import calendar
import collections
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics as st

HORIZONS = (3, 6, 12, 24, 36)
BENCHMARKS = {"SPY", "QQQ"}
EPS = 1e-9


def add_months(d, months):
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def episodes(run):
    q = collections.defaultdict(float)
    opened, closed = {}, []
    previous = ""
    for f in run["fills"]:
        if f["date"] < previous:
            raise ValueError("Unsorted fills")
        previous = f["date"]
        t = f["symbol"]
        if t in BENCHMARKS:
            continue
        d = dt.date.fromisoformat(f["date"])
        delta = f["delta_shares"]
        if delta > 0 and abs(q[t]) < EPS:
            opened[t] = dict(symbol=t, entry=d, entry_price=f["price"],
                             buys=0., sells=0., partial_sales=0)
        if t not in opened or not math.isfinite(delta) or delta == 0:
            raise ValueError(f"Invalid position fill: {t} {d}")
        a = opened[t]
        if delta > 0:
            a["buys"] += f["notional"] + f["fee"]
        else:
            a["sells"] += f["notional"] - f["fee"]
        q[t] += delta
        if q[t] < -EPS:
            raise ValueError(f"Unexpected short position: {t} {d}")
        if abs(q[t]) < EPS:
            q[t] = 0.
            closed.append(dict(**opened.pop(t), exit=d, exit_price=f["price"],
                               exit_notional=f["notional"], exit_reason=f["reason"],
                               holding_days=(d-a["entry"]).days,
                               net_return=a["sells"]/a["buys"]-1))
        elif delta < 0:
            a["partial_sales"] += 1
    expected = set(run["nav"][-1]["book"]) - BENCHMARKS
    if set(opened) != expected:
        raise ValueError("Open positions do not reconcile with final book")
    return closed


def mean(values):
    return st.mean(values) if values else None


def summarize(rows, h):
    eligible = [r for r in rows if r["after"][str(h)]["status"] != "right_censored"]
    good = [r for r in eligible if r["after"][str(h)]["status"] in ("priced", "settled_cash")]
    vals = [r["after"][str(h)] for r in good]
    n = len(vals)
    weight = sum(r["exit_notional"] for r in good)
    return dict(eligible=len(eligible), measured=n,
                coverage=n/len(eligible) if eligible else None,
                statuses=dict(collections.Counter(r["after"][str(h)]["status"] for r in rows)),
                mean_stock=mean([v["stock_return"] for v in vals]),
                mean_spy=mean([v["spy_return"] for v in vals]),
                mean_excess=mean([v["excess"] for v in vals]),
                median_excess=st.median([v["excess"] for v in vals]) if n else None,
                beat_spy=mean([v["excess"] > 0 for v in vals]),
                positive=mean([v["stock_return"] > 0 for v in vals]),
                sale_weighted_excess=(sum(r["exit_notional"]*r["after"][str(h)]["excess"] for r in good)
                                      /weight if weight else None),
                profitable_exit_continued_up=sum(r["net_return"] > 0 and
                    r["after"][str(h)]["stock_return"] > 0 for r in good),
                losing_exit_recovered_entry_price=sum(r["net_return"] < 0 and
                    r["exit_price"]*(1+r["after"][str(h)]["stock_return"]) >= r["entry_price"] for r in good))


def audit(runs, prices, sessions, settlements, halts):
    result = {}
    for key, run in runs.items():
        rows = episodes(run)
        for r in rows:
            t, d = r["symbol"], r["exit"]
            r["holding_stock_return"] = r["exit_price"]/r["entry_price"]-1
            r["holding_spy_return"] = prices["SPY"][d]/prices["SPY"][r["entry"]]-1
            r["holding_excess"] = r["holding_stock_return"]-r["holding_spy_return"]
            r["after"] = {}
            for h in HORIZONS:
                j = bisect.bisect_left(sessions, add_months(d, h))
                if j == len(sessions):
                    r["after"][str(h)] = {"status": "right_censored"}
                    continue
                end = sessions[j]
                terminal = settlements.get(t)
                if terminal and terminal[0] <= d:
                    r["after"][str(h)] = {"status": "already_settled", "end": end}
                    continue
                if terminal and d < terminal[0] <= end:
                    final, status = terminal[1], "settled_cash"
                elif (t, end) in halts or end not in prices.get(t, {}):
                    r["after"][str(h)] = {"status": "missing_endpoint", "end": end}
                    continue
                else:
                    final, status = prices[t][end], "priced"
                sr = final/r["exit_price"]-1
                br = prices["SPY"][end]/prices["SPY"][d]-1
                r["after"][str(h)] = dict(status=status, end=end, stock_return=sr,
                                         spy_return=br, excess=sr-br)
        result[key] = dict(closed_positions=len(rows),
                           unique_closed_symbols=len({r["symbol"] for r in rows}),
                           mean_holding_days=mean([r["holding_days"] for r in rows]),
                           median_holding_days=st.median([r["holding_days"] for r in rows]) if rows else None,
                           mean_net_return=mean([r["net_return"] for r in rows]),
                           mean_holding_stock_return=mean([r["holding_stock_return"] for r in rows]),
                           mean_holding_spy_return=mean([r["holding_spy_return"] for r in rows]),
                           mean_holding_excess=mean([r["holding_excess"] for r in rows]),
                           holding_beat_spy=mean([r["holding_excess"] > 0 for r in rows]),
                           horizons={str(h): summarize(rows, h) for h in HORIZONS},
                           positions=rows)
    return result


def verify_fills(runs, prices, settlements):
    checked = 0
    for run in runs.values():
        for f in run["fills"]:
            d, t = dt.date.fromisoformat(f["date"]), f["symbol"]
            if f["reason"] == "terminal_settlement":
                event = settlements.get(t)
                expected = event[1] if event and event[0] == d else None
            else:
                expected = prices.get(t, {}).get(d)
            if expected is None or not math.isclose(expected, f["price"], rel_tol=1e-8, abs_tol=1e-9):
                raise ValueError(f"Fill/PIT price mismatch: {t} {d}")
            checked += 1
    return checked


def main():
    import duckdb
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pit", default="data/pit/sp500pit-v4")
    ap.add_argument("--primary", default="data/runs/rwc-v1/primary")
    args = ap.parse_args()
    root, primary = Path(args.pit), Path(args.primary)
    manifest_path = root/"manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("price_basis") != "total_return_units_usd":
        raise ValueError("Unexpected price basis")
    artifacts = {a["path"]: a for a in manifest["artifacts"]}
    hashes = {}
    for name in ("sessions.parquet", "prices.parquet", "trading_events.parquet"):
        path = root/name
        hashes[name] = digest(path)
        if hashes[name] != artifacts[name]["sha256"]:
            raise ValueError(f"Hash mismatch: {path}")
    runs, run_hashes = {}, {}
    for i in range(1, 5):
        key = f"RWC0{i}"
        path = primary/f"{key}.json"
        raw = path.read_bytes()
        runs[key] = json.loads(raw)
        run_hashes[key] = hashlib.sha256(raw).hexdigest()
    # Check the originating run's pinned PIT manifest and prices, if available.
    run_manifest_path = primary.parent/"run-manifest.json"
    if run_manifest_path.is_file():
        frozen = json.loads(run_manifest_path.read_text())["data"]
        prefix = f"pit/{root.name}/"
        for name, actual in {"manifest.json": digest(manifest_path), **hashes}.items():
            if frozen.get(prefix+name) != actual:
                raise ValueError(f"Original run data hash mismatch: {name}")
    symbols = sorted({f["symbol"] for r in runs.values() for f in r["fills"]} | {"SPY"})
    marks = ",".join("?" for _ in symbols)
    con = duckdb.connect()
    try:
        sessions = [d for (d,) in con.execute(
            "SELECT session_date FROM read_parquet(?) ORDER BY session_date",
            [str(root/"sessions.parquet")]).fetchall()]
        prices = collections.defaultdict(dict)
        for t, d, v in con.execute(
                f"SELECT security_id,session_date,total_return_close FROM read_parquet(?) WHERE security_id IN ({marks})",
                [str(root/"prices.parquet"), *symbols]).fetchall():
            if d in prices[t] or not math.isfinite(v) or v <= 0:
                raise ValueError(f"Invalid/duplicate price: {t} {d}")
            prices[t][d] = float(v)
        settlements, halts = {}, set()
        for t, d, k, v in con.execute(
                f"SELECT security_id,session_date,kind,settlement_value FROM read_parquet(?) WHERE security_id IN ({marks})",
                [str(root/"trading_events.parquet"), *symbols]).fetchall():
            if k == "HALT":
                halts.add((t, d))
            elif k == "SETTLEMENT":
                settlements[t] = (d, float(v))
    finally:
        con.close()
    if not sessions or len(set(sessions)) != len(sessions) or set(prices["SPY"]) != set(sessions):
        raise ValueError("Incomplete/duplicate session calendar or SPY prices")
    checked = verify_fills(runs, prices, settlements)
    print(json.dumps(dict(dataset=manifest["snapshot_id"], data_end=sessions[-1],
         fills_checked=checked, input_sha256=run_hashes, pit_sha256=hashes,
         original_manifest_checked=run_manifest_path.is_file(),
         notes=["Post-hoc descriptive audit only; no new portfolio simulation or causal exit attribution.",
                "Returns after exit are gross, matched against SPY over identical dates.",
                "Modeled terminal settlements then held as cash; no stale endpoints or extrapolation.",
                "Only observed prices/settlements; missing endpoints and right censoring counted separately.",
                "Repeated and overlapping positions and strategies are not independent.",
                "Sale-weighted excess is not a portfolio CAGR or an achievable counterfactual portfolio."],
         strategies=audit(runs, prices, sessions, settlements, halts)),
         default=str, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
