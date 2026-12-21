import unittest

from evaluate import classify,changes,edge_states
from test_reduce import node


class ScoringTest(unittest.TestCase):
    def setUp(self):
        self.nodes=[node("a",[.1,.2,.3,.4]),node("b",[0,0,.5,.5],label="drawer"),
                    node("c",[0,0,.8,.8],label="box")]
        self.refs=[dict(id=k,parent=p,relation="inside" if p else None,bbox=n["bbox"],category=c)
                   for n,k,p,c in zip(self.nodes,("1","2","3"),("2","3",None),("can","box","box"),strict=True)]
        self.graph=dict(groups=[["a"],["b","c"]],inside={"a":"b","b":"c"})

    def test_types_and_two_links(self):
        first=classify(self.nodes,self.graph,self.refs)
        self.assertEqual(first["counts"]["position_chain"],1)
        self.assertEqual(first["counts"]["typed_hit"],0)
        self.nodes[1]["label"]="box"
        second=classify(self.nodes,self.graph,self.refs)
        c=second["counts"]
        self.assertEqual((c["typed_hit"],c["typed_chain"],c["item_typed_hit"],c["item_typed_shown"]),(2,1,1,0))
        delta=changes(first,second,{"1"})
        self.assertEqual(delta["typed_hit"]["item_gain"],["1"])
        self.assertEqual(delta["position_hit"]["loss"],[])

    def test_lost_node(self):
        with self.assertRaises(ValueError):
            classify(self.nodes[:2],self.graph,self.refs)
        with self.assertRaises(ValueError):
            classify(self.nodes,dict(self.graph,inside={"q":"b"}),self.refs)
        with self.assertRaises(ValueError):
            classify(self.nodes,dict(self.graph,groups=[["a","b"],["b","c"]]),self.refs)

    def test_edge_partition(self):
        states=edge_states({"a":"b","b":"a","c":"a","d":"e"},{"1":"a","2":"b","3":"c"},{"1":"2","2":"3"})
        self.assertEqual(states,dict(correct=1,reverse=1,wrong=1,unmatched=1))


if __name__=="__main__":
    unittest.main()
