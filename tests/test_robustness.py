import datetime as dt
import math
import unittest
from validation.robustness import (paired_bootstrap, random_planner,
                                    contributions, exclude, stable_seed, quantile)

class RobustnessTests(unittest.TestCase):
    def path(self,rate):
        start=dt.date(2025,1,1)
        return {"initial":10000., "nav":[{"date":start+dt.timedelta(days=i),
                 "nav":10000*(1+rate)**(i+1)} for i in range(84)]}
    def test_paired_bootstrap_identical_and_deterministic(self):
        a,b=self.path(.001),self.path(.0005)
        identical=paired_bootstrap(a,a,100,21,123)
        self.assertEqual(identical["interval"]["median"],0.)
        x=paired_bootstrap(a,b,100,21,123)
        self.assertEqual(x,paired_bootstrap(a,b,100,21,123))
        self.assertAlmostEqual(x["interval"]["median"],100*((1.001/1.0005)**252-1))
        self.assertEqual(x["fraction_positive"],1.)
        with self.assertRaises(ValueError): paired_bootstrap(a,b,10,85,123)
        b["nav"][0]["date"]=dt.date(2024,12,31)
        with self.assertRaisesRegex(ValueError,"Unaligned"): paired_bootstrap(a,b,10,21,123)
    def test_random_sector_cap_and_order_invariance(self):
        names=list("ABCDEFGHIJKL")
        s={"blocks":{t:[1]*4 for t in names}}
        groups={t:("a" if t in "ABCDEFGH" else "b" if t in "IJK" else "c") for t in names}
        p=random_planner(44); d=dt.date(2025,1,2)
        w=p(d,s,"CFOGrowth","PO5",5,{},groups)
        self.assertEqual(len(w),5)
        self.assertAlmostEqual(sum(w.values()),1)
        self.assertTrue(all(sum(groups[t]==g for t in w)<=2 for g in set(groups.values())))
        self.assertEqual(w,p(d,{"blocks":dict(reversed(list(s["blocks"].items())))},"CFOGrowth","PO5",5,{},groups))
        self.assertNotEqual(stable_seed(44,d),stable_seed(45,d))
    def test_exclusion_preserves_original_percentiles(self):
        d=dt.date(2025,1,2)
        s={d:{"blocks":{"A":[1],"B":[0]},"features":{"A":{},"B":{}},
              "ranks":{"x":{"A":1.,"B":0.}}}}
        result=exclude(s,["A"])
        self.assertEqual(result[d]["ranks"],{"x":{"B":0.}})
        self.assertIn("A",s[d]["blocks"])
        with self.assertRaises(ValueError): exclude(s,["A","B"])
    def test_contributions_signed_fills(self):
        d,e,f=map(dt.date.fromisoformat,["2025-01-02","2025-01-03","2025-01-06"])
        r={"nav":[{"date":d,"book":{"A":100}},{"date":e,"book":{"A":120,"B":50}},
                  {"date":f,"book":{"B":60}}],
           "fills":[{"date":d,"symbol":"A","delta_shares":1,"price":100},
                    {"date":e,"symbol":"B","delta_shares":1,"price":50},
                    {"date":f,"symbol":"A","delta_shares":-1,"price":130}]}
        self.assertEqual(contributions(r),{"A":30.,"B":10.})
    def test_quantiles(self):
        self.assertEqual(quantile([1,3],.5),2)
        self.assertEqual(quantile([3],.025),3)
if __name__=="__main__": unittest.main()
