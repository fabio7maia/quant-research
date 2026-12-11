"""Write the audit universe as validation.pit_data contracts (data/pit/, never in Git).

    python -m validation.pit_build

Two datasets: sp500pit-v1 (every sp500-data label, identity from the security master) and
pit34-v1 (the frozen 34-name cohort with its legacy current-ticker CIKs, for the ladder).

Rules (protocol v2, section "corrected rules"), applied without looking at any result:
- a fact or 10-K is available on its SEC acceptance date (America/New_York); without an
  acceptance time, on the next session after the filing date (counted);
- sector is the SIC of the latest filing accepted before the signal date; dates before the
  first one use the current SIC (effective 1900-01-01, counted at signal time);
- a membership starts being known on its effective date and a removal the day before it, so
  that neither makes a name eligible earlier (announcement dates are not available);
- sessions without a real price are halts and no price is imputed; exit_gaps and series that
  end while the name can still be held become settlements.

Factor discovery (fd-07, all optional, the audit tables are unchanged without them):
- --fd-facts adds fundamental_facts_fd, price_detail (provider close, volume, splits, source) and
  event_evidence (verification status of halts, settlements and moves, and one row per mandatory
  data sensitivity of research/factor-discovery/DATA_INTEGRITY.md);
- --price-overrides and --settlement-overrides apply the reviewed corrections, each of which needs
  an evidence row with action "override".

    python -m validation.pit_build --version v4 --derived security-master-v3 \
        --master results/independent-audit/coverage/dataset-v3/security_master.csv \
        --facts sec-universe-v2-fd1 --fd-facts --price-overrides datasets/price_overrides.csv \
        --settlement-overrides datasets/settlement_overrides.csv
No network.
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import shutil

import duckdb

from backtesting.run import PROTOCOL, git_state, require_clean
from factors.engine import CFO_FALLBACK, TAGS
from ingestion import security_master as sm, successors
from ingestion.download import read_json
from ingestion.disk import ensure_disk
from ingestion.normalize import COHORT, FD_TAGS, FD_UNITS, allowed_tags, digest, verified
from validation.pit_data import AUDITS, BENCHMARKS, FALLBACK, TABLES

SESSION_START = dt.date(2009, 1, 2)
HASH_PREFIX = "quality-independent-2013:"
# The 61 names of the first dossier sample ("Amostra original, 61 nomes").
ORIGINAL_61 = ("AAPL MSFT NVDA IBM ORCL CSCO INTC QCOM TXN AMD AMAT ADI MU AVGO JPM BAC WFC GS MS C USB PNC "
               "UNH JNJ PFE MRK ABBV ABT BMY CVS TMO DHR AMGN PG KO PEP COST WMT HD LOW MCD SBUX NKE DIS CAT "
               "DE HON UPS FDX XOM CVX COP SLB EOG LIN APD NEE DUK SO T VZ").split()
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A", "10-K405", "10-K405/A"}
INSTANT = ("asset", "cl", "cash")
FACTS_SNAPSHOT = "sec-universe-v1"
DERIVED = "security-master-v1"
FACT_FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")
FROZEN_VERSIONS = ("v1", "v2", "v3")  # the audit datasets: never replaced

DATASETS = Path("datasets")
EVIDENCE_FILES = ("price_event_evidence.csv", "settlement_evidence.csv", "spinoff_evidence.csv", "halt_evidence.csv")
CONTINGENTS = DATASETS / "settlement_contingents.csv"  # non-tradeable rights outside the base value
SPINOFFS = Path("results/factor-discovery/integrity/spinoff_consistency.csv")  # F17 rows

# Instant (balance sheet and cover page) concepts of the fd allowlist; every other one is a duration.
FD_INSTANT = {"Assets", "Liabilities", "LiabilitiesCurrent", "CashAndCashEquivalentsAtCarryingValue",
              "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "StockholdersEquity",
              "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "PreferredStockValue",
              "MinorityInterest", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebtNoncurrent",
              "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings", "ShortTermDebtCurrent",
              "LongTermDebtAndCapitalLeaseObligationsNoncurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent",
              "EntityCommonStockSharesOutstanding", "EntityPublicFloat"}

SCHEMA = {
    "securities": [("security_id", "VARCHAR"), ("prior_research", "BOOLEAN")],
    "membership_events": [("security_id", "VARCHAR"), ("effective_date", "DATE"), ("known_date", "DATE"), ("active", "BOOLEAN")],
    "sector_events": [("security_id", "VARCHAR"), ("effective_date", "DATE"), ("known_date", "DATE"), ("ff5", "VARCHAR"), ("ff12", "VARCHAR")],
    "fundamental_facts": [("security_id", "VARCHAR"), ("tag", "VARCHAR"), ("form", "VARCHAR"), ("period_start", "DATE"),
                          ("period_end", "DATE"), ("available_date", "DATE"), ("value", "DOUBLE"), ("filed_date", "DATE")],
    "trading_events": [("security_id", "VARCHAR"), ("session_date", "DATE"), ("kind", "VARCHAR"), ("settlement_value", "DOUBLE")],
    "identity": [("security_id", "VARCHAR"), ("cik", "VARCHAR"), ("status", "VARCHAR")],
    "annual_reports": [("security_id", "VARCHAR"), ("available_date", "DATE")],
    "exclusions": [("security_id", "VARCHAR"), ("start_date", "DATE"), ("end_date", "DATE"), ("reason", "VARCHAR")],
}

# Factor discovery side tables, written only on request.
FD_SCHEMA = {
    "fundamental_facts_fd": [("security_id", "VARCHAR"), ("taxonomy", "VARCHAR"), ("tag", "VARCHAR"), ("unit", "VARCHAR"),
                             ("form", "VARCHAR"), ("period_start", "DATE"), ("period_end", "DATE"),
                             ("available_date", "DATE"), ("value", "DOUBLE"), ("filed_date", "DATE")],
    "price_detail": [("security_id", "VARCHAR"), ("session_date", "DATE"), ("close", "DOUBLE"), ("volume", "DOUBLE"),
                     ("stock_splits", "DOUBLE"), ("source", "VARCHAR")],
    "event_evidence": [("security_id", "VARCHAR"), ("session_date", "DATE"), ("category", "VARCHAR"),
                       ("event_id", "VARCHAR"), ("status", "VARCHAR"), ("sensitivity", "VARCHAR"),
                       ("sensitivity_value", "DOUBLE"), ("source_url", "VARCHAR")],
    "permnos": [("security_id", "VARCHAR"), ("permno", "VARCHAR")],
}


# ---------------------------------------------------------------- ledger

def hash_key(label):
    return hashlib.sha256((HASH_PREFIX + label).encode("utf-8")).hexdigest()


def hash_sample(universe, date=dt.date(2013, 1, 2), size=150):
    """U150: members on 2013-01-02 minus the 61 names, in dossier hash order."""
    members = [t for t, v in universe.items() if sm.inside(date, v) and t not in ORIGINAL_61]
    return sorted(members, key=hash_key)[:size]


def prior_ledger(universe):
    return set(ORIGINAL_61) | set(hash_sample(universe))


# ---------------------------------------------------------------- pure rules

def merge_intervals(intervals):
    out = []
    for a, b in sorted(intervals, key=lambda x: x[0]):
        if out and (out[-1][1] is None or a <= out[-1][1]):
            out[-1][1] = None if out[-1][1] is None or b is None else max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def membership_rows(label, intervals):
    out = []
    for a, b in merge_intervals(intervals):
        out.append((label, a, a, True))
        if b is not None:
            out.append((label, b, b - dt.timedelta(days=1), False))
    return out


def next_session(days, date):
    """First session after date; after the last session, the next weekday."""
    i = bisect.bisect_right(days, date)
    if i < len(days):
        return days[i]
    date += dt.timedelta(days=1)
    while date.weekday() >= 5:
        date += dt.timedelta(days=1)
    return date


def trading_events(days, intervals, prices, halts, gap=None):
    """Halts and the terminal settlement of one security.

    prices {session: total return close}; halts: sessions flagged by sp500-data; gap: the
    (last_trade, next_trade) exit_gaps record. Returns ({session: kind}, settlement or None,
    note), where settlement is (session, value, source).
    """
    events = {d: "no_trade_day" for d in halts}
    if not prices:
        return events, None, ""
    mine = sorted(prices)
    first, last = mine[0], mine[-1]
    for d in days[bisect.bisect_left(days, first):bisect.bisect_right(days, last)]:
        if d not in prices:
            events.setdefault(d, "unpriced_session")
    settlement = None
    note = ""
    if gap and gap[1] is not None and gap[1] in prices:
        last_trade, next_trade = gap
        for d in days[bisect.bisect_right(days, last_trade):bisect.bisect_left(days, next_trade)]:
            events[d] = "exit_gap"
        settlement = (next_trade, prices[next_trade], "exit_gap")
    elif last < days[-1]:
        merged = merge_intervals(intervals)
        end = None if any(b is None for _, b in merged) else max(b for _, b in merged)
        sale = None
        if end is not None:
            j = bisect.bisect_left(days, end) + 1  # session after the removal is known
            sale = days[j] if j < len(days) else None
        if sale is None or last < sale:
            when = days[bisect.bisect_right(days, last)]
            if any(a > when for a, _ in merged):
                note = "series_ends_before_a_later_membership"
            else:
                settlement = (when, prices[last], "series_end")
    if settlement:
        events = {d: k for d, k in events.items() if d < settlement[0]}
    return events, settlement, note


def as_of(items, acceptance, days, labels_of, counts):
    """The availability and successor rules of every fact table.

    items: (cik, key, start, end, filed, accession, form, value, instant) where key identifies the
    concept and instant says whether it must have no period start.
    Returns {(label, key, start, end, available): (order, value, form, filed, without acceptance time)}.
    """
    kept = {}
    conflicts = set()
    for cik, concept, start, end, filed, accession, form, value, instant in items:
        accepted = acceptance.get((cik, accession))
        available = accepted.date() if accepted else next_session(days, filed)
        if instant != (start is None):
            counts["dropped_wrong_instant_or_duration"] += 1
            continue
        if start is not None and start > end:
            counts["dropped_invalid_period"] += 1
            continue
        if available < end:
            counts["dropped_available_before_period_end"] += 1
            continue
        # Latest accepted filing of the day wins; within one filing the smallest value, as legacy.
        order = (accepted or dt.datetime.combine(filed, dt.time()), accession)
        for label, lower, upper in labels_of.get(cik, ()):
            if not successors.inside(available, lower, upper):
                counts["outside_successor_window"] += 1
                continue
            key = (label, concept, start, end, available)
            old = kept.get(key)
            if old and old[1] != value:
                conflicts.add(key)
            if old is None or order > old[0] or (order == old[0] and value < old[1]):
                kept[key] = (order, value, form, filed, accepted is None)
    counts["same_day_conflicting_values"] = len(conflicts)
    return kept


def ordered(kept):
    """Deterministic row order: label, concept, period end, period start, availability."""
    return sorted(kept.items(), key=lambda x: (x[0][0], x[0][1], x[0][3], x[0][2] or dt.date.min, x[0][4]))


def facts_rows(raw, acceptance, days, labels_of, counts):
    """Contract fact rows. raw: (cik, tag, form, start, end, filed, accession, value).

    labels_of {cik: [(label, from, until)]}: a successor or predecessor only counts for a label
    when from <= available date < until.
    """
    tagmap = {tag: k for k, tags in TAGS.items() for tag in tags}
    tagmap[CFO_FALLBACK] = "cfo"
    items = ((cik, tag, start, end, filed, accession, form, value, tagmap[tag] in INSTANT)
             for cik, tag, form, start, end, filed, accession, value in raw)
    out = []
    fallback = collections.Counter()
    for (label, tag, start, end, available), (_, value, form, filed, no_time) in ordered(
            as_of(items, acceptance, days, labels_of, counts)):
        if no_time:
            fallback[label] += 1
        out.append((label, tag, form, start, end, available, value, filed))
    return out, fallback


def fd_facts_rows(raw, acceptance, days, labels_of, counts):
    """fundamental_facts_fd rows. raw: (cik, taxonomy, tag, unit, form, start, end, filed, accession, value)."""
    items = ((cik, (taxonomy, tag, unit), start, end, filed, accession, form, value, tag in FD_INSTANT)
             for cik, taxonomy, tag, unit, form, start, end, filed, accession, value in raw)
    return [(label, *concept, form, start, end, available, value, filed)
            for (label, concept, start, end, available), (_, value, form, filed, _no_time) in ordered(
                as_of(items, acceptance, days, labels_of, counts))]


# ---------------------------------------------------------------- evidence and overrides

PRICE_KINDS = ("extreme_move", "unbooked_distribution")  # an open one annuls its session in sensitivity

def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_evidence(directory):
    """{event_id: event} from the evidence files; an event has one row per source."""
    out = {}
    for name in EVIDENCE_FILES:
        for r in read_csv(Path(directory) / name):
            e = out.setdefault(r["event_id"], dict(
                event_id=r["event_id"], label=r["label"], date=dt.date.fromisoformat(r["date"]), category=r["kind"],
                verdicts=set(), actions=set(), source_url=r["source_url"]))
            if (e["label"], e["date"].isoformat(), e["category"]) != (r["label"], r["date"], r["kind"]):
                raise ValueError("Inconsistent evidence rows: " + r["event_id"])
            e["verdicts"].add(r["verdict"])
            e["actions"].add(r["action"])
    for e in out.values():
        e["status"] = next(v for v in ("contradicted", "confirmed", "unresolved") if v in e["verdicts"])
    return out


def read_overrides(path, evidence, date_column):
    """Override rows keyed by (label, date); each needs an evidence event with action override."""
    out = {}
    for r in read_csv(path):
        e = evidence.get(r["event_id"])
        key = (r["label"], dt.date.fromisoformat(r[date_column]))
        if not e or "override" not in e["actions"] or (e["label"], e["date"]) != key:
            raise ValueError("Override without matching evidence: " + r["event_id"])
        if not r["source_url"] or key in out:
            raise ValueError("Override without source or duplicated: " + r["event_id"])
        out[key] = r
    return out


class Corrections:
    """Reviewed overrides, evidence and the inputs of the data sensitivities."""

    def __init__(self, evidence_dir=DATASETS, price_overrides=None, settlement_overrides=None,
                 contingents=CONTINGENTS, spinoffs=SPINOFFS):
        self.evidence = read_evidence(evidence_dir)
        self.prices = read_overrides(price_overrides, self.evidence, "session_date") if price_overrides else {}
        self.settlements = (read_overrides(settlement_overrides, self.evidence, "settlement_session")
                            if settlement_overrides else {})
        # {(label, date): (nominal USD with the contingent right, source)}
        self.contingents = {}
        for r in read_csv(contingents) if contingents else ():
            self.contingents[(r["label"], dt.date.fromisoformat(r["settlement_session"]))] = (
                float(r["value_per_share_usd"]) + float(r["contingent_nominal_usd"]), r["source_url"])
        for key, r in self.settlements.items():
            if float(r["contingent_nominal_usd"] or 0):
                self.contingents[key] = (float(r["value_per_share_usd"]) + float(r["contingent_nominal_usd"]),
                                         r["source_url"])
        # {(label, ex date): Yahoo daily total return} of the F17 spin-off events
        self.yahoo = {(r["label"], dt.date.fromisoformat(r["ex_date"])): float(r["yahoo_return_pct"]) / 100
                      for r in (read_csv(spinoffs) if spinoffs else ()) if r["f17_event"] == "yes"}
        self.files = [Path(evidence_dir) / n for n in EVIDENCE_FILES] + [
            Path(p) for p in (price_overrides, settlement_overrides, contingents, spinoffs) if p]

    def hashes(self):
        return {p.as_posix(): digest(p) for p in self.files}


def raw_close(close, source, day, splits):
    """Yahoo closes are split adjusted up to today; the other sources are raw. splits: [(date, ratio)]."""
    if source == "yahoo":
        for d, ratio in splits:
            if d > day:
                close *= ratio
    return close


def override_returns(label, prices, settlement, overrides):
    """Replace the daily total return of the overridden sessions; later levels keep their returns.

    Mutates prices {session: total return close} and returns the settlement on the new level."""
    for (owner, day), row in sorted(overrides.items()):
        if owner != label:
            continue
        before = [d for d in prices if d < day]
        if day not in prices or not before:
            raise ValueError("Price override without both quotes: " + row["event_id"])
        factor = (1 + float(row["daily_total_return"])) * prices[max(before)] / prices[day]
        if not factor > 0:
            raise ValueError("Impossible price override: " + row["event_id"])
        for d in prices:
            if d >= day:
                prices[d] *= factor
        if settlement and settlement[0] >= day:
            settlement = (settlement[0], settlement[1] * factor, settlement[2])
    return settlement


def per_share(label, when, usd, prices, detail, splits):
    """USD per share in total-return units: TR(last trade) x usd / raw close(last trade)."""
    last = max(d for d in prices if d < when)
    close, _, _, source = detail[last]
    return prices[last] * usd / raw_close(close, source, last, splits)


def settlement_override(label, settlement, prices, detail, splits, overrides):
    """The settlement with the reviewed amount per share, when one exists for its session."""
    sessions = [day for owner, day in overrides if owner == label]
    if not sessions:
        return settlement, False
    if not settlement or sessions != [settlement[0]]:
        raise ValueError("Settlement override without a matching settlement: " + label)
    usd = float(overrides[(label, settlement[0])]["value_per_share_usd"])
    return (settlement[0], per_share(label, settlement[0], usd, prices, detail, splits), settlement[2]), True


def event_rows(labels, prices, detail, splits, settlements, overridden, last_session, corrections):
    """event_evidence rows: every reviewed event plus one row per data sensitivity.

    settlements {label: (session, source)}; overridden: {(label, date)} actually applied. Sensitivities:
    annul_day (the session return is 0), settle_zero (settlement value 0: exit gaps, the failed banks),
    final_return (the protocol return on top of the last price: unverified settlements and series that
    end unsettled), contingent_nominal (settlement value to use instead), yahoo_return (daily return to
    use instead).
    """
    labels = set(labels)
    rows = {}

    def add(label, day, category, event_id, status, sensitivity=None, value=None, url=None):
        rows[(label, day, category, sensitivity or "")] = (
            label, day, category, event_id, status, sensitivity, value, url)

    reviewed = {}  # the evidence event of a settlement
    for e in corrections.evidence.values():
        label, day, category = e["label"], e["date"], e["category"]
        if label not in labels:
            continue
        status = "override_applied" if (label, day) in overridden else e["status"]
        if category == "settlement" and settlements.get(label, (None,))[0] == day:
            reviewed[(label, day)] = (e["event_id"], status, e["source_url"])
            continue
        sensitivity = value = None
        if "sensitivity" in e["actions"] and category in PRICE_KINDS:
            sensitivity = "annul_day"
        elif category == "spinoff" and (label, day) in corrections.yahoo:
            sensitivity, value = "yahoo_return", corrections.yahoo[(label, day)]
        add(label, day, category, e["event_id"], status, sensitivity, value, e["source_url"])
    for (label, day), value in corrections.yahoo.items():
        if label in labels and (label, day, "spinoff", "yahoo_return") not in rows:
            add(label, day, "spinoff", f"spinoff:{label}:{day}", "unverified", "yahoo_return", value)
    for label, (day, source) in settlements.items():
        event_id, status, url = reviewed.get((label, day), (f"settlement:{label}:{day}", "unverified", None))
        sensitivities = []
        if status not in ("confirmed", "override_applied"):
            sensitivities.append(("final_return", None))
        if source == "exit_gap":
            sensitivities.append(("settle_zero", 0.0))
        for sensitivity, value in sensitivities or [(None, None)]:
            add(label, day, "settlement", event_id, status, sensitivity, value, url)
    for (label, day), (usd, url) in corrections.contingents.items():
        if label not in labels:
            continue
        if settlements.get(label, (None,))[0] != day:
            raise ValueError("Contingent right without a matching settlement: " + label)
        event_id, status, _ = reviewed.get((label, day), (f"settlement:{label}:{day}", "unverified", None))
        add(label, day, "settlement", event_id, status, "contingent_nominal",
            per_share(label, day, usd, prices[label], detail[label], splits.get(label, [])), url)
    for label in labels:
        if label not in settlements and prices.get(label) and max(prices[label]) < last_session:
            day = max(prices[label])
            add(label, day, "series_end_unsettled", f"series_end:{label}:{day}", "unverified", "final_return")
    return [rows[k] for k in sorted(rows)]


# ---------------------------------------------------------------- inputs

class Inputs:
    def __init__(self, data_root, master_csv, derived=DERIVED, facts=FACTS_SNAPSHOT):
        self.data_root = Path(data_root)
        self.derived = self.data_root / "derived" / derived
        self.sp500 = self.data_root / "normalized/sp500-v1"
        self.facts = self.data_root / "normalized" / facts
        self.master_csv = Path(master_csv)
        local = sm.local_inputs(data_root)
        self.universe, self.end = local["universe"], local["end"]
        for root in (self.sp500, self.facts):
            manifest = json.loads((root / "manifest.json").read_text())
            for a in manifest["artifacts"]:
                if digest(root / a["path"]) != a["sha256"]:
                    raise ValueError("Normalized artifact integrity failure: " + a["path"])
        with self.master_csv.open(newline="", encoding="utf-8") as f:
            self.master = {r["label"]: r for r in csv.DictReader(f) if r["status"] != "benchmark"}
        if set(self.master) != set(self.universe):
            raise ValueError("Security master and universe labels differ")
        core = self.data_root / "raw/core34-v2"
        verified(core)
        tickers = {x["ticker"]: str(x["cik_str"]).zfill(10) for x in read_json(core / "sec/tickers.json.gz").values()}
        self.cohort_ciks = {t: tickers[t] for t in COHORT}
        self.group = sm.groups(self.data_root / "raw/sp500-v1/french")
        path = self.derived / "successor_links.parquet"  # absent in a protocol v2 security master
        self.links = {s: (p, d) for s, p, d in self.query(
            "SELECT successor_cik,predecessor_cik,succession_date FROM read_parquet(?)", [str(path)])} if path.is_file() else {}

    def hashes(self):
        files = [self.master_csv, self.sp500 / "manifest.json", self.facts / "manifest.json",
                 self.data_root / "raw/core34-v2/manifest.json",
                 *(self.derived / n for n in ("acceptance.parquet", "sector_events.parquet", "fsds_sub.parquet"))]
        if self.links:
            files.append(self.derived / "successor_links.parquet")
        return {p.as_posix(): digest(p) for p in files}

    def query(self, sql, params):
        con = duckdb.connect()
        try:
            return con.execute(sql, params).fetchall()
        finally:
            con.close()

    def sec_history(self, ciks):
        """Acceptance times, annual report acceptance dates and sector events of the CIKs."""
        ciks = sorted(ciks)
        acceptance, annual = {}, collections.defaultdict(set)
        for cik, accession, form, stamp in self.query(
                "SELECT cik,accession,form,acceptance_datetime_et FROM read_parquet(?) WHERE list_contains(?,cik)",
                [str(self.derived / "acceptance.parquet"), ciks]):
            acceptance[(cik, accession)] = stamp
            if form in ANNUAL_FORMS:
                annual[cik].add(stamp.date())
        sectors = collections.defaultdict(list)
        for cik, effective, sic, ff5, ff12, source in self.query(
                "SELECT cik,effective,sic,ff5,ff12,source FROM read_parquet(?) WHERE list_contains(?,cik)",
                [str(self.derived / "sector_events.parquet"), ciks]):
            sectors[cik].append((effective, ff5, ff12))
        mapped = {c for r in self.master.values() if r["cik"] for c, _, _ in successors.chain(r["cik"], self.links)}
        missing = [c for c in ciks if c not in mapped]
        if missing:  # cohort CIKs the mapping rules did not verify
            companies = sm.load_companies(sm.latest(self.data_root, "sec-submissions"), missing)
            history = collections.defaultdict(list)
            for r in self.query("SELECT cik,adsh,sic,accepted FROM read_parquet(?)",
                                [str(self.derived / "fsds_sub.parquet")]):
                cik = str(r[0]).zfill(10)
                if cik in missing and str(r[2]).strip().isdigit() and r[3]:
                    history[cik].append((sm.fsds_accepted(r[3]), int(r[2])))
            for cik in missing:
                company = companies[cik]
                for accession, form, _, _, stamp in company["filings"]:
                    if stamp:
                        accepted = sm.acceptance_et(stamp)
                        acceptance[(cik, accession)] = accepted
                        if form in ANNUAL_FORMS:
                            annual[cik].add(accepted.date())
                for accepted, sic in history[cik]:
                    sectors[cik].append((accepted, self.group(sic, "FF5"), self.group(sic, "FF12")))
                if company["sic"].isdigit():
                    sic = int(company["sic"])
                    sectors[cik].append((None, self.group(sic, "FF5"), self.group(sic, "FF12")))
        return acceptance, annual, sectors

    def fd_raw_facts(self, ciks):
        allow = sorted(t + ":" + tag for t, tag in FD_TAGS | allowed_tags())
        return self.query("SELECT cik,taxonomy,tag,unit,form,period_start,period_end,filed_date,accession,value "
                          "FROM read_parquet(?) WHERE list_contains(?,taxonomy||':'||tag) AND list_contains(?,unit) "
                          "AND list_contains(?,form) AND isfinite(value) AND list_contains(?,cik) "
                          "ORDER BY cik,taxonomy,tag,unit,filed_date,period_end,period_start,accession,value",
                          [str(self.facts / "fundamental_facts_sec.parquet"), allow, list(FD_UNITS),
                           list(FACT_FORMS), sorted(ciks)])

    def raw_facts(self, ciks):
        tags = [t for v in TAGS.values() for t in v] + [CFO_FALLBACK]
        return self.query("SELECT cik,tag,form,period_start,period_end,filed_date,accession,value FROM read_parquet(?) "
                          "WHERE taxonomy='us-gaap' AND unit='USD' AND form IN ('10-K','10-Q','10-K/A','10-Q/A') "
                          "AND isfinite(value) AND list_contains(?,tag) AND list_contains(?,cik) "
                          "ORDER BY cik,tag,filed_date,period_end,period_start,accession,value",
                          [str(self.facts / "fundamental_facts_sec.parquet"), tags, sorted(ciks)])


def sector_rows(label, history):
    """One sector event per date: the latest accepted filing of the day."""
    by_date = {}
    for effective, ff5, ff12 in sorted(history, key=lambda x: x[0] or dt.datetime.min):
        by_date[effective.date() if effective else FALLBACK] = (ff5, ff12)
    return [(label, d, d, ff5, ff12) for d, (ff5, ff12) in sorted(by_date.items())]


def history_rows(label, chain, sectors, annual):
    """Sector events and first annual report of a label across its registrant chain."""
    history, reports = [], []
    for cik, lower, upper in chain:
        for effective, ff5, ff12 in sectors.get(cik, []):
            # The undated current SIC is the fallback of the current registrant only.
            if upper is None if effective is None else successors.inside(effective.date(), lower, upper):
                history.append((effective, ff5, ff12))
        reports += [d for d in annual.get(cik, ()) if successors.inside(d, lower, upper)]
    return sector_rows(label, history), min(reports, default=None)


def exclusion_rows(universe, master):
    """Dates on which a flagged share class overlaps the kept label of the same issuer."""
    out = []
    for label, r in master.items():
        if not r.get("duplicate_issuer_class"):
            continue
        for kept, other in master.items():
            if kept == label or other["cik"] != r["cik"] or other.get("duplicate_issuer_class"):
                continue
            for a, b in universe[label]:
                for c, d in universe[kept]:
                    first = max(a, c)
                    last = min(b or dt.date.max, d or dt.date.max)
                    if first < last:
                        out.append((label, first, None if last == dt.date.max else last, "duplicate_issuer_class"))
    return sorted(set(out), key=lambda x: (x[0], x[1]))


# ---------------------------------------------------------------- writing

def finite(x):
    return x if x is not None and math.isfinite(x) else None


def load_prices(path, sessions, first, last, labels, detail=False):
    """{label: {session: total return close}}, optionally {label: {session: (close, volume, splits,
    source)}} and {label: [(date, split ratio)]}, and the count of off-calendar quotes."""
    prices = collections.defaultdict(dict)
    details = collections.defaultdict(dict)
    splits = collections.defaultdict(list)
    off_calendar = 0
    columns = ",close,volume,stock_splits,source" if detail else ""
    con = duckdb.connect()
    cursor = con.execute(
        f"SELECT ticker,CAST(date AS DATE),adj_close{columns} FROM read_parquet(?) WHERE adj_close>0 "
        "AND isfinite(adj_close) AND CAST(date AS DATE) BETWEEN ? AND ? AND list_contains(?,ticker) ORDER BY 1,2",
        [path, first, last, labels])
    while batch := cursor.fetchmany(100_000):
        for t, d, v, *rest in batch:
            if d not in sessions:
                off_calendar += 1
                continue
            prices[t][d] = v
            if detail:
                close, volume, split, source = rest
                details[t][d] = (finite(close), finite(volume), finite(split), source)
                if split not in (None, 0, 1) and math.isfinite(split) and split > 0:
                    splits[t].append((d, split))
    con.close()
    return prices, details, splits, off_calendar


def write_tables(out, tables, schemas, days, prices, details=None):
    """Write the contract and return the manifest artifacts. tables {name: [tuples]}."""
    out = Path(out)
    out.mkdir(parents=True)
    ensure_disk(out, 10**9)
    names = [*schemas, "sessions", "prices"]
    for name, schema in schemas.items():
        threads = 1 if name in FD_SCHEMA else None  # their hashes are frozen by the protocol
        if name == "price_detail":
            columns = [c for c, _ in schema]
            sm.parquet(out / (name + ".parquet"), schema, (
                dict(zip(columns, (t, d, *details[t][d]))) for t in sorted(prices) for d in sorted(prices[t])), threads)
        else:
            sm.parquet(out / (name + ".parquet"), schema, [dict(zip([c for c, _ in schema], r)) for r in tables[name]],
                       threads)
    sm.parquet(out / "sessions.parquet", [("session_date", "DATE")], [dict(session_date=d) for d in days])
    sm.parquet(out / "prices.parquet", [("security_id", "VARCHAR"), ("session_date", "DATE"), ("total_return_close", "DOUBLE")],
               [dict(security_id=t, session_date=d, total_return_close=v)
                for t in sorted(prices) for d, v in sorted(prices[t].items())])
    artifacts = []
    for name in sorted(names):
        p = out / (name + ".parquet")
        artifacts.append(dict(path=p.name, bytes=p.stat().st_size, sha256=digest(p)))
    return artifacts


def write_dataset(out, snapshot, inputs, labels, ciks, statuses, ledger, state, corrections=None, fd=False,
                  replace=False):
    """ciks {label: CIK} of the labels with a usable identity; statuses {label: status}.

    corrections: reviewed overrides and evidence (needed with fd); fd: add the FD_SCHEMA side tables."""
    final = out = Path(out)
    if out.exists() and not replace:
        raise FileExistsError("Refusing to overwrite " + str(out))
    if replace:
        out = final.with_name("." + final.name + ".building")
        if out.exists():
            shutil.rmtree(out)
    universe = {k: inputs.universe[k] for k in labels}
    chains = {label: successors.chain(cik, inputs.links) for label, cik in ciks.items()}
    labels_of = collections.defaultdict(list)
    for label in sorted(chains):
        for cik, lower, upper in chains[label]:
            labels_of[cik].append((label, lower, upper))
    sp = inputs.sp500
    prices_path = str(sp / "daily_prices_sp500.parquet")
    days = [r[0] for r in inputs.query(
        "SELECT CAST(date AS DATE) FROM read_parquet(?) WHERE ticker='SPY' AND adj_close>0 "
        "AND CAST(date AS DATE) BETWEEN ? AND ? ORDER BY 1", [prices_path, SESSION_START, inputs.end])]
    if not days or days[-1] != inputs.end:
        raise ValueError("SPY does not reach END")
    sessions = set(days)
    if fd and corrections is None:
        corrections = Corrections()
    prices, details, splits, off_calendar = load_prices(
        prices_path, sessions, SESSION_START, inputs.end, sorted(labels) + list(BENCHMARKS),
        detail=fd or corrections is not None)
    halted = collections.defaultdict(set)
    for t, d in inputs.query("SELECT ticker,CAST(date AS DATE) FROM read_parquet(?)",
                             [str(sp / "no_trade_days_sp500.parquet")]):
        if t in universe and d in sessions:
            halted[t].add(d)
    gaps = {t: (a, b) for t, a, b in inputs.query(
        "SELECT ticker,CAST(last_trade AS DATE),CAST(next_trade AS DATE) FROM read_parquet(?) WHERE CAST(removed AS DATE)>=?",
        [str(sp / "exit_gaps_sp500.parquet"), SESSION_START]) if t in universe}

    tables = {k: [] for k in SCHEMA}
    kinds = collections.Counter()
    settlements, notes = [], {}
    overridden = set()
    for label in sorted(universe):
        intervals = universe[label]
        events, settlement, note = trading_events(days, intervals, prices.get(label, {}), halted[label], gaps.get(label))
        for d, kind in sorted(events.items()):
            tables["trading_events"].append((label, d, "HALT", None))
            kinds[kind] += 1
        if corrections:
            settlement = override_returns(label, prices.get(label, {}), settlement, corrections.prices)
            overridden |= {k for k in corrections.prices if k[0] == label}
            settlement, replaced = settlement_override(label, settlement, prices.get(label, {}),
                                                       details.get(label, {}), splits.get(label, []),
                                                       corrections.settlements)
            if replaced:
                overridden.add((label, settlement[0]))
        if settlement:
            when, value, source = settlement
            tables["trading_events"].append((label, when, "SETTLEMENT", value))
            settlements.append(dict(label=label, session=when.isoformat(), source=source))
            prices[label] = {d: v for d, v in prices[label].items() if d <= when}
        if note:
            notes[label] = note
        tables["securities"].append((label, label in ledger))
        tables["membership_events"] += membership_rows(label, intervals)
        tables["identity"].append((label, ciks.get(label), statuses[label]))

    acceptance, annual, sectors = inputs.sec_history(labels_of)
    counts = collections.Counter()
    facts, fallback = facts_rows(inputs.raw_facts(labels_of), acceptance, days, labels_of, counts)
    tables["fundamental_facts"] = facts
    for label in sorted(chains):
        rows, first_report = history_rows(label, chains[label], sectors, annual)
        tables["sector_events"] += rows
        if first_report:
            tables["annual_reports"].append((label, first_report))
    tables["exclusions"] = exclusion_rows(universe, {k: inputs.master[k] for k in labels})

    schemas = dict(SCHEMA)
    if fd:
        schemas.update({k: FD_SCHEMA[k] for k in ("fundamental_facts_fd", "price_detail", "event_evidence")})
        fd_counts = collections.Counter()
        tables["fundamental_facts_fd"] = fd_facts_rows(inputs.fd_raw_facts(labels_of), acceptance, days,
                                                       labels_of, fd_counts)
        tables["event_evidence"] = event_rows(
            universe, prices, details, splits,
            {x["label"]: (dt.date.fromisoformat(x["session"]), x["source"]) for x in settlements},
            overridden, days[-1], corrections)
    artifacts = write_tables(out, tables, schemas, days, prices, details)
    audit = dict(
        identity="security master (SEC submissions verification)" + (
            ", reviewed overrides and successor registrants of protocol v3" if inputs.links else "")
        if snapshot.startswith("sp500")
                 else "frozen cohort, current SEC ticker table of core34-v2 (legacy identity)",
        membership="sp500-data membership_intervals, snapshot sp500-v1; labels, not permanent identifiers",
        sectors="SIC of SEC Financial Statement Data Sets sub.txt by acceptance date; current SIC fallback; French FF5/FF12",
        fundamentals=f"SEC companyfacts, normalised as {inputs.facts.name}; availability by acceptance date",
        prices="sp500-data adj_close, snapshot sp500-v1",
        terminal_events="sp500-data exit_gaps and no_trade_days; series ends settled at the last close",
        prior_exposure="61 original names and the 150 hash-sample labels of the dossier")
    if overridden:
        audit["terminal_events"] += "; reviewed overrides with evidence (datasets/*_overrides.csv)"
    if set(audit) != set(AUDITS):
        raise ValueError("Incomplete source audit")
    manifest = dict(schema_version="independent-v1", price_basis="total_return_units_usd", kind="curated_historical",
                    snapshot_id=snapshot, source_audit=audit, artifacts=artifacts, end=inputs.end.isoformat(),
                    build=dict(state, inputs=dict(inputs.hashes(), **(corrections.hashes() if corrections else {}))))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    report = dict(snapshot_id=snapshot, rows={k: len(v) for k, v in tables.items()}, sessions=len(days),
                  price_rows=sum(map(len, prices.values())), off_calendar_quotes=off_calendar,
                  halt_kinds=dict(sorted(kinds.items())), settlements=settlements, notes=notes,
                  facts=dict(sorted(counts.items())), facts_without_acceptance_time=sum(fallback.values()),
                  facts_without_acceptance_time_by_label=dict(sorted(fallback.items())),
                  prior_research_labels=sum(t in ledger for t in universe))
    if corrections:
        report["overrides_applied"] = sorted(f"{t}:{d}" for t, d in overridden)
    if fd:
        report["fd_facts"] = dict(sorted(fd_counts.items()))
        report["sensitivities"] = dict(sorted(collections.Counter(
            r[5] for r in tables["event_evidence"] if r[5]).items()))
    (out / "build_report.json").write_text(json.dumps(report, indent=2) + "\n")
    if out != final:
        if final.exists():
            shutil.rmtree(final)
        out.rename(final)
    return report


def build(data_root=Path("data"), master_csv=Path("results/independent-audit/coverage/security_master_v1.csv"), state=None,
          derived=DERIVED, facts=FACTS_SNAPSHOT, version="v1", fd=False, price_overrides=None,
          settlement_overrides=None, replace=False):
    """replace: rebuild an existing, not yet frozen version (never the audit ones)."""
    if replace and version in FROZEN_VERSIONS:
        raise ValueError("Audit datasets are frozen: " + version)
    corrections = (Corrections(price_overrides=price_overrides, settlement_overrides=settlement_overrides)
                   if fd or price_overrides or settlement_overrides else None)
    inputs = Inputs(data_root, master_csv, derived, facts)
    ledger = prior_ledger(inputs.universe)
    state = state or {}
    master = inputs.master
    reports = {}
    verified_ciks = {k: r["cik"] for k, r in master.items() if r["status"].startswith("verified")}
    name = "sp500pit-" + version
    reports[name] = write_dataset(Path(data_root) / "pit" / name, name, inputs,
                                           sorted(inputs.universe), verified_ciks,
                                           {k: r["status"] for k, r in master.items()}, ledger, state,
                                           corrections, fd, replace)
    if corrections:
        unused = (set(corrections.prices) | set(corrections.settlements)) - {
            (t, dt.date.fromisoformat(d)) for t, d in (x.split(":") for x in reports[name]["overrides_applied"])}
        if unused:
            raise ValueError("Overrides of labels outside the universe: " + str(sorted(unused)))
    name = "pit34-" + version
    reports[name] = write_dataset(Path(data_root) / "pit" / name, name, inputs, sorted(COHORT),
                                        inputs.cohort_ciks, {t: "cohort_current_ticker" for t in COHORT}, ledger, state,
                                        corrections, fd, replace)
    return reports


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--master", type=Path, default=Path("results/independent-audit/coverage/security_master_v1.csv"))
    p.add_argument("--derived", default=DERIVED, help="security master directory under data/derived")
    p.add_argument("--facts", default=FACTS_SNAPSHOT, help="normalised companyfacts under data/normalized")
    p.add_argument("--version", default="v1", help="suffix of the dataset names")
    p.add_argument("--fd-facts", action="store_true", help="add the factor discovery side tables")
    p.add_argument("--price-overrides", type=Path, help="reviewed daily return overrides")
    p.add_argument("--settlement-overrides", type=Path, help="reviewed settlement amounts")
    p.add_argument("--replace", action="store_true", help="rebuild an existing, not yet frozen version")
    p.add_argument("--allow-dirty", action="store_true")
    a = p.parse_args()
    commit, dirty = git_state()
    state = dict(commit=commit, non_reproducible=require_clean(commit, dirty, a.allow_dirty),
                 protocol_sha256=digest(PROTOCOL), duckdb_version=duckdb.__version__)
    reports = build(a.data_root, a.master, state, a.derived, a.facts, a.version, a.fd_facts,
                    a.price_overrides, a.settlement_overrides, a.replace)
    for name, r in reports.items():
        print(name, json.dumps({k: v for k, v in r.items()
                                if k not in ("settlements", "facts_without_acceptance_time_by_label")}, indent=2))
        print("settlements", len(r["settlements"]))


if __name__ == "__main__":
    main()
