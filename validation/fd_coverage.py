"""Coverage report of the fd-v1 and fdhist-v1 panels and the U_EVAL decision (fd-08).

    python -m validation.fd_coverage

Writes results/factor-discovery/coverage/. u_eval.json is read by validation.fd_protocol --freeze:
required_factors is the U_EVAL intersection after the 250 names rule
(validation.factor_eval.coverage_rule on the exploratory signals whose 6 month horizon ends before
the period does; only dates are read to select them). Everything else is descriptive: factor
availability, distributions, flag counts and cross-sectional correlations between factors. No return
after a signal date is read and nothing relates a factor to later prices.
"""
import argparse
import collections
import csv
import itertools
import json
from pathlib import Path
import statistics as st

from factors import panel as panels
from ingestion.normalize import digest
from validation import factor_eval, fd_protocol, ranking_ic
from validation.pit_data import PITData

OUT = Path("results/factor-discovery/coverage")
QUANTILES = (0, 0.001, 0.01, 0.25, 0.5, 0.75, 0.99, 0.999, 1)
FLAG_COLUMNS = ("ttm_source", "revenue_source", "mcap_flag", "debt_flag", "mcap_unreliable", "mcap_fallback", "debt_assumed_zero",
                "capex_assumed_zero", "sector_ff12")
MIN_CORRELATION_NAMES = 20


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def share(part, whole):
    return round(part / whole, 6) if whole else None


def reliable_non_financial(row):
    return factor_eval.known_non_financial(row) and not row["mcap_unreliable"]


def availability(cohorts, names, key):
    """[factor, group, U_PIT member-dates, share present, base member-dates, share present in base]."""
    counts = collections.defaultdict(lambda: [0, 0, 0, 0])
    for c in cohorts:
        for row in c["names"].values():
            base = reliable_non_financial(row)
            group = key(c, row)
            for name in names:
                x = counts[(name, group)]
                x[0] += 1
                x[1] += name in row
                x[2] += base
                x[3] += base and name in row
    return [[name, group, n, share(have, n), base, share(have_base, base)]
            for (name, group), (n, have, base, have_base) in sorted(counts.items(), key=lambda x: str(x[0]))]


def sizes(cohorts, factors, required):
    out = []
    for c in cohorts:
        rows = c["names"].values()
        out.append([c["signal"].isoformat(), len(c["names"]),
                    sum(factor_eval.known_non_financial(r) for r in rows),
                    sum(reliable_non_financial(r) for r in rows),
                    sum(factor_eval.in_u_eval(r, factors, required) for r in rows),
                    c["excluded"]["no_price_or_halt"], c["excluded"]["terminal"],
                    c["excluded"]["duplicate_class"], c["excluded"]["unverified_identity"]])
    return out


def correlations(cohorts, factors, required, names):
    """Time mean of the cross-sectional Spearman correlation of every pair, in U_EVAL."""
    values = collections.defaultdict(list)
    for c in cohorts:
        rows = [r for r in c["names"].values() if factor_eval.in_u_eval(r, factors, required)]
        for a, b in itertools.combinations(names, 2):
            both = [r for r in rows if a in r and b in r]
            if len(both) < MIN_CORRELATION_NAMES:
                continue
            value = ranking_ic.spearman([r[a] for r in both], [r[b] for r in both])
            if value is not None:
                values[(a, b)].append(value)
    return [[a, b, len(values[(a, b)]), round(st.mean(values[(a, b)]), 6) if values[(a, b)] else None]
            for a, b in itertools.combinations(names, 2)]


def distributions(panel, names):
    out = []
    for name in names:
        v = sorted(row[name] for row in panel.values() if name in row)
        out.append([name, len(v), *(v[round(q * (len(v) - 1))] if v else None for q in QUANTILES)])
    return out


def flag_counts(cohorts):
    counts = collections.Counter()
    for c in cohorts:
        for row in c["names"].values():
            for column in FLAG_COLUMNS:
                counts[(column, str(row.get(column)), c["signal"].year)] += 1
    return [[*k, n] for k, n in sorted(counts.items())]


