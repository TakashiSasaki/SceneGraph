import unittest
import numpy as np

import matched
import replay as d


class TestLabels(unittest.TestCase):
    def test_token_positions(self):
        q="bookshelf. remote control."
        self.assertEqual(d.terms(q,[(0,0),(0,5),(5,8),(8,9),(9,10),(11,17),(18,25),(25,26),(0,0)]),
                         [("bookshelf",[1,2,3]),("remote control",[5,6])])
        with self.assertRaises(ValueError):
            d.terms(q,[(0,5),(5,8),(11,17),(18,25)])

    def test_same_box_is_only_used_once(self):
        n=dict(id="n",label="book",bbox=[0,0,1,1])
        a=dict(id="a",category="book",bbox=n["bbox"])
        b=dict(a,id="b",category="box")
        hits=d.best_assignment([n],[["book","box"]],[a,b])
        self.assertEqual(len(hits),1)
        hits=d.best_assignment([n,dict(n,id="w")],[["book","box"],["book"]],[a,b])
        self.assertEqual(hits,{"b":"n","a":"w"})

    def test_top_names_and_threshold(self):
        proposals=[[dict(words=["book","pencil","folder"],rank=[2,0,1],values=np.array([.16,.15,.3]))]]
        node=dict(label="folder",raw_index=[0,0])
        self.assertEqual(d.named(node,proposals,1),["folder"])
        self.assertEqual(d.named(node,proposals,3),["folder","book"])

    def test_name_isnt_identification(self):
        q=dict(id="q",code="III",label="book",hint="")
        base=dict(label="folder",color="",text="",bbox=[0,0,.4,.4])
        nodes=[dict(base,id="n1"),dict(base,id="n2",bbox=[.55,.55,.95,.95])]
        labels=[["folder","book"]]*2
        correct=matched.probe(q,nodes[1],nodes,labels)
        other=matched.probe(q,nodes[0],nodes,labels)
        self.assertEqual(correct["returned"],other["returned"])
        self.assertEqual((correct["counts"]["hit1"],correct["counts"]["hit3"]),(0,1))
        self.assertEqual(other["counts"]["hit1"],1)

    def test_book_counts_separate_room(self):
        cases=d.c.unpack(d.HERE/"reports/predictions.jsonl.gz")
        refs,_=d.c.refs()
        nums={i:sum(t["category"]=="book" for t in r["nodes"].values())
              for i,r in refs.items() if r["medium"]=="synthetic"}
        self.assertEqual((nums["p09"],nums["p15"],sum(nums.values())),(1,44,45))
        r,=[x for x in cases if x["id"]=="p15" and x["cut"]==.2 and x["mode"]=="fixed_plus_top2"]
        self.assertEqual(sum(refs["p15"]["nodes"][i]["category"]=="book" for i in r["hits"]),40)


if __name__=="__main__":
    unittest.main()
