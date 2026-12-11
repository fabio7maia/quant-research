"""Security master: sp500-data membership labels to SEC CIKs, acceptance times and SIC history.

The mapping rules are those of the audit plan (Phase 4) and were fixed before any mapping
result was seen. Candidates come, in this order, from the current ticker table (a), issuer
names published with sp500-data matched against the SEC name list (b), and the ticker prefix of
XBRL instance file names in the Financial Statement Data Sets (d, an addition). A reviewed
override (c) beats them all. Every candidate is verified against its SEC submissions: name
(or former name) token Jaccard >= 0.6 and a 10-K/10-Q with a period inside the membership.
Nothing is dropped: a label that cannot be verified stays, with its status and reason.

Build (no network): python -m ingestion.security_master
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import html
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

import duckdb

from ingestion import fsds, successors
from ingestion.academic import sic_rows
from ingestion.download import read_json
from ingestion.normalize import digest, literal, sec_rows, verified

START = dt.date(2013, 1, 2)
BENCHMARKS = ("SPY", "QQQ")
NY = ZoneInfo("America/New_York")
THRESHOLD = 0.6
PERIODIC = {"10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT", "10-QT", "10-KT/A", "10-QT/A", "10-K405", "10-K405/A"}
FACT_FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")
# Legal-form words ignored when names are compared ("and" matches "&").
SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc",
            "holdings", "holding", "group", "the", "and"}
NAME_WINDOW = dt.timedelta(days=90)
OVERRIDES = Path("datasets/security_master_overrides.csv")
LEVELS = {1: "current_ticker", 2: "name_match", 3: "xbrl_instance_prefix"}


# ---------------------------------------------------------------- names

def tokens(name):
    s = html.unescape(name or "").lower()
    s = re.sub(r"\s*[/\\][a-z]{2,4}[/\\]?\s*$", "", s)  # EDGAR state tag: /DE/, /MN
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\bclass [a-z]\b", " ", s)
    s = re.sub(r"\b([a-z])\.", r"\1", s)  # U.S. -> us
    s = s.replace("'", "").replace("’", "")
    words = re.findall(r"[a-z0-9]+", s)
    merged = []
    run = ""
    for w in words:  # J P Morgan -> jp morgan
        if len(w) == 1 and w.isalpha():
            run += w
            continue
        if run:
            merged.append(run)
            run = ""
        merged.append(w)
    if run:
        merged.append(run)
    kept = [w for w in merged if w not in SUFFIXES]
    return tuple(kept or merged)


def name_key(name):
    return " ".join(tokens(name))


def jaccard(a, b):
    x, y = set(tokens(a)), set(tokens(b))
    return len(x & y) / len(x | y) if x | y else 0.0


# ---------------------------------------------------------------- universe

def base_ticker(label):
    return re.sub(r"-\d{6}(_crsp)?$", "", label)


def load_universe(rows, end, start=START):
    """{label: [(start, end_or_None)]} for every interval intersecting [start, END]."""
    out = collections.defaultdict(list)
    for label, first, last in rows:
        if first <= end and (last is None or last > start):
            out[label].append((first, last))
    return {k: sorted(v, key=lambda x: x[0]) for k, v in sorted(out.items())}


def is_open(intervals):
    return any(e is None for _, e in intervals)


def read_renames(path):
    with Path(path).open(newline="", encoding="utf-8") as f:
        return {r["old"]: r["new"] for r in csv.DictReader(f)}


def independent_names(universe, renames, wiki_rows, listed):
    """Names published with sp500-data, per label. wiki rows are matched by ticker and date."""
    out = {}
    for label, intervals in universe.items():
        base = base_ticker(label)
        symbols = {base} | {old for old, new in renames.items() if new == base}
        close, loose = [], []
        for row in wiki_rows:
            try:
                date = dt.date.fromisoformat(row["date"])
            except ValueError:
                continue
            for side in ("added", "removed"):
                name = (row.get(side + "_name") or "").strip()
                if not name or (row.get(side + "_ticker") or "").strip().replace(".", "-") not in symbols:
                    continue
                for first, last in intervals:
                    edge = first if side == "added" else last
                    if edge is not None and abs(date - edge) <= NAME_WINDOW:
                        close.append(name)
                    elif first - NAME_WINDOW <= date and (last is None or date <= last + NAME_WINDOW):
                        loose.append(name)
        found = [(n, "wiki_changes") for n in dict.fromkeys(close or loose)]
        found += [(n, source) for n, source in listed.get(label, [])]
        out[label] = found
    return out


def read_listed_names(perma_ids, report):
    """label -> [(name, source)] from perma_ids.csv and perma_names_report.txt."""
    out = collections.defaultdict(list)
    with Path(perma_ids).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("company"):
                out[r["label"]].append((r["company"].strip(), "perma_ids"))
    for line in Path(report).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s+(\S+)\s{2,}(.+?)\s+\(\S+ \d{4}-\d\d-\d\d\.\.\d{4}-\d\d-\d\d\)\s*$", line)
        if m:
            out[m[1]].append((m[2].strip(), "perma_names_report"))
    return dict(out)


# ---------------------------------------------------------------- SEC reference data

def ticker_table(obj):
    """company_tickers.json -> {ticker: (cik10, title)}."""
    return {x["ticker"].upper().replace(".", "-"): (str(x["cik_str"]).zfill(10), x["title"]) for x in obj.values()}


def lookup_index(path, wanted):
    """cik-lookup-data.txt ("NAME:CIK:" lines) restricted to the wanted name keys."""
    out = collections.defaultdict(set)
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="latin-1") as f:
        for line in f:
            parts = line.rstrip("\r\n").rsplit(":", 2)
            if len(parts) != 3 or not parts[1].isdigit():
                continue
            key = name_key(parts[0])
            if key in wanted:
                out[key].add(parts[1].zfill(10))
    return dict(out)


def sec_date(text):
    """FSDS dates are YYYYMMDD."""
    return dt.datetime.strptime(text, "%Y%m%d").date() if text and text.isdigit() else None


def instance_prefixes(sub_rows, wanted):
    """{prefix: {cik: [periods]}} from XBRL instance names such as aapl-20120929.xml."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in sub_rows:
        m = re.match(r"^([a-z]{1,6})[-_]\d{8}", (r.get("instance") or "").lower())
        if m and m[1] in wanted and r.get("form") in PERIODIC:
            period = sec_date(r.get("period"))
            if period:
                out[m[1]][str(r["cik"]).zfill(10)].append(period)
    return out