def report(data, panel, hist, hist_panel, out=OUT, minimum=250, inputs=None):
    protocol = fd_protocol.design()
    factors = protocol["factors"]
    period = protocol["periods"]["exploratory"]
    primary = list(fd_protocol.PRIMARY)
    every = [f["name"] for f in factors.values()] + list(fd_protocol.CONTROLS)
    price = [f["name"] for f in factors.values() if f["kind"] == "price"] + ["DV63"]

    cohorts = factor_eval.universe_cohorts(data, panel, factor_eval.signal_dates(data, factor_eval.day(
        period["first_signal"])))
    horizon = protocol["primary_horizon"]
    exploratory = [c for c in cohorts if factor_eval.horizon_end(data.days, c["entry"], horizon, period) is not None]
    if not exploratory:
        raise ValueError("No exploratory signal date")
    rule = factor_eval.coverage_rule(exploratory, factors, primary, minimum)
    required = rule["required_factors"]
    size = sizes(cohorts, factors, required)
    exploratory_dates = {c["signal"].isoformat() for c in exploratory}
    in_period = [r[4] for r in size if r[0] in exploratory_dates]

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    decision = dict(
        required_factors=required, dropped_factors=rule["dropped_factors"], min_mean_u_eval=minimum,
        rule="validation.factor_eval.coverage_rule on the exploratory signals with a complete 6M horizon",
        signals=len(exploratory), first_signal=exploratory[0]["signal"].isoformat(),
        last_signal=exploratory[-1]["signal"].isoformat(),
        u_eval=dict(mean=st.mean(in_period), min=min(in_period), median=st.median(in_period), max=max(in_period)),
        coverage={k: dict(name=factors[k]["name"],
                          mean_names=round(rule["coverage"][k], 3)) for k in primary},
        history=rule["history"], inputs=inputs or {})
    (out / "u_eval.json").write_text(json.dumps(decision, indent=2, allow_nan=False) + "\n")
    write_csv(out / "u_eval_size.csv",
              ["signal", "u_pit", "known_non_financial", "reliable_non_financial", "u_eval", "no_price_or_halt",
               "terminal", "duplicate_class", "unverified_identity"], size)
    header = ["factor", "group", "u_pit_member_dates", "u_pit_share", "base_member_dates", "base_share"]
    write_csv(out / "coverage_by_year.csv", header, availability(cohorts, every, lambda c, r: c["signal"].year))
    write_csv(out / "coverage_by_sector.csv", header, availability(cohorts, every, lambda c, r: r["sector_ff12"]))
    write_csv(out / "coverage_total.csv", header, availability(exploratory, every, lambda c, r: "exploratory"))
    write_csv(out / "correlations.csv", ["a", "b", "signals", "mean_spearman"],
              correlations(exploratory, factors, required, every))
    write_csv(out / "flags.csv", ["column", "value", "year", "u_pit_member_dates"], flag_counts(cohorts))
    write_csv(out / "distributions.csv",
              ["factor", "n", "min", "p0_1", "p1", "p25", "median", "p75", "p99", "p99_9", "max"],
              distributions(panel, every))

    # The historical panel: price factors only, no sector and no market capitalisation.
    old = protocol["periods"]["historical"]
    past = factor_eval.universe_cohorts(hist, hist_panel, factor_eval.signal_dates(
        hist, factor_eval.day(old["first_signal"]), factor_eval.day(old["last_signal"])), hist=True)
    counts = collections.defaultdict(lambda: [0, 0])
    for c in past:
        for row in c["names"].values():
            for name in price:
                x = counts[(name, c["signal"].year)]
                x[0] += 1
                x[1] += name in row
    write_csv(out / "hist_coverage_by_year.csv", ["factor", "year", "u_pit_member_dates", "u_pit_share"],
              [[name, year, n, share(have, n)] for (name, year), (n, have) in sorted(counts.items())])
    write_csv(out / "hist_u_pit_size.csv", ["signal", "u_pit"],
              [[c["signal"].isoformat(), len(c["names"])] for c in past])
    return decision


def run(root=".", data_root="data", out=None):
    data_root = Path(data_root)
    paths = fd_protocol.DATA_PATHS
    data = PITData(data_root / paths["pit"], cfo_fallback=True)
    hist = PITData(data_root / paths["hist"], cfo_fallback=True)
    sets = fd_protocol.design()["panel_feature_sets"]
    panel = panels.read(data_root / paths["panel"], feature_set=sets["panel"])
    hist_panel = panels.read(data_root / paths["panel_hist"], feature_set=sets["panel_hist"])
    inputs = {k: digest(data_root / paths[k] / "manifest.json") for k in ("pit", "hist", "panel", "panel_hist")}
    return report(data, panel, hist, hist_panel, Path(root) / (out or OUT), inputs=inputs)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    a = p.parse_args()
    print(json.dumps(run(".", a.data_root), indent=2))


if __name__ == "__main__":
    main()
