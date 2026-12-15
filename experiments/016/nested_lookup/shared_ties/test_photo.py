"""CPU-only tests on synthetic lexical hits and the prior saved trial."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from photo_rank import METHODS,OUT,inputs,compute,rerank,word,filter_rows
from photo_score import compare,parent_score,reach,save_or_check


def hit(frame,name="box",score=2,cues=("box",),caption=False):
    return dict(frame_id=frame,label=None if caption else name,object_id=None if caption else "k",
                bbox=None if caption else [0.,0.,1.,1.],score=[score],full=[],broad=[],wrap=[],
                cues=list(cues),t_ms=9999,clip_id="ignored")


def order(items,condition="R1-Q",intent="object"):
    a,b = inputs.np.eye(2)
    wide = {"a":a,"b":b,"c":b,"d":a}
    language = {"q":dict(english=b,name=a,wrap=a,ja=b)}
    request = dict(condition=condition,id="q",hits=items,intent=intent)
    return {r["method"]:r for r in rerank(request,wide,language)}


class PhotoTests(unittest.TestCase):
    def test_same_label_same_match_same_score_only(self):
        examples = [hit("a"),hit("b","bag"),hit("c","BOX."),hit("b",cues=("package",)),hit("c",score=1)]
        ranks = order(examples)
        self.assertEqual(tuple(ranks),METHODS)
        self.assertEqual(ranks["id"]["order"],list(range(5)))
        self.assertEqual(ranks["full_english"]["order"],[2,1,0,3,4])
        self.assertEqual(ranks["full_english"]["possible"],[0,2])
        self.assertEqual(len(ranks["full_english"]["values"]),4)

    def test_caption_requires_same_matched_terms(self):
        rows = [hit("a",caption=True),hit("b",caption=True,cues=("cable",)),hit("c",caption=True)]
        self.assertEqual(order(rows,"R0-G")["full_english"]["order"],[2,1,0])
        with self.assertRaises(ValueError):
            word(hit("a"),True)
        with self.assertRaises(ValueError):
            word(hit("b",caption=True),False)

    def test_stable_residual_ties_and_no_clock(self):
        items = [hit("b"),hit("c"),hit("a")]
        r = order(items)["full_english"]
        self.assertEqual(r["order"],[0,1,2])
        changed = [dict(h,t_ms=-i,clip_id="x",cutoff_ms=0,reference="a") for i,h in enumerate(items)]
        other = order(changed)["full_english"]
        self.assertEqual((other["order"],other["values"]),(r["order"],r["values"]))

    def test_wrapping_language_only_for_container(self):
        rows = [hit("a"),hit("b")]
        self.assertEqual(order(rows)["full_wrap"]["order"],[1,0])
        self.assertEqual(order(rows,intent="container")["full_wrap"]["order"],[0,1])

    def test_unknown_and_no_candidates(self):
        r = order([])["full_ja"]
        baseline = dict(group="a/unknown",flags=dict(returned=0,tied=0),refs=[],first_ties=[])
        detail = parent_score.join(r,dict(hits=[]),baseline)
        self.assertNotIn("hit1",detail)
        self.assertEqual(reach(dict(hits=[]),baseline,detail),"unscored")
        self.assertEqual(reach(dict(hits=[]),dict(refs=["a"],first_ties=[]),dict(group="visible")),
                         "no_candidate")

    def test_photos_unique_after_reordering(self):
        items = [hit("a"),dict(hit("a"),object_id="z"),hit("b")]
        row = order(items)["full_english"]
        baseline = dict(group="a/visible",flags=dict(returned=1,tied=1,top1=0,top3=1),refs=["b"])
        detail = parent_score.join(row,dict(hits=items),baseline)
        self.assertEqual((detail["candidates"],detail["frames"],detail["top3"]),(3,2,"b|a"))
        self.assertEqual((detail["delta1"],detail["delta3"]),(1,0))

    def test_no_other_scope_or_form(self):
        x = dict(scope="library",form="text",rule="container")
        self.assertEqual(filter_rows([x,dict(x,scope="prefix"),dict(x,scope="clip"),
                                      dict(x,form="alternate"),dict(x,rule="literal")]),[x])

    def test_reference_not_movable(self):
        h = dict(hits=[hit("a"),hit("b"),hit("c")])
        row = dict(group="parent_only",reachable_hit=0)
        for key,reason in (("b","different_word"),("c","lower_lexical_score"),("d","no_reference_in_candidates")):
            self.assertEqual(reach(h,dict(first_ties=["a","b"],refs=[key]),row),reason)

    def test_prior_dino_exact(self):
        parents,ranks,_ = compute("d")
        self.assertEqual((len(parents),len(ranks)),(48,240))
        _,counts = compare("d",parents,ranks)
        self.assertEqual(counts,{"cases.tsv":240,"summary.tsv":80,"scored.tsv":20})

    @unittest.skipUnless((OUT/"proof.json").exists(),"all-v1 comparison not yet sealed")
    def test_complete_replay(self):
        save_or_check(False)


if __name__=="__main__":
    unittest.main()