def inside(period, intervals):
    return any(first <= period and (last is None or period < last) for first, last in intervals)


def read_overrides(path):
    out = {}
    with Path(path).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            url = (r.get("evidence_url") or "").strip()
            if not url.startswith("https://www.sec.gov/"):
                raise ValueError("Override requires an EDGAR evidence URL: " + str(r.get("label")))
            cik = (r.get("cik") or "").strip()
            if not cik.isdigit() or len(cik) > 10 or r["label"] in out:
                raise ValueError("Invalid or duplicate override: " + str(r.get("label")))
            out[r["label"]] = (cik.zfill(10), url, r.get("note") or "")
    return out


def candidates(universe, names, tickers, lookup, prefixes, overrides, renames, recycled):
    """{label: [(level, cik, evidence)]}; level 0 is a reviewed override."""
    out = {}
    for label, intervals in universe.items():
        found = []
        if label in overrides:
            found.append((0, overrides[label][0], overrides[label][1]))
        symbol = renames.get(label, label).replace(".", "-")
        if base_ticker(label) == label and label not in recycled and symbol in tickers:
            found.append((1, tickers[symbol][0], "company_tickers:" + symbol))
        for name, source in names.get(label, []):
            for cik in sorted(lookup.get(name_key(name), ())):
                found.append((2, cik, f"cik-lookup:{source}:{name}"))
        prefix = base_ticker(label).replace("-", "").replace(".", "").lower()
        for cik, periods in sorted(prefixes.get(prefix, {}).items()):
            if any(inside(p, intervals) for p in periods):
                found.append((3, cik, "fsds-instance:" + prefix))
        unique = {}
        for level, cik, evidence in found:
            unique.setdefault((level, cik), evidence)
        out[label] = [(level, cik, e) for (level, cik), e in sorted(unique.items())]
    return out


