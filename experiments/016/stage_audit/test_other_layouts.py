"""Cross-layout measurement must retain absent pairs and lose no units."""
import unittest
from test_parent_context import node
import other_layouts as a


def item(i, n, parent=None, pixels=100, correct=True):
    return dict(truth_id=i,prediction=n,relation="inside",parent=parent,pixels=pixels,name_correct=correct)


class AlternateScenes(unittest.TestCase):
    def test_hidden_parents_are_excluded_but_failed_detections_remain(self):
        child = node("a",[.1,.1,.2,.2])
        details = [item("x","a","y"),item("y",None,"z"),item("z",None,pixels=0)]
        groups,pairs = a.trace([child],details)
        self.assertEqual(len(pairs),1)
        self.assertFalse(pairs[0]["both"])
        self.assertEqual(pairs[0]["shown"],[])

    def test_a_wrong_name_is_not_a_typed_match(self):
        nodes = [node("a",[.1,.1,.2,.2]),node("b",[0,0,1,1])]
        groups,pairs = a.trace(nodes,[item("x","a","y"),item("y","b",correct=False)])
        self.assertTrue(pairs[0]["both"])
        self.assertFalse(pairs[0]["typed"])
        self.assertCountEqual(pairs[0]["shown"], a.METHODS)
        result = a.summarize([dict(nodes=2,groups=groups,pairs=pairs,meta=dict(clip_id="d",scene=1),condition="test")])
        for r in result:
            self.assertEqual((r["shown"],r["typed_shown"],r["calls"]),(1,0,1))

    def test_rejects_one_id_for_both_roles(self):
        with self.assertRaises(ValueError):
            a.trace([node("a",[.1,.1,.2,.2])],[item("x","a","y"),item("y","a")])

    def test_single_reference_parent_may_serve_two_groups(self):
        groups = [dict(primary=["a"],extra={"c":["z"]}),dict(primary=["b","z"],extra={"c":[]})]
        options = a.available(groups,"c")
        self.assertEqual(options["a"],{"z"})
        self.assertEqual(options["b"],{"z"})
        self.assertEqual(options["z"],{"b"})
