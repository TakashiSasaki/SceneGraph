import unittest

import detect as a
import relations as h


def node(i,label,box):
    return dict(id=i,label=label,bbox=box)


class VocabularyTest(unittest.TestCase):
    def test_same_queries_everywhere(self):
        images=list(a.stream_rows(a.SOURCE))
        jobs,units=a.matrix(images)
        self.assertEqual((384,384),(len(jobs),len(units)))
        self.assertEqual(16,len({t["query"] for t in jobs}))
        for item in images:
            self.assertEqual(16,len({q["query"] for q in jobs if q["unit"]==item["id"]}))
            self.assertEqual(16,len({q["condition"] for q in units if q["id"]==item["id"]}))
        self.assertTrue(all(len(t["additional"])==14 for t in units if t["mode"]=="fixed"))

    def test_support_and_neighbor(self):
        n=[node("a","book",[.1,.2,.2,.4]),node("b","book",[.21,.21,.29,.4]),
           node("c","book",[.1,.5,.15,.75]),node("d","shelf",[.05,.41,.8,.46])]
        self.assertEqual("b",h.neighbor(n[0],n))
        self.assertIsNone(h.neighbor(n[1],n))
        self.assertEqual("on",h.possible(n[0],n[3])[-1])
        self.assertIsNone(h.possible(n[2],n[3]))
        edges,_=h.spatial(n)
        self.assertEqual({"left_of","on"},{e["predicate"] for e in edges if e["subject_id"]=="a"})

    def test_compartment_and_box_and_room(self):
        n=[node("a","bead",[.15,.15,.20,.20]),node("b","compartment",[.10,.10,.3,.3]),
           node("c","box",[.05,.05,.55,.55]),node("d","room",[0,0,1,1])]
        edges,_=h.spatial(n)
        self.assertEqual([("a","inside","b"),("b","part_of","c"),("c","located_in","d")],
                         [(e["subject_id"],e["predicate"],e["object_id"]) for e in edges])

    def test_no_two_node_cycle(self):
        a=node("a","desk",[.14,.31,.38,.39])
        b=node("b","box",[.10,.12,.42,.38])
        edges,trace=h.spatial([a,b])
        self.assertEqual(1,len(edges))
        self.assertEqual("cycle",trace["b"][0]["reason"])

    def test_preserve_old_id_and_allow_only_fixed_label_override(self):
        row=dict(index=1,score=.22,decoded={"0.25":""},xyxy=[30,40,80,90])
        result=dict(width=100,height=100,rows=[row],query="compartment.")
        old=[node("n8","bottle",[0,0,.1,.1])]
        for style,cut,n in (("one",.2,1),("fixed",.3,1),("fixed",.2,2)):
            items=h.fuse(old,[result],style,cut,a.r)
            self.assertEqual(old[0],items[0])
            self.assertEqual(n,len(items))
            if n==2:
                self.assertEqual(("x1","compartment"),(items[1]["id"],items[1]["label"]))
        self.assertEqual("",row["decoded"]["0.25"])


if __name__=="__main__":
    unittest.main()