# ---------------------------------------------------------------- submissions

COLUMNS = ("accessionNumber", "form", "filingDate", "reportDate", "acceptanceDateTime")


def filing_rows(block):
    arrays = [block.get(c) for c in COLUMNS]
    if any(a is None for a in arrays) or len({len(a) for a in arrays}) != 1:
        raise ValueError("Unexpected submissions filing block")
    return zip(*arrays)


def page_names(main, cik):
    out = []
    for page in main["filings"].get("files", []):
        if not re.fullmatch(rf"CIK{cik}-submissions-\d+\.json", page["name"]):
            raise ValueError("Unexpected submissions page name for CIK " + cik)
        out.append(page["name"])
    return out


def company(main, pages):
    filings = list(filing_rows(main["filings"]["recent"]))
    for page in pages:
        filings += list(filing_rows(page))
    return dict(cik=str(main["cik"]).zfill(10), name=main.get("name") or "",
                former=[x["name"] for x in main.get("formerNames", []) if x.get("name")],
                sic=str(main.get("sic") or ""), filings=filings)


def periodic_periods(filings):
    return sorted(dt.date.fromisoformat(r) for _, form, _, r, _ in filings if form in PERIODIC and r)


def acceptance_et(raw):
    """Submissions acceptanceDateTime is UTC ("...Z"); returns naive America/New_York time.

    Checked on the 34 submissions of core34-v2: read as UTC, filings accepted by 17:30 New York
    time carry the same filing date and later ones the next; the build also compares the
    values with the FSDS acceptance times.
    """
    stamp = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Acceptance time without a time zone")
    return stamp.astimezone(NY).replace(tzinfo=None)


def check(company_, intervals, check_names):
    periods = periodic_periods(company_["filings"])
    score = max((jaccard(a, b) for a in check_names for b in [company_["name"], *company_["former"]]), default=0.0)
    return dict(filing_ok=any(inside(p, intervals) for p in periods), name_ok=score >= THRESHOLD,
                score=score, first_period=periods[0] if periods else None)


def check_names(label, intervals, names, tickers, renames):
    """Independent names; a current member may also use its current-ticker title."""
    out = [n for n, _ in names.get(label, [])]
    symbol = renames.get(label, label).replace(".", "-")
    if is_open(intervals) and base_ticker(label) == label and symbol in tickers:
        out.append(tickers[symbol][1])
    return out


def map_labels(universe, names, tickers, found, companies, renames):
    """One record per label. companies: {cik: company() or None when unavailable}."""
    records = {}
    for label, intervals in universe.items():
        cands = found.get(label, [])
        expected = check_names(label, intervals, names, tickers, renames)
        checks = {(level, cik): check(companies[cik], intervals, expected)
                  for level, cik, _ in cands if companies.get(cik)}
        passing = sorted({cik for (level, cik), c in checks.items() if c["filing_ok"] and (c["name_ok"] or level == 0)})
        r = dict(label=label, cik="", issuer_name="", method="", status="", reason="", evidence="",
                 notes=[], first_period=None)

        def take(level, cik, status, evidence, c):
            r.update(cik=cik, issuer_name=companies[cik]["name"], status=status, evidence=evidence,
                     method=LEVELS.get(level, "manual_override"), first_period=c["first_period"])
            others = [x for x in passing if x != cik]
            if others:
                r["notes"].append("other_verified_candidates=" + "|".join(others))

        manual = [x for x in cands if x[0] == 0]
        if manual:
            _, cik, evidence = manual[0]
            c = checks.get((0, cik))
            if c and c["filing_ok"]:
                take(0, cik, "verified_manual", evidence, c)
                if not c["name_ok"]:
                    r["notes"].append("override_name_differs")
            else:
                r.update(status="ambiguous", reason="override_failed_filing_check" if companies.get(cik)
                         else "override_documents_not_downloaded")
        elif not cands:
            r.update(status="unmapped", reason="no_independent_name" if not expected else "no_candidate")
        else:
            for level in sorted(LEVELS):
                ok = [(cik, e) for lv, cik, e in cands if lv == level and (lv, cik) in checks
                      and checks[(lv, cik)]["filing_ok"] and checks[(lv, cik)]["name_ok"]]
                if len(ok) == 1:
                    take(level, ok[0][0], "verified_auto", ok[0][1], checks[(level, ok[0][0])])
                    break
                if ok:
                    r.update(status="ambiguous", reason="multiple_verified_candidates")
                    break
            if not r["status"]:
                if not checks:
                    reason = "submissions_unavailable"
                elif not expected:
                    reason = "no_independent_name"
                elif any(c["filing_ok"] for c in checks.values()):
                    reason = "name_mismatch"
                elif any(c["name_ok"] for c in checks.values()):
                    reason = "no_periodic_report_in_membership"
                else:
                    reason = "name_mismatch_and_no_periodic_report_in_membership"
                r.update(status="ambiguous", reason=reason)
        if r["status"] == "ambiguous":
            r["notes"].append("candidates=" + "|".join(sorted({cik for _, cik, _ in cands})))
        # A successor registrant (new CIK) cannot report the years of its predecessor.
        if r["first_period"] and r["first_period"] > max(intervals[0][0], START) + dt.timedelta(days=400):
            r["notes"].append("periodic_reports_start_after_membership=" + r["first_period"].isoformat())
        records[label] = r
    flag_duplicate_classes(universe, records)
    return records


