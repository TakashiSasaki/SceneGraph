"""Check the status/structure distinction against committed graph evidence."""
import unittest
import box_direct
from direct_graphs import records, EGO, GAP, summarize, table


class DirectGraphQuality(unittest.TestCase):
    def test_complete_box_sequence(self):
        rows={(r["model"],r["selection"]):r for r in box_direct.table()}
        for model in "QG":
            before,after,whole=[rows[model,k] for k in ("K2","complement","all")]
            self.assertEqual((before["frames"],after["frames"],whole["frames"]),(60,510,570))
            for key in whole.keys()-{"model","selection"}:
                self.assertEqual(whole[key],before[key]+after[key])
            self.assertEqual(whole["frames"],whole["sealed"]+whole["pending"])
            self.assertEqual(whole["sealed"],sum(whole[k] for k in ("ok","truncated","invalid","other")))
            self.assertEqual(whole["ok"],whole["empty"]+whole["with_nodes"])
        self.assertEqual([rows["Q","all"][k] for k in ("sealed","ok","truncated","with_nodes","kept")],
                         [570,166,404,47,0])
        self.assertEqual([rows["G","K2"][k] for k in ("invalid","invalid_all_blank","invalid_blank_labels")],
                         [44,44,175])
        first=list(box_direct.saved(GAP,"G").values())[:25]
        self.assertEqual(len(first),25)
        self.assertEqual(sum(r["blank_labels"] for _,r in first),81)
        self.assertTrue(all(r["outcome"]=="invalid" and r["blank_labels"]==r["proposed_nodes"]>0
                            and r["kept"]=="-" for _,r in first))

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
