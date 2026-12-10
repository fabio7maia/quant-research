import calendar
import datetime as dt
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import duckdb
from ingestion.normalize import digest
from validation.pit_data import PITData, AUDITS
from validation.independent import split, folds, freeze, holm, centered_test, run_folds
from backtesting.corrected import rebalance, run

D=dt.date.fromisoformat

class IndependentTests(unittest.TestCase):
    def test_exact_fees_and_cash(self):
        target,cash,trade,cost=rebalance(10000.,{},{"A":1.},.001)
        self.assertAlmostEqual(target["A"],10000/1.001)
        self.assertAlmostEqual(cash,0)
        self.assertAlmostEqual(cost,.001*trade)
        target,cash,trade,cost=rebalance(200.,{"A":700.,"B":100.},{"B":.6},.01)
        self.assertAlmostEqual(trade,700+abs(target["B"]-100))
        self.assertAlmostEqual(cash+sum(target.values())+cost,1000)
        self.assertAlmostEqual(cost,.01*trade)
    def test_historical_availability(self):
        records=[(D("2024-01-01"),D("2023-12-20"),True),
                 (D("2024-02-01"),D("2024-02-01"),False)]
        self.assertTrue(PITData.state(records,D("2024-02-01"))[2])
        self.assertFalse(PITData.state(records,D("2024-02-02"))[2])
    def test_freeze_split_and_holm(self):
        ledger={f"id-{i}":i<10 for i in range(60)}
        dev,hold=split(ledger)
        self.assertEqual((dev,hold),split(dict(reversed(list(ledger.items())))))
        self.assertFalse(set(dev)&set(hold))
        self.assertEqual(set(dev)|set(hold),set(ledger))
        self.assertTrue(all(not ledger[x] for x in hold))
        self.assertEqual(len(folds(2013,2025)),10)
        self.assertEqual(holm({"a":.01,"b":.04,"c":.03}),{"a":.03,"c":.06,"b":.06})
        self.assertEqual(centered_test([[0.]*42],100)["p_raw"],1.)
        self.assertAlmostEqual(centered_test([[.001]*42],100)["p_raw"],1/101)
        with self.assertRaises(ValueError): centered_test([[.001]*10],100)
    def test_terminal_zero_and_missing_quote(self):
        dates=[D("2024-01-02"),D("2024-01-03"),D("2024-01-04"),D("2024-01-05")]
        data=SimpleNamespace(days=dates,P={"A":{dates[0]:100,dates[1]:110}},
              terminal={"A":(dates[3],0.)},halts={("A",dates[2])},member=lambda t,d:True)
        s={dates[0]:dict(signal_date=D("2023-12-29"),blocks={"A":[1.]*4},ranks={"CFOGrowth":{"A":1.}},g5={"A":"one"})}
        r=run(data,s,"S01",dates[0],dates[-1])
        self.assertEqual(r["missing_position_days"],1)
        self.assertEqual(r["fills"][-1]["reason"],"terminal_settlement")
        self.assertEqual(r["fills"][-1]["notional"],0.)
        self.assertEqual(r["nav"][-1]["book"],{})
        self.assertAlmostEqual(sum(x["fee"] for x in r["fills"]),sum(x["fees"] for x in r["nav"]))
        data.halts=set()
        with self.assertRaisesRegex(ValueError,"Unexplained missing held price"):
            run(data,s,"S01",dates[0],dates[-1])
    def test_halted_target_not_replaced(self):
        dates=[D("2024-01-02"),D("2024-01-03")]
        data=SimpleNamespace(days=dates,P={"A":{}},terminal={},halts={("A",dates[0])},member=lambda t,d:True)
        s={dates[0]:dict(signal_date=D("2023-12-29"),blocks={"A":[1.]*4},ranks={"CFOGrowth":{"A":1.}},g5={"A":"one"})}
        r=run(data,s,"S01",dates[0],dates[-1])
        self.assertEqual(r["unfilled_orders"],1)
        self.assertEqual(r["fills"],[])
        self.assertEqual(r["nav"][-1]["nav"],10000.)

