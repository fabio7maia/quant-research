"""Coverage of the audit universe by signal date and by name. No portfolio is simulated.

    python -m validation.pit_coverage

Covered (protocol v2): verified CIK, price window (s, s-21, s-252 and s-63..s) and at least one
10-K available before the signal date s. Eligible is the strategy rule (v7, or v6 for S08):
a covered name can still be ineligible, for example a bank without operating income.
Reads data/pit and data/derived; writes names, dates, counts and shares only.
"""
import argparse
import collections
import csv
import datetime as dt
import json
from pathlib import Path

import duckdb

from backtesting.run import git_state, require_clean
from factors import panel
from ingestion.normalize import digest
from ingestion.security_master import write_csv
from validation.pit_data import PITData

THRESHOLD = 0.75
FIRST = dt.date(2013, 1, 1)
REPLICATION_YEARS = range(2013, 2026)
DATE_FIELDS = ["execution_date", "signal_date", "active", "duplicate_issuer_class", "data_covered",
               "covered_share", "eligible_v7", "eligible_v6", "sector_fallback", "unverified_identity",
               "terminal", "signal_price_or_halt", "historical_sector_missing", "incomplete_factors"]
NAME_FIELDS = ["label", "cik", "identity_status", "prior_research", "member_dates", "covered_dates",
               "eligible_v7_dates", "eligible_v6_dates", "first_eligible", "last_eligible", "no_verified_cik",
               "no_prior_10k", "no_price_window", "duplicate_class_dates", "v7_statuses",
               "facts_without_acceptance_time", "settlement"]
MISSING = ("no_verified_cik", "no_prior_10k", "no_price_window")


def share(a, b):
    return round(a / b, 4) if b else None


def summarise(cells):
    """cells: (member_dates, covered, eligible_v7, eligible_v6) rows of one group."""
    totals = [sum(c[i] for c in cells) for i in range(4)]
    members, covered, v7, v6 = totals
    return dict(member_dates=members, covered=covered, covered_share=share(covered, members),
                eligible_v7=v7, eligible_v7_share=share(v7, members),
                eligible_v6=v6, eligible_v6_share=share(v6, members))


def report(data, signals_v7, signals_v6, identity, build_report):
    """identity {label: (cik, status)}; signals from PITData.signals with identity tables."""
    names = collections.defaultdict(lambda: dict(member=0, covered=0, v7=0, v6=0, missing=collections.Counter(),
                                                 statuses=collections.Counter(), duplicates=0, eligible=[]))
    dates, by_year = [], collections.defaultdict(list)
    primary = collections.Counter()
    cells = []  # (year, prior_research, member, covered, v7, v6)
    index = {d: i for i, d in enumerate(data.days)}
    for d, s in sorted(signals_v7.items()):
        six = signals_v6[d]
        i = index[s["signal_date"]]
        c = s["coverage"]
        covered = set(s["covered"])
        eligible6 = set(six["features"])
        dates.append(dict(execution_date=d, signal_date=s["signal_date"], active=c["active"],
                          duplicate_issuer_class=c["duplicate_issuer_class"], data_covered=c["data_covered"],
                          covered_share=share(c["data_covered"], c["active"]), eligible_v7=c["eligible"],
                          eligible_v6=six["coverage"]["eligible"], sector_fallback=c["sector_fallback"],
                          **{k: c["excluded"].get(k, 0) for k in DATE_FIELDS[9:]}))
        for t in s["duplicates"]:
            names[t]["duplicates"] += 1
        for t, status in s["status"].items():
            row = names[t]
            row["member"] += 1
            row["statuses"][status] += 1
            row["covered"] += t in covered
            row["v7"] += t in s["features"]
            row["v6"] += t in eligible6
            if t in s["features"]:
                row["eligible"].append(d)
            if t not in covered:
                gaps = [t not in data.verified_ids,
                        t not in data.annual or data.annual[t] >= data.days[i],
                        not data.price_window(t, i)]
                row["missing"].update(k for k, gap in zip(MISSING, gaps) if gap)
                primary[next(k for k, gap in zip(MISSING, gaps) if gap)] += 1
            cells.append((d.year, data.prior[t], 1, int(t in covered), int(t in s["features"]), int(t in eligible6)))

    def group(keep):
        return summarise([c[2:] for c in cells if keep(c)])

    years = sorted({c[0] for c in cells})
    replication = group(lambda c: c[0] in REPLICATION_YEARS)
    summary = dict(
        definition="covered = verified CIK, price window and a 10-K available before the signal date",
        threshold=THRESHOLD,
        replication_window_R=replication,
        meets_threshold_on_R=replication["covered_share"] >= THRESHOLD,
        all_signals=group(lambda c: True),
        by_year={str(y): group(lambda c: c[0] == y) for y in years},
        by_exposure_on_R=dict(
            U_UNSEEN=group(lambda c: c[0] in REPLICATION_YEARS and not c[1]),
            U_SEEN=group(lambda c: c[0] in REPLICATION_YEARS and c[1])),
        uncovered_member_dates_by_first_reason={k: primary.get(k, 0) for k in MISSING},
        signal_dates=len(dates),
        dates_below_five_eligible=sum(r["eligible_v7"] < 5 for r in dates),
        eligible_v7_per_date=dict(min=min(r["eligible_v7"] for r in dates), max=max(r["eligible_v7"] for r in dates),
                                  mean=round(sum(r["eligible_v7"] for r in dates) / len(dates), 2)),
        sector_fallback_member_dates=sum(r["sector_fallback"] for r in dates),
        duplicate_class_member_dates=sum(r["duplicate_issuer_class"] for r in dates))

    settled = {x["label"]: f'{x["source"]}:{x["session"]}' for x in build_report["settlements"]}
    fallback = build_report["facts_without_acceptance_time_by_label"]
    rows = []
    for t in sorted(data.prior):
        r = names[t]
        cik, status = identity[t]
        rows.append(dict(label=t, cik=cik, identity_status=status, prior_research=data.prior[t],
                         member_dates=r["member"], covered_dates=r["covered"], eligible_v7_dates=r["v7"],
                         eligible_v6_dates=r["v6"], first_eligible=min(r["eligible"], default=None),
                         last_eligible=max(r["eligible"], default=None), **{k: r["missing"][k] for k in MISSING},
                         duplicate_class_dates=r["duplicates"],
                         v7_statuses=";".join(f"{k}={v}" for k, v in sorted(r["statuses"].items())),
                         facts_without_acceptance_time=fallback.get(t, 0), settlement=settled.get(t, "")))
    held = [r for r in rows if r["member_dates"]]
    summary["names"] = dict(
        labels=len(rows), with_member_dates=len(held),
        never_covered=sum(not r["covered_dates"] for r in held),
        never_eligible_v7=sum(not r["eligible_v7_dates"] for r in held),
        always_covered=sum(r["covered_dates"] == r["member_dates"] for r in held))
    return summary, dates, rows


