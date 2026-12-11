"""Post-hoc RWC phase 1: short forward horizons of existing monthly signals.
No portfolio simulation, weekly recomputation, fitting, downloads or orders.
"""
import argparse
import bisect
import collections
import datetime as dt
import json
import math
from pathlib import Path
import random
import statistics as st
import subprocess

HORIZONS = (5, 10, 21, 42, 63)
STRATEGIES = ("RWC01", "RWC02", "RWC03", "RWC04")
FEES = (.001, .0025, .005)
SCORE_EDGES = (.60, .70, .80, .85, .90)
STABILITY_EDGES = (.25, .50, .75, .95)
WINDOWS = {
    "2013-2025": (dt.date(2013, 1, 1), dt.date(2025, 12, 31)),
    "2013-2016": (dt.date(2013, 1, 1), dt.date(2016, 12, 31)),
    "2017-2020": (dt.date(2017, 1, 1), dt.date(2020, 12, 31)),
    "2021-2025": (dt.date(2021, 1, 1), dt.date(2025, 12, 31)),
    "2026": (dt.date(2026, 1, 1), dt.date(2026, 12, 31)),
}
PRIMARY = "2013-2025"
SUBPERIODS = ("2013-2016", "2017-2020", "2021-2025")
TRIALS = 4000
SEED = 20261211
PROTOCOL = Path("research/weighted-consensus/SHORT_HORIZON_PROTOCOL.md")


def mean(v):
    return st.mean(v) if v else None


def median(v):
    return st.median(v) if v else None


def quantile(v, q):
    v = sorted(v)
    i = (len(v)-1)*q
    a = int(i)
    return v[a] + (v[min(a+1, len(v)-1)]-v[a])*(i-a)


def forward(data, t, entry, end):
    """Same strict endpoint and settlement convention as the frozen RWC."""
    p = data.P.get(t, {})
    terminal = data.terminal.get(t)
    a = p.get(entry)
    if a is None or a <= 0 or (t, entry) in data.halts or (terminal and terminal[0] <= entry):
        return None, "no_entry"
    settled = terminal and entry < terminal[0] <= end
    b = terminal[1] if settled else p.get(end)
    if b is None or (not settled and (t, end) in data.halts):
        return None, "no_end"
    return b/a-1, "settlement" if settled else "priced"


def cohort_stats(attempted, obs):
    # Observations are (entry, stock return, matched SPY return).
    r = [x[1] for x in obs]
    e = [x[1]-x[2] for x in obs]
    by_date = collections.defaultdict(list)
    for d, a, b in obs:
        by_date[d].append(a-b)
    return dict(attempted=attempted, measured=len(obs),
                coverage=len(obs)/attempted if attempted else None,
                dates=len(by_date), mean_return=mean(r), median_return=median(r),
                mean_spy=mean([x[2] for x in obs]), mean_excess=mean(e),
                median_excess=median(e), loss_share=mean([x<0 for x in r]),
                beat_spy_share=mean([x>0 for x in e]),
                date_equal_mean_excess=mean([mean(x) for x in by_date.values()]))


def net_excess(stock, spy, fee):
    # Conservative four-leg fee proxy: stock buy/sell plus displaced SPY sell/buy,
    # charged against the stock gross wealth. Not the simulator's execution model.
    return (1+stock)*(1-fee)**4-(1+spy)


