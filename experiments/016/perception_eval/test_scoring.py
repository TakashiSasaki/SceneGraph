"""CPU-only fixtures, plus a zero-output control on the actual 25 public videos."""
from copy import deepcopy
import csv
import gzip
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import scoring as s

A,B,C,D = s.CONDITIONS
V = "video_123"
BIG = [0.,0.,1.,1.]
SMALL = [.2,.2,.5,.45]


def node(key,label,bbox):
    return dict(id=key,label=label,bbox=bbox)


def edge(x,y):
    return dict(subject_id=x,predicate="inside",object_id=y,basis="geometry_only")


def track(k,label,bbox,frames):
    return dict(id=k,label=label,bounding_boxes=[bbox]*len(frames),frame_ids=frames,
                timestamps=[round(i*1e6/30) for i in frames])


def action(k,verb,parents,start,end):
    return dict(id=k,label_id=verb,label=s.ACTIONS[verb][1],parent_objects=parents,frame_ids=[start,end])


def fixture():
    # The last public book frame (59) is between samples 30 and 60.
    ref = dict(video=V,family="book-bag-changes",
               metadata=dict(num_frames=63,video_id=V,split="train",is_cup_game=0),
               object_tracking=[track(4,"book",SMALL,[0,30,59]),track(7,"bag",BIG,[0,30,60,62])],
               action_localisation=[action(0,46,[4,7],0,30),action(1,53,[7,4],30,58),
                                    action(2,38,[4,7],31,50),action(3,46,[4,7],59,62)])
    times = {V:{i:i*34836 for i in range(63)}}
    return ref,times


def blank(times):
    return [dict(clip=v,frame=f,t_us=seq[f],id=f"{v}_{f:06d}",condition=c,status="ok",nodes=[],edges=[])
            for v,seq in times.items() for f in s.grid(len(seq)) for c in s.CONDITIONS]


def only(rows,**props):
    matches = [r for r in rows if all(r[k]==v for k,v in props.items())]
    if len(matches)!=1:
        raise AssertionError(f"{len(matches)} rows for {props}")
    return matches[0]


def fill(pred,c,f,nodes=None,edges=None,status="ok"):
    only(pred,condition=c,frame=f).update(nodes=nodes or [],edges=edges or [],status=status)


def simultaneous(pred,c,f,inside=True):
    fill(pred,c,f,[node("n1","book",SMALL),node("n2","bag",BIG)],[edge("n1","n2")] if inside else [])


def contents(files,k):
    data = gzip.decompress(files[k]) if k.endswith(".gz") else files[k]
    return list(csv.DictReader(io.StringIO(data.decode("utf-8")),delimiter="\t"))