def build(pit_dir, panel_dir, out, direct_check=True, commit=None, cfo_fallback=True):
    pit_dir, out = Path(pit_dir), Path(out)
    data = PITData(pit_dir, cfo_fallback)
    if data.verified_ids is None or data.annual is None:
        raise ValueError("Coverage needs the identity and annual report tables")
    con = duckdb.connect()
    identity = {t: (cik or "", status) for t, cik, status in con.execute(
        "SELECT security_id,cik,status FROM read_parquet(?)", [str(pit_dir / "identity.parquet")]).fetchall()}
    con.close()
    cached = panel.read(panel_dir, "accepted_lt_fallback" if cfo_fallback else "accepted_lt")
    ids = sorted(data.prior)
    last = data.days[-1]
    v7 = data.signals(ids, FIRST, last, panel=cached)
    v6 = data.signals(ids, FIRST, last, profile="v6", panel=cached)
    if direct_check and data.signals(ids, FIRST, last) != v7:
        raise ValueError("Cached panel differs from the direct computation")
    build_report = json.loads((pit_dir / "build_report.json").read_text())
    summary, dates, rows = report(data, v7, v6, identity, build_report)
    summary["inputs"] = dict(pit_snapshot=data.manifest["snapshot_id"], pit_manifest_sha256=data.manifest_hash,
                             panel_sha256=digest(Path(panel_dir) / "panel.parquet"),
                             build=data.manifest["build"], report_commit=commit)
    summary["panel_equals_direct_computation"] = True if direct_check else None
    summary["operating_cash_flow"] = "primary tag, else continuing operations" if cfo_fallback else "primary tag only"
    summary["dataset"] = {k: build_report[k] for k in
                          ("rows", "sessions", "price_rows", "halt_kinds", "facts", "facts_without_acceptance_time", "notes")}
    summary["dataset"]["settlements"] = dict(collections.Counter(x["source"] for x in build_report["settlements"]))
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "pit_coverage_by_date.csv", DATE_FIELDS, dates)
    write_csv(out / "pit_coverage_by_name.csv", NAME_FIELDS, rows)
    (out / "pit_coverage_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pit", type=Path, default=Path("data/pit/sp500pit-v1"))
    p.add_argument("--panel", type=Path, default=Path("data/derived/panel-sp500pit-v1"))
    p.add_argument("--out", type=Path, default=Path("results/independent-audit/coverage"))
    p.add_argument("--primary-tag-only", action="store_true", help="the legacy operating cash flow input rule")
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    require_clean(commit, dirty, a.allow_dirty)
    s = build(a.pit, a.panel, a.out, commit=commit, cfo_fallback=not a.primary_tag_only)
    print(json.dumps({k: v for k, v in s.items() if k not in ("inputs",)}, indent=2))


if __name__ == "__main__":
    main()