def selected_date(entry, end, rows, outcomes, spy, weights):
    selected = {t: w for t, w in weights.items() if t != "SPY"}
    n = len(selected)
    missing = [t for t in selected if t not in outcomes]
    base = dict(entry=entry, end=end, selected=n, measured=n-len(missing),
                missing=missing, active_weight=sum(selected.values()))
    if missing:
        return dict(**base, status="missing_selected", active_excess=None,
                    target_excess=None, sector_excess=None,
                    net_target={str(f): None for f in FEES})
    if not n:
        return dict(**base, status="passive_only", active_excess=None,
                    target_excess=0., sector_excess=None,
                    net_target={str(f): 0. for f in FEES})
    active_weight = base["active_weight"]
    # Matched expectation: all observed complete names in selected FF12 sectors,
    # including selected names. This is a descriptive equal-weight reference.
    pools = collections.defaultdict(list)
    for t, r in outcomes.items():
        pools[rows[t]["sector"]].append(r)
    sector_excess = sum(w*(outcomes[t]-mean(pools[rows[t]["sector"]]))
                        for t,w in selected.items())
    target_excess = sum(w*(outcomes[t]-spy) for t,w in selected.items())
    return dict(**base, status="measured", active_excess=target_excess/active_weight,
                target_excess=target_excess, sector_excess=sector_excess/active_weight,
                net_target={str(f): sum(w*net_excess(outcomes[t],spy,f)
                                        for t,w in selected.items()) for f in FEES})


def bootstrap(values, block=6, trials=TRIALS, seed=SEED):
    """Circular calendar-month blocks, retaining missing slots and passive zeros.
    One-sided centered-null bootstrap. Date-level inference, not stock iid.
    """
    n = len(values)
    observed = [v for v in values if v is not None]
    if n < block*2 or len(observed) < block*2:
        return None
    point = mean(observed)
    rng = random.Random(seed+block)
    draws = []
    for _ in range(trials):
        total = count = 0
        left = n
        while left:
            start = rng.randrange(n)
            length = min(block,left)
            for k in range(length):
                v = values[(start+k)%n]
                if v is not None:
                    total += v
                    count += 1
            left -= length
        if count:
            draws.append(total/count)
    return dict(block_months=block, trials=len(draws), observed=point,
                ci95=[quantile(draws,.025),quantile(draws,.975)],
                p_one_sided=(1+sum(v-point>=point for v in draws))/(len(draws)+1))


def holm(p):
    ordered = sorted(p,key=lambda k:(p[k],k))
    out, floor = {}, 0.
    for i,k in enumerate(ordered):
        floor = max(floor,min(1.,(len(p)-i)*p[k]))
        out[k] = floor
    return out


def describe_dates(records, infer=False):
    active = [r for r in records if r["selected"]]
    measured = [r for r in active if r["status"]=="measured"]
    net = {str(f): [r["net_target"][str(f)] for r in records] for f in FEES}
    sums = lambda key: mean([r[key] for r in records if r[key] is not None])
    out = dict(dates=len(records), active_dates=len(active), measured_active_dates=len(measured),
               passive_dates=len(records)-len(active), missing_active_dates=len(active)-len(measured),
               active_date_coverage=len(measured)/len(active) if active else None,
               selected_observations=sum(r["selected"] for r in records),
               measured_selected_observations=sum(r["measured"] for r in records),
               mean_active_weight=sums("active_weight"),
               mean_active_excess=sums("active_excess"),
               median_active_excess=median([r["active_excess"] for r in measured]),
               active_beat_spy_share=mean([r["active_excess"]>0 for r in measured]),
               mean_sector_matched_active_excess=sums("sector_excess"),
               mean_target_excess=sums("target_excess"),
               mean_net_target_excess={f:mean([x for x in v if x is not None]) for f,v in net.items()})
    if infer:
        out["inference"]={str(b):bootstrap(net[str(FEES[0])],b) for b in (6,12)}
    return out


