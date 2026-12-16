import unittest
import csv

import known_relations as kr
import known_overlap as ko


class KnownRelationTest(unittest.TestCase):
    def test_match_reassigns_candidates_and_prevents_double_count(self):
        self.assertEqual(kr.assign({1:{"a","b"},2:{"a"}}),{1:"b",2:"a"})
        self.assertEqual(len(kr.assign({1:{"a"},2:{"a"}})),1)

    def test_distinct_photos_or_predicates_are_never_collapsed(self):
        node=dict(label="person",bbox=[0,0,1,1])
        a=dict(subject=node,object=dict(node,label="hat"),predicate="wearing",primary=False,line=2,id="abc")
        items=[a,dict(a,primary=True,line=5),dict(a,line=3,predicate="on"),dict(a,id="xyz",line=1),
               dict(a,line=4,subject=dict(node,bbox=[0,0,.5,.5]))]
        new,mapping=ko.collapse(items,90)
        self.assertEqual(len(new),4)
        self.assertEqual(mapping,{1:1,2:5,3:3,4:4,5:5})

    def test_both_directions_are_not_unique(self):
        refs=[dict(line=1,predicate="holding")]
        d={1:dict(covered=1,p={"a"},r={"b"})}
        scores,_,_=ko.stats(refs,d)
        self.assertEqual((scores["matched"],scores["opposite"],scores["unidirectional"]),(1,1,0))

    def test_sensitivity_agrees_at_original_scope(self):
        def tab(path):
            with (kr.OUT/path).open(encoding="utf8") as f:
                return list(csv.DictReader(f,delimiter="\t"))
        refs={x["condition"]:x for x in tab("summary.tsv")}
        groups=tab("overlap.tsv")
        self.assertEqual((len(refs),len(groups)),(270,1080))
        for r in groups:
            self.assertLessEqual(int(r["unidirectional"]),int(r["matched"]))
            if r["iou_percent"]=="100":
                prev=refs[r["condition"]]
                for k in ("annotated","covered","matched","complete_images"):
                    self.assertEqual(prev[k],r[k])


if __name__=="__main__":
    unittest.main()
