"""Integrity scan of the price, membership, filing and identity data (plan fd-03). No network.

    python -m validation.data_integrity          # write the tables
    python -m validation.data_integrity --check  # fail if the committed files differ

No factor, ranking, portfolio or forward return value is computed: forward_status.json records
statuses only and extreme_moves.csv records a yes/no reversal flag. Public tables
(results/factor-discovery/integrity/, datasets/sec_document_requests.csv) hold 2013+ rows; rows
dated before 2013 go to data/validation/fd/ and only their counts are published.
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import io
import itertools
import json
import re
import sys
from pathlib import Path

import duckdb

from factors.panel import signal_indices
from ingestion import security_master as sm, successors
from ingestion.download import read_json
from ingestion.normalize import digest, verified
from validation import corporate_actions
from validation.pit_data import FALLBACK, PITData, verify_manifest
from validation.ranking_ic import add_months

PUBLIC_START = dt.date(2013, 1, 1)
HIST_START = dt.date(1995, 1, 1)
OUT = Path("results/factor-discovery/integrity")
REQUESTS = Path("datasets/sec_document_requests.csv")
LOCAL = Path("validation/fd")  # under the data root
PIT = "sp500pit-v3"
DERIVED = "security-master-v3"
COVERAGE = Path("results/independent-audit/coverage/dataset-v3")

MOVE = 0.25
LARGE_MOVE = 0.40
AGREE = 0.005               # daily return or holder return difference treated as agreement
MATERIAL_DIVIDEND = 0.10    # dividend / previous close that can explain a >25% move
REVERSAL_SESSIONS = 5
VOLUME_SESSIONS = 63
HORIZON_MONTHS = 12
CUTOFF_MINUTES = 17 * 60 + 30  # EDGAR: later acceptances carry the next filing date

DEAL_ITEMS = ("2.01", "3.01", "5.01")
BANKRUPTCY_ITEM = "1.03"
PROXY_FORMS = ("DEFM14A", "DEFM14C")
MRNA = ("MRNA", dt.date(2026, 8, 1), dt.date(2026, 9, 30))
MRNA_JUMP = dt.date(2026, 8, 19)
VIATRIS = ("VTRS", dt.date(2019, 12, 1), dt.date(2020, 11, 30))
DEAN_FOODS = ("DF", dt.date(2013, 5, 24))
BBBY = "BBBY-202305"

MOVE_FIELDS = ["label", "date", "return_pct", "source", "previous_source", "sessions_since_previous_quote",
               "volume_to_63d_median", "reverted_within_5_sessions", "actions", "dividend_to_previous_close",
               "second_source_return_pct", "second_source_agrees", "eight_k", "class"]
UNPRICED_FIELDS = ["label", "first_session", "last_session", "sessions", "has_v3_price", "class"]
SETTLEMENT_FIELDS = ["label", "cik", "identity_status", "settlement_session", "kind", "settlement_total_return",
                     "last_trade_date", "last_close_raw", "last_total_return_close", "price_source",
                     "membership_end", "source_notes", "eight_k", "proposed_class"]
PRICE_LEVEL_FIELDS = ("settlement_total_return", "last_close_raw", "last_total_return_close")
PUBLIC_SETTLEMENT_FIELDS = [f for f in SETTLEMENT_FIELDS if f not in PRICE_LEVEL_FIELDS]
SPINOFF_FIELDS = ["label", "ex_date", "spinco", "in_spinoffs_csv", "parent_shares", "ratio", "cash", "dividend",
                  "holder_return_pct", "adj_return_pct", "difference_pp", "consistent", "dividend_in_holder_return", "yahoo_return_pct",
                  "yahoo_minus_sp500_pp", "f17_event", "csv_closes_match_series"]
FALLBACK_FIELDS = ["label", "cik", "member_dates", "fallback_dates", "fallback_dates_scored", "first_fallback",
                   "last_fallback"]
IDENTITY_FIELDS = ["label", "category", "cik", "identity_status", "member_signal_dates", "detail"]
SPLIT_FIELDS = ["label", "date", "ratio", "close_ratio", "source", "previous_source", "basis"]
REQUEST_FIELDS = ["cik", "accession", "reason", "label", "form", "filing_date", "items"]


# ---------------------------------------------------------------- small rules

def inside(day, intervals):
    """Membership on a date: start <= day < end."""
    return any(a <= day and (b is None or day < b) for a, b in intervals)


def pct(x):
    return None if x is None else round(100 * x, 4)


def iso(d):
    return "" if d is None else d.isoformat()


def csv_text(fields, rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fields, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: "" if r.get(k) is None else r.get(k) for k in fields})
    return out.getvalue()


def json_text(value):
    return json.dumps(value, indent=1, sort_keys=True, default=str, allow_nan=False) + "\n"


def counts(values):
    return dict(sorted(collections.Counter(values).items()))


def split_basis(ratio, previous_close, close):
    """raw: the close drops by the split ratio; adjusted: it does not move; else indeterminate."""
    import math
    step = abs(math.log(ratio))
    move = math.log(close / previous_close)
    raw, adjusted = abs(move + math.log(ratio)), abs(move)
    if step < math.log(1.2) or min(raw, adjusted) > step / 2:
        return "indeterminate"
    return "raw" if raw < adjusted else "adjusted"


def raw_close(close, source, day, splits):
    """Yahoo closes are split adjusted up to today; the other sources are raw.

    splits: [(date, ratio, source)] of the same series."""
    if source != "yahoo":
        return close
    for d, k, _ in splits:
        if d > day:
            close *= k
    return close


def eight_ks(filings, first, last, items=None):
    """8-K and 8-K/A accepted from first to last; items: keep those naming one of them."""
    out = []
    for f in filings:
        if f["form"] not in ("8-K", "8-K/A") or not first <= f["accepted"] <= last:
            continue
        if items is None or set(f["items"].split(",")) & set(items):
            out.append(f)
    return out


def describe(found):
    return ";".join(f'{f["accession"]}@{f["accepted"].isoformat()}[{f["items"]}]' for f in found)


def deal_class(notes, bankrupt):
    """Consideration proposed from local evidence only; unknown unless a note or 8-K 1.03 says it."""
    if bankrupt:
        return "bankruptcy"
    text = " ".join(notes)
    cash = bool(re.search(r"\$\s?\d[\d.]* cash|\$\d[\d.]* \+|\$\d[\d.]*\s*\+|\+\s*\$\d|buyout", text))
    stock = bool(re.search(r"became [\d.]+|share per share|\b[\d.]+ [A-Z][A-Za-z]*(?: share)?s? per share"
                           r"|\b[\d.]+ [A-Z]{2,5} (?:share )?\+ ?\$|\+ [\d.]+ [A-Z][A-Za-z]+ per share"
                           r"|\b1 SW\b|or 1 share", text))
    return "mixed" if cash and stock else "cash" if cash else "stock" if stock else "unknown"


def forward_status(days, priced, terminal, entry, horizon=HORIZON_MONTHS):
    """Status of validation.ranking_ic.forward_return without computing a value."""
    end = bisect.bisect_left(days, add_months(entry, horizon))
    if end == len(days):
        return "horizon_beyond_data", None
    end = days[end]
    if entry not in priced:
        return "no_entry_price", end
    if terminal and entry < terminal <= end:
        return "settlement", end
    return ("priced" if end in priced else "last_price"), end


def sequences(sessions, days):
    """Runs of consecutive trading sessions."""
    index = {d: i for i, d in enumerate(days)}
    out = []
    for d in sorted(sessions):
        if out and index[d] == index[out[-1][-1]] + 1:
            out[-1].append(d)
        else:
            out.append([d])
    return out


# ---------------------------------------------------------------- tables

def chain_filings(data, label):
    cik = data["identity"].get(label, (None, ""))[0]
    if not cik:
        return []
    out = []
    for c, lower, upper in successors.chain(cik, data["links"]):
        out += [f for f in data["filings"].get(c, []) if successors.inside(f["accepted"], lower, upper)]
    return sorted(out, key=lambda f: (f["accepted"], f["accession"]))


def booked_actions(data, label, day, split, dividend):
    flags = []
    if split not in (None, 0, 1):
        flags.append("split")
    if dividend and dividend > 0:
        flags.append("dividend")
    if (label, day) in data["spinoff_days"]:
        flags.append("spinoff")
    if (label, day) in data["override_days"]:
        flags.append("override")
    return flags


def move_class(actions, dividend_ratio, agrees, filings):
    explains = set(actions) - {"dividend"}
    if explains or (dividend_ratio or 0) >= MATERIAL_DIVIDEND:
        return "booked_action"
    if agrees:
        return "second_source_agrees"
    return "filing_same_day" if filings else "needs_external_check"


def extreme_moves(data):
    """Member-days with |daily total return| > 25%. data['moves']: quote rows with their neighbours."""
    days = data["sessions"]
    rows = []
    for q in data["moves"]:
        label, d = q["label"], q["date"]
        r = q["adj"] / q["previous_adj"] - 1
        if abs(r) <= MOVE or d < HIST_START or not inside(d, data["universe"].get(label, ())):
            continue
        previous = q["previous_date"]
        gap = bisect.bisect_left(days, d) - bisect.bisect_left(days, previous) if days and previous >= days[0] else None
        dividend = (q["dividend"] or 0) / q["previous_close"] if q["previous_close"] else None
        actions = booked_actions(data, label, d, q["split"], q["dividend"])
        other = data["yahoo"].get(label, {})
        second = other[d] / other[previous] - 1 if d in other and previous in other else None
        agrees = None if second is None else abs(second - r) <= AGREE
        found = eight_ks(chain_filings(data, label), previous, d)
        reverted = None
        if q["later_adj"] is not None:
            reverted = abs(q["later_adj"] / q["previous_adj"] - 1) < abs(r) / 2
        volume = q["volume"] / q["median_volume"] if q["median_volume"] and q["volume"] is not None else None
        restricted = str(q["source"]).startswith("crsp")  # uncertain licence: no value published
        rows.append(dict(
            label=label, date=d, return_pct=None if restricted and d >= PUBLIC_START else pct(r), source=q["source"],
            previous_source=q["previous_source"], sessions_since_previous_quote=gap,
            volume_to_63d_median=None if volume is None else round(volume, 2),
            reverted_within_5_sessions=None if reverted is None else ("yes" if reverted else "no"),
            actions="|".join(actions),
            dividend_to_previous_close=round(dividend, 4) if q["dividend"] else None,
            second_source_return_pct=pct(second),
            second_source_agrees=None if agrees is None else ("yes" if agrees else "no"),
            eight_k=describe(found), magnitude=abs(r), **{"class": move_class(actions, dividend, agrees, found)}))
    return sorted(rows, key=lambda x: (x["date"], x["label"]))


def unpriced_sessions(data):
    """Member sessions since 2013 without a v3 price, and member HALT sessions with a carried price."""
    rows = []
    halted = collections.defaultdict(set)
    for label, d in data["halts"]:
        halted[label].add(d)
    for label in sorted(data["members"]):
        spans = data["universe"].get(label, ())
        priced = data["priced"].get(label, ())
        found = {d for d in data["sessions"]
                 if d >= PUBLIC_START and inside(d, spans) and (d not in priced or d in halted[label])}
        gap = data["exit_gaps"].get(label)
        terminal = data["terminal"].get(label, (None,))[0]

        def kind(d):
            if (label, d) in data["no_trade"]:
                return "no_trade_days"
            if gap and gap[0] < d < gap[1]:
                return "exit_gap"
            return "after_series_end" if terminal and d >= terminal else "unknown"

        for has_price in (False, True):
            for run in sequences({d for d in found if (d in priced) == has_price}, data["sessions"]):
                for name, part in itertools.groupby(run, kind):
                    part = list(part)
                    rows.append(dict(label=label, first_session=part[0], last_session=part[-1], sessions=len(part),
                                     has_v3_price="yes" if has_price else "no", **{"class": name}))
    return sorted(rows, key=lambda r: (r["label"], r["first_session"]))


def settlements(data):
    rows, requests = [], []
    for label, (when, value) in sorted(data["terminal"].items()):
        cik, status = data["identity"].get(label, (None, "missing"))
        priced = sorted(d for d in data["priced"].get(label, ()) if d <= when)
        gap = data["exit_gaps"].get(label)
        kind = "exit_gap" if gap and when == gap[1] else "series_end"
        last = gap[0] if kind == "exit_gap" else (priced[-1] if priced else None)
        quote = data["quotes"].get((label, last))
        filings = chain_filings(data, label)
        near, wide, broke, proxy = [], [], [], []
        if last:
            near = eight_ks(filings, last - dt.timedelta(days=30), last + dt.timedelta(days=15), DEAL_ITEMS)
            broke = eight_ks(filings, last - dt.timedelta(days=180), last + dt.timedelta(days=30),
                             (BANKRUPTCY_ITEM,))
            wide = sorted({f["accession"]: f for f in near + broke}.values(), key=lambda f: (f["accepted"], f["accession"]))
            if not any("2.01" in f["items"] for f in near):
                proxy = [f for f in filings if f["form"] in PROXY_FORMS
                         and last - dt.timedelta(days=500) <= f["accepted"] <= last][-1:]
        collapsed = False
        if kind == "exit_gap" and quote:
            after = data["quotes"].get((label, when))
            collapsed = bool(after) and after["adj"] / quote["adj"] < 0.1
        notes = data["notes"].get(label, [])
        proposed = deal_class(notes, bool(broke) or collapsed)
        restricted = bool(quote) and str(quote["source"]).startswith("crsp")
        ends = [b for _, b in data["universe"].get(label, ())]
        membership_end = "open" if None in ends else iso(max(ends, default=None))
        rows.append(dict(
            label=label, cik=cik, identity_status=status, settlement_session=when, kind=kind,
            settlement_total_return=None if restricted else round(value, 4), last_trade_date=last,
            last_close_raw=None if restricted or not quote else
            round(raw_close(quote["close"], quote["source"], last, data["splits_by_label"].get(label, [])), 4),
            last_total_return_close=None if restricted or not quote else round(quote["adj"], 4),
            price_source=quote["source"] if quote else None,
            membership_end=membership_end,
            source_notes=" | ".join(notes), eight_k=describe(wide), proposed_class=proposed))
        for c, f, why in [(f["cik"], f, "8-K near the last trade") for f in wide] + \
                         [(f["cik"], f, "merger proxy (no 8-K item 2.01 found)") for f in proxy]:
            requests.append(request(f, f"settlement: {why}", label))
    return rows, requests


def request(filing, reason, label):
    return dict(cik=filing["cik"], accession=filing["accession"], reason=reason, label=label, form=filing["form"],
                filing_date=filing["filed"], items=filing["items"])


def spinoffs(data):
    """Holder return rebuilt from spinoffs.csv against the adj_close return, member events since 2013."""
    events = collections.defaultdict(list)
    for r in data["spinoffs"]:
        d = dt.date.fromisoformat(r["ex_date"])
        if d >= PUBLIC_START and inside(d, data["universe"].get(r["ticker"], ())):
            events[(r["ticker"], d)].append(r)
    f17 = {(r["ticker"], r["date"]): r["difference_pp"] for r in data["f17"]
           if r["difference_pp"] is not None and abs(r["difference_pp"]) > 100 * AGREE}
    rows, requests = [], []
    for label, d in sorted(set(events) | set(f17), key=lambda x: (x[1], x[0])):
        parts = events.get((label, d), [])
        q = data["quotes"].get((label, d))
        row = dict(label=label, ex_date=d, spinco="|".join(p["spinco"] for p in parts),
                   in_spinoffs_csv="yes" if parts else "no", f17_event="yes" if (label, d) in f17 else "no")
        other = data["yahoo"].get(label, {})
        adj = q["adj"] / q["previous_adj"] - 1 if q and q["previous_adj"] else None
        row["adj_return_pct"] = pct(adj)
        if q and d in other and q["previous_date"] in other:
            yahoo = other[d] / other[q["previous_date"]] - 1
            row["yahoo_return_pct"] = pct(yahoo)
            row["yahoo_minus_sp500_pp"] = round(100 * (yahoo - adj), 4)
        if parts:
            first = parts[0]
            prev = float(first["parent_prev_close"])
            close = float(first["parent_close"])
            shares = float(first["parent_shares"] or 1)
            cash = sum(float(p["cash"] or 0) for p in parts)
            dividend = (q["dividend"] or 0) if q else 0
            spun = sum(float(p["ratio"]) * float(p["spinco_close"]) for p in parts)
            # The plan's formula, with parent_shares for same-day reverse splits. The dividends column can
            # still hold the vendor's booking of the same distribution, so it is added only if needed.
            holder = (shares * close + spun + cash) / prev - 1
            with_dividend = holder + shares * dividend / prev
            row.update(parent_shares=shares, ratio="|".join(p["ratio"] for p in parts), cash=cash or None,
                       dividend=dividend or None, holder_return_pct=pct(holder))
            if adj is not None:
                row["difference_pp"] = round(100 * (adj - holder), 4)
                added = abs(adj - holder) > AGREE and bool(dividend) and abs(adj - with_dividend) <= AGREE
                if added:
                    row.update(holder_return_pct=pct(with_dividend), difference_pp=round(100 * (adj - with_dividend), 4))
                row["dividend_in_holder_return"] = "yes" if added else "no"
                row["consistent"] = "yes" if added or abs(adj - holder) <= AGREE else "no"
                splits = data["splits_by_label"].get(label, [])
                series = raw_close(q["close"], q["source"], d, splits)
                row["csv_closes_match_series"] = "yes" if abs(series / close - 1) <= 0.01 else "no"
        rows.append(row)
        if row.get("consistent") != "yes" or row["f17_event"] == "yes":
            for f in eight_ks(chain_filings(data, label), d - dt.timedelta(days=10), d + dt.timedelta(days=5),
                              ("2.01", "7.01", "8.01")):
                why = "F17 spin-off event" if row["f17_event"] == "yes" else "spin-off return not reproduced"
                requests.append(request(f, f"spinoff {d}: {why}", label))
    return rows, requests


PERIODS = (("before_1995", dt.date.min, HIST_START), ("from_1995_to_2012", HIST_START, PUBLIC_START),
           ("from_2013", PUBLIC_START, dt.date.max))


def split_table(data):
    events = []
    for s in data["splits"]:
        events.append(dict(label=s["label"], date=s["date"], ratio=s["split"],
                           close_ratio=round(s["close"] / s["previous_close"], 6), source=s["source"],
                           previous_source=s["previous_source"],
                           basis=split_basis(s["split"], s["previous_close"], s["close"])))
    events.sort(key=lambda x: (x["date"], x["label"]))
    summary = {}
    for name, first, last in PERIODS:
        table = collections.defaultdict(collections.Counter)
        for e in events:
            if first <= e["date"] < last:
                table[e["source"]][e["basis"]] += 1
        summary[name] = {k: dict(sorted(v.items())) for k, v in sorted(table.items())}
    return summary, events


def exceptions_to_basis(events):
    """Determinate events that contradict the rule: yahoo adjusted, every other source raw."""
    out = []
    for e in events:
        expected = "adjusted" if e["source"] == "yahoo" else "raw"
        if e["basis"] not in (expected, "indeterminate"):
            out.append(dict(e, expected=expected))
    return out


def signal_dates(data):
    """(signal session, execution session) of every monthly signal executed from 2013."""
    days = data["sessions"]
    return [(days[i], days[i + 1]) for i in signal_indices(days, PUBLIC_START, latest=False)]


def active_members(data, s):
    """Members at s as validation.pit_data sees them, duplicate share classes left out."""
    out = []
    for t, events in data["members"].items():
        state = PITData.state(events, s)
        if state and state[2] and not any(a <= s and (b is None or s < b) for a, b, _ in data["exclusions"].get(t, ())):
            out.append(t)
    return sorted(out)


def member_dates(data):
    """Per signal date and member: sector fallback and the 12 month forward status."""
    fallback = collections.defaultdict(lambda: dict(member=0, fallback=0, scored=0, dates=[]))
    status_counts, by_year = collections.Counter(), collections.defaultdict(collections.Counter)
    exceptions = collections.defaultdict(list)
    for s, entry in signal_dates(data):
        for t in active_members(data, s):
            row = fallback[t]
            row["member"] += 1
            sector = PITData.state(data["sectors"].get(t, []), s)
            terminal = data["terminal"].get(t, (None,))[0]
            if sector is not None and sector[0] == FALLBACK:
                row["fallback"] += 1
                row["dates"].append(s)
                verified_id = data["identity"].get(t, (None,))[0] is not None
                halted = (t, s) in data["halt_set"]
                row["scored"] += not (terminal and terminal <= s) and verified_id and s in data["priced"].get(t, ()) \
                    and not halted
            if terminal and terminal <= s:
                status, end = "terminal_at_signal", None
            else:
                status, end = forward_status(data["sessions"], data["priced"].get(t, ()), terminal, entry)
            status_counts[status] += 1
            by_year[str(s.year)][status] += 1
            reason = explain(data, t, status, entry, end)
            if reason is not None:
                exceptions[(t, status, reason)].append(s)
    rows = [dict(label=t, cik=data["identity"].get(t, (None,))[0], member_dates=r["member"],
                 fallback_dates=r["fallback"], fallback_dates_scored=r["scored"], first_fallback=min(r["dates"]),
                 last_fallback=max(r["dates"])) for t, r in sorted(fallback.items()) if r["fallback"]]
    forward = dict(
        horizon_months=HORIZON_MONTHS,
        definition="status of the 12 month forward return of every member at every monthly signal; no value",
        member_dates=sum(status_counts.values()), by_status=dict(sorted(status_counts.items())),
        by_signal_year={y: dict(sorted(c.items())) for y, c in sorted(by_year.items())},
        unexplained=sum(len(v) for k, v in exceptions.items() if k[2] == "unexplained"),
        exceptions=[dict(label=t, status=status, reason=reason, signals=len(v), first_signal=min(v).isoformat(),
                         last_signal=max(v).isoformat(),
                         last_price_date=iso(max(data["priced"].get(t, ()), default=None)))
                    for (t, status, reason), v in sorted(exceptions.items())])
    return rows, forward, {t: r["member"] for t, r in fallback.items()}


def explain(data, label, status, entry, end):
    """Reason for a status that is neither priced, settled nor beyond the data; None otherwise."""
    if status not in ("last_price", "no_entry_price", "terminal_at_signal"):
        return None
    terminal = data["terminal"].get(label, (None,))[0]
    if status == "terminal_at_signal":
        return "settled_before_signal"
    day = end if status == "last_price" else entry
    if status == "no_entry_price" and terminal and terminal <= entry:
        return "settled_at_entry"
    if (label, day) in data["halt_set"]:
        return "end_session_unpriced" if status == "last_price" else "entry_session_unpriced"
    priced = data["priced"].get(label, ())
    if priced and day > max(priced) and not terminal:
        return "series_ends_after_index_removal_without_settlement"
    if not priced:
        return "label_has_no_price"
    return "unexplained"


def identity_review(data, member_counts):
    rows = []

    def add(label, category, detail):
        cik, status = data["identity"].get(label, (None, "missing"))
        rows.append(dict(label=label, category=category, cik=cik, identity_status=status,
                         member_signal_dates=member_counts.get(label, 0), detail=detail))

    for label, (_, status) in data["identity"].items():
        if not status.startswith("verified") and member_counts.get(label):
            add(label, "unverified_identity", "no verified CIK in security master v3")
    for r in data["coverage_by_name"]:
        if int(r["member_dates"]) and not int(r["covered_dates"]):
            add(r["label"], "never_covered", "audit coverage v3: " + (r["v7_statuses"] or "no status"))
    for label, spans in data["exclusions"].items():
        for a, b, reason in spans:
            add(label, "duplicate_share_class", f"{reason} {iso(a)} to {iso(b) or 'open'}")
    by_cik = collections.defaultdict(list)
    for label, (cik, _) in data["identity"].items():
        if cik:
            by_cik[cik].append(label)
    for r in data["successor_review"]:
        if r["status"] != "linked":
            for label in by_cik.get(r["successor_cik"], []):
                add(label, "failed_successor_link",
                    f'{r["status"]}: {r["relationship"]} (predecessor {r["predecessor_cik"]}, '
                    f'{r["matching_periods"]}/{r["common_periods"]} periods match)')
    label, first, last = VIATRIS
    affected = sum(first <= s <= last and label in active_members(data, s) for s, _ in signal_dates(data))
    add(label, "named_case", f"{first} to {last}: the mapped registrant reports Upjohn before the merger, not "
        f"Mylan, the index member; {affected} signal dates affected (finding recorded in DATA_COVERAGE 5.2)")
    label, day = DEAN_FOODS
    q = data["quotes"].get((label, day))
    if q:
        booked = booked_actions(data, label, day, q["split"], q["dividend"])
        add(label, "named_case", f"{day}: adj_close return {pct(q['adj'] / q['previous_adj'] - 1)}% on the removal "
            f"date with booked actions [{'|'.join(booked) or 'none'}]; a distribution that adj_close may omit")
    series = sorted(data["priced"].get(BBBY, ()))
    if series:
        add(BBBY, "named_case", f"ticker later reused by another issuer; price series ends {series[-1]}, "
            f"membership ends {iso(max((b for _, b in data['universe'].get(BBBY, ()) if b), default=None))}")
    return sorted(rows, key=lambda x: (x["category"], x["label"], x["detail"]))


def mrna(data):
    """8-K of MRNA in August and September 2026."""
    label, first, last = MRNA
    found = eight_ks(chain_filings(data, label), first, last)
    return found, [request(f, "MRNA 8-K 2026-08/09 (price jump of 2026-08-19)", label) for f in found]


def merge_requests(requests):
    out = {}
    for r in requests:
        key = (r["cik"], r["accession"])
        if key not in out:
            out[key] = dict(r, reason=[], label=set())
        if r["reason"] not in out[key]["reason"]:
            out[key]["reason"].append(r["reason"])
        out[key]["label"].add(r["label"])
    return [dict(r, reason="; ".join(sorted(r["reason"])), label="|".join(sorted(r["label"])))
            for _, r in sorted(out.items())]


# ---------------------------------------------------------------- assembly

def prepare(data):
    """Derived lookups used by several tables."""
    splits = collections.defaultdict(list)
    for s in data["splits"]:
        splits[s["label"]].append((s["date"], s["split"], s["source"]))
    data["splits_by_label"] = splits
    data["halt_set"] = set(data["halts"])
    data["spinoff_days"] = {(r["ticker"], dt.date.fromisoformat(r["ex_date"])) for r in data["spinoffs"]}
    return data


def analyze(data):
    """Return ({public file name: text}, {local file name: text}, requests text). Deterministic."""
    data = prepare(data)
    moves = extreme_moves(data)
    public_moves = [r for r in moves if r["date"] >= PUBLIC_START]
    old_moves = [r for r in moves if r["date"] < PUBLIC_START]
    unpriced = unpriced_sessions(data)
    settled, req_settled = settlements(data)
    old_settled = [r for r in settled if r["settlement_session"] < PUBLIC_START]
    settled = [r for r in settled if r["settlement_session"] >= PUBLIC_START]
    spun, req_spun = spinoffs(data)
    basis, split_events = split_table(data)
    old_splits = [e for e in split_events if e["date"] < PUBLIC_START]
    fallback, forward, member_counts = member_dates(data)
    review = identity_review(data, member_counts)
    mrna_filings, req_mrna = mrna(data)
    requests = merge_requests(req_settled + req_spun + req_mrna)
    split_json = dict(
        rule="raw close drops by the split ratio; adjusted close does not; ratios under 1.2 are indeterminate",
        counts=basis,
        exceptions_from_2013=[dict(e, date=e["date"].isoformat()) for e in exceptions_to_basis(split_events)
                              if e["date"] >= PUBLIC_START],
        exceptions_before_2013_by_source=counts(e["source"] for e in exceptions_to_basis(old_splits)))

    def move_counts(rows):
        return dict(over_25pct=len(rows), over_40pct=sum(r["magnitude"] > LARGE_MOVE for r in rows),
                    from_2025=sum(r["date"].year >= 2025 for r in rows), by_class=counts(r["class"] for r in rows),
                    by_class_over_40pct=counts(r["class"] for r in rows if r["magnitude"] > LARGE_MOVE),
                    by_source=counts(r["source"] for r in rows),
                    second_source_same_provider=sum(r["class"] == "second_source_agrees" and r["source"] == "yahoo"
                                                    for r in rows),
                    reverted_within_5_sessions=sum(r["reverted_within_5_sessions"] == "yes" for r in rows))

    mrna_row = next((r for r in public_moves if r["label"] == MRNA[0] and r["date"] == MRNA_JUMP), None)
    summary = dict(
        inputs=data.get("inputs", {}),
        data_end=iso(data["sessions"][-1]) if data["sessions"] else "",
        extreme_moves=dict(from_2013=move_counts(public_moves), years_1995_2012=move_counts(old_moves)),
        unpriced_member_sessions=dict(
            without_v3_price=sum(r["sessions"] for r in unpriced if r["has_v3_price"] == "no"),
            halted_with_carried_price=sum(r["sessions"] for r in unpriced if r["has_v3_price"] == "yes"),
            runs=len(unpriced), labels=len({r["label"] for r in unpriced}),
            sessions_by_class=dict(sorted(sum((collections.Counter({r["class"]: r["sessions"]}) for r in unpriced),
                                              collections.Counter()).items()))),
        settlements=dict(total=len(settled), before_2013=len(old_settled),
                         by_kind=counts(r["kind"] for r in settled),
                         by_proposed_class=counts(r["proposed_class"] for r in settled),
                         without_8k=sum(not r["eight_k"] for r in settled),
                         membership_still_open=sorted(r["label"] for r in settled if r["membership_end"] == "open"),
                         unverified_identity=sum(not r["cik"] for r in settled)),
        spinoffs=dict(rows=len(spun), in_spinoffs_csv=sum(r["in_spinoffs_csv"] == "yes" for r in spun),
                      consistent=sum(r.get("consistent") == "yes" for r in spun),
                      inconsistent=sum(r.get("consistent") == "no" for r in spun),
                      not_evaluated=sum(r["in_spinoffs_csv"] == "yes" and "consistent" not in r for r in spun),
                      dividend_column_not_a_separate_payment=sum(
                          bool(r.get("dividend")) and r.get("dividend_in_holder_return") == "no" for r in spun),
                      f17_events=sum(r["f17_event"] == "yes" for r in spun),
                      f17_events_in_spinoffs_csv=sum(r["f17_event"] == "yes" and r["in_spinoffs_csv"] == "yes"
                                                     for r in spun)),
        split_events=dict(total=len(split_events), before_2013=len(old_splits), counts=basis,
                          exceptions_from_2013=[f'{e["label"]} {e["date"]}' for e in split_json["exceptions_from_2013"]]),
        sector_fallback=dict(labels=len(fallback), member_dates=sum(r["fallback_dates"] for r in fallback),
                             member_dates_scored=sum(r["fallback_dates_scored"] for r in fallback),
                             member_signal_dates=forward["member_dates"],
                             labels_with_a_fallback_row=sum(any(r[0] == FALLBACK for r in v)
                                                            for v in data["sectors"].values())),
        identity_review=counts(r["category"] for r in review),
        forward_status=dict(by_status=forward["by_status"], unexplained=forward["unexplained"],
                            last_price_by_reason=dict(sorted(sum((collections.Counter({e["reason"]: e["signals"]})
                                for e in forward["exceptions"] if e["status"] == "last_price"),
                                collections.Counter()).items()))),
        mrna=dict(jump_row=None if mrna_row is None else {k: mrna_row[k] for k in
                  ("return_pct", "source", "volume_to_63d_median", "actions", "eight_k", "class")},
                  eight_k_aug_sep=[dict(accession=f["accession"], accepted=iso(f["accepted"]), items=f["items"])
                                   for f in mrna_filings]),
        sec_document_requests=dict(rows=len(requests), ciks=len({r["cik"] for r in requests})))
    public = {
        "extreme_moves.csv": csv_text(MOVE_FIELDS, public_moves),
        "unpriced_member_sessions.csv": csv_text(UNPRICED_FIELDS, unpriced),
        "settlements.csv": csv_text(PUBLIC_SETTLEMENT_FIELDS, [{k: r.get(k) for k in PUBLIC_SETTLEMENT_FIELDS} for r in settled]),
        "spinoff_consistency.csv": csv_text(SPINOFF_FIELDS, spun),
        "split_basis.json": json_text(split_json),
        "sector_fallback.csv": csv_text(FALLBACK_FIELDS, fallback),
        "identity_review.csv": csv_text(IDENTITY_FIELDS, review),
        "fundamentals_availability.json": json_text(data["fundamentals"]),
        "forward_status.json": json_text(forward),
        "summary.json": json_text(summary),
    }
    local = {
        "extreme_moves_pre2013.csv": csv_text(MOVE_FIELDS, old_moves),
        "split_events.csv": csv_text(SPLIT_FIELDS, split_events),
        "settlements_pre2013.csv": csv_text(SETTLEMENT_FIELDS, old_settled),
        # Price levels are derived market data and stay local.
        "settlements_levels.csv": csv_text(SETTLEMENT_FIELDS, settled),
    }
    return public, local, csv_text(REQUEST_FIELDS, requests)


# ---------------------------------------------------------------- local inputs

def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_filings(root, ciks):
    """{cik: filings with items} of 8-K and merger proxy forms from a submissions snapshot."""
    out = {}
    for cik in sorted(ciks):
        main = root / f"sec/submissions/CIK{cik}.json.gz"
        if not main.is_file():
            continue
        doc = read_json(main)
        tables = [doc["filings"]["recent"]]
        tables += [read_json(root / "sec/submissions" / (n + ".gz")) for n in sm.page_names(doc, cik)]
        rows = []
        for t in tables:
            for i, form in enumerate(t["form"]):
                if form not in ("8-K", "8-K/A", *PROXY_FORMS) or not t["acceptanceDateTime"][i]:
                    continue
                rows.append(dict(cik=cik, accession=t["accessionNumber"][i], form=form, filed=t["filingDate"][i],
                                 accepted=sm.acceptance_et(t["acceptanceDateTime"][i]).date(), items=t["items"][i]))
        out[cik] = sorted(rows, key=lambda f: (f["accepted"], f["accession"]))
    return out


def fundamentals_availability(con, pit, acceptance, ciks):
    facts = str(pit / "fundamental_facts.parquet")
    total, early, before_filed, k_a, q_a = con.execute(
        "SELECT count(*), count(*) FILTER (WHERE available_date<period_end), count(*) FILTER "
        "(WHERE available_date<filed_date), count(*) FILTER (WHERE form='10-K/A'), count(*) FILTER "
        "(WHERE form='10-Q/A') FROM read_parquet(?)", [facts]).fetchone()
    gaps = dict(con.execute("SELECT date_diff('day',available_date,filed_date), count(*) FROM read_parquet(?) "
                            "WHERE available_date<filed_date GROUP BY 1 ORDER BY 1", [facts]).fetchall())
    late, unexplained = con.execute(
        "SELECT count(*), count(*) FILTER (WHERE hour(acceptance_datetime_et)*60+minute(acceptance_datetime_et)<? "
        "AND dayofweek(acceptance_datetime_et) BETWEEN 1 AND 5) FROM read_parquet(?) WHERE form IN "
        "('10-K','10-Q','10-K/A','10-Q/A') AND filed>CAST(acceptance_datetime_et AS DATE)",
        [CUTOFF_MINUTES, str(acceptance)]).fetchone()
    amended = dict(con.execute(
        "SELECT form, count(*) FROM read_parquet(?) WHERE form IN ('10-K/A','10-Q/A') AND filed>=? "
        "AND list_contains(?,cik) GROUP BY 1 ORDER BY 1", [str(acceptance), PUBLIC_START, sorted(ciks)]).fetchall())
    return dict(
        dataset=pit.name, facts=total, available_before_period_end=early, available_before_filed_date=before_filed,
        available_before_filed_date_by_days={str(k): v for k, v in gaps.items()},
        explanation=dict(
            rule="available_date is the SEC acceptance date; filings accepted after 17:30 New York carry the "
                 "next business day as filing date",
            periodic_filings_filed_after_acceptance_date=late,
            of_which_accepted_before_17_30_on_a_weekday=unexplained),
        facts_by_amended_form={"10-K/A": k_a, "10-Q/A": q_a},
        amended_filings_since_2013_of_mapped_ciks=amended)


def source_notes(repo):
    """{label: [notes]} of the sp500-data repository files that explain how a series ends."""
    notes = collections.defaultdict(list)
    for name in ("series_end.csv", "tiingo_aliases.csv"):
        for r in read_csv(repo / name):
            notes[r["label"]].append(f'{name}: {r["note"]}')
    return notes


def load(data_root=Path("data"), repo_root=Path(".")):
    data_root, repo_root = Path(data_root), Path(repo_root)
    sp_raw, sp = data_root / "raw/sp500-v1", data_root / "normalized/sp500-v1"
    pit, derived = data_root / "pit" / PIT, data_root / "derived" / DERIVED
    for p in (sp_raw, sp / "manifest.json", pit / "manifest.json", derived):
        if not p.exists():
            raise FileNotFoundError(f"Missing local input {p}: this scan needs the data/ snapshots")
    submissions = sm.latest(data_root, "sec-submissions")
    verified(submissions)
    for a in json.loads((sp / "manifest.json").read_text())["artifacts"]:
        if digest(sp / a["path"]) != a["sha256"]:
            raise ValueError("Normalized artifact integrity failure: " + a["path"])
    verify_manifest(pit)
    yahoo, other, events = corporate_actions.load(data_root)  # also verifies sp500-v1 and market34-v2
    f17, _ = corporate_actions.compare(yahoo, other, events)

    con = duckdb.connect()
    prices = str(sp / "daily_prices_sp500.parquet")

    def rows(sql, params=()):
        return con.execute(sql, list(params)).fetchall()

    def table(name, columns, where=""):
        return rows(f"SELECT {columns} FROM read_parquet(?) {where}", [str(pit / (name + ".parquet"))])

    universe = collections.defaultdict(list)
    for t, a, b in rows('SELECT ticker,CAST(start AS DATE),CAST("end" AS DATE) FROM read_parquet(?) ORDER BY ALL',
                        [str(sp / "universe_membership_sp500.parquet")]):
        universe[t].append((a, b))
    con.execute(
        f"CREATE TEMP TABLE q AS SELECT ticker AS label, CAST(date AS DATE) AS date, close, adj_close AS adj, volume, "
        f"dividends AS dividend, stock_splits AS split, source, lag(adj_close) OVER w AS previous_adj, "
        f"lag(close) OVER w AS previous_close, lag(CAST(date AS DATE)) OVER w AS previous_date, "
        f"lag(source) OVER w AS previous_source, lead(adj_close,{REVERSAL_SESSIONS}) OVER w AS later_adj, "
        f"median(volume) OVER (PARTITION BY ticker ORDER BY date ROWS BETWEEN {VOLUME_SESSIONS} PRECEDING AND "
        f"1 PRECEDING) AS median_volume FROM read_parquet(?) WHERE adj_close>0 AND isfinite(adj_close) "
        f"WINDOW w AS (PARTITION BY ticker ORDER BY date)", [prices])

    def quote_rows(where, params=()):
        cursor = con.execute("SELECT * FROM q WHERE " + where + " ORDER BY label,date", list(params))
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, r)) for r in cursor.fetchall()]

    moves = quote_rows(f"abs(adj/previous_adj-1)>{MOVE} AND date>=?", [HIST_START])
    splits = quote_rows("split IS NOT NULL AND split>0 AND split<>1 AND previous_close>0 AND close>0")

    sessions = sorted(d for (d,) in table("sessions", "session_date"))
    priced = collections.defaultdict(set)
    for t, d in table("prices", "security_id,session_date"):
        priced[t].add(d)
    members, sectors = collections.defaultdict(list), collections.defaultdict(list)
    for t, e, k, active in table("membership_events", "security_id,effective_date,known_date,active", "ORDER BY ALL"):
        members[t].append((e, k, active))
    for t, e, k, g5, g12 in table("sector_events", "security_id,effective_date,known_date,ff5,ff12", "ORDER BY ALL"):
        sectors[t].append((e, k, g5, g12))
    identity = {t: (cik, status) for t, cik, status in table("identity", "security_id,cik,status")}
    exclusions = collections.defaultdict(list)
    for t, a, b, reason in table("exclusions", "security_id,start_date,end_date,reason", "ORDER BY ALL"):
        exclusions[t].append((a, b, reason))
    halts, terminal = [], {}
    for t, d, kind, value in table("trading_events", "security_id,session_date,kind,settlement_value", "ORDER BY ALL"):
        if kind == "HALT":
            halts.append((t, d))
        else:
            terminal[t] = (d, value)
    no_trade = set(rows("SELECT ticker,CAST(date AS DATE) FROM read_parquet(?)",
                        [str(sp / "no_trade_days_sp500.parquet")]))
    exit_gaps = {t: (a, b) for t, a, b in rows(
        "SELECT ticker,CAST(last_trade AS DATE),CAST(next_trade AS DATE) FROM read_parquet(?) "
        "WHERE CAST(removed AS DATE)>=?", [str(sp / "exit_gaps_sp500.parquet"), dt.date(2009, 1, 2)])}

    repo = sp_raw / "sp500-repo"
    spin = read_csv(repo / "spinoffs.csv")
    override_days = {(r["ticker"], dt.date.fromisoformat(r["date"]))
                     for r in read_csv(repo / "corporate_action_overrides.csv")}
    wanted = {(r["ticker"], dt.date.fromisoformat(r["ex_date"])) for r in spin} \
        | {(r["ticker"], r["date"]) for r in f17} | {DEAN_FOODS}
    for t, (when, _) in terminal.items():
        gap = exit_gaps.get(t)
        before = [d for d in priced[t] if d <= when]
        wanted |= {(t, d) for d in (when, gap[0] if gap else None, max(before, default=None)) if d}
    con.execute("CREATE TEMP TABLE wanted(label VARCHAR, date DATE)")
    con.executemany("INSERT INTO wanted VALUES (?,?)", sorted(wanted))
    quotes = {(r["label"], r["date"]): r for r in quote_rows("(label,date) IN (SELECT (label,date) FROM wanted)")}

    links = {s: (p, d) for s, p, d in rows("SELECT successor_cik,predecessor_cik,succession_date FROM read_parquet(?)",
                                           [str(derived / "successor_links.parquet")])}
    ciks = {c for cik, _ in identity.values() if cik for c, _, _ in successors.chain(cik, links)}
    filings = read_filings(submissions, ciks)
    fundamentals = fundamentals_availability(con, pit, derived / "acceptance.parquet", ciks)
    con.close()
    manifests = [sp_raw / "manifest.json", sp / "manifest.json", pit / "manifest.json",
                 submissions / "manifest.json", data_root / "raw/market34-v2/manifest.json",
                 derived / "acceptance.parquet", derived / "successor_links.parquet",
                 repo_root / COVERAGE / "pit_coverage_by_name.csv", repo_root / COVERAGE / "successor_links.csv"]
    return dict(
        inputs={p.as_posix(): digest(p) for p in manifests}, sessions=sessions, universe=dict(universe), moves=moves,
        splits=splits, quotes=quotes, spinoffs=spin, override_days=override_days, yahoo=yahoo, f17=f17,
        priced=dict(priced), members=dict(members), sectors=dict(sectors), identity=identity,
        exclusions=dict(exclusions), halts=halts, terminal=terminal, no_trade=no_trade, exit_gaps=exit_gaps,
        notes=source_notes(repo), links=links, filings=filings, fundamentals=fundamentals,
        coverage_by_name=read_csv(repo_root / COVERAGE / "pit_coverage_by_name.csv"),
        successor_review=read_csv(repo_root / COVERAGE / "successor_links.csv"))


# ---------------------------------------------------------------- output

def targets(public, requests, out=OUT, requests_path=REQUESTS):
    files = {Path(out) / name: text for name, text in public.items()}
    files[Path(requests_path)] = requests
    return files


def differences(files):
    """Paths that are missing or whose content is not the expected text."""
    return [str(p) for p, text in sorted(files.items())
            if not p.is_file() or p.read_text(encoding="utf-8") != text]


def write(files):
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--check", action="store_true", help="regenerate in memory and compare, write nothing")
    a = p.parse_args(argv)
    public, local, requests = analyze(load(a.data_root))
    files = targets(public, requests)
    files.update({a.data_root / LOCAL / name: text for name, text in local.items()})
    if a.check:
        stale = differences(files)
        if stale:
            sys.exit("Stale or missing integrity files:\n" + "\n".join(stale))
        print(f"{len(files)} files match")
        return
    from ingestion.disk import ensure_disk
    ensure_disk(a.data_root, sum(len(t.encode()) for t in files.values()))
    write(files)
    print(json.dumps(json.loads(public["summary.json"]), indent=1))


if __name__ == "__main__":
    main()
