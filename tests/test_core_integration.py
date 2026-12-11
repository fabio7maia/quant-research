"""Synthetic full-core integration, no external data, no performance claim."""
import calendar
import datetime as dt
import json
import math
from pathlib import Path
import tempfile
import unittest
import zipfile
import duckdb
from ingestion.normalize import COHORT, digest, normalize
from ingestion.validate import validate
from factors.engine import Data
from strategies.ranking import SUPPORTED
from backtesting.engine import run, metrics
from validation.robustness import summarize
from backtesting.run import run_protocol
from validation.parity import protocol_report
from validation.legacy_diagnostics import variant_table

class CoreIntegration(unittest.TestCase):
    def test_complete_synthetic_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); raw=root/"raw"; raw.mkdir()
            entries=[]
            def register(p):
                entries.append(dict(path=p.relative_to(raw).as_posix(),source_id="synthetic",url="https://example.invalid/fixture",sha256=digest(p),bytes=p.stat().st_size,retrieved_at="2026-12-10T00:00:00Z",redistribution="cleared"))
            def write(name,obj):
                p=raw/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(json.dumps(obj));register(p)
            days=[];d=dt.date(2009,1,2)
            while d<=dt.date(2026,11,30):
                if d.weekday()<5: days.append(d)
                d+=dt.timedelta(days=1)
            timestamps=[int(dt.datetime.combine(d,dt.time(17),dt.timezone.utc).timestamp()) for d in days]
            for i,t in enumerate(COHORT+["SPY","QQQ"]):
                prices=[round(40*(1+.00005*(i+1))**j*(1+.015*math.sin(j/20+i)),6) for j in range(len(days))]
                write("yahoo/"+t+".json",{"chart":{"error":None,"result":[{"meta":{"symbol":t,"exchangeTimezoneName":"America/New_York","currency":"USD"},"timestamp":timestamps,"indicators":{"quote":[{"open":prices,"high":[x*1.01 for x in prices],"low":[x*.99 for x in prices],"close":prices,"volume":[1000]*len(prices)}],"adjclose":[{"adjclose":prices}]}}]}})
            mapping={}
            for i,t in enumerate(COHORT,1):
                cik=str(i).zfill(10);mapping[str(i)]={"ticker":t,"cik_str":i}
                facts={}
                def fact(tag,val,end,start=None):
                    rec={"end":str(end),"val":val,"filed":str(end+dt.timedelta(days=25)),"accn":f"{cik}-{end.year}-{end.month:02d}","form":"10-K" if end.month==12 else "10-Q"}
                    if start is not None: rec["start"]=str(start)
                    facts.setdefault(tag,{"units":{"USD":[]}})["units"]["USD"].append(rec)
                for year in range(2009,2027):
                    for q in range(1,5):
                        month=q*3; end=dt.date(year,month,calendar.monthrange(year,month)[1]);start=dt.date(year,month-2,1)
                        fact("Assets",1000+i*10,end)
                        fact("LiabilitiesCurrent",100,end)
                        fact("CashAndCashEquivalentsAtCarryingValue",50,end)
                        # Standalone quarter values; Q4 annual observation distinct.
                        fact("NetCashProvidedByUsedInOperatingActivities",30+i+(year-2021)*i*.2,end,start)
                    fy=dt.date(year,12,31); ys=dt.date(year,1,1)
                    fact("OperatingIncomeLoss",80+i,fy,ys)
                    fact("NetIncomeLoss",60+i,fy,ys)
                    fact("NetCashProvidedByUsedInOperatingActivities",4*(30+i+(year-2021)*i*.2),fy,ys)
                    fact("RevenueFromContractWithCustomerExcludingAssessedTax",(500+i)*(1+.03+i*.001)**(year-2021),fy,ys)
                write(f"sec/{cik}-facts.json",{"cik":i,"facts":{"us-gaap":facts}})
                write(f"sec/{cik}-submissions.json",{"cik":cik,"name":"Synthetic","sic":"1234","tickers":[t]})
            write("sec/tickers.json",mapping)
            sp=raw/"sp500";sp.mkdir()
            c=duckdb.connect()
            c.execute('CREATE TABLE membership(ticker VARCHAR,start DATE,"end" DATE)')
            c.executemany("INSERT INTO membership VALUES (?,DATE '2000-01-01',NULL)",[(t,) for t in COHORT])
            c.execute("COPY membership TO ? (FORMAT PARQUET)",[str(sp/"membership_intervals.parquet")])
            c.close();register(sp/"membership_intervals.parquet")
            for name,body in [("no_trade_days.csv","ticker,date,kind\n"),("exit_gaps.csv","ticker,removed,last_trade,next_trade\n")]:
                p=sp/name;p.write_text(body);register(p)
            fr=raw/"french";fr.mkdir()
            for n in (5,12):
                p=fr/f"Siccodes{n}.zip"
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("source.txt"," 1 Cnsmr Synthetic\n          0100-9999\n")
                register(p)
            (raw/"manifest.json").write_text(json.dumps(dict(snapshot_id="synthetic",status="reconstructed",end_exclusive="2026-12-01",files=entries)))
            norm=root/"normalized"; report=root/"report.json"
            normalize(raw,norm,"core")
            result=validate(norm,report)
            self.assertEqual(result["errors"],[])
            data=Data(raw,norm,report)
            start=dt.date(2025,1,1);end=dt.date(2025,12,31)
            signals=data.signals(start,end)
            self.assertEqual(len(signals),12)
            self.assertTrue(all(len(x["blocks"])==34 for x in signals.values()))
            for k in SUPPORTED:
                with self.subTest(strategy=k):
                    r=run(data,signals,k,start,end)
                    m=metrics(r)
                    self.assertTrue(math.isfinite(m["final_nav"]))
                    self.assertGreater(m["final_nav"],0)
                    self.assertEqual(m["missing_position_days"],0)
                    self.assertGreater(len(r["decisions"]),0)
            # Run the complete robustness suite on synthetic inputs with small trial counts.
            report=summarize(data,signals,start,end,"S01",random_trials=5,bootstrap_trials=20,seed=12)
            self.assertEqual(len(report["costs"]),4)
            self.assertEqual(len(report["sizes"]),3)
            self.assertEqual(len(report["frequencies"]),4)
            self.assertEqual(len(report["calendar_phases"]),6)
            self.assertEqual(len(report["random_control"]["trials"]),5)
            self.assertEqual(len(report["bootstrap"]["SPY"]),2)
            self.assertEqual(report["baseline"],metrics(run(data,signals,"S01",start,end)))
            ensemble=summarize(data,signals,start,end,"S04",random_trials=5,bootstrap_trials=20,seed=12)
            self.assertIsNone(ensemble["random_control"])
            self.assertEqual(len(ensemble["costs"]),4)
            self.protocol(data,root)
    def protocol(self,data,root):
        """The frozen-protocol run, its parity report and the variant table, on synthetic data."""
        manifest=run_protocol(data,root/"legacy",commit="0"*40,non_reproducible=True)
        self.assertEqual(manifest["end"],dt.date(2026,11,30))
        self.assertEqual(manifest["coverage"]["signals"],167)
        report=protocol_report(root/"legacy/run.json")
        refs=report["rows"]
        self.assertEqual(len(refs),len(Path("results/independent-audit/frozen/checkpoints-v1.csv").read_text().splitlines())-1)
        missing={r["reason"] for r in refs if r["status"]=="not_computed"}
        self.assertNotIn("no run for this configuration",missing)
        self.assertEqual(set(report["strategies"]),set(SUPPORTED)|{"S09"})
        self.assertTrue(all("reproduced" in report["strategies"][k] for k in SUPPORTED))
        # S08 is run with v6 eligibility, with v7 kept as the V9 sensitivity.
        profiles={r["profile"] for r in manifest["results"] if r["strategy"]=="S08" and r["window"]=="R"}
        self.assertEqual(profiles,{"v6","v7"})
        table,_=variant_table(data,["S01","S08","SPY"])
        self.assertEqual(table["SPY"]["variants"]["V1"]["status"],"not_applicable")
        self.assertEqual(table["S01"]["variants"]["V9"]["status"],"not_applicable")
        for variant in ("V1","V2","V3","V4","V5","V6","V7","V8","V10"):
            self.assertIn("cagr_pct",table["S01"]["variants"][variant],variant)
        self.assertIn("cagr_pct",table["S08"]["variants"]["V9"])
if __name__=="__main__": unittest.main()
