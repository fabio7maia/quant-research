import datetime as dt
import statistics as st
import unittest
from types import SimpleNamespace
from factors.engine import asof, quarters, ranks, components
from strategies.ranking import plan, score
from backtesting.engine import run, metrics

D=dt.date.fromisoformat
class EngineTests(unittest.TestCase):
    def test_asof(self):
        e=D("2024-12-31");s=D("2024-01-01")
        records=[(D("2025-02-01"),e,s,1,100),(D("2025-02-01"),e,s,0,110),(D("2025-03-01"),e,s,0,120)]
        # Actual loader sorts records by filing/end/start/priority/value.
        records.sort()
        self.assertEqual(asof(records,D("2025-01-31")),{})
        self.assertEqual(asof(records,D("2025-02-15"))[(s,e)],110)
        self.assertEqual(asof(records,D("2025-03-01"))[(s,e)],120)
    def test_quarter_ytd(self):
        s=D("2024-01-01")
        q=quarters({(s,D("2024-03-31")):10,(s,D("2024-06-30")):30,
                    (s,D("2024-09-30")):60,(s,D("2024-12-31")):100})
        self.assertEqual(list(q[d] for d in sorted(q)),[10,20,30,40])
    def test_average_ties(self):
        self.assertEqual(ranks({"a":1,"b":1,"c":3}),{"a":.25,"b":.25,"c":1.})
    def test_sector_cap_and_buffer(self):
        tickers=list("ABCDEFGHI")
        signal={"blocks":{t:[i/8]*4 for i,t in enumerate(tickers)},
                "ranks":{"CFOGrowth":{t:i/8 for i,t in enumerate(tickers)}}}
        groups={t:"one" if t in "FGHI" else "two" if t in "CDE" else "three" for t in tickers}
        w=plan(signal,"CFOGrowth","PO5",5,{},groups)
        self.assertEqual(set(w),set("HIEDB"))
        self.assertAlmostEqual(sum(w.values()),1)
        w=plan(signal,"CFOGrowth","PO6",5,{"A":1,"B":1},groups)
        self.assertEqual(set(w),set("ABGHI"))
    def test_score_and_volatility_weights(self):
        # Dossier v7: PO2 max(0.01, score), PO3 1/vol63, PO4 their product, normalised.
        signal={"blocks":{t:[0]*4 for t in "ABC"},"ranks":{"CFOGrowth":{"A":1.,"B":.5,"C":0.}},
                "features":{"A":{"vol":.4},"B":{"vol":.2},"C":{"vol":.1}}}
        for allocation,expected in (("PO2",{"A":1/1.51,"B":.5/1.51,"C":.01/1.51}),
                                    ("PO3",{"A":2.5/17.5,"B":5/17.5,"C":10/17.5}),
                                    ("PO4",{"A":2.5/5.1,"B":2.5/5.1,"C":.1/5.1})):
            w=plan(signal,"CFOGrowth",allocation,3,{},{})
            for t,v in expected.items(): self.assertAlmostEqual(w[t],v,msg=allocation+t)
            self.assertAlmostEqual(sum(w.values()),1)
        self.assertEqual(set(plan(signal,"CFOGrowth","PO2",2,{},{})),{"A","B"})
    def test_buy_hold_cost_and_nav(self):
        dates=[D("2025-01-02"),D("2025-01-03"),D("2025-01-06")]
        data=SimpleNamespace(days=dates,P={"SPY":dict(zip(dates,[100.,110.,90.]))},halts=set(),G5={},member=lambda t,d:True)
        signals={dates[0]:{"signal_date":D("2024-12-31"),"blocks":{}}}
        result=run(data,signals,"SPY",dates[0],dates[-1])
        self.assertAlmostEqual(result["nav"][0]["nav"],9990)
        self.assertAlmostEqual(result["nav"][-1]["nav"],8991)
        self.assertAlmostEqual(metrics(result)["max_drawdown_pct"],100*(90/110-1))
        self.assertEqual(len(result["fills"]),1)
        self.assertAlmostEqual(result["nav"][0]["fees"],10)
    def test_membership_exit(self):
        dates=[D("2025-01-02"),D("2025-01-03"),D("2025-01-06")]
        data=SimpleNamespace(days=dates,P={"A":dict(zip(dates,[100.,110.,150.]))},halts=set(),G5={"A":"one"},member=lambda t,d:d<dates[1])
        s={dates[0]:{"signal_date":D("2024-12-31"),"blocks":{"A":[1,1,1,1]},"ranks":{"CFOGrowth":{"A":1}}}}
        result=run(data,s,"S01",dates[0],dates[-1])
        self.assertEqual(result["forced_exits"],1)
        self.assertEqual(result["fills"][-1]["reason"],"membership_exit")
        self.assertEqual(result["nav"][-1]["book"],{})
        self.assertAlmostEqual(result["nav"][-1]["nav"],result["nav"][-2]["nav"])
if __name__=="__main__": unittest.main()
