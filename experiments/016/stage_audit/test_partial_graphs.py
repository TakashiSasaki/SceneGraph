"""Regression tests for the C01 post-hoc audit. All graphs below are artificial."""
import unittest
import partial_graphs as p


def node(i, label="box"):
    return dict(id=i,kind="container",label=label,bbox=[0.,0.,1.,1.],color="",text="")


def edge(a,b,pred="inside"):
    return dict(subject_id=a,predicate=pred,object_id=b)


class Partial(unittest.TestCase):
    def test_duplicate_quarantined_both_times(self):
        scope = [node(k) for k in "abcd"]
        data = dict(nodes=[*scope,node("a","new")],edges=[edge("a","b"),edge("b","c")])
        fixed, problems = p.screen("G", scope, data)
        self.assertEqual(problems["duplicate"], ["a"])
        self.assertEqual([x["id"] for x in fixed["nodes"]],list("bcd"))
        self.assertEqual(fixed["edges"],[edge("b","c")])
        self.assertEqual(len(data["nodes"]),5)

    def test_empty_and_unexpected_not_filled(self):
        scope = [node("a"),node("b"),node("c")]
        data = dict(nodes=[node("a"," "),node("b"),node("z")],edges=[edge("a","b"),edge("b","z")])
        fixed, problems = p.screen("Q",scope,data)
        self.assertEqual((problems["blank"],problems["other"]),(["a"],["z"]))
        self.assertEqual(fixed["nodes"],[node("b")])
        self.assertFalse(fixed["edges"])

    def test_dispute_is_not_a_choice(self):
        nodes=[node(k) for k in "abcd"]
        edges=[edge("a","b"),edge("a","c"),edge("a","d","left_of"),edge("d","c")]
        safe=p.one_parent(dict(nodes=nodes,edges=edges))
        self.assertEqual(safe["edges"],edges[2:])
        self.assertEqual(safe["nodes"],nodes)

    def test_splits(self):
        groups = [list("12345"),list("67")]
        self.assertEqual(p.subjects(groups,"0.0.0"),["1","2"])
        self.assertEqual(p.subjects(groups,"0.1"),["4","5"])
        with self.assertRaises(ValueError):
            p.subjects(groups,"1.2")
