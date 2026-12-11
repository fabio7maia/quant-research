"""Restatements, reproduction of the original cohort rules and the survivorship gap they leave.

    python -m validation.pit_audit

The survivorship gap is a diagnostic, not a strategy: equal weight of a fixed group of names,
rebalanced quarterly, membership respected, no fees, 2013-2025, under the corrected exit rules.
Writes names, counts, relative changes and aggregate returns only; no raw value leaves data/.
"""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
import statistics as st

import duckdb

from backtesting.corrected import metrics, simulate
from backtesting.run import git_state, require_clean
from factors.engine import TAGS
from ingestion import security_master as sm
from ingestion.download import read_json
from ingestion.normalize import COHORT, digest
from validation.pit_build import Inputs, hash_sample
from validation.pit_data import PITData

START, END = dt.date(2013, 1, 1), dt.date(2025, 12, 31)
OI_CUTOFF = dt.date(2013, 1, 1)
EQUAL_WEIGHT = ("Universe", "PO1", 0, 3)


def restatements(rows, examples=10, material=1e8):
    """rows: (cik, tag, start, end, filed, accession, form, value). A period is revised when
    filings report more than one value for it; the change is last against first."""
    periods = collections.defaultdict(list)
    for cik, tag, start, end, filed, accession, form, value in rows:
        periods[(cik, tag, start, end)].append((filed, accession, form, value))
    factor = {tag: k for k, tags in TAGS.items() for tag in tags}
    stats = collections.defaultdict(lambda: dict(periods=0, repeated=0, revised=0, by_amendment=0, relative=[], zero=0))
    largest = []
    for (cik, tag, start, end), found in periods.items():
        found.sort(key=lambda x: (x[0], x[1]))
        first, last = found[0][3], found[-1][3]
        revised = len({x[3] for x in found}) > 1
        for group in ("all", factor[tag]):
            s = stats[group]
            s["periods"] += 1
            s["repeated"] += len({x[1] for x in found}) > 1
            if revised:
                s["revised"] += 1
                s["by_amendment"] += any(x[2].endswith("/A") and x[3] != first for x in found)
                if first:
                    s["relative"].append(abs(last - first) / abs(first))
                else:
                    s["zero"] += 1
        if revised and abs(first) >= material:
            largest.append((abs(last - first) / abs(first), cik, tag, start, end, found))
    out = {}
    for group, s in sorted(stats.items()):
        out[group] = dict(periods=s["periods"], reported_more_than_once=s["repeated"], revised=s["revised"],
                          revised_share=s["revised"] / s["periods"],
                          revised_share_of_repeated=s["revised"] / s["repeated"] if s["repeated"] else None,
                          median_relative_change=st.median(s["relative"]) if s["relative"] else None,
                          share_above_5pct=sum(x > .05 for x in s["relative"]) / len(s["relative"]) if s["relative"] else None,
                          revised_with_an_amendment_form=s["by_amendment"], revised_from_zero=s["zero"])
    sample = [dict(cik=cik, tag=tag, period_start=str(start or ""), period_end=str(end),
                   first_filed=str(found[0][0]), last_filed=str(found[-1][0]),
                   forms="|".join(dict.fromkeys(x[2] for x in found)), relative_change=round(rel, 3))
              for rel, cik, tag, start, end, found in sorted(largest, key=lambda x: (-x[0], x[1], x[2], x[4]))[:examples]]
    return dict(by_factor=out, largest_material_examples=sample)


def cohort_rules(sample, tickers, facts_ciks, early_oi, first=50):
    """The dossier rules on today's SEC ticker table. sample: labels in hash order.

    early_oi: CIKs with an OperatingIncomeLoss filed by 2013-01-01. Returns one record per
    label with the reason it is dropped, if any, and whether it is among the first 50 mapped.
    """
    out, mapped = [], 0
    for position, label in enumerate(sample):
        symbol = label.replace(".", "-")
        cik = tickers[symbol][0] if symbol in tickers else ""
        if not cik:
            reason = "not_in_current_ticker_table"
        elif cik not in facts_ciks:
            reason = "company_facts_not_acquired"
        elif cik not in early_oi:
            reason = "no_operating_income_filed_by_2013_01_01"
        else:
            reason = ""
        mapped += bool(cik)
        out.append(dict(position=position, label=label, cik=cik, dropped_reason=reason,
                        in_first_50_mapped=bool(cik) and mapped <= first, in_dossier_cohort=label in COHORT,
                        within_first_50_span=mapped < first or (bool(cik) and mapped == first)))
    return out


def group_signals(data, names):
    """Monthly equal-weight signals of a fixed group, from information at the signal date."""
    out = {}
    for i, d in enumerate(data.days):
        if i == 0 or d < START or d > END or data.days[i - 1].month == d.month:
            continue
        s = data.days[i - 1]
        held = [t for t in names if data.member(t, s) and s in data.P.get(t, {}) and (t, s) not in data.halts
                and not (t in data.terminal and data.terminal[t][0] <= s)]
        out[d] = dict(signal_date=s, blocks={t: [0.] * 4 for t in held}, g5={})
    return out


