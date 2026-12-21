import unittest
from collections import Counter
from compare_cpu import compare_graphs, compare_messages, pair_nodes


def node(key, label="book", left=0.):
    return dict(uid=key, label=label, bbox=[left,0.,left+.25,.25])


def graph(nodes, source, owner):
    return dict(nodes=nodes, failed=[],
                edges=[dict(subject_id=source,predicate="inside",object_id=owner)])


class Compare(unittest.TestCase):
    def test_direction_not_order(self):
        a = graph([node("a"),node("b","box")],"a","b")
        b = graph([node("x","box"),node("y",left=.02)],"y","x")
        self.assertEqual(compare_graphs(a,b)["matched_edges"],1)
        self.assertEqual(compare_graphs(a,graph(b["nodes"],"x","y"))["matched_edges"],0)
        self.assertIsNone(compare_graphs(None,b))

    def test_match_is_one_to_one(self):
        old = [node("a"),node("b",left=.5)]
        new = [node("x",left=.3),node("y"),node("z",left=.03),node("s","box",.5)]
        self.assertEqual(pair_nodes(old,new),{"y":"a"})
        self.assertEqual(pair_nodes([],new),{})

    def test_multiplicity_and_text(self):
        a = Counter({("image1","yes"):2,("image2","yes"):1})
        b = Counter({("image1","yes"):1,("image1","no"):1,("image3","yes"):1})
        self.assertEqual(compare_messages(a,b),dict(gpu_ok=3,cpu_ok=3,same_request=2,
                                                    same_request_and_text=1))


if __name__=="__main__":
    unittest.main()
