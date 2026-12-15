"""Offline comparator, reachability, no-label and replay checks. Does not load an encoder."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import METRICS,POLICIES,REPORT,read,np,require,rectangles,leading,signature,approved_text
from ties import score,arrange,verify
from evaluate_ties import calculate,join,unique


class TieTests(unittest.TestCase):
    def test_same_words_keep_their_positions(self):
        words=["box","bag","box","bag","tray"]
        values=[.1,.4,.6,.8,1.]
        self.assertEqual(arrange(words,values,"word"),([2,3,0,1,4],[0,2]))
        self.assertEqual(arrange(words,values,"score"),([4,3,2,1,0],[0,1,2,3,4]))
        self.assertEqual(arrange(words,[0.]*5,"word")[0],list(range(5)))
        self.assertEqual(arrange([],[],"word"),([],[]))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            arrange(["box"],[],"word")
        with self.assertRaises(ValueError):
            arrange([],[],"clock")
        with self.assertRaises(ValueError):
            rectangles(dict(size=[640,480]),[0.,0.,.3,1.1])

    def test_word_keys_and_lower_scores(self):
        a=dict(label="BOX",wrap=["box"],full=[],cues=[],broad=[],score=[1,0,3])
        b=dict(a,label="box.")
        self.assertEqual(signature(a),signature(b))
        self.assertNotEqual(signature(a),signature(dict(b,wrap=[])))
        self.assertEqual(leading([a,b,dict(a,score=[0,1,3])]),[a,b])
        self.assertEqual(leading([]),[])

    def test_rectangle_rounding(self):
        self.assertEqual(rectangles(dict(size=[8,10]),[.03,.24,.94,.66]),[0,2,8,7])
        self.assertEqual(rectangles(dict(size=[8,10]),None),[0,0,8,10])

    def test_wrap_only_for_container_queries(self):
        axis=np.eye(2)
        language=dict(name=axis[0],english=axis[1],ja=axis[1],wrap=axis[0])
        item=dict(crop=axis[0],full=axis[1],d=.9,area=.4)
        p=score(item,language,True)
        q=score(item,language,False)
        self.assertEqual(set(p),set(METRICS))
        self.assertEqual((p["crop_wrap"],q["crop_wrap"]),(1.,0.))
        self.assertEqual((p["full_wrap"],q["full_wrap"]),(0.,1.))
        self.assertEqual(p["mean_english"],.5)
        self.assertEqual(q,score(dict(item,t_ms=999,clip_id="other",cutoff_ms=42),language,False))

    def test_deduplicate_after_reordering(self):
        hits=[dict(frame_id="f1",object_id="a"),dict(frame_id="f1",object_id="b"),dict(frame_id="f2",object_id="c")]
        self.assertEqual(unique(hits),["f1","f2"])
        row=dict(id="q",condition="r",policy="word",method="detector",order=[2,1,0],possible=[0,1,2],
                 values=[.1,.2,.3])
        prior=dict(refs=["f2"],group="group/visible",flags=dict(returned=1,tied=1,top1=0,top3=1))
        result=join(row,dict(hits=hits),prior)
        self.assertEqual((result["rank"],result["delta1"],result["delta3"]),(1,1,0))
        prior.update(refs=[],group="group/unknown")
        self.assertNotIn("hit1",join(row,dict(hits=hits),prior))


class SavedStudy(unittest.TestCase):
    def test_restores_all_rows_and_baselines(self):
        self.assertEqual(len(approved_text()),12)
        outputs,proof=calculate()
        for name,data in outputs.items():
            self.assertEqual((REPORT/name).read_bytes(),data)
        self.assertEqual(proof,read(REPORT/"proof.json"))

    def test_exact_scope_and_cap(self):
        ranks,parents=verify()
        self.assertEqual(len(ranks),1248)
        self.assertEqual(len(parents),48)
        self.assertEqual(set(r["policy"] for r in ranks),set(POLICIES))
        self.assertEqual(len(read(REPORT/"inputs.json")["captures"]),30)
        normal={(r["id"],r["policy"],r["method"]):r["order"] for r in ranks if r["condition"]=="R2-D"}
        capped={(r["id"],r["policy"],r["method"]):r["order"] for r in ranks if r["condition"]=="R2-cap12"}
        self.assertEqual(normal,capped)
        self.assertTrue(all((p["scope"],p["rule"],p["form"])==("library","container","text") for p in parents.values()))


if __name__=="__main__":
    unittest.main()
