"""No GPU, model or new data. Unit tests plus immutable r22 prediction integration."""
import unittest
from collections import Counter
import numpy as np

from dino_stages import conditions, complete_word, ordered, post, raw_evidence, reach, terms, why
from dino_audit import evaluate, tsv


def group(entries):
    boxes=[]
    rows={}
    words=[dict(word=w, category=w, tokens=[j], minimum=[], maximum=[]) for j,w in enumerate(["bottle","can"])]
    for i,(score,name,box) in enumerate(entries):
        boxes.append(box)
        words[0]["maximum"].append(score)
        words[0]["minimum"].append(score)
        words[1]["maximum"].append(.1)
        words[1]["minimum"].append(.1)
        if score>.2:
            rows[i]=dict(index=i,score=score,decoded={"0.25":name})
    for w in words:
        for k in ("minimum","maximum"):
            w[k]=np.array(w[k])
    return dict(group=0,parsed=rows,scores=np.array([v[0] for v in entries]),
                points=np.array(boxes,dtype=float),spans=words)


class Stages(unittest.TestCase):
    def setUp(self):
        self.cfg=dict(conditions()[0],groups=[0])
        self.target=dict(id="f",category="bottle",bbox=[0.,0.,.3,.3])

    def explain(self,entries,semantic=False,cfg=None,target=None):
        data=[group(entries)]
        truth=target or self.target
        c=cfg or self.cfg
        trial=post(data,c)
        reached=reach(trial["nodes"],[truth])
        return why(truth,raw_evidence(data,truth),trial,reached,c,semantic)

    def test_score_and_named_phases(self):
        box=self.target["bbox"]
        self.assertEqual(self.explain([(.9,"bottle",[.6,.6,.99,.99])]),"no_raw_overlap")
        self.assertEqual(self.explain([(.2,"bottle",box)]),"score_at_most_020")
        self.assertEqual(self.explain([(.30,"bottle",box)]),"score_020_to_030")
        self.assertEqual(self.explain([(.4,"",box)]),"blank")
        self.assertEqual(self.explain([(.4,"bottle can",box)]),"not_single_vocabulary_entry")
        self.assertEqual(self.explain([(.4,"can",box)],True),"only_other_labels")
        self.assertEqual(self.explain([(.4,"can",box)],False),"assigned")
        self.assertEqual(self.explain([(.4,"can",box)],True,target=dict(self.target,category="room")),
                         "class_not_in_query")

    def test_nms_cap_and_rank_stability(self):
        a,b,c = [0,0,.5,.5],[.1,0,.6,.5],[.2,0,.7,.5]
        rows=[(.9,"bottle",a),(.8,"bottle",b)]
        target=dict(self.target,bbox=c)
        self.assertEqual(self.explain(rows,target=target),"nms")
        self.assertEqual(self.explain(rows,target=target,cfg=dict(self.cfg,nms=.70)),"assigned")
        self.assertEqual(self.explain(rows,target=target,cfg=dict(self.cfg,nms=None,cap=1)),"cap")
        self.assertEqual(self.explain(rows,target=target,cfg=dict(self.cfg,nms=None)),"assigned")
        trial=post([group([(.8,"bottle",a),(.8,"can",a),(.8,"bottle",a)])],self.cfg)
        self.assertEqual(len(trial["nodes"]),2)
        self.assertEqual(trial["trace"][(0,2)]["target"],"n1")

    def test_competing_instances(self):
        box = self.target["bbox"]
        data=[group([(.90,"bottle",box)])]
        result=post(data,self.cfg)
        second=dict(self.target,id="b",bbox=[.01,0,.31,.30])
        matched=reach(result["nodes"],[self.target,second])
        self.assertEqual(matched["assigned"],{"f"})
        self.assertEqual(why(second,raw_evidence(data,second),result,matched,self.cfg),"one_to_one_competition")

    def test_spans_and_best_complete(self):
        z=terms("cup. remote control.",[[0,0],[0,3],[3,4],[5,11],[12,19],[19,20],[0,0]])
        self.assertEqual(z[1]["tokens"],[3,4])
        self.assertEqual(z[0]["tokens"],[1])
        z[0].update(minimum=[.40,.25])
        z[1].update(minimum=[.31,.04])
        self.assertEqual(complete_word(dict(spans=z),0,.25),"cup")
        self.assertEqual(complete_word(dict(spans=z),1,.25),"")
        with self.assertRaises(ValueError):
            terms("cup. remote control.",[[0,0],[0,3],[3,4],[5,11]])

    def test_non_relevant_group(self):
        q=group([(.9,"bottle",self.target["bbox"])])
        q["spans"][0]["category"]=None
        q["spans"][0]["word"]="jar"
        q["parsed"][0]["decoded"]["0.25"]="jar"
        r=group([(.95,"bottle",[.8,.8,.9,.9])])
        r["group"]=1
        cfg=dict(self.cfg,groups=[0,1])
        data=[q,r]
        trial=post(data,cfg)
        raw=raw_evidence(data,self.target)
        self.assertEqual(why(self.target,raw,trial,reach(trial["nodes"],[self.target]),cfg,True),
                         "no_overlap_in_class_group")

    def test_pilot(self):
        report,frames,targets=evaluate("pilot")
        self.assertEqual((len(frames),len(targets)),(6,72))
        self.assertEqual(report["raw"]["rows"],27000)
        self.assertEqual(report["raw"]["exported"],287)
        self.assertEqual(report["item_excluded_phrases"],{"can / bottle jar":6,"bottle / bottle jar":2})
        counts=report["totals"]
        self.assertEqual([counts[k]["assigned"] for k in ("R2-D","R2-low","R2-cap12")],[47,54,41])
        self.assertEqual(counts["R2-D"]["nms"],6)
        self.assertEqual(counts["R2-D"]["item_typed"],0)
        self.assertEqual(counts["box30-text35"]["item_assigned"],16)
        self.assertEqual(counts["box30-phrase25"]["item_assigned"],18)
        self.assertEqual(counts["box30-phrase25"]["item_typed"],2)
        self.assertEqual(counts["without-stationery"]["item_lost"],5)
        self.assertEqual(len(tsv(targets).splitlines()),21)
        for k,by_class in report["breakdown"].items():
            if k!="tokens":
                self.assertEqual(sum(by_class["item"].values()),20)


if __name__=="__main__":
    unittest.main()
