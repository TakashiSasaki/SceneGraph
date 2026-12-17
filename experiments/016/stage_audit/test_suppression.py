"""Unit tests for location-only clustering and direct parent inference."""
import copy
import unittest

import suppression as s


def proposal(i,x,w,score=.9,word="box"):
    return dict(id=i,kind="unknown",label=word,bbox=[x,x,x+w,x+w],score=score)


class SuppressionTests(unittest.TestCase):
    def test_keep_best_and_store_aliases(self):
        a = proposal("a",0,.4,score=.7)
        b = proposal("b",0,.4,word="book")
        c = proposal("c",.45,.5)
        nodes = [a,c,b]
        old = copy.deepcopy(nodes)
        kept,m = s.compact(nodes,.75)
        self.assertEqual(kept,[c,b])
        self.assertEqual(m["b"],[b,a])
        self.assertEqual(nodes,old)
        self.assertEqual(s.compact(nodes,None)[0],nodes)

    def test_avoid_transitive_suppression(self):
        nodes = [proposal(str(i),i*.075,.5) for i in range(3)]
        kept,groups = s.compact(nodes,.5)
        self.assertEqual(kept,[nodes[0],nodes[2]])
        self.assertEqual(groups["0"],nodes[:2])

    def test_pick_immediate_parent_and_two_step_chain(self):
        nodes = [proposal("a",.35,.1),proposal("b",.2,.5),proposal("c",0,1)]
        objects = {n["id"]:dict(n,pixels=1,category="box",parent=p,relation="inside")
                   for n,p in zip(nodes,["b","c",None])}
        result = s.inspect(nodes,dict(objects=objects),.75)
        for tag in ("word","voted","geometry"):
            c = result["methods"][tag]["counts"]
            self.assertEqual((c["correct"],c["typed_correct"],c["two_steps"]),(2,2,1))
        self.assertEqual(result["methods"]["kind"]["counts"]["predicted"],0)

    def test_geometry_does_not_prove_inside(self):
        nodes = [proposal("a",.1,.3),proposal("b",0,.8)]
        objects = {n["id"]:dict(n,pixels=1,category="box",parent=p,relation="on")
                   for n,p in zip(nodes,["b",None])}
        result = s.inspect(nodes,dict(objects=objects),None)
        c = result["methods"]["voted"]["counts"]
        self.assertEqual((c["other_relation"],c["correct"]),(1,0))

    def test_partial_children_have_no_credit_if_unmatched(self):
        x,y = proposal("x",.1,.05),proposal("y",.3,.2)
        scored = s.check_edges([dict(subject_id="x",object_id="y",predicate="inside")],
                               {"c":x},{},{"c":"p"},{"c"})
        self.assertEqual(scored["counts"]["unmatched"],1)
        self.assertEqual(scored["correct"],[])

    def test_partial_overlap_is_not_enough(self):
        child = proposal("small",.4,.3)
        parent = proposal("parent",0,.6)
        nodes,groups = s.compact([child,parent],None)
        self.assertEqual(len(s.predict(nodes,groups,"word")),1)
        self.assertFalse(s.predict(nodes,groups,"geometry"))
        self.assertFalse(s.predict(nodes,groups,"voted"))
