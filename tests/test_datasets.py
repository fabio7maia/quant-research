import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import duckdb
from ingestion.normalize import digest, normalize, verified
from ingestion.validate import validate

class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.raw=self.root/"raw"
        self.raw.mkdir()
        self.entries=[]
    def add(self, name, obj):
        p=self.raw/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(obj))
        self.entries.append({"source_id":"fixture","url":"https://example.invalid/synthetic","path":name,"sha256":digest(p),"bytes":p.stat().st_size,"retrieved_at":"2026-12-10T00:00:00Z","redistribution":"cleared"})
        return p
    def seal(self):
        (self.raw/"manifest.json").write_text(json.dumps({"snapshot_id":"fixture","status":"reconstructed","files":self.entries}))
    def yahoo(self, duplicate=False):
        ts=int(dt.datetime(2025,1,2,14,30,tzinfo=dt.timezone.utc).timestamp())
        times=[ts,ts if duplicate else ts+86400]
        self.add("yahoo/SPY.json",{"chart":{"error":None,"result":[{"meta":{"symbol":"SPY","exchangeTimezoneName":"America/New_York","currency":"USD"},"timestamp":times,"indicators":{"quote":[{"open":[100,102],"high":[103,105],"low":[99,101],"close":[102,104],"volume":[1000,1200]}],"adjclose":[{"adjclose":[99,101]}]},"events":{"splits":{"x":{"date":ts,"numerator":2,"denominator":1}}}}]}})
    def sec(self):
        self.add("sec/0000000001-facts.json",{"cik":1,"facts":{"us-gaap":{"Assets":{"units":{"USD":[{"end":"2024-12-31","val":123,"filed":"2025-02-01","accn":"0000000001-25-000001","form":"10-K","fy":2024,"fp":"FY"}]}}}}})
        self.add("sec/0000000001-submissions.json",{"cik":"0000000001","name":"Synthetic","sic":"1234","tickers":["SYN"]})
    def test_partial_roundtrip(self):
        self.yahoo()
        self.sec()
        self.seal()
        dest=self.root/"out"
        m=normalize(self.raw,dest,"partial")
        self.assertEqual(len(m["artifacts"]),5)  # includes sec_accessions
        r=validate(dest,self.root/"report.json")
        self.assertEqual(r["status"],"passed_with_warnings")
        con=duckdb.connect()
        rows=con.execute("SELECT session_date::VARCHAR,close,adjusted_close FROM read_parquet(?) ORDER BY session_date",[str(dest/"daily_prices_yahoo.parquet")]).fetchall()
        self.assertEqual(rows,[("2025-01-02",102.,99.),("2025-01-03",104.,101.)])
        self.assertEqual(con.execute("SELECT cik, filed_date::VARCHAR, value FROM read_parquet(?)",[str(dest/"fundamental_facts_sec.parquet")]).fetchone(),("0000000001","2025-02-01",123.))
        con.close()
        with self.assertRaises(FileExistsError): normalize(self.raw,dest,"partial")
    def test_academic_and_index_adapters(self):
        def track(p):
            self.entries.append({"source_id":"fixture","url":"https://example.invalid/synthetic","path":p.relative_to(self.raw).as_posix(),"sha256":digest(p),"bytes":p.stat().st_size,"retrieved_at":"2026-12-10T00:00:00Z","redistribution":"cleared"})
        p=self.raw/"indices"/"DJA.csv"
        p.parent.mkdir()
        p.write_text(",High,Low,Open,Close,Volume,Adj Close\n1885-05-02,31,31,31,31,0,31\n")
        track(p)
        for name,body in [("Siccodes5.zip"," 1 Cnsmr Consumer\n          0100-0999\n"),("6_Portfolios_2x3_CSV.zip","Average Value Weighted Returns -- Monthly\n,SMALL LoBM,BIG HiBM\n192607,1.5,-99.99\n\nAverage Equal Weighted Returns -- Monthly\n,SMALL LoBM,BIG HiBM\n192607,2,3\n")]:
            p=self.raw/"french"/name
            p.parent.mkdir(exist_ok=True)
            with zipfile.ZipFile(p,"w") as z: z.writestr("source.txt",body)
            track(p)
        self.seal()
        dest=self.root/"out"
        normalize(self.raw,dest,"partial")
        r=validate(dest,self.root/"report.json")
        self.assertEqual(r["status"],"passed_with_warnings")
        con=duckdb.connect()
        rows=con.execute("SELECT series,return_decimal FROM read_parquet(?) ORDER BY series",[str(dest/"academic_monthly_returns.parquet")]).fetchall()
        self.assertEqual(rows,[("BIG HiBM",None),("SMALL LoBM",.015)])
        con.close()
    def test_raw_tamper(self):
        self.yahoo()
        self.seal()
        (self.raw/"yahoo/SPY.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"Checksum/size mismatch"): verified(self.raw)
    def test_partial_download(self):
        self.yahoo()
        self.seal()
        (self.raw/"unexpected.partial").write_text("unfinished")
        with self.assertRaisesRegex(ValueError,"Unmanifested"): verified(self.raw)
    def test_core_missing(self):
        self.yahoo()
        self.seal()
        with self.assertRaisesRegex(ValueError,"Missing core inputs"): normalize(self.raw,self.root/"out","core")
    def test_duplicate_bar_detected(self):
        self.yahoo(duplicate=True)
        self.seal()
        dest=self.root/"out"
        normalize(self.raw,dest,"partial")
        r=validate(dest,self.root/"report.json")
        self.assertEqual(r["status"],"failed")
        self.assertTrue(any(x.get("check")=="duplicate Yahoo symbol/session" for x in r["errors"] if isinstance(x,dict)))
    def test_normalized_tamper(self):
        self.yahoo()
        self.seal()
        dest=self.root/"out"
        normalize(self.raw,dest,"partial")
        with (dest/"daily_prices_yahoo.parquet").open("ab") as f: f.write(b"bad")
        with self.assertRaisesRegex(ValueError,"Artifact checksum mismatch"): validate(dest,self.root/"report.json")

if __name__=="__main__":
    unittest.main()
