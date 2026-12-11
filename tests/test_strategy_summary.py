import unittest
from research_api import strategy_summary as ss
from research_api.stock_research import order_ranks, restore_rank_percentiles


def methods(rank=2,n=5):
    one={"rank":rank,"universe_size":n}
    return {k:{"components":{str(i):dict(one) for i in range(4 if k=="S04" else 1)}}
            for k in ss.IDS}


class StrategySummaryTests(unittest.TestCase):
    def test_all_eleven(self):
        r=ss.summarize(methods())
        self.assertEqual(len(r["scores"]),11)
        self.assertAlmostEqual(r["score"],.75)
        self.assertAlmostEqual(sum(r["contributions"].values()),r["score"])
        self.assertAlmostEqual(r["coverage"],1.)

    def test_family_weights(self):
        w=ss.normalize_weights()
        self.assertAlmostEqual(w["S01"]+w["S03"]+w["S11"],1/7)
        self.assertAlmostEqual(w["S02"]+w["S06"],1/7)
        self.assertEqual(w["S04"],0)
        self.assertAlmostEqual(sum(w.values()),1)

    def test_missing_no_renormalization(self):
        m=methods()
        del m["S09"]
        r=ss.summarize(m)
        self.assertIsNone(r["score"])
        self.assertEqual(r["missing_weighted_strategies"],["S09"])
        self.assertAlmostEqual(r["coverage"],6/7)
        w=dict.fromkeys(ss.IDS,0);w["S01"]=100
        self.assertEqual(ss.summarize(m,w)["score"],.75)

    def test_custom_weight_scale(self):
        m=methods()
        m["S08"]["components"]["0"]["rank"]=5
        w=dict.fromkeys(ss.IDS,0);w.update(S01=3,S08=1)
        self.assertAlmostEqual(ss.summarize(m,w)["score"],.5625)
        for invalid in ({},{**w,"S01":True},{**w,"S01":-1},{**w,"S01":float("inf")},
                        dict.fromkeys(ss.IDS,0)):
            with self.assertRaises(ValueError):
                ss.normalize_weights(invalid)

    def test_composite_requires_four(self):
        m=methods()
        m["S04"]["components"]["0"]["rank"]=5
        self.assertAlmostEqual(ss.strategy_scores(m)["S04"],.5625)
        del m["S04"]["components"]["1"]
        self.assertIsNone(ss.strategy_scores(m)["S04"])

    def test_legacy_cache_ties_reconstructed_globally(self):
        rows={t:{"methods":{"S01":{"components":{"CFOGrowth":{
            "score":v,"rank":i+1,"universe_size":3}}}}}
            for i,(t,v) in enumerate((("A",1),("B",1),("C",0)))}
        restore_rank_percentiles(rows)
        for t in ("A","B"):
            self.assertEqual(ss.strategy_scores(rows[t]["methods"])["S01"],.75)

    def test_ties_and_singleton(self):
        ranks=order_ranks({"A":1,"B":1,"C":0})
        self.assertEqual(ranks["A"]["rank"],1)
        self.assertEqual(ranks["B"]["rank"],2)
        self.assertEqual(ss.rank_percentile(ranks["A"]),.75)
        self.assertEqual(ss.rank_percentile(ranks["B"]),.75)
        self.assertEqual(ss.rank_percentile(ranks["C"]),0)
        self.assertIsNone(ss.rank_percentile(order_ranks({"A":1})["A"]))
        self.assertAlmostEqual(ss.rank_percentile({"rank":2,"universe_size":5}),.75)


if __name__=="__main__":
    unittest.main()