def flag_duplicate_classes(universe, records, end=dt.date.max):
    """One security per issuer per date: the label with the longest membership is kept."""
    spans = {k: [(max(a, START), b or end) for a, b in v] for k, v in universe.items()}
    by_cik = collections.defaultdict(list)
    for label, r in records.items():
        r["duplicate_issuer_class"] = ""
        if r["cik"]:
            by_cik[r["cik"]].append(label)
    for labels in by_cik.values():
        order = sorted(labels, key=lambda t: (-sum((b - a).days for a, b in spans[t]), t))
        kept = []
        for label in order:
            clash = next((k for k in kept if any(a < d and c < b for a, b in spans[label] for c, d in spans[k])), None)
            if clash:
                records[label]["duplicate_issuer_class"] = clash
            else:
                kept.append(label)


def facts_ciks(universe, found, companies):
    """CIKs whose companyfacts are downloaded: ticker matches, overrides and any candidate that
    reported inside the membership (so that a later override needs no new download)."""
    out = set()
    for label, cands in found.items():
        for level, cik, _ in cands:
            c = companies.get(cik)
            if level in (0, 1) or (c and any(inside(p, universe[label]) for p in periodic_periods(c["filings"]))):
                out.add(cik)
    return out


# ---------------------------------------------------------------- local snapshots

def snapshots(data_root, prefix):
    """Frozen versions <prefix>-v1, -v2 ... in order."""
    found = []
    for p in (Path(data_root) / "raw").glob(prefix + "-v*"):
        m = re.fullmatch(re.escape(prefix) + r"-v(\d+)", p.name)
        if m:
            found.append((int(m[1]), p))
    return [p for _, p in sorted(found)]


def latest(data_root, prefix):
    found = snapshots(data_root, prefix)
    if not found:
        raise FileNotFoundError("Missing snapshot: " + prefix)
    return found[-1]


def local_inputs(data_root):
    """Universe, names and sp500-data guards from the local non-SEC snapshots."""
    raw = Path(data_root) / "raw"
    sp = raw / "sp500-v1"
    manifest = json.loads((sp / "manifest.json").read_text())
    end = dt.date.fromisoformat(manifest["end_exclusive"]) - dt.timedelta(days=1)
    con = duckdb.connect()
    rows = con.execute('SELECT ticker, CAST(start AS DATE), CAST("end" AS DATE) FROM read_parquet(?)',
                       [str(sp / "sp500/membership_intervals.parquet")]).fetchall()
    con.close()
    universe = load_universe(rows, end)
    renames = read_renames(sp / "sp500/renames.csv")
    with (sp / "sp500/recycled_tickers.csv").open(newline="", encoding="utf-8") as f:
        recycled = {r["ticker"] for r in csv.DictReader(f)}
    names_dir = latest(data_root, "names") / "sp500-names"
    with (names_dir / "wiki_changes.csv").open(newline="", encoding="utf-8") as f:
        wiki = list(csv.DictReader(f))
    listed = read_listed_names(sp / "sp500-repo/perma_ids.csv", names_dir / "perma_names_report.txt")
    return dict(end=end, universe=universe, renames=renames, recycled=recycled,
                names=independent_names(universe, renames, wiki, listed))


