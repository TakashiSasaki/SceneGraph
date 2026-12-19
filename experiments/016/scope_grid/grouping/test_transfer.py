"""Test the grouping counterfactuals without reading prediction or reference files."""
import unittest
from transfer import simulate
from test_groups import node


class TestTransfer(unittest.TestCase):
    def test_empty_detections_still_count_edges(self):
        rows=list(simulate([], [("a","b","inside"),("b","d","on")],{}))
        self.assertEqual(len(rows),20)
        for _,_,_,count,hit,_,_ in rows:
            self.assertEqual(count["inside_n"],1)
            self.assertEqual(count["all_n"],2)
            self.assertEqual(count["calls"],0)
            self.assertEqual(hit,[])

    def test_hiding_kind_and_restoring_a_parent_by_name(self):
        nodes=[node(f"x{i}",[0.,.02*i,.2,.10+.02*i]) for i in range(12)]
        nodes.append(node("drawer",[0.,0.,1.,1.],kind="container",label="drawer"))
        rows={(k,e):(count,hit,add,lost) for k,o,e,count,hit,add,lost in
              simulate(nodes,[("coin","d","inside")],{"coin":"x0","d":"drawer"}) if o=="registered"}
        self.assertEqual(rows["known","same"][1],["coin"])
        self.assertEqual(rows["unknown","same"][1],[])
        self.assertEqual(rows["unknown","vote"][2],["coin"])
        self.assertEqual(rows["known","vote"][2],[])
        self.assertEqual(nodes[-1]["kind"],"container")

    def test_wrong_ids_fail(self):
        with self.assertRaises((RuntimeError,ValueError)):
            list(simulate([],[],{"a":"fake"}))


if __name__=="__main__":
    unittest.main()
