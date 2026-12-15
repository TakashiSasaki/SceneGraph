import unittest
import rank as r


def example():
    return dict(outcome="ok",condition="R1-G",task_id="R1-G/x",source_ref="source",clip_id="a",frame_id="a:1",
        t_ms=9,nodes=[dict(id="a",label="cable",bbox=[.3,.3,.4,.4]),
                      dict(id="b",label="bag",bbox=[.2,.2,.8,.8])],
        edges=[dict(subject_id="a",object_id="b",predicate="inside")])


class Checks(unittest.TestCase):
    def test_disjoint(self):
        qs=r.read_queries()
        self.assertEqual(r.Counter(q["intent"] for q in qs),dict(object=12,container=6,unresolved=6))
        for q in qs:
            self.assertFalse({"cutoff_ms","status","visible_frames","clip_id","note","parent_frames"}&q.keys())
        f=r.nested_run.checked()
        rows=list(r.rank(f,{},qs))
        totals,_=r.score(rows)
        for k,n in [("visible",6),("parent_only",3)]:
            self.assertEqual(totals["prefix/clock/recent/text/"+k]["top1"],n)
        self.assertNotIn("top1",totals["clip/clock/recent/text/unknown"])

    def test_containment(self):
        q=dict(target="計測",intent="container",literal="coiled probe cable",cues=[])
        row=example()
        hits=r.evidence(row,q,"container")
        self.assertEqual([h["object_id"] for h in hits],["a","b"])
        self.assertGreater(hits[0]["score"],hits[1]["score"])
        self.assertTrue(hits[0]["container_lead"])
        self.assertFalse(r.evidence(dict(row,outcome="truncated"),q,"container"))
        row["edges"].append(dict(subject_id="b",object_id="a",predicate="inside"))
        bad=r.evidence(row,q,"container")
        self.assertEqual([h["object_id"] for h in bad],["b"])
        self.assertEqual(bad[0]["route_status"],"cycle")

    def test_scope(self):
        f=example()
        h=[dict(f,score=[1],object_id="a"),dict(f,score=[1],object_id="b",frame_id="b:1",clip_id="b")]
        cut=dict(clip_id="a",cutoff_ms=8)
        self.assertEqual(r.order(h,"prefix",cut),[])
        self.assertEqual(r.order(h,"clip",cut),h[:1])
        self.assertEqual(r.order(h[::-1],"library"),h)
        with self.assertRaises(ValueError):
            r.order(h,"library",cut)
        with self.assertRaises(ValueError):
            r.order(h,"library",control="recent")

    def test_tokens(self):
        self.assertEqual(r.phrases(["phone"],"headphones"),[])
        self.assertEqual(r.phrases(["box"],"3 boxes"),["box"])

    def test_dry(self):
        spec,f=r.plan("d")
        records={c:[dict(example(),**{k:item[k] for k in ("clip_id","frame_id","t_ms")},condition=c)
                    for item in f] for c in spec["conditions"]}
        rows=list(r.rank(f,records,spec["requests"]))
        self.assertEqual(len(rows),spec["planned"])
        scores,cases=r.score(rows)
        self.assertEqual(len(rows),len(cases))
        self.assertEqual(scores["library/R2-D/names/text/visible"]["n"],6)


if __name__=="__main__":
    unittest.main()
