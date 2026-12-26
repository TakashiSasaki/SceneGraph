"""Check the paired analysis and identify which DINO gains were missing an endpoint."""
import csv
import gzip
from itertools import product
import unittest

import pair_order as p


def edge(a, b, predicate="on"):
    return dict(subject_id=a, predicate=predicate, object_id=b)


class Paired(unittest.TestCase):
    nodes = [dict(uid=k) for k in "abc"]

    def test_ids_predicates_and_directions(self):
        groups = dict(Q=[edge("a","b")], G=[edge("b","a"),edge("a","c"),edge("a","b","holding")])
        x = p.edge_sets(self.nodes, groups)
        self.assertEqual(len(x["union"]), 4)
        self.assertFalse(x["intersection"])
        groups["G"].append(dict(edge("a","b"),task_id="other"))
        y = p.edge_sets(self.nodes, groups)
        self.assertEqual(y["intersection"], groups["Q"])
        self.assertEqual(len(y["union"]), 4)

    def test_invalid_edges(self):
        for edges in ([edge("a","a")], [edge("x","b")], [edge("a","b")]*2):
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                p.edge_sets(self.nodes,dict(Q=edges,G=[]))
        with self.assertRaises(ValueError):
            p.edge_sets(self.nodes*2,dict(Q=[],G=[]))

    def test_one_missing_judge(self):
        x = p.edge_sets(self.nodes,dict(Q=[],G=[edge("a","b")]))
        self.assertEqual(x["union"], x["G"])
        self.assertFalse(x["intersection"])

    def test_difference_of_differences_and_alignment(self):
        def rows(hits):
            return [dict({k:0 for k in p.MEASURES},image=str(i),hit=h) for i,h in enumerate(hits)]
        w = p.np.array([[1,1,1,1]]*10)
        left,right = rows([1,0,0,1]), rows([1,1,1,0])
        data,change = p.pair_stats(left,right,right,left,w)
        self.assertEqual(data["hit_gain_ids"], "1,2")
        self.assertEqual(data["hit_loss_ids"], "3")
        self.assertEqual(data["hit_delta"], 1)
        self.assertEqual(change["hit_delta"], 2)
        self.assertEqual(change["hit_lo"], 50)
        with self.assertRaisesRegex(ValueError,"unpaired"):
            p.pair_stats(left,right[::-1],right,left,w)

    def test_all_planned_views(self):
        with gzip.open(p.OUT/"images.tsv.gz","rt",encoding="utf8") as f:
            records = list(csv.DictReader(f,delimiter="\t"))
        rows = {(r["pool"],r["rule"],r["view"],r["image"]):r for r in records}
        images = {r["image"] for r in records}
        self.assertEqual(len(images),40)
        self.assertEqual(len(records),4320)
        self.assertEqual(set(rows), set(product(p.POOLS,p.RULES,p.VIEWS,images)))
        for pool,i,v in product(p.POOLS,images,p.VIEWS):
            q,g,u,x = (rows[pool,j,v,i] for j in p.RULES)
            self.assertEqual(int(q["edges"])+int(g["edges"]),int(u["edges"])+int(x["edges"]))
            for k in ("both","covered","n"):
                self.assertEqual(len({a[k] for a in (q,g,u,x)}),1)
            for k in ("hit","reverse"):
                self.assertEqual(max(q[k],g[k]),u[k])
                # Different prediction IDs can identify the same annotated endpoints.
                self.assertLessEqual(x[k],min(q[k],g[k]))
        for pool,j,i in product(p.POOLS,p.RULES,images):
            self.assertEqual(rows[pool,j,"first",i]["triples_sha256"],
                             rows[pool,j,"selected",i]["triples_sha256"])

    def test_posthoc_dino_gains(self):
        with gzip.open(p.OUT/"images.tsv.gz","rt",encoding="utf8") as f:
            rows = {(r["pool"],r["rule"],r["image"]):r for r in csv.DictReader(f,delimiter="\t")
                    if r["view"]=="first"}
        paired = p.table(p.OUT/"contrasts.tsv")
        gains = [r for r in paired if r["axis"]=="add_dino" and r["view_a"]=="first"]
        self.assertEqual(len(gains),8)
        events,missing,unique = 0,0,set()
        for r in gains:
            a,b,j = r["pool_a"],r["pool_b"],r["rule_a"]
            changed = set(r["hit_gain_ids"].split(","))
            self.assertEqual(changed, {i for s,m,i in rows if s==a and m==j
                                       and rows[s,m,i]["hit"]<rows[b,m,i]["hit"]})
            self.assertEqual(int(r["hit_loss"]),0)
            count = sum(rows[a,j,i]["both"]=="0" for i in changed)
            events += len(changed)
            missing += count
            unique.update(changed)
            print(a,j,len(changed),"gains,",count,"with an endpoint originally missing")
        self.assertEqual((events,missing),(34,30))
        print("distinct photos with a gain:",len(unique))


if __name__=="__main__":
    unittest.main()
