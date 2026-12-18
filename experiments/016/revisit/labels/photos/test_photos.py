"""Checks for score isolation, detector reuse, and query ties."""
from itertools import permutations
import csv
import unittest

import sensitivity as s
from measure import a,c,compare,check_inputs,read,sha,HERE,MEASURES


def node(k,score,x=.1,code=""):
    return dict(id=k,bbox=[x,.1,x+.1,.5],score=score,label="book",text=code,color="")


class Photos(unittest.TestCase):
    def test_name_only_tie(self):
        q=dict(hint="",label="book",code="5")
        v=[node("n10",.77),node("n2",.9),node("n3",.3)]
        default,bounds,leaders,strongest=s.rank_intervals(q,v)
        self.assertEqual(bounds,{"n10":[1,3],"n2":[1,3],"n3":[1,3]})
        self.assertEqual(default,leaders)
        self.assertEqual((default[0],strongest),("n10","n2"))
        for perm in permutations(range(len(v))):
            renamed=[dict(n,id="k"+str(perm[j])) for j,n in enumerate(v)]
            _,b,_,winner=s.rank_intervals(q,renamed)
            self.assertTrue(all(x==[1,3] for x in b.values()))
            self.assertEqual(winner,renamed[1]["id"])

    def test_keep_real_clues(self):
        q=dict(hint="top_left",label="book",code="5")
        nodes=[node("n1",.9),node("n2",.7,.3),node("n3",.4,.6,"5")]
        self.assertEqual(s.rank_intervals(q,nodes)[1],{"n1":[2,2],"n2":[3,3],"n3":[1,1]})
        self.assertEqual(s.rank_intervals(q,[]),([],{},[],None))

    def test_partial_path(self):
        q=dict(predicates=["inside"])
        edges={("n1","inside","n2"),("n2","inside","n3")}
        self.assertTrue(s.take("n1",edges,q,["n1","n2"],False)["full"])
        self.assertFalse(s.take("n1",edges,q,["n1","n2"],True)["full"])
        self.assertFalse(s.take("n1",edges,q,["n1",None],False)["full"])
        self.assertFalse(s.take(None,edges,q,[None,None],False)["found"])

    def test_exact_budget_same_nodes(self):
        plan,_=check_inputs()
        self.assertEqual(len(set(plan["tasks"])),864)
        gs=c.unpack(a.GRAPHS)
        inputs={x["id"]:x["image"] for x in plan["inputs"]}
        existing={}
        for tid,g in zip(plan["tasks"],gs,strict=True):
            cnd,i=tid.split("/")
            self.assertEqual(inputs[i],g["image"])
            self.assertEqual(len(g["receipts"]),5)
            self.assertTrue(all(":D/" in key for key in g["receipts"]))
            cut,policy,cap,rule=cnd.split("-")
            existing[i,cut,policy,cap,rule]=g["nodes"]
            self.assertEqual(g["nodes"],existing[i,cut,policy,cap,"geo"])
            if cap=="budget":
                n=len(existing[i,cut,"native","full","geo"])
                self.assertEqual(len(g["nodes"]),n)
                self.assertEqual(g["nodes"],existing[i,cut,policy,"full","geo"][:n])

    def test_baseline_and_receipts(self):
        info=read(MEASURES)
        self.assertEqual(info["prior_matches"],192)
        self.assertEqual(len(c.unpack(a.LOGS)),120)
        for report in [info,read(HERE/"sensitivity.json")]:
            for k,h in report["files"].items():
                self.assertEqual(sha(HERE/k),h)
        with (HERE/"ties.tsv").open(encoding="utf8") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),216)
        self.assertEqual(max(int(r["stable_full"]) for r in rows if r["medium"]=="real"),1)
        self.assertEqual(max(int(r["possible_full"]) for r in rows if r["medium"]=="synthetic"),0)


if __name__=="__main__":
    unittest.main()
