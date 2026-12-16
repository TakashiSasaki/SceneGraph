"""Check split accounting without a model or image input."""
import unittest

import relation_splits as a


class RequestTests(unittest.TestCase):
    def test_repeats_ignores_a_partial_final_edge(self):
        data = '{"subject_id":"c","object_id":"p","predicate":"inside"}'
        r = a.repeats(dict(text='{"edges": ['+data+', '+data+', {"object_id":"p"'))
        self.assertEqual((r["written"],r["distinct"],r["repeated"]),(2,1,1))
        self.assertIsNone(a.repeats(dict(text="cut off before edge list")))

    def setUp(self):
        def call(path,ids,known,status):
            return dict(task="x",image="i",stage="relationships",mode="g",path=path,primary=ids,
                        scope=known,outcome=status,limited=status=="truncated",edge_counts=None,
                        seconds=2,tokens=4,cap=4)
        self.calls=[call("0",["a","b"],["a","b"],"truncated"),call("0.0",["a"],["a"],"ok"),
                    call("0.1",["b"],["b"],"ok")]
        self.record = dict(groups=[dict(primary=["a","b"],extra={"registered":[]})],
                           pairs=[dict(child="k",parent="j",relation="on",child_candidate="a",
                                       parent_candidate="b",both=True,shown={"registered":True})])

    def test_both_halves_can_return_but_lose_the_parent(self):
        r = a.summarize([a.family(self.calls,self.record,2)])[0]
        self.assertEqual((r["split"],r["recovered"],r["lost"],r["usable"]),(1,1,1,0))
        self.assertEqual((r["seconds"],r["cut_seconds"],r["follow_seconds"]),(6,2,4))

    def test_visible_but_rejected(self):
        self.calls[1].update(scope=["a","b"],outcome="invalid")
        r = a.summarize([a.family(self.calls,self.record,2)])[0]
        self.assertEqual((r["recovered"],r["final"],r["usable"]),(0,1,0))

    def test_only_the_affected_leaf_blocks_a_pair(self):
        self.calls[1].update(scope=["a","b"])
        self.calls[2].update(outcome="invalid")
        r = a.summarize([a.family(self.calls,self.record,2)])[0]
        self.assertEqual((r["recovered"],r["final"],r["usable"]),(0,1,1))

    def test_unaccounted_children_are_rejected(self):
        with self.assertRaises(ValueError):
            a.family(self.calls[:2],self.record,2)
        self.calls[2]["primary"]=["a"]
        with self.assertRaises(ValueError):
            a.family(self.calls,self.record,2)
