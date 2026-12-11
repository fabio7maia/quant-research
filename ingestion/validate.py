"""Validate normalized snapshots; emit a separate report, never mutate data."""
import argparse
import datetime as dt
import json
from pathlib import Path
import duckdb
from ingestion.normalize import digest, literal, COHORT

def validate(root, report_path):
    root=Path(root); report_path=Path(report_path)
    if report_path.exists():
        raise FileExistsError("Refusing to overwrite validation report")
    m=json.loads((root/"manifest.json").read_text())
    con=duckdb.connect()
    errors=[]; warnings=[]; coverage={}
    tables={}
    for a in m["artifacts"]:
        name=a["path"]; p=(root/name).resolve()
        if not p.is_relative_to(root.resolve()) or p.name!=name or name in tables:
            raise ValueError("Invalid artifact path")
        if p.stat().st_size!=a["bytes"] or digest(p)!=a["sha256"]:
            raise ValueError("Artifact checksum mismatch: "+name)
        tables[name]=f"read_parquet({literal(p)})"
        actual=con.execute(f"SELECT count(*) FROM {tables[name]}").fetchone()[0]
        if actual!=a["rows"]: errors.append(f"{name}: row count mismatch")
    def count(label,sql,warning=False):
        n=con.execute(sql).fetchone()[0]
        if n: (warnings if warning else errors).append({"check":label,"count":n})
    def table(name): return tables.get(name+".parquet")
    end=None
    if m.get("end_exclusive"):
        end=(dt.date.fromisoformat(m["end_exclusive"])-dt.timedelta(days=1)).isoformat()
        coverage["end"]=end
    elif m["profile"] in ("core","sp500"):
        errors.append("Snapshot manifest records no END date")
    y=table("daily_prices_yahoo")
    if y:
        count("duplicate Yahoo symbol/session",f"SELECT count(*) FROM (SELECT symbol,session_date FROM {y} GROUP BY ALL HAVING count(*)>1)")
        count("invalid Yahoo dates/prices/volume",f"SELECT count(*) FROM {y} WHERE session_date IS NULL OR symbol IS NULL OR (close IS NOT NULL AND close<=0) OR (adjusted_close IS NOT NULL AND adjusted_close<=0) OR volume<0 OR high<low OR open>high OR open<low OR close>high OR close<low")
        count("Yahoo null close/adjusted close; no imputation",f"SELECT count(*) FROM {y} WHERE close IS NULL OR adjusted_close IS NULL",True)
        coverage["yahoo"]=con.execute(f"SELECT symbol,min(session_date)::VARCHAR,max(session_date)::VARCHAR,count(*),count(adjusted_close) FROM {y} GROUP BY symbol ORDER BY symbol").fetchall()
        if m["profile"]=="core":
            absent=set(COHORT+["SPY","QQQ"])-{r[0] for r in coverage["yahoo"]}
            if absent: errors.append("Missing core price series: "+",".join(sorted(absent)))
            count("SPY/QQQ session mismatch",f"SELECT count(*) FROM (SELECT session_date FROM {y} WHERE symbol IN ('SPY','QQQ') AND adjusted_close IS NOT NULL GROUP BY session_date HAVING count(DISTINCT symbol)<>2)")
            # A core pass asserts minimum date coverage, not historical identity.
            for symbol,start,last,rows,usable in coverage["yahoo"]:
                if symbol in {"SPY","QQQ"} and (start>"2009-01-05" or (end is not None and last!=end) or usable<4400):
                    errors.append("Insufficient benchmark date coverage: "+symbol)
            coverage["missing_vs_benchmark"]=con.execute(f"""WITH b AS (SELECT DISTINCT session_date FROM {y} WHERE symbol='SPY' AND adjusted_close IS NOT NULL),
                s AS (SELECT symbol,min(session_date) lo,max(session_date) hi FROM {y} GROUP BY symbol)
                SELECT s.symbol,count(*) FROM s JOIN b ON b.session_date BETWEEN s.lo AND s.hi
                LEFT JOIN {y} p ON p.symbol=s.symbol AND p.session_date=b.session_date AND p.adjusted_close IS NOT NULL
                WHERE p.symbol IS NULL GROUP BY s.symbol ORDER BY s.symbol""").fetchall()
            if coverage["missing_vs_benchmark"]: warnings.append("Some sessions missing inside symbol coverage; review halts and source gaps.")
    s=table("fundamental_facts_sec")
    if s:
        count("invalid SEC period or filing date",f"SELECT count(*) FROM {s} WHERE cik IS NULL OR tag IS NULL OR unit IS NULL OR accession IS NULL OR period_end IS NULL OR filed_date IS NULL OR filed_date<period_end OR period_start>period_end OR value IS NULL OR NOT isfinite(value)")
        count("SEC conflicting facts; retain for review, no arbitrary resolution",f"""SELECT count(*) FROM (
            SELECT cik,taxonomy,tag,unit,period_start,period_end,accession,filed_date,form,frame
            FROM {s} GROUP BY ALL HAVING count(DISTINCT value)>1)""",True)
        coverage["sec"]=con.execute(f"SELECT cik,count(*),min(filed_date)::VARCHAR,max(filed_date)::VARCHAR FROM {s} GROUP BY cik ORDER BY cik").fetchall()
        warnings.append("SEC facts are filing-date-aware, not filing-time-aware; same-day disclosures require a lag in corrected backtests.")
    held=table("sec_quarantined_facts")
    if held:
        count("quarantined SEC fact that is not dated after its filing",f"SELECT count(*) FROM {held} WHERE filed_date IS NULL OR period_end IS NULL OR period_end<=filed_date")
        count("SEC facts quarantined: period ends after the filing date; not usable, kept for review",f"SELECT count(*) FROM {held}",True)
        coverage["sec_quarantined"]=con.execute(f"SELECT cik,tag,period_end::VARCHAR,filed_date::VARCHAR,accession,form FROM {held} ORDER BY ALL").fetchall()
    i=table("identity_sec_current")
    if i:
        count("duplicate current CIK records",f"SELECT count(*) FROM (SELECT cik FROM {i} GROUP BY cik HAVING count(*)>1)")
        if s: count("facts without corresponding current SEC identity",f"SELECT count(*) FROM (SELECT DISTINCT cik FROM {s} EXCEPT SELECT cik FROM {i})")
        warnings.append("Current ticker/CIK and SIC mapping is not a historical security master.")
    u=table("universe_membership_sp500")
    if u:
        count("invalid membership interval",f'SELECT count(*) FROM {u} WHERE ticker IS NULL OR CAST(start AS DATE) IS NULL OR ("end" IS NOT NULL AND CAST("end" AS DATE)<=CAST(start AS DATE))')
        count("overlapping membership intervals",f'''SELECT count(*) FROM (SELECT ticker,CAST(start AS DATE) AS st,
            max(coalesce(CAST("end" AS DATE),DATE '9999-12-31')) OVER (PARTITION BY ticker ORDER BY CAST(start AS DATE),CAST("end" AS DATE) ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_end FROM {u}) WHERE st<prev_end''')
    h=table("daily_prices_sp500")
    if h:
        count("duplicate upstream ticker/date",f"SELECT count(*) FROM (SELECT ticker,date FROM {h} GROUP BY ALL HAVING count(*)>1)")
        count("invalid upstream adjusted close",f"SELECT count(*) FROM {h} WHERE ticker IS NULL OR date IS NULL OR adj_close IS NULL OR adj_close<=0 OR NOT isfinite(adj_close)")
    if h and m["profile"]=="sp500":
        coverage["sp500"]=con.execute(f"SELECT min(date)::VARCHAR,max(date)::VARCHAR,count(*),count(DISTINCT ticker),count(DISTINCT date) FROM {h}").fetchone()
        coverage["sp500_sources"]=con.execute(f"SELECT source,count(*) FROM {h} GROUP BY source ORDER BY source").fetchall()
        coverage["benchmarks"]=con.execute(f"SELECT ticker,min(date)::VARCHAR,max(date)::VARCHAR,count(*) FROM {h} WHERE ticker IN ('SPY','QQQ') GROUP BY ticker ORDER BY ticker").fetchall()
        rows={r[0]:r for r in coverage["benchmarks"]}
        if "SPY" not in rows:
            errors.append("SPY absent from the sp500-data prices: END rule cannot be checked")
        elif end is not None and rows["SPY"][2][:10]<end:
            errors.append("sp500-data SPY ends before END")
        for name in ["universe_membership_sp500","no_trade_days_sp500","exit_gaps_sp500","sic_industry_ranges","academic_monthly_returns"]:
            if not table(name): errors.append("Missing normalized sp500 table: "+name)
    a=table("corporate_actions_yahoo")
    if a:
        count("invalid corporate action",f"SELECT count(*) FROM {a} WHERE effective_date IS NULL OR symbol IS NULL OR (action_type='splits' AND (ratio IS NULL OR ratio<=0)) OR (action_type='dividends' AND (amount IS NULL OR amount<0))")
    hist=table("historical_indices")
    if hist:
        count("duplicate historical index session",f"SELECT count(*) FROM (SELECT symbol,session_date FROM {hist} GROUP BY ALL HAVING count(*)>1)")
        count("invalid historical index close",f"SELECT count(*) FROM {hist} WHERE session_date IS NULL OR close IS NULL OR close<=0 OR NOT isfinite(close)")
        coverage["historical_indices"]=con.execute(f"SELECT symbol,min(session_date)::VARCHAR,max(session_date)::VARCHAR,count(*) FROM {hist} GROUP BY symbol ORDER BY symbol").fetchall()
    sic=table("sic_industry_ranges")
    if sic:
        count("invalid SIC interval",f"SELECT count(*) FROM {sic} WHERE sic_start<0 OR sic_end>9999 OR sic_start>sic_end OR group_code IS NULL")
        count("overlapping SIC intervals within taxonomy",f"SELECT count(*) FROM (SELECT taxonomy,sic_start,max(sic_end) OVER (PARTITION BY taxonomy ORDER BY sic_start,sic_end ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) prev_end FROM {sic}) WHERE sic_start<=prev_end")
        coverage["sic_taxonomies"]=con.execute(f"SELECT taxonomy,count(*),count(DISTINCT group_code) FROM {sic} GROUP BY taxonomy ORDER BY taxonomy").fetchall()
        if m["profile"]=="core" and {r[0] for r in coverage["sic_taxonomies"]}!={"FF5","FF12"}:
            errors.append("Both SIC taxonomies required for core")
    ff=table("academic_monthly_returns")
    if ff:
        count("duplicate monthly factor row",f"SELECT count(*) FROM (SELECT dataset,month,series FROM {ff} GROUP BY ALL HAVING count(*)>1)")
        count("invalid academic observation",f"SELECT count(*) FROM {ff} WHERE month IS NULL OR series IS NULL OR (return_decimal IS NOT NULL AND NOT isfinite(return_decimal))")
        coverage["academic"]=con.execute(f"SELECT dataset,min(month)::VARCHAR,max(month)::VARCHAR,count(*),count(return_decimal) FROM {ff} GROUP BY dataset ORDER BY dataset").fetchall()
    if m["profile"]=="core":
        for name in ["daily_prices_yahoo","fundamental_facts_sec","identity_sec_current","universe_membership_sp500","no_trade_days_sp500","exit_gaps_sp500","sic_industry_ranges"]:
            if not table(name): errors.append("Missing normalized core table: "+name)
    elif m["profile"]=="partial":
        warnings.append("Partial profile: never a full core reconstruction.")
    warnings.append("Data-quality checks do not certify redistribution rights, survivorship-free coverage or strategy replication.")
    result={"snapshot_id":m["snapshot_id"],"profile":m["profile"],"normalized_manifest_sha256":digest(root/"manifest.json"),
            "status":"failed" if errors else "passed_with_warnings" if warnings else "passed",
            "errors":errors,"warnings":warnings,"coverage":coverage}
    report_path.parent.mkdir(parents=True,exist_ok=True)
    with report_path.open("x") as f: json.dump(result,f,indent=2);f.write("\n")
    con.close()
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args(); result=validate(a.snapshot,a.report)
    print(json.dumps(result,indent=2))
    raise SystemExit(1 if result["errors"] else 0)
if __name__=="__main__": main()