def fsds_paths(root):
    return sorted(Path(root).glob("fsds/*-sub.txt.gz"))


def candidate_inputs(inputs, tickers_file, lookup_file, fsds_files, overrides):
    """Candidates of every label from the SEC reference downloads."""
    universe, names = inputs["universe"], inputs["names"]
    tickers = ticker_table(read_json(tickers_file))
    wanted = {name_key(n) for found in names.values() for n, _ in found}
    lookup = lookup_index(lookup_file, wanted)
    prefix_wanted = {base_ticker(k).replace("-", "").replace(".", "").lower() for k in universe}
    prefixes = instance_prefixes((r for p in fsds_files for r in fsds.rows(p)), prefix_wanted)
    return tickers, candidates(universe, names, tickers, lookup, prefixes, overrides, inputs["renames"], inputs["recycled"])


# ---------------------------------------------------------------- coverage

def price_coverage(universe, end, prices_parquet, sessions_symbol="SPY"):
    """Price availability per label: no SEC data involved."""
    con = duckdb.connect()
    labels = sorted(universe)
    rows = con.execute("SELECT ticker, CAST(date AS DATE) FROM read_parquet(?) WHERE adj_close > 0 AND CAST(date AS DATE) <= ? "
                       "AND list_contains(?, ticker)", [str(prices_parquet), end, labels + [sessions_symbol]]).fetchall()
    con.close()
    days = collections.defaultdict(set)
    for t, d in rows:
        days[t].add(d)
    sessions = sorted(days.get(sessions_symbol, ()))
    out = {}
    for label, intervals in universe.items():
        mine = days.get(label, set())
        member = [d for d in sessions if d >= START and inside(d, intervals)]
        first = intervals[0][0]
        out[label] = dict(price_first=min(mine, default=None), price_last=max(mine, default=None),
                          pre_membership_sessions=sum(d < first for d in mine),
                          member_sessions=len(member), member_sessions_priced=sum(d in mine for d in member))
    return out


def membership_columns(label, intervals, names):
    last = None if is_open(intervals) else max(e for _, e in intervals)
    return dict(label=label, base_ticker=base_ticker(label), membership_first=intervals[0][0],
                membership_last=last, independent_name_sources="|".join(sorted({s for _, s in names.get(label, [])})))


LABEL_FIELDS = ["label", "base_ticker", "membership_first", "membership_last", "price_first", "price_last",
                "pre_membership_sessions", "member_sessions", "member_sessions_priced", "independent_name_sources"]
MASTER_FIELDS = ["label", "base_ticker", "cik", "issuer_name", "method", "status", "reason", "evidence",
                 "membership_first", "membership_last", "price_first", "price_last", "pre_membership_sessions",
                 "member_sessions", "member_sessions_priced", "sic_source", "acceptance_coverage",
                 "duplicate_issuer_class", "notes"]
LINK_FIELDS = ["successor_cik", "predecessor_cik", "relationship", "status", "succession_date", "common_periods",
               "matching_periods"]


def write_csv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if r.get(k) is None else r.get(k) for k in fields})


def label_table(inputs, prices_parquet):
    prices = price_coverage(inputs["universe"], inputs["end"], prices_parquet)
    return [dict(membership_columns(k, v, inputs["names"]), **prices[k]) for k, v in inputs["universe"].items()]


# ---------------------------------------------------------------- build

def groups(french_dir):
    ranges = [r for name in ("Siccodes5.zip", "Siccodes12.zip") for r in sic_rows(Path(french_dir) / name)]
    def group(sic, taxonomy):
        return next((r["group_code"] for r in ranges
                     if r["taxonomy"] == taxonomy and r["sic_start"] <= sic <= r["sic_end"]), "Other")
    return group


