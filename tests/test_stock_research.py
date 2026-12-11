import gzip
import json
import tempfile
import unittest
from pathlib import Path
from research_api.stock_research import (AXES, METHODS, weighted_score, order_ranks,
    method_matrix, resolve, report, sha, changes, validate_request)
from research_api.stock_report import render, dashboard_assets


class StockResearchTests(unittest.TestCase):
    def test_weights_and_missing(self):
        self.assertAlmostEqual(weighted_score(dict.fromkeys(AXES,.8),[1,2,3,4,5]),.8)
        self.assertIsNone(weighted_score({},[1]*5))
        for w in ([0]*5,[-1,1,1,1,1],[float("nan")]*5):
            with self.assertRaises(ValueError):
                weighted_score({},w)

    def test_universe_and_composites(self):
        ranked=order_ranks({"A":.5,"B":.9,"C":.1})
        r=method_matrix("A",{m:ranked for modes in METHODS.values() for m in modes})
        self.assertEqual(len(r),11)
        self.assertEqual(r["S01"]["components"]["CFOGrowth"]["rank"],2)
        self.assertEqual(r["S01"]["components"]["CFOGrowth"]["universe_size"],3)
        self.assertIsNone(r["S04"]["score"])
        self.assertIsNone(r["S11"]["score"])
        self.assertEqual(len(r["S04"]["components"]),4)

    def test_resolution(self):
        self.assertEqual(resolve({"X":{"ticker":"ABC"}},"abc"),("X",None))
        self.assertEqual(resolve({"X":{"ticker":"ABC"},"Y":{"ticker":"ABC"}},"ABC"),(None,"ambiguous"))
        self.assertEqual(resolve({},"ABC"),(None,"not_in_snapshot"))

    def test_history_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);entries=[]
            for date,raw in [("2026-10-30",.1),("2026-11-30",.2)]:
                row=dict(ticker="A",company="A </script>",security_id="A",sector="Tech",status="complete",
                         signals=dict.fromkeys(AXES,.5),raw_factors={"ROIC":raw})
                f=p/(date+".json.gz")
                with gzip.open(f,"wt") as stream:
                    json.dump(dict(signal_date=date,coverage={"complete":1,"active":1},rows={"A":row}),stream)
                entries.append(dict(date=date,file=f.name,sha256=sha(f)))
            (p/"manifest.json").write_text(json.dumps(dict(version=1,dates=entries,latest=entries[-1]["date"],
                dataset="fixture",commit="fixture",evidence={})))
            r=report(p,["A","MISSING"])
            self.assertEqual(r["unavailable"],{"MISSING":"not_in_snapshot"})
            self.assertAlmostEqual(r["companies"][0]["changes"]["ROIC"]["delta"],.1)
            h=render(r)
            self.assertNotIn("A </script>",h)
            self.assertIn("A \\u003c/script\\u003e",h)
            self.assertNotIn("__PAYLOAD__",h)
            (p/entries[-1]["file"]).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError,"integrity"):
                report(p,["A"])

    def test_request_validation(self):
        self.assertEqual(validate_request({"tickers":[" nvda ","BRK-B"]}),(["NVDA","BRK-B"],60))
        for body in ({"tickers":["../secret"]},{"tickers":["A"],"history_months":True},
                     {"tickers":["A"],"cache":"/tmp"},{"tickers":[]},{"tickers":["A"]*11}):
            with self.assertRaises(ValueError):
                validate_request(body)

    def test_dashboard_assets_csp(self):
        assets=dashboard_assets()
        html=assets["/stock-research"][0]
        self.assertIn('src="/stock-research.js"',html)
        self.assertNotIn("<style>",html)
        self.assertNotIn("<script>",html)
        self.assertNotIn("__PAYLOAD__",html)
        self.assertIn('fetch("/v1/stock-research/compare"',assets["/stock-research.js"][0])
        self.assertIn("function mount(d)",assets["/stock-research.js"][0])

    def test_no_interpolation(self):
        self.assertEqual(changes([{"row":None},{"row":{"raw_factors":{"ROIC":.2}}}]),{})


if __name__=="__main__":
    unittest.main()
