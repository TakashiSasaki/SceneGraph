"""No inference. Verify leakage boundaries, temporal tolerances and sealed results."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from video_index import MEDIA, OUT, digest, read, np, load, sources
from search import FORMS, strip, retrieve, ordered, replay, RANK
from score_video import (annotated, temporal_error, thin, measure, control_order, aggregate,
                         evaluate, baseline, report, REPORT)


def item(clip,t,n):
    return dict(clip_id=clip,t_ms=t,key=digest(f"mock-frame-{n}".encode()),number=n)


def synthetic_vec(count):
    data=np.zeros((count,768),dtype=np.float32)
    data[:,0]=1
    return data


class IsolationTests(unittest.TestCase):
    def test_reference_changes_do_not_change_queries(self):
        raw=[json.loads(x) for x in (MEDIA/"queries.jsonl").read_bytes().splitlines()]
        altered=copy.deepcopy(raw)
        for q in altered:
            for k in q.keys()-set(FORMS):
                q[k]="DO NOT INCLUDE"
        self.assertEqual(strip(raw),strip(list(reversed(altered))))
        self.assertTrue(all(set(p)=={"key","text"} for p in strip(raw)))
        with self.assertRaises(ValueError):
            strip(raw+[raw[0]])

    def test_ranking_sees_no_clock_or_source_order(self):
        frames=[item("a",0,0),item("b",100,1),item("a",150,2)]
        vec=synthetic_vec(3)
        vec[2,0]=-1
        text=synthetic_vec(1)
        direct=ordered(frames,vec,[dict(key="test")],text)
        changed=[dict(r,t_ms=-999,clip_id="wrong",number=9000) for r in reversed(frames)]
        self.assertEqual(direct,ordered(changed,vec[::-1],[dict(key="test")],text))
        self.assertEqual(direct[0]["top_ties"],2)
        self.assertEqual(direct[0]["order"][:2],sorted([frames[0]["key"],frames[1]["key"]]))

    def test_corruption_rejected(self):
        a=synthetic_vec(1)
        with self.assertRaises(ValueError):
            retrieve(["one","one"],synthetic_vec(2),["id"],a)
        with self.assertRaises(ValueError):
            retrieve(["one"],a,["id"],a*0)
        a[0,0]=np.nan
        with self.assertRaises(ValueError):
            retrieve(["one"],a,["id"],synthetic_vec(1))

    def test_same_clip_and_any_reference(self):
        q=dict(id="x",clip_id="a",targets=[0,4000],status="parent_only")
        frames=[item("b",4000,0),item("a",5000,1),item("a",1500,2)]
        self.assertIsNone(temporal_error(frames[0],q))
        self.assertEqual(temporal_error(frames[1],q),1000)
        m=measure(q,"text","all",frames)
        self.assertEqual(m["rank_1000"],2)
        self.assertEqual(m["hit_1000_1"],0)
        self.assertEqual(m["hit_1000_3"],1)
        self.assertEqual(m["near_1000"],1)
        self.assertEqual(m["near_3000"],2)

    def test_dense_neighbors_and_other_videos(self):
        frames=[item("a",0,0),item("a",3000,1),item("b",2000,2),item("a",3001,3)]
        self.assertEqual([f["number"] for f in thin(frames)],[0,2,3])
        self.assertEqual(control_order(frames,"latest")[0],frames[-1])
        self.assertEqual(control_order(frames,"earliest")[0],frames[0])

    def test_unknown_context_excluded(self):
        qs,_=annotated()
        for q in qs:
            if q["status"]=="unknown":
                m=measure(q,"english","all",[item(q["clip_id"],q["cutoff_ms"],0)])
                self.assertNotIn("hit_1000_1",m)
                self.assertNotIn("clip_first",m)
                self.assertEqual(aggregate([m]),[])

    def test_leaky_baseline_can_be_perfect_without_text(self):
        qs,_=annotated()
        self.assertEqual(sum(bool(q["targets"]) for q in qs),9)
        self.assertTrue(all(max(q["targets"])==q["cutoff_ms"] for q in qs if q["targets"]))

    def test_uniform_control(self):
        single=[dict(eligible=1,method="text",scope="all",candidates=10,near_1000=1,near_3000=1)]
        hits=[r["expected_hits"] for r in baseline(single) if r["scope"]=="all" and r["window"]==1000]
        self.assertEqual(hits,[.1,.3,1.])
        single[0]["candidates"]=2
        hits=[r["expected_hits"] for r in baseline(single) if r["scope"]=="all" and r["window"]==1000]
        self.assertEqual(hits,[.5,1.,1.])


@unittest.skipUnless((REPORT/"manifest.json").is_file(),"not yet sealed")
class ReplayTests(unittest.TestCase):
    def test_frozen_scores(self):
        files,manifest=report()
        self.assertEqual(manifest,read(REPORT/"manifest.json"))
        for name,data in files.items():
            self.assertEqual((REPORT/name).read_bytes(),data)

    def test_scope_and_population(self):
        frames,rows=replay()
        qs,_=annotated()
        data=evaluate(frames,rows,qs)
        self.assertEqual(len([r for r in data if r["scope"]=="leak"]),9)
        self.assertEqual(len(rows),36)
        self.assertEqual(len([r for r in data if r["scope"]=="all" and
                              r["method"] in FORMS and r["eligible"]]),27)
        self.assertTrue(all(r["candidates"]==len(frames) for r in data if r["scope"]=="all"))
        self.assertEqual(len({r["key"] for r in frames}),len(frames))
        self.assertEqual({r["clip_id"] for r in frames},{clip["clip_id"] for clip,_ in sources()})
        self.assertEqual(len(set(x["utc"] for x in read(OUT/"batches.json"))),len(read(OUT/"batches.json")))
        self.assertEqual(read(RANK/"complete.json")["queries"],36)


if __name__=="__main__":
    unittest.main()