class Assignment(unittest.TestCase):
    def test_split_and_competition(self):
        gt = {1:node("g1","bag",[0,0,.6,1]),2:node("g2","bag",[.2,0,.8,1])}
        nodes = [node("n1","bag",[.05,0,.65,1]),node("n2","bag",[0,0,.35,1])]
        match,_ = s.align(gt,nodes)
        self.assertEqual({k:v[0] for k,v in match.items()},{1:"n2",2:"n1"})
        match,best = s.align(gt,nodes[:1])
        self.assertEqual(len(match),1)
        self.assertGreater(best[2],.5)
        self.assertIn(1,match)

    def test_same_label_and_inclusive_threshold(self):
        found,_ = s.align({1:node("g1","book",BIG)},
                          [node("n1","bag",BIG),node("n2","book",[0,0,.5,1])])
        self.assertEqual(found,{1:("n2",.5)})

    def test_events_require_same_frame(self):
        ref,times = fixture()
        pred = blank(times)
        fill(pred,A,0,[node("n1","book",SMALL)])
        fill(pred,A,30,[node("n2","bag",BIG)])
        simultaneous(pred,B,30)
        store = s.evaluate(pred,[ref],times)
        x = only(store["summary"],condition=A)
        y = only(store["summary"],condition=B)
        self.assertEqual((x["track_any"],x["both_events"]),(2,0))
        self.assertEqual((y["events"],y["sampled_events"],y["joint_events"],y["both_events"]),(4,3,2,2))
        self.assertEqual(y["forward_events"],2)
        first = only(store["events"],condition=B,action=0)
        self.assertEqual(first["both_frames"],1)
        take = only(store["events"],condition=B,action=1)
        self.assertTrue(take["swapped"] and take["forward"])
        # Neither a nearby frame nor a missed annotation is a same-frame hit.
        self.assertFalse(only(store["events"],condition=B,action=2)["sampled"])
        self.assertFalse(only(store["events"],condition=B,action=3)["joint"])

    def test_same_class_and_reverse(self):
        ref,times = fixture()
        ref["object_tracking"][0]["label"]="bag"
        pred = blank(times)
        fill(pred,A,0,[node("n1","bag",SMALL),node("n2","bag",BIG)],[edge("n1","n2")])
        fill(pred,A,30,[node("n1","bag",SMALL),node("n2","bag",BIG)],[edge("n1","n2")])
        events = s.evaluate(pred,[ref],times)["events"]
        take = only(events,condition=A,action=1)
        self.assertEqual(take["pair"],"bag-bag")
        self.assertTrue(take["same_class"] and take["reverse"] and take["either"])
        self.assertFalse(take["forward"])

    def test_unannotated_and_other_actions(self):
        ref,times = fixture()
        ref["action_localisation"].extend([action(4,46,[4,-1],1,5),action(5,46,[4,7,9],10,30)])
        ref["object_tracking"].append(track(8,"pen",SMALL,[8,11]))
        ref["action_localisation"].append(action(6,46,[8,7],10,30))
        store = s.evaluate(blank(times),[ref],times)
        totals = only(store["summary"],condition=A)
        self.assertEqual((totals["annotations"],totals["boxes"],totals["events"]),(9,6,4))
        self.assertEqual((totals["tracks"],totals["sampled_tracks"]),(3,2))
        self.assertIsNone(only(store["tracks"],condition=A,track=8)["sampled_last_hit"])

    def test_off_grid_last_and_actual_pts(self):
        ref,times = fixture()
        pred = blank(times)
        simultaneous(pred,A,30)
        store = s.evaluate(pred,[ref],times)
        book = only(store["tracks"],condition=A,track=4)
        self.assertTrue(book["sampled_last_hit"])
        self.assertEqual((book["sampled_last"],book["official_last"]),(30,59))
        self.assertIsNone(book["official_last_hit"])
        ann = only(store["boxes"],condition=A,track=4,frame=30)
        self.assertEqual((ann["annotation_us"],ann["t_us"]),(1_000_000,1_045_080))
        self.assertEqual(only(store["boxes"],condition=A,track=4,frame=59)["status"],"not_sampled")
        self.assertEqual(s.grid(1),[0])
        self.assertEqual(s.grid(61),[0,30,60])
        self.assertEqual(s.grid(63),[0,30,60,62])

    def test_changes_common_frames_only(self):
        ref,times = fixture()
        pred = blank(times)
        simultaneous(pred,A,0)
        fill(pred,B,0,status="upstream_failed")
        simultaneous(pred,B,30)
        before = deepcopy(pred)
        store = s.evaluate(pred,[ref],times)
        self.assertEqual(pred,before)
        self.assertEqual(store,s.evaluate(list(reversed(pred)),[ref],times))
        totals = only(store["summary"],condition=B)
        self.assertEqual((totals["failed"],totals["boxes"],totals["ok_boxes"]),(1,6,4))
        def pair(metric,scope):
            return only(store["pairs"],base=A,test=B,metric=metric,scope=scope,level="all")
        by_box = pair("box","all")
        self.assertEqual((by_box["gain"],by_box["loss"],by_box["delta"]),(2,2,0))
        self.assertEqual(pair("box","both_ok")["loss"],0)
        self.assertEqual(pair("track_any","all")["kept"],2)
        self.assertEqual(pair("track_any","both_ok")["gain"],2)
        self.assertEqual(pair("event_both","all")["n"],4)
        self.assertEqual(pair("event_both","both_ok")["n"],2)
        self.assertEqual(pair("event_both","both_ok")["gain"],2)
        self.assertEqual(len({(r["base"],r["test"]) for r in store["pairs"]}),6)

    def test_declared_length_exception_does_not_shift_frames(self):
        ref,times = fixture()
        ref["metadata"]["num_frames"]=64
        declared = {V:dict(public=64,decoded=63,mp4_samples=63,last_track_frame=62,
                           max_track_error_us=times[V][62]-round(62*1e6/30))}
        s.validate_lengths({V:ref},times,declared)
        rows = s.evaluate(blank(times),[ref],times)
        self.assertEqual([r["frame"] for r in rows["frames"] if r["condition"]==A],[0,30,60,62])
        self.assertEqual(only(rows["tracks"],condition=A,track=7)["official_last"],62)
        with self.assertRaises(ValueError):
            s.validate_lengths({V:ref},times,{})
        ref["object_tracking"][1]["frame_ids"][-1]=63
        with self.assertRaises(ValueError):
            s.validate_lengths({V:ref},times,declared)

    def test_bad_inputs_stop(self):
        for mutate in (lambda p,r:p.pop(),lambda p,r:p.append(p[0]),
                       lambda p,r:p[0].update(t_us=1),lambda p,r:p[0].update(status="pending"),
                       lambda p,r:p[0].update(id="other"),lambda p,r:p[0].update(condition="extra"),
                       lambda p,r:p[0].update(status="failed",nodes=[node("n","bag",BIG)]),
                       lambda p,r:p[0].update(edges=[edge("n","x")]),
                       lambda p,r:p[0].update(nodes=[node("n","book",BIG),node("n","bag",SMALL)]),
                       lambda p,r:r["object_tracking"][0].update(frame_ids=[0,30,30]),
                       lambda p,r:r["object_tracking"][0].update(id=7),
                       lambda p,r:r["object_tracking"][0]["bounding_boxes"].pop(),
                       lambda p,r:r["action_localisation"][0].update(frame_ids=[60,65])):
            ref,times = fixture()
            pred = blank(times)
            mutate(pred,ref)
            with self.assertRaises(ValueError):
                s.evaluate(pred,[ref],times)


class PublicControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs = list(map(json.loads,(s.MEDIA/".local/reference.jsonl").read_bytes().splitlines()))

    def test_annotation_coverage(self):
        # Tests interval coverage independently of a decoded timeline, not an estimate of real time.
        clocks = {r["video"]:{i:i for i in range(r["metadata"]["num_frames"])} for r in self.refs}
        rows = s.evaluate(blank(clocks),self.refs,clocks)
        for x in rows["summary"]:
            self.assertEqual([x[k] for k in ("clips","frames","annotations","boxes","tracks","sampled_tracks",
                                              "official_last_sampled","events","sampled_events","joint_events",
                                              "sampled_frames","joint_frames","matched","both_events")],
                             [25,620,2316,2246,102,102,84,70,68,68,160,153,0,0])
        counts = {e["verb"]:(e["events"],e["joint_events"]) for e in rows["event_summary"]
                  if e["condition"]==A and e["pair"]=="all"}
        self.assertEqual(counts,dict(all=(70,68),put=(47,45),take=(15,15),pretend=(8,8)))
        excluded = {(e["clip"],e["action"]) for e in rows["events"] if not e["sampled"]}
        self.assertEqual(excluded,{("video_3680",2),("video_9872",8)})

    def test_actual_sample_manifest_empty(self):
        inputs = list(map(json.loads,(s.MEDIA/"inputs.jsonl").read_bytes().splitlines()))
        pred = [dict(clip=r["clip"],frame=r["frame"],id=r["id"],t_us=r["t_us"],
                     condition=c,nodes=[],edges=[],status="ok")
                for r in inputs if r["detection"] for c in s.CONDITIONS]
        self.assertEqual(len(pred),2480)
        files = s.tables(pred,self.refs)
        self.assertEqual(files,s.tables(list(reversed(pred)),list(reversed(self.refs))))
        for key,n in {"summary.tsv":4,"clips.tsv":100,"classes.tsv":20,"tracks.tsv":408,
                      "events.tsv":280,"event_summary.tsv":68,"boxes.tsv.gz":9264,
                      "frames.tsv.gz":2480,"event_frames.tsv.gz":640,"changes.tsv.gz":0,"pairs.tsv":672}.items():
            self.assertEqual(len(contents(files,key)),n)
        for r in contents(files,"summary.tsv"):
            self.assertEqual([r[k] for k in ("empty_ok","failed","matched","track_any","both_events")],
                             ["620","0","0","0","0"])
        current = only(contents(files,"clips.tsv"),condition=A,clip="video_2629")
        self.assertEqual((current["public_frames"],current["decoded_frames"]),("400","399"))
        self.assertEqual(only(contents(files,"frames.tsv.gz"),condition=A,clip="video_2629",
                              last_frame="1")["frame"],"398")
        with self.assertRaises(ValueError):
            s.tables(pred[:-1],self.refs)
        with self.assertRaises(ValueError):
            s.tables(pred,self.refs[:-1])


if __name__=="__main__":
    unittest.main()