def parquet(path, schema, rows, threads=None):
    """threads=1 gives the same bytes on every run for large tables."""
    con = duckdb.connect(config={"threads": threads} if threads else {})
    con.execute("CREATE TABLE t (" + ",".join(f'"{k}" {v}' for k, v in schema) + ")")
    stage = Path(str(path) + ".ndjson")
    written = 0
    with stage.open("w", encoding="utf-8") as f:  # rows may be a generator
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
            written += 1
    if written:
        columns = "{" + ",".join(f"{literal(k)}:{literal(v)}" for k, v in schema) + "}"
        con.execute(f"INSERT INTO t SELECT * FROM read_json({literal(stage)}, format='newline_delimited', columns={columns})")
    stage.unlink()
    con.execute(f"COPY t TO {literal(path)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()


def fsds_accepted(text):
    return dt.datetime.fromisoformat(text).replace(microsecond=0) if text else None


def agreement(submissions, sub):
    """Compare submissions acceptance times with FSDS, under both time-zone readings."""
    n = utc = local = 0
    for key, raw in submissions.items():
        other = sub.get(key)
        if not other or not raw:
            continue
        n += 1
        utc += abs((acceptance_et(raw) - other).total_seconds()) <= 120
        local += abs((dt.datetime.fromisoformat(raw.replace("Z", "")) - other).total_seconds()) <= 120
    return dict(matched=n, agree_as_utc=utc, agree_as_new_york=local,
                share_as_utc=utc / n if n else None, share_as_new_york=local / n if n else None)


def load_companies(root, ciks):
    root = Path(root)
    out = {}
    for cik in ciks:
        main = root / f"sec/submissions/CIK{cik}.json.gz"
        out[cik] = None  # unavailable unless the main document and every page are there
        if main.is_file():
            data = read_json(main)
            pages = [root / "sec/submissions" / (n + ".gz") for n in page_names(data, cik)]
            if all(p.is_file() for p in pages):
                out[cik] = company(data, [read_json(p) for p in pages])
    return out


def unavailable_quarters(root):
    if root is None:
        return None
    manifest = json.loads((root / "manifest.json").read_text())
    return sorted(u["url"].rsplit("/", 1)[1].removesuffix(".zip") for u in manifest.get("unavailable", []))


def linked_records(pairs, companies, facts_root):
    """Successor pairs resolved from local companyfacts and submissions."""
    cache = {}

    def facts(cik):
        if cik not in cache:
            path = Path(facts_root) / f"sec/facts/{cik}-facts.json.gz"
            cache[cik] = successors.factor_facts(path) if path.is_file() else None
        return cache[cik]
    return successors.resolve(pairs, companies, facts, lambda stamp: acceptance_et(stamp).date())


def build(data_root, out, results, overrides_path=OVERRIDES, links_path=successors.PAIRS, name="security_master_v1"):
    data_root, out, results = Path(data_root), Path(out), Path(results)
    if out.exists():
        raise FileExistsError("Refusing to overwrite " + str(out))
    inputs = local_inputs(data_root)
    universe = inputs["universe"]
    roots = {k: latest(data_root, k) for k in ("sec-index", "sec-submissions", "sec-universe", "names")}
    fsds_roots = snapshots(data_root, "fsds")
    if fsds_roots:
        roots["fsds"] = fsds_roots[-1]
    for root in [*roots.values(), data_root / "raw/sp500-v1"]:
        verified(root)
    sub_files = fsds_paths(roots["fsds"]) if "fsds" in roots else []
    overrides = read_overrides(overrides_path)
    tickers, found = candidate_inputs(inputs, roots["sec-index"] / "sec/tickers.json.gz",
                                      roots["sec-index"] / "sec/cik-lookup-data.txt.gz", sub_files, overrides)
    pairs = successors.read_pairs(links_path)
    companies = load_companies(roots["sec-submissions"], sorted({c for v in found.values() for _, c, _ in v}
                                                                | {c for s, p, _ in pairs for c in (s, p)}))
    records = map_labels(universe, inputs["names"], tickers, found, companies, inputs["renames"])
    mapped = sorted({r["cik"] for r in records.values() if r["cik"]})
    resolved = linked_records(pairs, companies, roots["sec-universe"])
    links = {r["successor_cik"]: (r["predecessor_cik"], r["succession_date"]) for r in resolved if r["status"] == "linked"}
    # Acceptance times and SIC history also cover the predecessors of the mapped registrants.
    history = sorted({c for cik in mapped for c, _, _ in successors.chain(cik, links)})
    group = groups(data_root / "raw/sp500-v1/french")

    sub = {}
    for p in sub_files:
        for r in fsds.rows(p):
            cik = str(r["cik"]).zfill(10)
            if cik in companies:
                sub[(cik, r["adsh"])] = r
    raw_times = {(cik, a): t for cik, c in companies.items() if c for a, _, _, _, t in c["filings"]}
    cross = agreement({k: v for k, v in raw_times.items() if k[0] in set(mapped)},
                      {k: fsds_accepted(r["accepted"]) for k, r in sub.items()})

    acceptance, with_time = [], set()
    for cik in history:
        for accession, form, filed, _, stamp in companies[cik]["filings"]:
            if not stamp:
                continue
            with_time.add((cik, accession))
            acceptance.append(dict(cik=cik, accession=accession, form=form, filed=filed or None,
                                   acceptance_datetime_et=acceptance_et(stamp).isoformat(sep=" "), source="submissions"))
    for (cik, accession), r in sorted(sub.items()):
        if cik in set(history) and (cik, accession) not in with_time and r["accepted"]:
            with_time.add((cik, accession))
            acceptance.append(dict(cik=cik, accession=accession, form=r["form"], filed=sec_date(r["filed"]),
                                   acceptance_datetime_et=fsds_accepted(r["accepted"]).isoformat(sep=" "), source="fsds"))

    sectors, has_history = [], set()
    for (cik, accession), r in sorted(sub.items()):
        if cik not in set(history) or not r["sic"].strip().isdigit() or not r["accepted"]:
            continue
        sic = int(r["sic"])
        has_history.add(cik)
        sectors.append(dict(cik=cik, effective=fsds_accepted(r["accepted"]).isoformat(sep=" "), accession=accession,
                            sic=sic, ff5=group(sic, "FF5"), ff12=group(sic, "FF12"), source="fsds"))
    current = set()
    for cik in history:
        if companies[cik]["sic"].isdigit():
            sic = int(companies[cik]["sic"])
            current.add(cik)
            sectors.append(dict(cik=cik, effective=None, accession=None, sic=sic, ff5=group(sic, "FF5"),
                                ff12=group(sic, "FF12"), source="current_submissions"))

    share, totals = {}, [0, 0]
    facts_root = roots["sec-universe"]
    for cik in mapped:
        p = facts_root / f"sec/facts/{cik}-facts.json.gz"
        if not p.is_file():
            continue
        stats = {"accessions": set(), "dropped_facts": 0, "dropped_tags": set()}
        for _ in sec_rows(p, set(), stats):
            pass
        wanted = {a for _, a, form, _ in stats["accessions"] if form in FACT_FORMS}
        have = sum((cik, a) in with_time for a in wanted)
        totals[0] += have
        totals[1] += len(wanted)
        share[cik] = round(have / len(wanted), 4) if wanted else None

    rows = label_table(inputs, data_root / "normalized/sp500-v1/daily_prices_sp500.parquet")
    for row in rows:
        r = records[row["label"]]
        cik = r["cik"]
        row.update({k: r[k] for k in ("cik", "issuer_name", "method", "status", "reason", "evidence",
                                      "duplicate_issuer_class")})
        row["sic_source"] = "" if not cik else "fsds" if cik in has_history else "current_sic_fallback" if cik in current else "none"
        row["acceptance_coverage"] = share.get(cik)
        notes = list(r["notes"])
        if cik and cik not in share:
            notes.append("no_companyfacts")
        earlier = [c for c, _, _ in successors.chain(cik, links)[1:]] if cik else []
        if earlier:
            notes.append("predecessor_ciks=" + "|".join(earlier))
        row["notes"] = ";".join(notes)
    for t in BENCHMARKS:
        rows.append(dict(label=t, base_ticker=t, status="benchmark", reason="ETF, no issuer fundamentals"))

    labels = [r for r in rows if r["status"] != "benchmark"]
    verified_rows = [r for r in labels if r["status"].startswith("verified")]
    member = sum(r["member_sessions"] for r in labels)
    summary = dict(
        universe=dict(start=START.isoformat(), end=inputs["end"].isoformat(), labels=len(labels)),
        status=dict(sorted(collections.Counter(r["status"] for r in labels).items())),
        method=dict(sorted(collections.Counter(r["method"] for r in verified_rows).items())),
        reasons=dict(sorted(collections.Counter(r["reason"] for r in labels if r["reason"]).items())),
        verified_label_share=len(verified_rows) / len(labels),
        verified_member_session_share=sum(r["member_sessions"] for r in verified_rows) / member if member else None,
        priced_member_session_share=sum(r["member_sessions_priced"] for r in labels) / member if member else None,
        unverified=[dict(label=r["label"], status=r["status"], reason=r["reason"]) for r in labels
                    if not r["status"].startswith("verified")],
        acceptance=dict(periodic_accessions=totals[1], with_acceptance_time=totals[0],
                        share=totals[0] / totals[1] if totals[1] else None, required_share=0.95),
        acceptance_cross_check=cross,
        sectors=dict(fsds_quarters=len(sub_files), fsds_unavailable_quarters=unavailable_quarters(roots.get("fsds")),
                     ciks_with_history=len(has_history & set(mapped)),
                     ciks_current_sic_fallback=len((current - has_history) & set(mapped)),
                     ciks_without_sic=len(set(mapped) - has_history - current)),
        successor_pairs=dict(sorted(collections.Counter(r["status"] for r in resolved).items())),
        successor_pairs_sha256=digest(Path(links_path)),
        mapped_ciks=len(mapped),
        inputs={k: dict(snapshot=v.name, manifest_sha256=digest(v / "manifest.json")) for k, v in sorted(roots.items())},
        overrides_sha256=digest(Path(overrides_path)))

    out.mkdir(parents=True)
    parquet(out / "acceptance.parquet", [("cik", "VARCHAR"), ("accession", "VARCHAR"), ("form", "VARCHAR"), ("filed", "DATE"),
                                         ("acceptance_datetime_et", "TIMESTAMP"), ("source", "VARCHAR")], acceptance)
    parquet(out / "sector_events.parquet", [("cik", "VARCHAR"), ("effective", "TIMESTAMP"), ("accession", "VARCHAR"),
                                            ("sic", "INTEGER"), ("ff5", "VARCHAR"), ("ff12", "VARCHAR"), ("source", "VARCHAR")], sectors)
    columns = sorted({k for r in sub.values() for k in r})
    if columns:
        parquet(out / "fsds_sub.parquet", [(k, "VARCHAR") for k in columns], list(sub.values()))
    parquet(out / "successor_links.parquet", [("successor_cik", "VARCHAR"), ("predecessor_cik", "VARCHAR"),
                                              ("succession_date", "DATE")],
            [r for r in resolved if r["status"] == "linked"])
    write_csv(results / (name + ".csv"), MASTER_FIELDS, rows)
    write_csv(results / "successor_links.csv", LINK_FIELDS, resolved)
    (results / (name + "_summary.json")).write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("data/derived/security-master-v1"))
    p.add_argument("--results", type=Path, default=Path("results/independent-audit/coverage"))
    p.add_argument("--name", default="security_master_v1", help="base name of the result files")
    p.add_argument("--pre-sec", action="store_true", help="write only the label and price coverage, without SEC data")
    a = p.parse_args()
    if a.pre_sec:
        inputs = local_inputs(a.data_root)
        rows = label_table(inputs, a.data_root / "normalized/sp500-v1/daily_prices_sp500.parquet")
        write_csv(a.results / "universe_labels_v1.csv", LABEL_FIELDS, rows)
        print(len(rows), "labels")
        return
    summary = build(a.data_root, a.out, a.results, name=a.name)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("unverified", "inputs")}, indent=2))


if __name__ == "__main__":
    main()
