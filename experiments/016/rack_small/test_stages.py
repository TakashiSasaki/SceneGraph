"""CPU-only control cases for LOCO small-target diagnostics."""
import tempfile
import unittest
import random
import csv
import gzip
import json

from pool import (HERE,BASE,PLAN,MODES,t,project,postprocess,candidates,sha,raw_arrays,read,np)
from prompt_label import fast_join
from stages import (candidate_info,project_ref,stage,joint,solve,overlaps,upper)
import match


def local_fixture():
    return dict(src=dict(id="window",factor=2,rect=[2,3,12,8],extent=[20,10]),
        group=["box."],score=np.array([.31,.29,.20,.12,.10,.05]),valid=np.ones(6,dtype=bool),
        local=np.array([[.1,.2,.35,.9],[.1,.2,.34,.89],[.22,.2,.3,.3],[.55,.3,.7,.5],
                        [.75,.2,.8,.4],[.85,.2,.9,.4]]),names={0:"box",1:"box"},model_wh=[100,50])


def candidate(k,b,word="box",score=.8,border=False):
    return dict(id="n"+str(k),record="im",source_id=str(k),label=word,bbox=b,score=score,internal_border=border)


def raw(k):
    return dict(record="piece",query=1,index=k)


class StageTests(unittest.TestCase):
    def test_projection(self):
        win = local_fixture()
        b = win["local"][0]
        actual = project(win["local"],win["src"])[0]
        self.assertEqual(actual.tolist(),t.restore(candidate(1,b),win["src"])["bbox"])
        doc = dict(id="f",frame_id="f:00000000",width=20,height=10)
        g = dict(id="tiny",category="small_load_carrier",xywh=[0,3,4,2])
        x = project_ref(g,win,doc)
        self.assertEqual(x["projected_xywh"],[0,0,20,20])
        self.assertEqual(x["coverage"],.5)
        self.assertLessEqual(overlaps(np.array([actual]),[0,.3,.2,.5])[0],.5)
        g["xywh"] = [14,4,1,1]
        self.assertEqual(project_ref(g,win,doc)["coverage"],0.)
        self.assertIsNone(project_ref(g,win,doc)["projected_xywh"])

    def test_raw_and_checksum(self):
        (HERE/".local").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=HERE/".local") as tmp:
            from pathlib import Path
            file = Path(tmp)/"raw.npz"
            rect = np.tile(np.array([.5,.5,.5,.5],dtype="float32"),(900,1))
            logits = np.full((900,256),-20,dtype="float32")
            logits[2,0] = 0.
            np.savez(file,pred_boxes=rect,logits=logits,query="box.",image_sha256="sample",
                     input_ids=[1],offset_mapping=[[0,3]],image_size_wh=[100,200])
            args = dict(raw_sha256=sha(file),min_box_threshold=.2,width=100,height=200,
                        query="box.",image_sha256="sample",input_ids=[1],offset_mapping=[[0,3]],
                        rows=[dict(index=2,score=.5,xyxy=[25.,50.,75.,150.])])
            boxes,scores = raw_arrays(file,args)
            self.assertEqual(boxes[2].tolist(),[.25,.25,.75,.75])
            self.assertEqual(scores[2],.5)
            self.assertRaises(ValueError,raw_arrays,file,dict(args,rows=[]))
            self.assertRaises(ValueError,raw_arrays,file,dict(args,image_sha256="other"))
            file.write_bytes(b"changed")
            self.assertRaises(ValueError,raw_arrays,file,args)

    def test_fixed_word_and_strict_cut(self):
        win = local_fixture()
        self.assertEqual(len(candidates(win,.1)),2)
        self.assertEqual(len(candidates(win,.1,True)),4)
        self.assertEqual(len(candidates(win,.2,True)),2)
        win["group"] = ["box. shelf."]
        self.assertRaises(ValueError,candidates,win,.1,True)

    def test_local_prefix_and_missing_lower_score(self):
        win = local_fixture()
        nodes,index,_ = postprocess(win,.05,True)
        self.assertFalse(index[1]["kept"])
        self.assertEqual(index[1]["match"],"n1")
        win["post"] = {"prompt":(nodes,index)}
        for cut in PLAN["strict_box"]:
            other,_,_ = postprocess(win,cut,True)
            self.assertEqual(other,[x for x in nodes if x["score"]>cut])
        edge = dict(record="window",query=0,index=3,word="box",score=.12)
        got = candidate_info(edge,{("single","window"):win},"single","prompt",{},True,.2)
        self.assertFalse(got["pass_local"])

    def test_grouped_merge_equals_parent(self):
        rng = random.Random(191)
        pool = []
        for k in range(85):
            x,y = rng.randrange(6)/10,rng.randrange(6)/10
            pool.append(candidate(k,[x,y,x+.3,y+.3],rng.choice(["box","plastic crate","rack"]),
                                  rng.choice([.2,.1,.07,.8]),k%6==0))
        for rule in t.RULES:
            all_out,trace = fast_join(pool,rule)
            self.assertEqual((all_out,trace),t.combine(pool,rule))
            for cut in PLAN["strict_box"]:
                smaller = [n for n in pool if n["score"]>cut]
                expected = t.combine(smaller,rule)
                self.assertEqual(fast_join(smaller,rule),expected)
                self.assertEqual([n for n in all_out if n["score"]>cut],expected[0])
                self.assertEqual(trace[:len(smaller)],expected[1])

    def test_interior_and_aliases(self):
        bb = [.1,.2,.65,.85]
        ns = [candidate(1,bb,border=True),candidate(2,bb,"bin")]
        self.assertEqual(len(fast_join(ns,"name")[0]),2)
        self.assertEqual(fast_join(ns,"alias")[1][1][-2],"duplicate")
        self.assertEqual(fast_join(ns,"alias_inner")[1][0][-2],"border")

    def test_primary_and_loose_with_competition(self):
        refs = [dict(id="small",bbox=[0,0,.3,.3],category="small_load_carrier"),
                dict(id="large",bbox=[0,0,.4,.4],category="small_load_carrier")]
        nodes = [candidate(1,[0,0,.4,.4])]
        for mode in MODES:
            parent = {v["target"]:v["candidate"] for v in match.assign(refs,nodes,mode)}
            self.assertEqual(solve(joint(refs,nodes),mode,.5),parent)
        self.assertEqual(solve(joint(refs,nodes),"geometry",.5),{"large":"n1"})
        self.assertFalse(solve(joint(refs,[]),"expanded",.3))
        low = [candidate(2,[0,0,.5,.5])]
        self.assertEqual(solve(joint(refs[:1],low),"expanded",.3),{"small":"n2"})
        self.assertFalse(solve(joint(refs[:1],low),"expanded",.5))
        self.assertEqual(upper([[raw(0)],[raw(0)]]),1)
        self.assertEqual(upper([[raw(0),raw(1)],[raw(0)]]),2)
        self.assertEqual(upper([[],[]]),0)

    def test_explanations(self):
        g = dict(id="tiny",category="small_load_carrier")
        r = dict(score=.3,decoded="box",used_label="box",pass_local=True,merge="kept",merged_id="n1")
        def why(edges,assignment={}):
            return stage(g,edges,"expanded",.2,assignment,False)["reason"]
        self.assertEqual(why([]),"no_overlap")
        self.assertEqual(why([dict(r,score=.2)]),"score")
        self.assertEqual(why([dict(r,decoded="")]),"empty_label")
        self.assertEqual(why([dict(r,used_label=None)]),"not_in_query")
        self.assertEqual(why([dict(r,used_label="rack")]),"wrong_type")
        self.assertEqual(why([dict(r,pass_local=False)]),"within_nms")
        self.assertEqual(why([dict(r,merge="border")]),"border")
        self.assertEqual(why([dict(r,merge="duplicate")]),"duplicate")
        self.assertEqual(why([r],{"other":"n1"}),"competing")
        self.assertEqual(why([r],{"tiny":"n1"}),"hit")
        self.assertRaises(ValueError,why,[r])

    def test_published_evidence(self):
        for suite,n in [("native",126),("prompt",48)]:
            path = HERE/"reports"/(suite+"-v1")
            proof = read(path/"manifest.json")
            for f,h in proof["outputs"].items():
                self.assertEqual(sha(path/f),h)
            with (path/"funnel.csv").open() as f:
                records = list(csv.DictReader(f))
            self.assertEqual(len(records),n*2*3)
            for v in records:
                failures = sum(int(v[k]) for k in ("no_overlap","score_loss","empty","not_in_query","wrong_type",
                               "suppressed","border","duplicate","mixed","competing"))
                self.assertEqual(failures+int(v["matched"]),58)
                self.assertEqual(int(v["candidates"]),int(v["total_matches"])+int(v["unassigned"]))
            with gzip.open(path/"details.jsonl.gz","rb") as f:
                groups = {(r["condition"],r["profile"],r["iou"],r["photo"],r["target"])
                          for r in map(json.loads,f)}
            self.assertEqual(len(groups),n*58*2*3)


if __name__=="__main__":
    unittest.main()
