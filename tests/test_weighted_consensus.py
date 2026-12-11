import datetime as dt
import unittest
from types import SimpleNamespace
from strategies.weighted_consensus import consensus, GRID, target, signal_rows, eligible
from backtesting.weighted_consensus import simulate


class SignalTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(len(set(GRID)),551)
        for w in GRID:
            self.assertAlmostEqual(sum(w),1)
            self.assertTrue(all(.1 <= x <= .35 for x in w[:4]))
            self.assertTrue(.05 <= w[-1] <= .20)

    def test_reference(self):
        for v, score, passes in (
            ((.6671,.959,.995,.9453,.953),.87529,551),
            ((.8287,.779,.952,.9289,.946),.87519,547),
            ((.9961,.385,.993,.9841,.997),.87095,292),
            ((.9991,.142,.986,.9914,1),.82361,188)):
            r=consensus(v)
            self.assertAlmostEqual(r["balanced"],score)
            self.assertAlmostEqual(r["stability85"],passes/551)

    def test_incomplete(self):
        v7={"ranks":{"CFOGrowth":{"A":1},"M12":{"A":1},"Profitability":{"A":1}}}
        v6={"ranks":{"CashQuality":{"A":1}}}
        r=signal_rows(v7,v6,{},{"A":"Tech"},{"A":10})["A"]
        self.assertEqual(r["status"],"incomplete")
        self.assertFalse(eligible(r,"RWC04"))

    def test_caps_and_passive(self):
        r={**consensus([1]*5),"status":"complete","sector":"Tech"}
        rows={f"A{i:02}":r for i in range(10)}
        w=target(rows,"RWC04")
        self.assertEqual(len(w),5)
        self.assertAlmostEqual(w["SPY"],.8)
        self.assertEqual(target({},"RWC04"),{"SPY":1.})
        self.assertEqual(target({"A":{**r,"sector":"UNKNOWN"}},"RWC04"),{"SPY":1.})


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.days=[dt.date(2020,1,2),dt.date(2020,1,3),dt.date(2020,1,6)]
        self.data=SimpleNamespace(days=self.days, P={t:{d:100. for d in self.days}
                                                   for t in ("SPY","A","B")},
                                  terminal={},halts=set(),member=lambda t,d:True)
    def test_passive(self):
        r=simulate(self.data,{self.days[0]:{"SPY":1.}},self.days[0],self.days[-1])
        self.assertAlmostEqual(r["nav"][-1]["nav"],10000/1.001)
        self.assertAlmostEqual(r["nav"][-1]["cash"],0)
    def test_missing_slot(self):
        self.data.halts.add(("A",self.days[0]))
        r=simulate(self.data,{self.days[0]:{"SPY":.95,"A":.05}},self.days[0],self.days[-1])
        self.assertEqual(r["unfilled_orders"],1)
        self.assertEqual(set(r["nav"][-1]["book"]),{"SPY"})
    def test_exit_reinvest(self):
        self.data.terminal["A"]=(self.days[1],50.)
        r=simulate(self.data,{self.days[0]:{"A":.05,"SPY":.95}},self.days[0],self.days[-1])
        self.assertEqual(r["forced_exits"],1)
        self.assertEqual(set(r["nav"][-1]["book"]),{"SPY"})
        self.assertAlmostEqual(r["nav"][-1]["cash"],0)
        self.assertTrue(any(f["reason"]=="passive_residual" for f in r["fills"]))
    def test_missing_price_fails(self):
        del self.data.P["A"][self.days[0]]
        with self.assertRaisesRegex(ValueError,"missing execution"):
            simulate(self.data,{self.days[0]:{"A":.05,"SPY":.95}},self.days[0],self.days[-1])

if __name__=="__main__":
    unittest.main()