def analyze(data, signals, target_fn):
    dates = sorted(signals)
    day_index = {d:i for i,d in enumerate(data.days)}
    out = {w:{} for w in WINDOWS}
    details = {}
    for h in HORIZONS:
        # Evaluate all entry dates once per horizon, then slice by window.
        per_date = {}
        for entry in dates:
            j = day_index[entry]+h
            if j >= len(data.days):
                continue
            end = data.days[j]
            s = signals[entry]
            rows = {t:r for t,r in s["rows"].items() if r["status"]=="complete"
                    and r.get("sector") not in (None,"UNKNOWN")}
            spy = data.P["SPY"][end]/data.P["SPY"][entry]-1
            outcomes, groups = {}, collections.defaultdict(list)
            attempted, statuses = collections.Counter(), collections.Counter()
            for t,r in rows.items():
                keys = [f"score:{bisect.bisect_right(SCORE_EDGES,r['balanced'])}",
                        f"stability:{bisect.bisect_right(STABILITY_EDGES,r['stability85'])}"]
                keys += [f"eligible:{k}" for k in STRATEGIES if r["eligible"][k]]
                ret,status = forward(data,t,entry,end)
                statuses[status] += 1
                for key in keys:
                    attempted[key] += 1
                    if ret is not None:
                        groups[key].append((entry,ret,spy))
                if ret is not None:
                    outcomes[t] = ret
            picks = {k:selected_date(entry,end,rows,outcomes,spy,target_fn(s["rows"],k))
                     for k in STRATEGIES}
            per_date[entry] = (end,attempted,groups,statuses,picks)
        keys = [f"score:{i}" for i in range(6)]+[f"stability:{i}" for i in range(5)]+[
            f"eligible:{k}" for k in STRATEGIES]
        for window,(a,b) in WINDOWS.items():
            attempted, statuses = collections.Counter(), collections.Counter()
            groups, picks = collections.defaultdict(list), collections.defaultdict(list)
            excluded = 0
            for entry in dates:
                if not a <= entry <= b:
                    continue
                if entry not in per_date or per_date[entry][0]>b:
                    excluded += 1
                    continue
                _, aa, gg, ss, pp = per_date[entry]
                attempted.update(aa)
                statuses.update(ss)
                for k,v in gg.items():
                    groups[k].extend(v)
                for k,v in pp.items():
                    picks[k].append(v)
            out[window][str(h)] = dict(censored_entry_dates=excluded, forward_status=dict(statuses),
                cohorts={k:cohort_stats(attempted[k],groups[k]) for k in keys},
                targets={k:describe_dates(picks[k],window==PRIMARY) for k in STRATEGIES})
            if window == PRIMARY:
                details[str(h)] = dict(picks)
        print(f"Completed {h} trading sessions",flush=True)
    return out, details


def assess(windows):
    # All four strategies x all five horizons form one family; absent tests get p=1.
    primary = windows[PRIMARY]
    lookup = {(k,h): primary[str(h)]["targets"][k] for k in STRATEGIES for h in HORIZONS}
    names = {f"{k}:{h}":r for (k,h),r in lookup.items()}
    adjusted = holm({key:(r["inference"]["6"] or {}).get("p_one_sided",1.)
                     for key,r in names.items()})
    result = {}
    for (k,h),r in lookup.items():
        key = f"{k}:{h}"
        inf6 = r["inference"]["6"] or {}
        inf12 = r["inference"]["12"] or {}
        net = r["mean_net_target_excess"]
        positives = sum((windows[w][str(h)]["targets"][k]["mean_net_target_excess"][str(FEES[0])] or 0)>0
                        for w in SUBPERIODS)
        checks = dict(active_dates=r["measured_active_dates"]>=30,
                      coverage=(r["active_date_coverage"] or 0)>=.95,
                      net_positive=(net[str(FEES[0])] or 0)>0,
                      high_cost_positive=(net[str(FEES[-1])] or 0)>0,
                      sector_positive=(r["mean_sector_matched_active_excess"] or 0)>0,
                      subperiods=positives>=2,
                      bootstrap6=(inf6.get("ci95",[0])[0]>0),
                      bootstrap12=(inf12.get("ci95",[0])[0]>0),
                      holm=adjusted[key]<=.05)
        result[key] = dict(holm_p=adjusted[key],positive_subperiods=positives,
                           checks=checks, passes=all(checks.values()))
    monthly = [k for k in STRATEGIES if result[f"{k}:21"]["passes"]]
    weekly = [f"{k}:{h}" for k in STRATEGIES for h in (5,10) if result[f"{k}:{h}"]["passes"]]
    return dict(tests=result, monthly_candidates=monthly, weekly_research_candidates=weekly,
                decision="CONTINUE_DIAGNOSTIC" if monthly or weekly else "STOP_SHORT_HORIZON",
                note="Exploratory gate only; monthly signals cannot validate weekly entries or a tradable portfolio.")


