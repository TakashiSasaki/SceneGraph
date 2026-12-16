"""Checks for candidate context, with no image, label or truth input needed to rank proposals."""
import unittest
import parent_context as a


def node(i,box,label="object",kind="unknown"):
    return dict(id=i,bbox=box,label=label,kind=kind)


class ContextTests(unittest.TestCase):
    def test_unknown_is_excluded_only_in_registered(self):
        child = node("child",[.2,.2,.3,.3])
        parent = node("parent",[.1,.1,.6,.6],"box")
        choices = a.alternate([child],[child,parent])
        self.assertEqual(choices["registered"],[])
        self.assertEqual(choices["label_near"],["parent"])
        self.assertEqual(choices["cover"],["parent"])
        self.assertEqual(parent["kind"],"unknown")

    def test_capacity_and_one_to_one(self):
        def box(i):
            return [i/12,0,(i+1)/12,1]
        nodes = [node(str(i),box(i)) for i in range(8)]
        truth = {x["id"]:dict(x,pixels=4,parent=str(int(x["id"])+4),relation="inside") for x in nodes}
        groups = []
        for i,subset in enumerate([nodes[:4],nodes[4:]]):
            groups.append(dict(group=i,primary=[n["id"] for n in subset],extra=a.alternate(subset,nodes)))
        pairs,bound = a.opportunity(nodes,groups,dict(objects=truth))
        self.assertEqual((len(pairs),bound),(4,3))
        self.assertTrue(all(r["both"] and not r["shown"]["registered"] for r in pairs))
        self.assertEqual(sum(r["shown"]["largest"] for r in pairs),3)

    def test_same_box_does_not_identify_both_endpoints(self):
        n = node("a",[0,0,1,1])
        truth = {"x":dict(n,id="x",parent="y",pixels=12,relation="inside"),
                 "y":dict(n,id="y",parent=None,pixels=4,relation="on")}
        groups = [dict(group=0,primary=["a"],extra=a.alternate([n],[n]))]
        pairs,capacity = a.opportunity([n],groups,dict(objects=truth))
        self.assertEqual((len(pairs),capacity),(1,0))
        self.assertFalse(pairs[0]["any_both"])

    def test_bound_can_use_one_parent_for_multiple_children(self):
        nodes = [node("a",[0,0,.2,.2]),node("b",[.7,.7,.9,.9]),node("c",[0,0,1,1],"box")]
        gt = {n["id"]:dict(n,pixels=1,parent="c" if n["id"]!="c" else None,relation="inside") for n in nodes}
        groups = [dict(group=i,primary=[n["id"] for n in part],extra=a.alternate(part,nodes))
                  for i,part in enumerate((nodes[:2],nodes[2:]))]
        pairs,cap = a.opportunity(nodes,groups,dict(objects=gt))
        self.assertEqual((len(pairs),cap), (2,2))
        self.assertTrue(all(x["shown"]["cover"] for x in pairs))
