"""Compression policies, ID conservation, and equivalence to prior scalar implementations."""
import random
import unittest
from make_graphs import reduce, score, suppression, register


def node(i, box, score=.6, label="can"):
    return dict(id=str(i),bbox=box,score=score,label=label,kind="unknown")


class ReduceTest(unittest.TestCase):
    def test_chain(self):
        nodes=[node(i,[i*.04,0,.4+i*.04,.4]) for i in range(3)]
        self.assertEqual(reduce.clusters(nodes),{"0":["0","1"],"2":["2"]})
        self.assertEqual(reduce.clusters([node(1,[0,0,1,1]),node(2,[0,0,.75,1])]),{"1":["1","2"]})

    def test_policy(self):
        rows=[node(i,[0,0,.5,.5],s,l) for i,(s,l) in enumerate(
            [(.9,"piece"),(.8,"tin can"),(.7,"can"),(.72,"battery")])]
        out=reduce.select(rows,reduce.clusters(rows),score.metric.category)
        self.assertEqual({k:[x["id"] for x in v] for k,v in out.items()},
                         dict(raw=["0","1","2","3"],score=["0"],known=["1"],types=["1","3"]))
        self.assertTrue(all(len(z)==1 for z in reduce.select(rows[:1],{"0":["0"]},score.metric.category).values()))

    def test_invalid_and_empty(self):
        self.assertEqual(reduce.clusters([]),{})
        self.assertEqual(reduce.links([],suppression.holder),{})
        bad=node("x",[0,0,1,1])
        for ns in ([bad,bad],[node(1,[0,0,0,1])],[node(1,[0,0,float("nan"),1])]):
            with self.assertRaises(ValueError):
                reduce.clusters(ns)

    def test_scalar_replay(self):
        rng=random.Random(415)
        nodes=[]
        for i in range(150):
            x,y=rng.random()*.5,rng.random()*.5
            nodes.append(node(i,[x,y,x+rng.random()*.5,y+rng.random()*.5],
                              rng.randint(1,9)/10,rng.choice(["car","box","crate","bin"])))
        nodes.extend([node(151,[0,0,1,1],.9,"box"),node(152,[0,0,1,1],.9,"box")])
        for cutoff in (.5,.75,.9):
            old,members=suppression.compact(nodes,cutoff)
            expected={k:[x["id"] for x in v] for k,v in members.items()}
            current=reduce.clusters(nodes,cutoff)
            self.assertEqual(current,expected)
            self.assertEqual(reduce.select(nodes,current,score.metric.category)["score"],old)
        old=suppression.predict(nodes,{},"word")
        self.assertEqual(reduce.links(nodes,suppression.holder),{x["subject_id"]:x["object_id"] for x in old})

    def test_stable_parents(self):
        ns=[node(1,[0,0,1,1],.8,"box"),node(2,[0,0,1,1],.9,"box"),node(3,[.3,.3,.4,.4])]
        self.assertEqual(reduce.links(ns,suppression.holder),{"3":"1"})

    def test_plan(self):
        self.assertEqual(len(register()),576)


if __name__=="__main__":
    unittest.main()