def run(data_root, baseline, out, workers):
    from validation import weighted_consensus as rwc
    from backtesting.run_corrected import Dataset
    from strategies.weighted_consensus import STRATEGIES as frozen_strategies, target
    from ingestion.normalize import digest
    if tuple(frozen_strategies) != STRATEGIES:
        raise ValueError("Frozen strategies changed")
    root, baseline, out = Path(data_root), Path(baseline), Path(out)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite {out}")
    original = json.loads((baseline/"run-manifest.json").read_text())
    if not (baseline/"summary.json").is_file():
        raise ValueError("Original run is not complete")
    data_hashes = rwc.pins(root)
    if data_hashes != original["data"]:
        raise ValueError("Input data differ from the original RWC run")
    code = rwc.code_fingerprint()
    if any(code.get(p)!=h for p,h in original["code"].items()):
        raise ValueError("Original RWC implementation changed")
    if subprocess.run(["git","diff","--quiet","HEAD","--","backtesting","factors","ingestion",
                       "strategies","validation",str(PROTOCOL)]).returncode:
        raise ValueError("Commit or restore research-code changes first")
    frozen = dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  original_commit=original["commit"],data=data_hashes,code=code,
                  protocol_sha256=digest(PROTOCOL),horizons=HORIZONS,fees=FEES,
                  seed=SEED,trials=TRIALS,signal_frequency="monthly",
                  status="frozen_before_short_horizon_returns")
    out.mkdir(parents=True)
    rwc.write(out/"run-manifest.json",frozen)
    cohort=set(json.loads((root/"runs/legacy-s09/cohort.json").read_text())["cohort"])
    dataset=Dataset(root,rwc.SPEC,cohort,workers)
    print("Regenerating frozen monthly signals (no weekly signals)",flush=True)
    signals,_,_=rwc.all_signals(dataset)
    windows,details=analyze(dataset.data,signals,target)
    result=dict(status="completed_retrospective_phase1",data_end=dataset.days[-1],
                monthly_signal_dates=len(signals),horizons_sessions=HORIZONS,
                fees_per_leg=FEES,windows=windows,decision=assess(windows),
                limitations=["Previously studied history; not an independent holdout.",
                             "Monthly signal snapshots only; short returns are not weekly-signal evidence.",
                             "Forward returns start at next-session close; end after h trading sessions.",
                             "No new portfolio simulation, no actual trades.",
                             "Passive residual has zero excess; missing selected endpoints exclude the date.",
                             "Four-leg fees are a conservative proxy, not actual turnover or execution.",
                             "Sector control uses all observed complete names; not a random-portfolio backtest.",
                             "Month-block inference is exploratory and does not remove all historical dependence."])
    if rwc.pins(root)!=data_hashes or rwc.code_fingerprint()!=code or digest(PROTOCOL)!=frozen["protocol_sha256"]:
        raise ValueError("Inputs or code changed during execution")
    rwc.write(out/"target-dates.json",details)
    rwc.write(out/"summary.json",result)
    print("Completed:",out/"summary.json",result["decision"]["decision"],flush=True)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-root",default="data")
    ap.add_argument("--baseline",default="data/runs/rwc-v1")
    ap.add_argument("--out",default="data/runs/rwc-short-v1")
    ap.add_argument("--workers",type=int,default=2)
    a=ap.parse_args()
    if a.workers<1:
        ap.error("--workers must be positive")
    run(a.data_root,a.baseline,a.out,a.workers)


if __name__=="__main__":
    main()