def equal_weight(data, names):
    if not names:
        return dict(names=0)
    result = simulate(data, group_signals(data, names), START, END, EQUAL_WEIGHT, fee=0.)
    m = metrics(result)
    return dict(names=len(names), names_without_prices=sorted(t for t in names if not data.P.get(t)),
                cagr_pct=round(m["cagr_pct"], 2), total_return_pct=round(m["total_return_pct"], 1),
                max_drawdown_pct=round(m["max_drawdown_pct"], 1), mean_names_held=round(m["mean_positions"], 1),
                forced_exits=m["forced_exits"])


def survivorship(data, records):
    """Kept against dropped under both original rules."""
    def labels(keep):
        return [r["label"] for r in records if keep(r)]
    span = [r for r in records if r["within_first_50_span"]]
    sample150 = dict(
        kept=equal_weight(data, labels(lambda r: not r["dropped_reason"])),
        dropped=equal_weight(data, labels(lambda r: r["dropped_reason"])),
        dropped_not_mapped=equal_weight(data, labels(lambda r: r["dropped_reason"] == "not_in_current_ticker_table")),
        dropped_no_operating_income=equal_weight(
            data, labels(lambda r: r["dropped_reason"] == "no_operating_income_filed_by_2013_01_01")),
        all=equal_weight(data, labels(lambda r: True)))
    cohort = [r["label"] for r in span if r["in_dossier_cohort"]]
    cohort34 = dict(kept=equal_weight(data, cohort),
                    dropped=equal_weight(data, [r["label"] for r in span if not r["in_dossier_cohort"]]))
    for group in (sample150, cohort34):
        group["kept_minus_dropped_cagr_pp"] = round(group["kept"]["cagr_pct"] - group["dropped"]["cagr_pct"], 2)
    return dict(window=[START.isoformat(), END.isoformat()], fee=0, sample_150=sample150, first_50_mapped=cohort34)


def build(data_root, master_csv, pit_dir, out, commit=None):
    inputs = Inputs(data_root, master_csv)
    data = PITData(pit_dir)
    facts = str(inputs.facts / "fundamental_facts_sec.parquet")
    tags = [t for v in TAGS.values() for t in v]
    mapped = sorted({r["cik"] for r in inputs.master.values() if r["status"].startswith("verified")})
    raw = inputs.query("SELECT cik,tag,period_start,period_end,filed_date,accession,form,value FROM read_parquet(?) "
                       "WHERE taxonomy='us-gaap' AND unit='USD' AND form IN ('10-K','10-Q','10-K/A','10-Q/A') "
                       "AND isfinite(value) AND list_contains(?,tag) AND list_contains(?,cik)", [facts, tags, mapped])
    revisions = restatements(raw)
    names = {r["cik"]: r["label"] for r in inputs.master.values() if r["cik"]}
    for example in revisions["largest_material_examples"]:
        example["label"] = names[example["cik"]]

    tickers = sm.ticker_table(read_json(sm.latest(data_root, "sec-index") / "sec/tickers.json.gz"))
    acquired = {r[0] for r in inputs.query("SELECT DISTINCT cik FROM read_parquet(?)", [facts])}
    early = {r[0] for r in inputs.query(
        "SELECT DISTINCT cik FROM read_parquet(?) WHERE taxonomy='us-gaap' AND tag='OperatingIncomeLoss' "
        "AND unit='USD' AND filed_date<=?", [facts, OI_CUTOFF])}
    records = cohort_rules(hash_sample(inputs.universe), tickers, acquired, early)
    mapped150 = sum(bool(r["cik"]) for r in records)
    kept34 = [r["label"] for r in records if r["in_first_50_mapped"] and not r["dropped_reason"]]
    reproduction = dict(
        sample=len(records), mapped=mapped150, with_early_operating_income=sum(not r["dropped_reason"] for r in records),
        dossier_checkpoints=dict(sample=150, mapped=110, with_early_operating_income=76, cohort=34),
        dropped_by_reason=dict(sorted(collections.Counter(r["dropped_reason"] for r in records if r["dropped_reason"]).items())),
        first_50_rule=dict(selected=len(kept34), in_both=len(set(kept34) & set(COHORT)),
                           only_today=sorted(set(kept34) - set(COHORT)), only_dossier=sorted(set(COHORT) - set(kept34))),
        dossier_cohort_hash_positions=dict(min=min(r["position"] for r in records if r["in_dossier_cohort"]),
                                           max=max(r["position"] for r in records if r["in_dossier_cohort"]),
                                           found=sum(r["in_dossier_cohort"] for r in records)))
    state = dict(report_commit=commit, pit_manifest_sha256=data.manifest_hash,
                 facts_manifest_sha256=digest(inputs.facts / "manifest.json"))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sm.write_csv(out / "cohort_rules.csv",
                 ["position", "label", "cik", "dropped_reason", "in_first_50_mapped", "in_dossier_cohort"], records)
    for name, content in (("restatements.json", revisions),
                          ("survivorship.json", dict(reproduction=reproduction, equal_weight=survivorship(data, records)))):
        (out / name).write_text(json.dumps(dict(content, inputs=state), indent=2, allow_nan=False) + "\n")
    return reproduction


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--master", type=Path, default=Path("results/independent-audit/coverage/security_master_v1.csv"))
    p.add_argument("--pit", type=Path, default=Path("data/pit/sp500pit-v1"))
    p.add_argument("--out", type=Path, default=Path("results/independent-audit/coverage"))
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    require_clean(commit, dirty, a.allow_dirty)
    print(json.dumps(build(a.data_root, a.master, a.pit, a.out, commit), indent=2))


if __name__ == "__main__":
    main()
