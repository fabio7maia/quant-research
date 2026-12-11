"""Verify a raw snapshot and create source-separated Parquet tables.

Never uploads data. No ticker-to-security identity inference; normalized tickers
remain provider identifiers. Run from repo root: python -m ingestion.normalize ...
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
from zoneinfo import ZoneInfo
import duckdb
from ingestion.download import read_json
from ingestion.academic import historical_rows, sic_rows, academic_rows

VERSION = "1.3"
# Frozen allowlist for SEC facts: the tags the engines read plus the QARP tags of dossier section 12.
EXTRA_TAGS = [
    "Liabilities", "StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
    "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligationsNoncurrent", "DebtCurrent",
    "LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "ShortTermBorrowings",
    "ShortTermDebtCurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations",
    "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
]

# Factor discovery (allowlist "fd-v1"): the audit tags plus the tags of the pre-registered factor formulas.
FD_TAGS = {("us-gaap", t) for t in (
    "NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax", "GrossProfit", "CostOfRevenue",
    "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "OperatingIncomeLoss", "NetIncomeLoss", "ProfitLoss",
    "NetIncomeLossAvailableToCommonStockholdersBasic", "Assets", "Liabilities", "LiabilitiesCurrent",
    "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "PreferredStockValue", "MinorityInterest", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations",
    "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
    "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
    "EarningsPerShareBasic", "EarningsPerShareDiluted", "WeightedAverageNumberOfSharesOutstandingBasic",
    "WeightedAverageNumberOfDilutedSharesOutstanding")} | {
    ("dei", "EntityCommonStockSharesOutstanding"), ("dei", "EntityPublicFloat")}
FD_UNITS = ("USD", "shares", "USD/shares")
ALLOWLISTS = ("audit", "fd-v1")

def allowed_tags(name="audit"):
    from factors.engine import TAGS  # imported late: factors.engine imports this module
    audit = {("us-gaap", t) for ts in TAGS.values() for t in ts} | {("us-gaap", t) for t in EXTRA_TAGS} | {("dei", "EntityCommonStockSharesOutstanding")}
    if name not in ALLOWLISTS:
        raise ValueError("Unknown allowlist: " + name)
    return audit | FD_TAGS if name == "fd-v1" else audit

def sec_name(path, kind):
    """CIK encoded in a SEC file name, checked against its content by the caller."""
    return path.name.removesuffix(".gz").removesuffix("-" + kind + ".json")
COHORT = "DLTR MA EXPE NRG GL YUM ZBH WY JBL AON A BBWI PM PEG APH FAST SYK FSLR MKC TSN HAS CRM MMM DG BEN NBR PNR EBAY GE WU VIAV CAG OKE GIS".split()
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def verified(raw):
    raw = raw.resolve()
    manifest = json.loads((raw / "manifest.json").read_text())
    if manifest.get("status") not in {"reconstructed", "original_preserved"} or not manifest.get("snapshot_id"):
        raise ValueError("Invalid source manifest")
    entries = {}
    for entry in manifest["files"]:
        name = entry["path"]
        p = (raw / name).resolve()
        if not p.is_relative_to(raw) or name in entries or not p.is_file():
            raise ValueError("Unsafe, duplicate or missing manifest path: " + name)
        if p.stat().st_size != entry["bytes"] or digest(p) != entry["sha256"]:
            raise ValueError("Checksum/size mismatch: " + name)
        entries[name] = p
    if not entries:
        raise ValueError("Empty manifest")
    actual = {p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()}
    if actual != set(entries) | {"manifest.json"}:
        raise ValueError("Unmanifested or partial files in raw snapshot")
    return manifest, entries

def finite(v):
    if v is None:
        return None
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise ValueError("Non-numeric/non-finite data")
    return v

def yahoo_rows(path):
    obj = json.loads(path.read_text())["chart"]
    if obj.get("error") or len(obj.get("result") or []) != 1:
        raise ValueError("Yahoo error or missing result: " + str(path))
    data = obj["result"][0]
    meta = data["meta"]
    symbol = meta["symbol"]
    if symbol.upper() != path.stem.upper():
        raise ValueError("Unexpected returned ticker: " + symbol)
    # US daily bars use exchange-local session dates. Reject other time zones.
    if meta.get("exchangeTimezoneName") not in {"America/New_York", "US/Eastern"}:
        raise ValueError("Unsupported exchange timezone: " + str(meta.get("exchangeTimezoneName")))
    timestamps = data["timestamp"]
    q = data["indicators"]["quote"][0]
    adj = data["indicators"]["adjclose"][0]["adjclose"]
    arrays = [q[k] for k in ("open", "high", "low", "close", "volume")] + [adj]
    if not timestamps or any(len(a) != len(timestamps) for a in arrays):
        raise ValueError("Empty or misaligned Yahoo arrays")
    for ts, op, hi, lo, cl, volume, ac in zip(timestamps, *arrays):
        session = dt.datetime.fromtimestamp(ts, UTC).astimezone(NY).date().isoformat()
        yield dict(symbol=symbol, session_date=session, open=finite(op), high=finite(hi), low=finite(lo),
                   close=finite(cl), volume=finite(volume), adjusted_close=finite(ac),
                   currency=meta.get("currency"), source="yahoo", close_basis="provider_split_adjusted",
                   source_file=path.name)

def yahoo_actions(path):
    data = json.loads(path.read_text())["chart"]["result"][0]
    for kind in ("splits", "dividends"):
        for event in data.get("events", {}).get(kind, {}).values():
            ts = event["date"]
            day = dt.datetime.fromtimestamp(ts, UTC).astimezone(NY).date().isoformat()
            ratio = None
            if kind == "splits":
                ratio = finite(event["numerator"]) / finite(event["denominator"])
            yield dict(symbol=data["meta"]["symbol"], effective_date=day, action_type=kind,
                       ratio=ratio, amount=finite(event.get("amount")), source_file=path.name)

def sec_rows(path, allow=None, stats=None, units=None):
    """Facts of one company. With an allowlist (and units), the rest is dropped and counted in stats."""
    data = read_json(path)
    cik = str(data["cik"]).zfill(10)
    if sec_name(path, "facts") != cik:
        raise ValueError("CIK filename mismatch")
    for taxonomy, tags in data["facts"].items():
        for tag, concept in tags.items():
            keep = allow is None or (taxonomy, tag) in allow
            for unit, observations in concept["units"].items():
                kept = keep and (units is None or unit in units)
                for x in observations:
                    if stats is not None and x.get("accn"):
                        stats["accessions"].add((cik, x["accn"], x.get("form"), x.get("filed")))
                    if not kept:
                        stats["dropped_facts"] += 1
                        stats["dropped_tags"].add((taxonomy, tag))
                        continue
                    if not x.get("end") or not x.get("filed") or not x.get("accn"):
                        raise ValueError("SEC fact missing period, filing date or accession")
                    yield dict(cik=cik, taxonomy=taxonomy, tag=tag, unit=unit,
                               period_start=x.get("start"), period_end=x["end"], filed_date=x["filed"],
                               accession=x["accn"], form=x.get("form"), fiscal_year=x.get("fy"),
                               fiscal_period=x.get("fp"), frame=x.get("frame"),
                               value=finite(x["val"]), source_file=path.name)

def sec_identity(path):
    data = read_json(path)
    cik = str(data["cik"]).zfill(10)
    if sec_name(path, "submissions") != cik:
        raise ValueError("CIK filename mismatch")
    yield dict(cik=cik, company_name=data.get("name"), sic=str(data.get("sic") or ""),
               sic_description=data.get("sicDescription"), tickers=json.dumps(data.get("tickers", [])),
               classification_basis="current_submission_not_historical", source_file=path.name)

def impossible(row):
    """A filing cannot report a period that ends after its own filing date (filer context typo)."""
    return row["period_end"] > row["filed_date"]

def sec_tables(con, out, paths, allowlist="audit"):
    """Stream one company at a time: allowlisted facts and every accession seen.

    Impossible facts are not usable as known-at-date values. They are kept, unchanged, in
    sec_quarantined_facts so that nothing disappears silently.
    """
    stats = {"accessions": set(), "dropped_facts": 0, "dropped_tags": set()}
    allow = allowed_tags(allowlist)
    units = FD_UNITS if allowlist == "fd-v1" else None
    schema = SCHEMAS["fundamental_facts_sec"]
    columns = "{" + ",".join(literal(k)+":"+literal(v) for k,v in schema.items()) + "}"
    con.execute("CREATE TABLE facts (" + ",".join(ident(k)+" "+v for k,v in schema.items()) + ")")
    stage = out / "facts.ndjson"
    count = 0
    quarantined = []
    for p in sorted(paths):
        rows = 0
        with stage.open("w", encoding="utf-8") as f:
            for row in sec_rows(p, allow, stats, units):
                if impossible(row):
                    quarantined.append(row)
                    continue
                f.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
                rows += 1
        if rows:
            con.execute(f"INSERT INTO facts SELECT * FROM read_json({literal(stage)}, format='newline_delimited', columns={columns})")
        stage.unlink()
        count += rows
    con.execute(f"COPY facts TO {literal(out / 'fundamental_facts_sec.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.execute("DROP TABLE facts")
    accessions = sorted(stats["accessions"], key=lambda a: (a[0], a[1], a[2] or "", a[3] or ""))
    con.execute("CREATE TABLE accessions (cik VARCHAR, accession VARCHAR, form VARCHAR, filed DATE)")
    if accessions:
        con.executemany("INSERT INTO accessions VALUES (?,?,?,?)", accessions)
    con.execute(f"COPY accessions TO {literal(out / 'sec_accessions.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.execute("DROP TABLE accessions")
    counts = {"fundamental_facts_sec": count, "sec_accessions": len(accessions)}
    if quarantined:
        con.execute("CREATE TABLE quarantine (" + ",".join(ident(k)+" "+v for k,v in schema.items()) + ")")
        con.executemany("INSERT INTO quarantine VALUES (" + ",".join("?" * len(schema)) + ")", [[r[k] for k in schema] for r in quarantined])
        con.execute(f"COPY quarantine TO {literal(out / 'sec_quarantined_facts.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)")
        con.execute("DROP TABLE quarantine")
        counts["sec_quarantined_facts"] = len(quarantined)
    dropped = {"kept_facts": count, "dropped_facts": stats["dropped_facts"], "dropped_distinct_tags": len(stats["dropped_tags"])}
    return counts, dropped

def ident(name):
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", name):
        raise ValueError("Unsafe SQL identifier")
    return '"' + name + '"'

def literal(s):
    return "'" + str(s).replace("'", "''") + "'"

SCHEMAS = {
    "historical_indices": {"symbol":"VARCHAR","session_date":"DATE","close":"DOUBLE","source_file":"VARCHAR","price_basis":"VARCHAR"},
    "sic_industry_ranges": {"taxonomy":"VARCHAR","group_code":"VARCHAR","sic_start":"INTEGER","sic_end":"INTEGER","source_file":"VARCHAR"},
    "academic_monthly_returns": {"dataset":"VARCHAR","month":"DATE","series":"VARCHAR","return_decimal":"DOUBLE","source_file":"VARCHAR","weighting":"VARCHAR"},
    "daily_prices_yahoo": {"symbol":"VARCHAR","session_date":"DATE","open":"DOUBLE","high":"DOUBLE","low":"DOUBLE",
                           "close":"DOUBLE","volume":"DOUBLE","adjusted_close":"DOUBLE","currency":"VARCHAR",
                           "source":"VARCHAR","close_basis":"VARCHAR","source_file":"VARCHAR"},
    "corporate_actions_yahoo": {"symbol":"VARCHAR","effective_date":"DATE","action_type":"VARCHAR","ratio":"DOUBLE",
                                "amount":"DOUBLE","source_file":"VARCHAR"},
    "fundamental_facts_sec": {"cik":"VARCHAR","taxonomy":"VARCHAR","tag":"VARCHAR","unit":"VARCHAR","period_start":"DATE",
                              "period_end":"DATE","filed_date":"DATE","accession":"VARCHAR","form":"VARCHAR",
                              "fiscal_year":"INTEGER","fiscal_period":"VARCHAR","frame":"VARCHAR","value":"DOUBLE","source_file":"VARCHAR"},
    "identity_sec_current": {"cik":"VARCHAR","company_name":"VARCHAR","sic":"VARCHAR","sic_description":"VARCHAR",
                             "tickers":"VARCHAR","classification_basis":"VARCHAR","source_file":"VARCHAR"},
}

def parquet_rows(con, out, table, paths, parser):
    schema = SCHEMAS[table]
    stage = out / (table + ".ndjson")
    count = 0
    with stage.open("w", encoding="utf-8") as f:
        for p in sorted(paths):
            for row in parser(p):
                f.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
                count += 1
    dest = out / (table + ".parquet")
    if count:
        columns = "{" + ",".join(literal(k)+":"+literal(v) for k,v in schema.items()) + "}"
        query = f"SELECT * FROM read_json({literal(stage)}, format='newline_delimited', columns={columns})"
    else:
        query = "SELECT " + ",".join(f"CAST(NULL AS {v}) AS {ident(k)}" for k,v in schema.items()) + " WHERE FALSE"
    con.execute(f"COPY ({query}) TO {literal(dest)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    stage.unlink()
    return count

def import_table(con, out, table, path, required, parquet=True):
    # Preserve upstream schema and rows. No silent casts or adjusted-price merging.
    source = f"read_parquet({literal(path)})" if parquet else f"read_csv_auto({literal(path)}, header=true, sample_size=-1)"
    cols = {x[0] for x in con.execute(f"DESCRIBE SELECT * FROM {source}").fetchall()}
    if not set(required) <= cols:
        raise ValueError(f"{table}: missing columns {set(required)-cols}")
    dest = out / (table + ".parquet")
    con.execute(f"COPY (SELECT * FROM {source}) TO {literal(dest)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    return con.execute(f"SELECT count(*) FROM read_parquet({literal(dest)})").fetchone()[0]

def link_table(con, out, table, path, required):
    """Large upstream Parquet used as is: hard link instead of a second copy."""
    source = f"read_parquet({literal(path)})"
    cols = {x[0] for x in con.execute(f"DESCRIBE SELECT * FROM {source}").fetchall()}
    if not set(required) <= cols:
        raise ValueError(f"{table}: missing columns {set(required)-cols}")
    dest = out / (table + ".parquet")
    os.link(path, dest)
    return con.execute(f"SELECT count(*) FROM read_parquet({literal(dest)})").fetchone()[0]

def check_core(entries):
    required = {f"yahoo/{s}.json" for s in COHORT+["SPY","QQQ"]}
    tickers = "sec/tickers.json.gz" if "sec/tickers.json.gz" in entries else "sec/tickers.json"
    required |= {tickers,"sp500/membership_intervals.parquet","sp500/no_trade_days.csv","sp500/exit_gaps.csv","french/Siccodes5.zip","french/Siccodes12.zip"}
    if not required <= entries.keys():
        raise ValueError("Missing core inputs: "+", ".join(sorted(required-entries.keys())))
    mapping = {x["ticker"]:str(x["cik_str"]).zfill(10) for x in read_json(entries[tickers]).values()}
    for t in COHORT:
        if t not in mapping:
            raise ValueError("Missing current ticker/CIK mapping: "+t)
        for k in ("facts","submissions"):
            if not {f"sec/{mapping[t]}-{k}.json", f"sec/{mapping[t]}-{k}.json.gz"} & entries.keys():
                raise ValueError(f"Missing SEC {k} for {t}")

def normalize(raw, destination, profile="core", allowlist="audit"):
    raw=Path(raw); destination=Path(destination)
    manifest, entries=verified(raw)
    if profile=="core":
        check_core(entries)
    if destination.exists():
        raise FileExistsError("Refusing to overwrite snapshot: "+str(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".normalize-",dir=destination.parent))
    con=duckdb.connect()
    try:
        counts={}
        dropped=None
        facts=[p for k,p in entries.items() if k.startswith("sec/") and k.removesuffix(".gz").endswith("-facts.json")]
        if facts:
            table_counts,dropped=sec_tables(con,stage,facts,allowlist)
            if allowlist!="audit": dropped=dict(dropped,allowlist=allowlist,units=list(FD_UNITS))
            counts.update(table_counts)
        inputs=[("daily_prices_yahoo",[p for k,p in entries.items() if k.startswith("yahoo/") and k.endswith(".json")],yahoo_rows),
                ("corporate_actions_yahoo",[p for k,p in entries.items() if k.startswith("yahoo/") and k.endswith(".json")],yahoo_actions),
                ("identity_sec_current",[p for k,p in entries.items() if k.startswith("sec/") and k.removesuffix(".gz").endswith("-submissions.json")],sec_identity),
                ("historical_indices",[p for k,p in entries.items() if k in {"indices/DJA.csv","indices/SP500.csv"}],historical_rows),
                ("sic_industry_ranges",[p for k,p in entries.items() if k in {"french/Siccodes5.zip","french/Siccodes12.zip"}],sic_rows),
                ("academic_monthly_returns",[p for k,p in entries.items() if k.startswith("french/") and (p.name.startswith("6_Portfolios_") or p.name.startswith("F-F_"))],academic_rows)]
        for table,paths,parser in inputs:
            if paths: counts[table]=parquet_rows(con,stage,table,paths,parser)
        for name,table,cols,is_parquet in [
            ("prices.parquet","daily_prices_sp500",["date","ticker","adj_close"],True),
            ("membership_intervals.parquet","universe_membership_sp500",["ticker","start","end"],True),
            ("no_trade_days.csv","no_trade_days_sp500",["ticker","date","kind"],False),
            ("exit_gaps.csv","exit_gaps_sp500",["ticker","removed","last_trade","next_trade"],False)]:
            k="sp500/"+name
            if k not in entries: continue
            if profile=="sp500" and name=="prices.parquet":
                counts[table]=link_table(con,stage,table,entries[k],cols+["close","dividends","stock_splits","source"])
            else:
                counts[table]=import_table(con,stage,table,entries[k],cols,is_parquet)
        if not counts:
            raise ValueError("No supported normalized inputs")
        artifacts=[]
        for p in sorted(stage.glob("*.parquet")):
            artifacts.append({"path":p.name,"sha256":digest(p),"bytes":p.stat().st_size,"rows":counts[p.stem]})
        report={"schema_version":VERSION,"snapshot_id":manifest["snapshot_id"],"profile":profile,
                "status":"normalized_unvalidated","raw_manifest_sha256":digest(raw/"manifest.json"),
                "raw_status":manifest["status"],"duckdb_version":duckdb.__version__,"artifacts":artifacts,
                "end_exclusive":manifest.get("end_exclusive"),"sec_tag_allowlist":dropped,
                "not_normalized":[k for k in entries if k.startswith(("alpaca/","sp500-meta/","sp500-repo/")) or k.removesuffix(".gz")=="sec/tickers.json"
                                  or k.endswith((".txt","members.parquet","renames.csv","recycled_tickers.csv","dropped_placeholders.csv"))]}
        (stage/"manifest.json").write_text(json.dumps(report,indent=2)+"\n")
        stage.rename(destination)
        return report
    finally:
        con.close()
        if stage.exists(): shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--profile",choices=["core","partial","sp500"],default="core")
    p.add_argument("--allowlist",choices=ALLOWLISTS,default="audit",help="SEC tag allowlist")
    a=p.parse_args()
    print(json.dumps(normalize(a.raw,a.out,a.profile,a.allowlist),indent=2))
if __name__=="__main__":
    main()