class IndependentIntegration(unittest.TestCase):
    def test_complete_curated_contract_synthetic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"source";root.mkdir()
            out=Path(tmp)/"run";out.mkdir()
            con=duckdb.connect()
            con.execute("""CREATE TABLE sessions AS SELECT CAST(d AS DATE) session_date
                FROM generate_series(DATE '2019-01-01',DATE '2024-12-31',INTERVAL 1 DAY) t(d)
                WHERE dayofweek(d) BETWEEN 1 AND 5""")
            con.execute("""CREATE TABLE securities AS SELECT 'ID'||lpad(i::VARCHAR,3,'0') security_id,
                         i<8 prior_research FROM range(48) t(i)""")
            con.execute("""CREATE TABLE membership_events AS SELECT security_id,DATE '2018-01-01' effective_date,
                         DATE '2017-12-15' known_date,true active FROM securities""")
            con.execute("""CREATE TABLE sector_events AS SELECT security_id,DATE '2018-01-01' effective_date,
                         DATE '2017-12-15' known_date,'G'||(CAST(right(security_id,3) AS INT)%5)::VARCHAR ff5,
                         'H'||(CAST(right(security_id,3) AS INT)%12)::VARCHAR ff12 FROM securities""")
            con.execute("""CREATE TABLE prices AS WITH dates AS (SELECT session_date,
                         row_number() OVER (ORDER BY session_date) j FROM sessions),
                         ids AS (SELECT security_id,CAST(right(security_id,3) AS INT) i FROM securities
                         UNION ALL SELECT 'SPY',15 UNION ALL SELECT 'QQQ',25)
                         SELECT security_id,session_date,
                         100*exp(j*(.0001+i*.00001))*(1+.01*sin(j*.1+i)) total_return_close FROM dates CROSS JOIN ids""")
            con.execute("""CREATE TABLE trading_events(security_id VARCHAR,session_date DATE,kind VARCHAR,settlement_value DOUBLE)""")
            con.execute("""CREATE TABLE fundamental_facts(security_id VARCHAR,tag VARCHAR,form VARCHAR,period_start DATE,
                         period_end DATE,available_date DATE,value DOUBLE)""")
            ids=[r[0] for r in con.execute("SELECT security_id FROM securities").fetchall()]
            # SQL-generated fact history. Quarter cash flow and annual income
            # use distinct periods; values are invented for software testing.
            con.execute("""INSERT INTO fundamental_facts
                WITH q AS (SELECT make_date(y,m,1) quarter_start,last_day(make_date(y,m+2,1)) "end",y
                    FROM range(2016,2025) years(y) CROSS JOIN (VALUES (1),(4),(7),(10)) months(m)),
                ids AS (SELECT security_id,CAST(right(security_id,3) AS INT) i FROM securities),
                v AS (SELECT security_id,quarter_start,"end",y,i FROM q CROSS JOIN ids)
                SELECT security_id,tag,CASE WHEN month("end")=12 THEN '10-K' ELSE '10-Q' END,
                    CASE WHEN tag='NetCashProvidedByUsedInOperatingActivities' THEN quarter_start ELSE NULL END,
                    "end","end"+25,value
                FROM v CROSS JOIN LATERAL (VALUES
                    ('Assets',1000.+i*10),('LiabilitiesCurrent',100.),('CashAndCashEquivalentsAtCarryingValue',50.),
                    ('NetCashProvidedByUsedInOperatingActivities',30.+i+(y-2016)*i*.2)) tags(tag,value)""")
            con.execute("""INSERT INTO fundamental_facts
                WITH y AS (SELECT y,make_date(y,1,1) s,make_date(y,12,31) e FROM range(2016,2025) years(y)),
                ids AS (SELECT security_id,CAST(right(security_id,3) AS INT) i FROM securities)
                SELECT security_id,tag,'10-K',s,e,e+25,value
                FROM y CROSS JOIN ids CROSS JOIN LATERAL (VALUES
                    ('OperatingIncomeLoss',80.+i),('NetIncomeLoss',60.+i),
                    ('NetCashProvidedByUsedInOperatingActivities',4*(30.+i+(y-2016)*i*.2)),
                    ('RevenueFromContractWithCustomerExcludingAssessedTax',(500.+i)*pow(1.03+i*.001,y-2016))) tags(tag,value)""")
            artifacts=[]
            for table in ("sessions","securities","membership_events","sector_events","prices","fundamental_facts","trading_events"):
                p=root/(table+".parquet")
                con.execute(f"COPY {table} TO ? (FORMAT PARQUET)",[str(p)])
                artifacts.append(dict(path=p.name,bytes=p.stat().st_size,sha256=digest(p)))
            con.close()
            (root/"manifest.json").write_text(json.dumps(dict(schema_version="independent-v1",
                price_basis="total_return_units_usd",kind="synthetic",snapshot_id="fixture",
                source_audit={k:"synthetic fixture" for k in AUDITS},artifacts=artifacts)))
            protocol=freeze(root,2021,2024)
            self.assertEqual(len(protocol["folds"]),1)
            data=PITData(root)
            a,b=D("2024-01-01"),D("2024-12-31")
            before=data.signals(protocol["holdout"],a,b)
            first=min(before)
            # Changing a future execution-day quote cannot affect that signal.
            t=protocol["holdout"][0]
            v=data.P[t].pop(first)
            after=data.signals(protocol["holdout"],first,first)
            self.assertEqual(before[first],after[first])
            data.P[t][first]=v
            report=run_folds(data,protocol,dict(root=root,path=out))
            self.assertEqual(report["status"],"completed_synthetic_only")
            self.assertEqual(len(report["inference"]),5)
            self.assertEqual(len(report["folds"]),1)
            self.assertTrue(all(x["ratio"]==1 for x in report["folds"][0]["test_coverage"].values()))
            self.assertTrue(all(v["p_holm"]>=v["p_raw"] for v in report["inference"].values()))
            bad=dict(protocol,seed=1)
            with self.assertRaisesRegex(ValueError,"Frozen plan"):
                run_folds(data,bad,dict(root=root,path=out))
            # Sealed input tampering must be rejected.
            with (root/"prices.parquet").open("ab") as f: f.write(b"tamper")
            with self.assertRaisesRegex(ValueError,"integrity"): PITData(root)

if __name__=="__main__":unittest.main()
