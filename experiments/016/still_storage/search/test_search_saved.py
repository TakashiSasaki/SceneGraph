import unittest

import search_saved as a


def node(key,color=""):
    return dict(id=key,label="bottle",bbox=[0,0,1,1],color=color)


def edge(x,y):
    return dict(subject_id=x,object_id=y,predicate="inside")


def route(edges):
    keys = sorted({"a","b","c","d"} | {k for e in edges for k in e})
    nodes = [node(k) if k in "abcd" else dict(node(k),label="box") for k in keys]
    return a.candidates(dict(nodes=nodes,edges=[edge(x,y) for x,y in edges]),"bottle",None,"",False)[1]


class Selection(unittest.TestCase):
    def test_protocol(self):
        refs,qs,tasks = a.plan()
        self.assertEqual(len(tasks),5184)
        self.assertEqual(len(refs),24)
        self.assertEqual(len({(t["family"],t["condition"],t["image"],t["policy"]) for t in tasks}),5184)

    def test_single_path_in_top_three(self):
        cards = route([("c","x"),("d","y")])
        self.assertEqual(len(cards),3)
        self.assertEqual(a.select(cards,"single_route"),[cards[2]])
        self.assertEqual(a.select(cards,"top1"),[cards[0]])
        self.assertEqual(a.select([], "hint"),[])

    def test_conflict_and_cycle(self):
        cards = route([("a","x"),("a","y"),("b","x"),("x","b"),("c","z")])
        self.assertEqual([x["status"] for x in cards],["ambiguous","cycle","answered"])
        self.assertEqual(a.select(cards,"single_route"),[cards[-1]])

    def test_good_and_bad_on_one_image(self):
        cards = route([("a","x"),("b","y")])
        self.assertFalse(a.select(cards,"single_route"))
        counts,_ = a.result(cards,cards,["b","y"],["inside"],True,True)
        self.assertEqual((counts["guides"],counts["full"],counts["bad_path"],counts["review"]),(2,1,1,0))
        real,_ = a.result(cards,cards,["b","y"],["inside"],False,True)
        self.assertEqual((real["bad_path"],real["review"]),(0,1))

    def test_stop_at_reference_end(self):
        cards = route([("a","x"),("x","y")])
        synthes,_ = a.result(cards,cards,["a","x"],["inside"],True,True)
        partial,_ = a.result(cards,cards,["a","x"],["inside"],False,True)
        self.assertEqual((synthes["first"],synthes["bad_first"],synthes["bad_path"],partial["full"]),(1,0,1,1))

    def test_hint_and_code(self):
        self.assertTrue(a.supports(node("a","gray"),None,"silver"))
        self.assertFalse(a.supports(node("a"),None,"silver"))
        self.assertFalse(a.supports(dict(node("b"),text="P70"),"P7",""))
        self.assertTrue(a.supports(dict(node("b"),text="box P7"),"P7",""))
        self.assertTrue(a.supports(node("a"),None,"bottom_left"))

    def test_failed_and_empty(self):
        failed,_ = a.result([],[],[None,None],["on"],True,False)
        valid,_ = a.result([],[],[None,None],["on"],True,True)
        self.assertEqual(sum(failed.values()),0)
        self.assertEqual(sum(valid.values()),1)
