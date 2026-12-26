"""Regression tests for observational rather than accuracy comparisons at time cutoffs."""
from copy import deepcopy
import unittest
import cut_metrics as c


class DeadlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs=list(c.plan())
        cls.old=[t for t in cls.jobs if t["clip"]==c.BOX]
        cls.data,cls.pairs=c.series(c.BOX)
        cls.job=cls.old[0]
        cls.before=c.load(cls.job,"control")[0]
        cls.after=c.load(cls.job,"causal")[0]

    def test_registered_clocks(self):
        mid=[j for j in self.jobs if j["quarter"]<4]
        self.assertEqual((len(mid),sum(j["causal"]!=j["control"]for j in mid)),(42,38))
        total={f for j in self.jobs for f in j["causal"]|j["control"]}
        self.assertEqual(len(total),2289)
        self.assertTrue(all(j["control"]==j["causal"]for j in self.jobs if j["quarter"]==4))
        self.assertTrue(all(j["frames"][f]["t_ms"]<=j["at_ms"]for j in mid for f in j["control"]|j["causal"]))

    def test_prior_box(self):
        rows=list(c.summary(self.pairs,"all"))
        self.assertEqual((len(self.data),len(self.pairs),len(rows)),(1120,480,16))
        main,=[r for r in rows if (r["level"],r["ranker"],r["condition"])==("I4","fusion","R2-geo")]
        self.assertEqual((main["both"],main["changed_top"],main["from_added"]),(30,15,14))
        self.assertEqual(main["both_shared_changed"],1)
        self.assertTrue(all(v["questions"]==30 for v in rows))

    def test_changed_pairs_partition(self):
        for t in c.summary(self.pairs,"all"):
            self.assertEqual(t["changed_top"],t["both_shared_changed"]+t["shared_added"]+t["removed_added"]+t["removed_shared"])
            self.assertEqual(t["from_added"],t["shared_added"]+t["removed_added"])
            self.assertEqual(t["old_removed"],t["removed_shared"]+t["removed_added"])
            if t["level"]=="I4":
                self.assertLessEqual(t["parent_only"],t["changed_parent"])
            else:
                self.assertEqual(t["parent_only"],"-")
        for row in self.pairs:
            self.assertEqual(row["transition"]=="-",not row["changed"])

    def test_unpaired(self):
        for k in ("quarter","clip","dataset","at_ms","ranker","intent","question","level","text","condition"):
            with self.assertRaises(ValueError):
                c.pair(self.job,self.before,{**self.after,k:"changed"})
        with self.assertRaises(ValueError):
            c.pair(self.job,self.after,self.before)

    def test_absent_side(self):
        r=next(q for q in self.data if q["trial"]==self.before["trial"] and q["returned"])
        empty=dict(r,variant="causal",returned=0,event="-",frame="-",seen_ms="-",tied=0)
        obs=c.pair(self.job,r,empty)
        self.assertEqual((obs["outcome"],obs["changed"],obs["delta_ms"]),("control_only",0,"-"))
        rev=c.pair(self.job,dict(empty,variant="control"),dict(r,variant="causal"))
        self.assertEqual((rev["outcome"],rev["earlier"],rev["later"]),("causal_only",0,0))

    def test_equal_inputs(self):
        a=self.before
        job=dict(self.job,causal=self.job["control"])
        b=dict(a,variant="causal")
        self.assertEqual(c.pair(job,a,b)["changed"],0)
        with self.assertRaises(ValueError):
            c.pair(job,a,dict(b,state="not-reproduced",returned=1-int(b["returned"])))

    def test_changing_only_the_box(self):
        old=next(q for q in self.data if q["trial"]==self.before["trial"] and q["returned"])
        right=dict(old,variant="causal",bbox="[0,0,1,1]")
        obs=c.pair(self.job,old,right)
        self.assertEqual((obs["same_frame_other_box"],obs["changed"],obs["delta_ms"]),(1,1,0))

    def test_wrong_cutoff(self):
        job=deepcopy(self.job)
        job["at_ms"]-=1
        with self.assertRaises(ValueError):
            c.load(job,"control")

    def test_missing_frame(self):
        job=deepcopy(self.job)
        job["causal"].pop()
        with self.assertRaises(ValueError):
            c.load(job,"causal")


if __name__=="__main__":
    unittest.main()
