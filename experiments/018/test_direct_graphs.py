"""Check the status/structure distinction against committed graph evidence."""
import unittest
from direct_graphs import records, EGO, GAP, summarize, table


class DirectGraphQuality(unittest.TestCase):
    def test_detect_self_reference_and_empty(self):
        e={"subject_id":"a","predicate":"inside","object_id":"a"}
        r=dict(nodes=[dict(id="a")],data={"edges":[e]},issues=[e],edges=[])
        self.assertEqual(summarize(r)["self_only"],1)
        self.assertEqual(summarize(dict(r,data={"edges":[]},issues=[]))["self_only"],0)
        with self.assertRaisesRegex(ValueError,"invalid retained"):
            summarize(dict(r,edges=[e],issues=[]))
        with self.assertRaisesRegex(ValueError,"partition"):
            summarize(dict(r,issues=[]))

    def test_sealed_slices(self):
        totals={(r["number"],r["model"]):r for r in table()}
        for m,expected in [("Q",(915,574,4,1,1)),("G",(915,312,311,307,1891))]:
            row=totals[EGO.number,m]
            self.assertEqual(tuple(row[k] for k in ("frames","r1_ok","with_nodes","with_edges","kept")),expected)
        box=[r for r in records(GAP,"Q") if r["index"]<=287]
        self.assertEqual(len(box),17)
        self.assertEqual(sum(x["index"]>275 for x in box),11)
        self.assertTrue(all(x["self_only"] and x["self_edges"]==2 and x["nodes"]==2 and x["kept"]==0 for x in box))


if __name__=="__main__":
    unittest.main()
