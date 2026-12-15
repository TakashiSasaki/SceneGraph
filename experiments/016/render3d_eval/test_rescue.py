import copy
import unittest

from rescue import decode, diagnose, rectangle


def node(name, label):
    return dict(id=name,label=label,bbox=[100,200,300,400],text="P7",kind="item",color="red")


def edge(a,b):
    return dict(subject_id=a,predicate="inside",object_id=b)


class Partial(unittest.TestCase):
    def test_coordinates_only(self):
        row = node("n1","")
        data = dict(nodes=[row],edges=[])
        before = copy.deepcopy(data)
        result = decode("G",data)
        self.assertEqual(data,before)
        self.assertEqual(result["discard"]["nodes"],[])
        box = result["boxes"]["nodes"][0]
        self.assertEqual(box["bbox"],[.2,.1,.4,.3])
        self.assertEqual((box["text"],box["kind"],box["label"]),("","unknown",""))
        self.assertEqual(rectangle("Q",row["bbox"]),[.1,.2,.3,.4])
        for coords in ([2,3,1,4],[1,1,1,2],[-1,0,3,4],[1,2,3,1001],[1,True,3,4]):
            self.assertIsNone(rectangle("G",coords))

    def test_drop_incident_and_illegal_edges(self):
        data = dict(nodes=[node("n1","box"),node("n2","A1"),node("n3","")],
                    edges=[edge("n1","n2"),edge("n3","n2"),edge("n1","n3"),
                           edge("n1","n1"),edge("n1","n2"),edge("n1","n4")])
        res = decode("G",data)
        self.assertEqual(res["discard"]["edges"],[edge("n1","n2")])
        self.assertEqual(res["discard"]["nodes"][1]["label"],"A1")
        self.assertEqual(res["boxes"]["edges"],[])
        self.assertEqual(res["stats"]["edge_missing_or_removed_node"],3)
        self.assertEqual(res["stats"]["edge_self"],1)

    def test_no_id_guessing(self):
        data = dict(nodes=[node("n1","book"),node("n1","bin"),node("n2","box")],
                    edges=[edge("n1","n2")])
        res = decode("G",data)
        self.assertEqual(len(res["discard"]["nodes"]),1)
        self.assertEqual(len(res["boxes"]["nodes"]),3)
        self.assertEqual(res["discard"]["edges"],[])

    def test_pilot(self):
        results, rows = diagnose("pilot", ["G","Q"])
        g = results["results"]["G"]
        self.assertEqual(g["original"],{"invalid":6})
        self.assertEqual(g["diagnostic"]["node_empty_label"],17)
        self.assertEqual(g["diagnostic"]["removed_edges"],19)
        self.assertEqual(g["metrics"]["discard"]["groups"]["all"]["code_exact"],8)
        self.assertEqual(g["metrics"]["discard"]["groups"]["all"]["named"],0)
        self.assertEqual(g["metrics"]["boxes"]["groups"]["all"]["matched"],28)
        self.assertEqual(g["code_errors"],{"A1 → AI":3})
        self.assertEqual(g["extra_position_types"],{"container":3})
        self.assertEqual(results["results"]["Q"]["diagnostic"]["from_invalid"],0)
        self.assertEqual(sum(r["derived"] is None for r in rows),3)


if __name__ == "__main__":
    unittest.main()
