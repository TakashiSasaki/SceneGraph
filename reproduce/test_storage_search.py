"""Small clock, leakage, graph and ranking tests without model weights."""
import unittest
import numpy as np

import storage_search as m


def toy_records():
    frames,clock,qs = m.study()
    toy = []
    for row in frames:
        for c in m.s.CONDITIONS:
            graph = c not in m.s.CAPTIONS
            nodes = [dict(id="n1",bbox=[.1,.1,.3,.3],label="brush",color="blue",text="A2"),
                     dict(id="n2",bbox=[0.,0.,.5,.5],label="box",color="red",text="")]
            edge = dict(subject_id="n1",predicate="inside",object_id="n2")
            toy.append(dict(row,condition=c,outcome="ok",run_id="storage-v1",task_id=c+"/"+row["id"],
                            text="" if graph else "one brush",nodes=nodes if graph else [],
                            edges=[edge] if graph else []))
    return toy


class TestClock(unittest.TestCase):
    def test_nanosecond(self):
        q = dict(segment="u01",at_ms=1)
        f = dict(clip_id="u01_right",camera_id="right",head_relative_ns=1_000_000)
        self.assertTrue(m.allowed(f,q,"both"))
        self.assertFalse(m.allowed(f,q,"head"))
        for t in (-1,1_000_001):
            self.assertFalse(m.allowed(dict(f,head_relative_ns=t),q,"both"))
        self.assertFalse(m.allowed(dict(f,clip_id="u02"),q,"both"))

    def test_targets(self):
        answers = m.answers()
        for scope,ceilings in (("head",(93,13,10)),("both",(112,15,13))):
            groups = [x for x in m.registration()["observations"] if x["scope"]==scope]
            n = sum(len(x["eligible"]) for x in groups)
            direct = sum(answers[x["query"]]["role_frame"] in x["eligible"] for x in groups)
            full = sum(set(answers[x["query"]]["checkpoints"].split())<=set(x["eligible"]) for x in groups)
            self.assertEqual((n,direct,full),ceilings)

    def test_later_words_do_not_travel_backwards(self):
        frames,clock,qs = m.study()
        f = [x for x in frames if m.allowed(clock[x["sha256"]],qs[0],"head")]
        full = toy_records()
        data = {(r["sha256"],r["condition"]):r for r in full}
        expected = m.index_for(f,data)
        for r in full:
            if not m.allowed(clock[r["sha256"]],qs[0],"head"):
                r["outcome"]="failed"
                r["text"]="future"
                r["nodes"]=[{"label":"forbidden"}]
        self.assertEqual(m.index_for(f,data),expected)

    def test_edge_only(self):
        f = m.study()[0][:2]
        full = toy_records()
        data = {(r["sha256"],r["condition"]):r for r in full}
        first,second = [x["sha256"] for x in f]
        source = m.index_for(f,data)["R1-Q"]
        self.assertIsNone(source[first][0]["previous"])
        self.assertEqual(source[second][0]["previous"]["key"],first)
        self.assertIn("inside red box",source[first][0]["position"])
        self.assertNotIn("inside",source[first][0]["screen"])
        data[first,"R1-Q"]["edges"]=[]
        revised = m.index_for(f,data)["R1-Q"]
        self.assertEqual(source[first][0]["screen"],revised[first][0]["position"])
        self.assertEqual(source[second][0]["position"],revised[second][0]["position"])
        self.assertNotEqual(source[second][0]["history"],revised[second][0]["history"])


class TestScores(unittest.TestCase):
    def test_empty_and_missing(self):
        t = dict(query="q",role_frame="b",checkpoints="a b")
        r = dict(eligible=["a","b"],query="q",ranked=[],scope="both",method="example")
        x = m.measure(r,t)
        self.assertEqual((x["abstain"],x["top3"],x["all5"],x["rr"]),(1,0,0,0))
        x = m.measure(dict(r,ranked=[dict(frame="b")]),t)
        self.assertEqual((x["top3"],x["all5"],x["rr"]),(1,0,1))
        for order in (["a","a"],["c"]):
            with self.assertRaises(ValueError):
                m.measure(dict(r,ranked=[dict(frame=k) for k in order]),t)

    def test_complete_with_ties(self):
        ctx = m.contexts(toy_records())
        def unit(n):
            x = np.zeros((n,384))
            x[:,0]=1.
            return x
        vectors = dict(documents=unit(len(ctx[3])),queries=unit(15))
        ranked = list(m.rank_windows(ctx,vectors))
        self.assertEqual(len(ranked),2550)
        for x in ranked:
            if x["method"]=="R1-Q/position":
                self.assertEqual(x["eligible"],[k["frame"] for k in x["ranked"]])
                self.assertEqual({k["candidate"] for k in x["ranked"]},{"n1"})
        scores = m.scores(ranked)
        self.assertEqual(len(scores["scores.tsv"].splitlines()),171)
        self.assertEqual(len(scores["paired.tsv.gz"].splitlines()),1432)
        with self.assertRaises(ValueError):
            m.scores(ranked[:-1])
        ranked[0]["eligible"].append("extra")
        with self.assertRaises(ValueError):
            m.scores(ranked)


if __name__=="__main__":
    unittest.main()
