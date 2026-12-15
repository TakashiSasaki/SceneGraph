import unittest
from unittest.mock import patch

import capture
import readcuts
import ranking
import replay
import assess
from capture import regions


def node(label,box,score=.35):
    return dict(label=label,bbox=box,score=score,id="n1")


def detection(raw="2",box=(0,.1,.1,.3),source="s",conf=60.,mode="cut",degree=90):
    return {"raw":raw,"bbox":list(box),"source":source,"image":"a","index":0,"angle":degree,
            "pass":mode,"conf":conf}


class Geometry(unittest.TestCase):
    def test_round_after_margin_and_clip(self):
        self.assertEqual(capture.rect([.1,.2,.35,.45],[100,200],.1),[7,35,38,95])
        self.assertEqual(capture.rect([.01,0,.999,1],[100,200],.1),[0,0,100,200])
        with self.assertRaises(ValueError):
            capture.rect([0,0,0,1],[10,10],0)

    def test_eligibility(self):
        self.assertTrue(capture.item(node("book spine",[0,0,.4,1])))
        self.assertFalse(capture.item(node("book",[0,0,.41,1])))
        self.assertFalse(capture.item(node("bookshelf",[0,0,.1,1])))

    def test_shared_rects_and_source_links(self):
        k="a"
        frame={k:dict(input="h",nodes=[node("book",[0,0,.25,1])])}
        groups={"common/R2-D":frame,"single/R2-low":frame}
        plan=capture.enumerate_rects(groups,{k:dict(size=[100,100],sha256="h")})
        self.assertEqual((len(plan["tasks"]),len(plan["by_role"])),(2,4))
        self.assertEqual(ranking.selected_crops("single/R2-low",frame,plan,"item_d40"),(set(),0))
        self.assertNotEqual(ranking.selected_crops("single/R2-low",frame,plan,"item"),
                            ranking.selected_crops("single/R2-low",frame,plan,"item10"))

    def test_rotated_back_to_original_page(self):
        # Original local x[2,8], y[3,6] in a 20x10 crop. Integer coordinates scaled threefold.
        t=dict(rect=[10,40,30,50],size=[100,100],key="s",ordinal=0,image="a")
        receipt=dict(key="s",ordinal=0,passes=[])
        for angle,shape,local in ((0,[60,30],[6,9,18,9]),(90,[30,60],[9,36,9,18]),(270,[30,60],[12,6,9,18])):
            data="\t".join(map(str,[5,1,1,1,1,1,*local,95.5,"2"]))
            receipt["passes"].append(dict(angle=angle,size=shape,tsv=data))
        result=readcuts.restore(t,receipt)
        self.assertEqual(len(result),3)
        for w in result:
            for a,b in zip(w["bbox"],[.12,.43,.18,.46]):
                self.assertAlmostEqual(a,b)
        receipt["passes"][1]["angle"]=0
        with self.assertRaises(ValueError):
            readcuts.restore(t,receipt)

    def test_minimum_possible_overlap(self):
        t=dict(image="a",bbox=[.10,.20,.30,.40],kind="volume")
        rects=[dict(key="s",image="a",rect=[0,0,20,100],size=[100,100])]
        x=assess.possible(rects,{"s"},[t],{"q":t})
        self.assertEqual(x["words_possible"],1)
        self.assertEqual(x["complete_extent"],0)
        rects[0]["rect"][2]=19
        self.assertEqual(assess.possible(rects,{"s"},[t],{"q":t})["unreachable"],["q"])


class Retrieval(unittest.TestCase):
    def test_angle_confidence_filters_have_no_target_input(self):
        source={"s":[detection(conf=59),detection(degree=270)]}
        self.assertEqual(len(ranking.select_words(source,{"s"},"item_0")),0)
        self.assertEqual(len(ranking.select_words(source,{"s"},"item_ocr60")),1)
        self.assertEqual(len(ranking.select_words(source,{"s"},"item")),2)

    def test_fusion_reconsiders_overlap(self):
        old=detection(mode="en3",conf=97)
        new=detection(conf=95)
        choice=ranking.rank([old,new],"2",("en3","cut"))
        self.assertEqual(choice,[old])
        new["conf"]=98
        self.assertEqual(ranking.rank([old,new],"2",("en3","cut")),[new])
        self.assertFalse(ranking.rank([detection(raw="12")],"2",("cut",)))

    def test_maximum_pairs_and_label_gate(self):
        refs=[dict(image="a",bbox=b,token="2") for b in ([0,0,1,1],[0,0,.5,1])]
        words=[dict(detection(raw=x,box=b),uid=x) for x,b in (("2",[0,0,.5,1]),("3",[.5,0,1,1]))]
        edges=assess.overlap_graph(refs,words)
        for textual in (False,True):
            self.assertEqual(assess.cardinality(edges[textual],{"2","3"}),
                             regions.score.count_matches(refs,words,textual))
        self.assertEqual(assess.cardinality(edges[False],{"2"}),1)
        self.assertEqual(assess.cardinality(edges[False],{"2","3"}),2)

    def test_native_warning_scope_and_missing_angle(self):
        raw="PASS x 0\nPASS x 90\nnative warning\nPASS x 270\nEND\n"
        p=dict(tasks=[dict(key="x")])
        parsed=replay.parse(raw,p)
        self.assertEqual(parsed["flagged"],[dict(key="x",angle=90,messages=["native warning"])])
        with self.assertRaises(ValueError):
            replay.parse(raw.replace("PASS x 90\n",""),p)

    def test_reference_blocked_if_seal_changes(self):
        with patch.object(assess,"read",return_value=dict(inputs={})), \
             patch.object(assess.ranking,"dependencies",return_value=dict(a=1)), \
             patch.object(assess,"truth") as refs:
            with self.assertRaises(ValueError):
                assess.execute(False,False)
            refs.assert_not_called()


if __name__=="__main__":
    unittest.main()
