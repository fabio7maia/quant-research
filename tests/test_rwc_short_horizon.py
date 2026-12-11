import datetime as dt
import unittest
from types import SimpleNamespace
from validation.rwc_short_horizon import (
    forward, cohort_stats, selected_date, net_excess, bootstrap, holm,
    analyze, assess, STRATEGIES, HORIZONS, FEES, PRIMARY)


class ShortHorizonTests(unittest.TestCase):
    def setUp(self):
        self.days=[dt.date(2020,1,1)+dt.timedelta(days=i) for i in range(70)]
        self.entry,self.end=self.days[0],self.days[5]
        self.data=SimpleNamespace(days=self.days, P={
            "A":{d:100+i for i,d in enumerate(self.days)},
            "B":{d:100 for d in self.days},
            "SPY":{d:100+i*.2 for i,d in enumerate(self.days)}},
            terminal={},halts=set())
        self.rows={t:dict(status="complete",sector="Tech",balanced=.86,
                       stability85=.96,eligible={k:True for k in STRATEGIES})
                   for t in ("A","B")}

    def test_strict_execution_and_horizon(self):
        self.assertAlmostEqual(forward(self.data,"A",self.entry,self.end)[0],.05)
        self.data.halts.add(("A",self.end))
        self.assertEqual(forward(self.data,"A",self.entry,self.end),(None,"no_end"))
        self.data.halts.add(("A",self.entry))
        self.assertEqual(forward(self.data,"A",self.entry,self.end),(None,"no_entry"))

    def test_terminal_cash_and_no_entry(self):
        self.data.terminal["A"]=(self.days[2],0.)
        self.assertEqual(forward(self.data,"A",self.entry,self.end),(-1.,"settlement"))
        self.assertEqual(forward(self.data,"A",self.days[2],self.end),(None,"no_entry"))

    def test_selected_target_and_sector(self):
        r=selected_date(self.entry,self.end,self.rows,{"A":.10,"B":.02},.03,{"A":.05,"SPY":.95})
        self.assertAlmostEqual(r["active_excess"],.07)
        self.assertAlmostEqual(r["target_excess"],.0035)
        self.assertAlmostEqual(r["sector_excess"],.04)
        self.assertAlmostEqual(r["net_target"]["0.001"],.05*net_excess(.10,.03,.001))

    def test_passive_and_missing_not_reallocated(self):
        r=selected_date(self.entry,self.end,self.rows,{},.03,{"SPY":1.})
        self.assertEqual(r["target_excess"],0)
        self.assertIsNone(r["active_excess"])
        r=selected_date(self.entry,self.end,self.rows,{"A":.10},.03,{"A":.05,"B":.05,"SPY":.90})
        self.assertEqual(r["status"],"missing_selected")
        self.assertIsNone(r["target_excess"])
        self.assertEqual(r["missing"],["B"])

    def test_cohorts_dates_equal(self):
        d,e=self.entry,self.end
        r=cohort_stats(4,[(d,.10,0),(d,.10,0),(e,-.10,0)])
        self.assertAlmostEqual(r["coverage"],.75)
        self.assertAlmostEqual(r["date_equal_mean_excess"],0)
        self.assertAlmostEqual(r["mean_excess"],.10/3)

    def test_block_bootstrap_and_holm(self):
        r=bootstrap([.001]*48,6,trials=50)
        self.assertAlmostEqual(r["ci95"][0],.001)
        self.assertLess(r["p_one_sided"],.05)
        self.assertIsNone(bootstrap([.001]*3,6,trials=50))
        self.assertEqual(holm({"a":.01,"b":.04,"c":1.}),{"a":.03,"b":.08,"c":1.})

    def test_end_to_end_and_gate(self):
        signals={self.entry:dict(rows=self.rows)}
        result,details=analyze(self.data,signals,lambda rows,k:{"A":.05,"SPY":.95})
        s=result[PRIMARY]["5"]
        self.assertEqual(s["cohorts"]["score:4"]["measured"],2)
        self.assertAlmostEqual(s["targets"]["RWC04"]["mean_target_excess"],.002)
        self.assertEqual(details["5"]["RWC04"][0]["end"],self.end)
        self.assertEqual(assess(result)["decision"],"STOP_SHORT_HORIZON")
        self.assertEqual(len(assess(result)["tests"]),20)

if __name__=="__main__":
    unittest.main()
