"""Policy boundaries and paired accounting for the 160-image development reanalysis."""
import csv
import unittest

from decode import HERE, OUTPUT, PROOF, PLAN, sha, read, conditions, constrain, stages
from assess import conflict, rows


def node(i, word, end=1.):
    return dict(id="n"+str(i), label=word, bbox=[0.,0.,end,1.])


class Policy(unittest.TestCase):
    def test_budgets_are_per_frame_and_never_fill(self):
        a=[node(1,"bottle"),node(2,"jar")]
        self.assertEqual(constrain(a,"budget",0),[])
        self.assertEqual(constrain(a,"budget",1),a[:1])
        self.assertEqual(constrain(a,"budget",20),a)
        self.assertEqual(constrain(a,"full",0),a)
        for k,cap in [("budget",-1),("unknown",0)]:
            with self.assertRaises(ValueError):
                constrain(a,k,cap)

    def test_distinct_boundary(self):
        a=[node(1,"bottle"),node(2,"jar",.8),node(3,"bag",.799)]
        self.assertEqual(constrain(a,"distinct",0),[a[0],a[2]])
        self.assertEqual(conflict(a)["conflict_nodes"],3)
        self.assertEqual(conflict(a)["conflict_pairs"],2)
        self.assertEqual(conflict([a[0],node(4,"bottle")])["conflict_nodes"],0)

    def test_tie_follows_query_order(self):
        g={"spans":[dict(word="jar",minimum=[.25,.27]),dict(word="bag",minimum=[.25,.27])]}
        self.assertEqual(stages.complete_word(g,0,.25),"")
        self.assertEqual(stages.complete_word(g,1,.25),"jar")

    def test_complete_archive(self):
        p=read(PLAN)
        self.assertEqual(p["conditions"],conditions())
        self.assertEqual(len(set(p["tasks"])),18*160)
        self.assertEqual(sha(PLAN),read(PROOF)["design"])
        self.assertEqual(sha(OUTPUT),read(PROOF)["graphs"])
        for name,h in read(HERE/"assessment.json")["files"].items():
            self.assertEqual(sha(HERE/name),h)
        full={}
        for v,tid in zip(rows(OUTPUT),p["tasks"],strict=True):
            self.assertEqual(v["task"],tid)
            method,frame=tid.split("/")
            ids={n["id"] for n in v["nodes"]}
            self.assertEqual(len(ids),len(v["nodes"]))
            for e in v["edges"]:
                self.assertIn(e["subject_id"],ids)
                self.assertIn(e["object_id"],ids)
                self.assertNotEqual(e["subject_id"],e["object_id"])
            key=method.rsplit("-",1)[0],frame
            if method.endswith("-full"):
                full[key]=v["nodes"]
            if method.endswith("-budget"):
                self.assertEqual(v["nodes"],full[key][:v["before_cap"]])
                self.assertEqual(len(v["nodes"]),v["before_cap"])
            if method.endswith("-distinct"):
                self.assertFalse(conflict(v["nodes"])["conflict_pairs"])

    def test_equal_candidate_totals_and_scene_counts(self):
        with (HERE/"accuracy.tsv").open(encoding="utf8") as f:
            a={(r["condition"],r["scene"],r["role"]):r for r in csv.DictReader(f,delimiter="\t")}
        for cfg in conditions():
            c=cfg["id"]
            r=a[c,"all","all"]
            for metric in ["nodes","typed","visible","inside","correct_inside","gain","loss"]:
                self.assertEqual(int(r[metric]),sum(int(a[c,str(i),"all"][metric]) for i in range(1,9)))
            self.assertEqual((r["visible"],r["inside"]),("3128","1269"))
            if c.endswith("-budget"):
                self.assertEqual(r["nodes"],a[c[:2]+"-native-full","all","all"]["nodes"])
        self.assertEqual([int(a[k,"all","item"]["typed"]) for k in
                          ("20-native-budget","20-best-budget","20-multiple-budget")],[257,505,460])


if __name__=="__main__":
    unittest.main()
