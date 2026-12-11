"""Predecessor and successor registrants (protocol v3, corrected engine only).

A reviewed pair (datasets/successor_links.csv) is linked only with legal evidence (a
successor-issuer notice of the successor) and accounting evidence (the successor's
comparative figures reproduce the predecessor's). Everything is read from local documents.
No network.
"""
import csv
import datetime as dt
from pathlib import Path

from factors.engine import TAGS
from ingestion.normalize import sec_rows

PAIRS = Path("datasets/successor_links.csv")
NOTICE_FORMS = {"8-K12B", "8-K12G3", "8-K15D5"}
NOTICES_FROM = dt.date(2009, 1, 1)
# Earlier successions leave the successor with its own comparatives for every signal from 2013.
LINK_FROM = dt.date(2010, 1, 1)
MIN_PERIODS = 10
MIN_SHARE = 0.8
TOLERANCE = 0.01
COMPARATIVE_DAYS = 450
FACT_FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")


def read_pairs(path):
    out, seen = [], set()
    with Path(path).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s, p = (r.get("successor_cik") or "").strip(), (r.get("predecessor_cik") or "").strip()
            if not (s.isdigit() and p.isdigit()) or len(s) > 10 or len(p) > 10 or s == p or s in seen:
                raise ValueError("Invalid or duplicate successor pair: " + s)
            seen.add(s)
            out.append((s.zfill(10), p.zfill(10), r.get("relationship") or ""))
    return out


def succession_date(company, accepted_date):
    """America/New_York acceptance date of the first successor-issuer notice, or None."""
    dates = [accepted_date(stamp) for _, form, filed, _, stamp in company["filings"]
             if form in NOTICE_FORMS and stamp and filed >= NOTICES_FROM.isoformat()]
    return min(dates, default=None)


def factor_facts(path):
    """(tag, start, end, filed, value) of the factor tags of one companyfacts document."""
    allow = {("us-gaap", t) for tags in TAGS.values() for t in tags}
    stats = {"accessions": set(), "dropped_facts": 0, "dropped_tags": set()}
    return [(r["tag"], r["period_start"], r["period_end"], dt.date.fromisoformat(r["filed_date"]), r["value"])
            for r in sec_rows(path, allow, stats) if r["unit"] == "USD" and r["form"] in FACT_FORMS and r["value"] is not None]


def comparatives(predecessor, successor, cut):
    """(common periods, matching periods): successor figures against the predecessor's.

    Periods ended before the succession; the predecessor value is the last filed before it,
    the successor value the first filed from it, within COMPARATIVE_DAYS.
    """
    before = {}
    for tag, start, end, filed, value in sorted(predecessor, key=lambda x: x[3]):
        if filed < cut and end < cut.isoformat():
            before[(tag, start, end)] = value
    after = {}
    for tag, start, end, filed, value in sorted(successor, key=lambda x: x[3]):
        if cut <= filed < cut + dt.timedelta(days=COMPARATIVE_DAYS) and (tag, start, end) in before:
            after.setdefault((tag, start, end), value)
    matching = sum(abs(v - before[k]) <= TOLERANCE * abs(before[k]) for k, v in after.items())
    return len(after), matching


def resolve(pairs, companies, facts, accepted_date):
    """One record per pair. companies {cik: company() or None}; facts(cik) -> rows or None."""
    out = []
    for successor, predecessor, relationship in pairs:
        r = dict(successor_cik=successor, predecessor_cik=predecessor, relationship=relationship,
                 status="", succession_date=None, common_periods=None, matching_periods=None)
        out.append(r)
        new, old = companies.get(successor), companies.get(predecessor)
        new_facts, old_facts = facts(successor), facts(predecessor)
        if new is None or new_facts is None:
            r["status"] = "successor_documents_missing"
            continue
        r["succession_date"] = succession_date(new, accepted_date)
        if r["succession_date"] is None:
            r["status"] = "no_successor_notice"
        elif r["succession_date"] < LINK_FROM:
            r["status"] = "notice_before_2010"
        elif old is None or old_facts is None:
            r["status"] = "predecessor_documents_missing"
        else:
            r["common_periods"], r["matching_periods"] = comparatives(old_facts, new_facts, r["succession_date"])
            if r["common_periods"] < MIN_PERIODS:
                r["status"] = "insufficient_common_periods"
            elif r["matching_periods"] < MIN_SHARE * r["common_periods"]:
                r["status"] = "comparatives_do_not_match"
            else:
                r["status"] = "linked"
    return out


def chain(cik, links, upper=None):
    """[(cik, from, until)] whose filings make up the history of a registrant.

    links {successor: (predecessor, succession date)}. A filing counts when
    from <= available date < until (None: unbounded).
    """
    if cik not in links:
        return [(cik, None, upper)]
    predecessor, cut = links[cik]
    return [(cik, cut, upper)] + chain(predecessor, links, cut if upper is None else min(cut, upper))


def inside(date, lower, upper):
    return (lower is None or date >= lower) and (upper is None or date < upper)
