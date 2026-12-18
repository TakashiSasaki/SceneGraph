"""Synthetic timeline boundaries plus checks against the frozen development panel."""
import csv
import unittest

from evaluate_tracks import HERE, evidence as e, read, sha
import combine_views as cv


def frame(ts=700):
    return dict(meta=dict(id="vst01_0001",frame_id="vst01:0001",t_ms=ts),
                objects={"a":dict(role="item",pixels=100,typed_node="n1",typed=True,pair=True,both=True,
                                  parent="b",predicate="inside"),
                         "b":dict(pixels=100,typed_node="n2",parent="c",predicate="on"),
                         "c":dict(pixels=100,typed_node="n3",parent="room",predicate="located_in")})


def last(found,matched,edges):
    idx={(rule,f):edges for rule in ("relations","geo") for f in ("vst01:0001","vst01:0002")}
    return e.classify(frame(),"a",120700,frame(),"after_replacement",found,matched,idx)


class History(unittest.TestCase):
    def test_cutoff(self):
        ids={"a.n1":"t","b.n4":"t","c.n3":"t","b.n1":"other"}
        times={"a":0,"b":60700,"c":120000}
        self.assertEqual(e.latest_by_track(ids,times,60699),{"t":(0,"a","n1")})
        self.assertEqual(e.latest_by_track(ids,times,60700)["t"],(60700,"b","n4"))

    def test_only_nonconflicting_complete_path(self):
        found=(700,"vst01:0001","n1")
        edge={"n1":{("inside","n2")}}
        _,z=last(found,"a",edge)
        self.assertEqual((z["correct"],z["geo_direct"],z["geo_full"]),(1,1,0))
        edge["n2"]={("on","n3")}
        _,z=last(found,"a",edge)
        self.assertEqual(z["geo_full"],1)
        edge["n3"]={("on","n1")}
        _,z=last(found,"a",edge)
        self.assertEqual(z["geo_reported"],0)
        edge["n1"].add(("inside","n4"))
        self.assertEqual(e.trace("n1",edge)[-1],"ambiguous")

    def test_identical_position_and_distinct_physical_subject(self):
        r,z=last((120700,"vst01:0002","n1"),"replacement",{"n1":{("inside","n2")}})
        self.assertEqual((r["state"],z["replacement"],z["absolute_ms"]),("newer",1,120000))
        self.assertEqual((z["correct"],z["geo_direct"]),(0,0))
        r,z=last((700,"vst01:0001","n4"),"other",{})
        self.assertEqual((r["state"],z["correct"]),("wrong_at_time",0))

    def test_no_detection_remains_in_denominator(self):
        src=frame()
        src["objects"]["a"].update(typed=False,typed_node=None)
        r,z=e.classify(src,"a",60700,frame(),"fixed",None,None,{})
        self.assertEqual((z["n"],z["no_start"],z["answered"]),(1,1,0))
        self.assertEqual(r["state"],"no_start")

    def test_two_views_support_a_path(self):
        before=frame(0)
        after=frame()
        before["meta"]["frame_id"]="before"
        after["meta"]["frame_id"]="after"
        sol=dict(tracks={"before.a":"x","before.b":"y","after.b2":"y","after.d":"z"})
        labels={("before","a"):"a",("before","b"):"b",("after","b2"):"b",("after","d"):"c"}
        edges={("relations","before"):{"a":{("inside","b")}},
               ("relations","after"):{"b2":{("on","d")}}}
        route,proof=cv.merged([before,after],sol,edges)
        path,verbs,status=e.trace("x",route)
        self.assertEqual((path,status),(["x","y","z"],"returned"))
        self.assertEqual(cv.validate(path,verbs,proof,"a",after,labels)[:2],(True,True))
        labels["after","b2"]="different"
        self.assertEqual(cv.validate(path,verbs,proof,"a",after,labels)[:2],(True,False))
        sol["tracks"]["after.alt"]="x"
        edges["relations","after"]["alt"]={("on","d")}
        new,_=cv.merged([before,after],sol,edges)
        self.assertEqual(e.trace("x",new)[-1],"ambiguous")

    def test_newest_repeated_fact(self):
        before=frame(0)
        after=frame()
        before["meta"]["frame_id"]="p"
        after["meta"]["frame_id"]="q"
        links=dict(tracks={"p.a":"x","p.b":"y","q.a":"x","q.b":"y"})
        edges={("relations",f):{"a":{("on","b")}} for f in ("p","q")}
        _,proof=cv.merged([before,after],links,edges)
        self.assertEqual(proof["x","on","y"],["q","a","b"])

    def test_archives(self):
        proof=read(HERE/"source.json")
        self.assertEqual((proof["tasks"],proof["prefixes"],proof["reused_results"]),(3888,9072,432))
        for k,v in read(HERE/"assessment.json")["results"].items():
            self.assertEqual(sha(HERE/k),v)
        extra=read(HERE/"views.json")
        self.assertEqual(extra["queries"],386208)
        self.assertEqual(extra["input"],sha(HERE/"assessment.json"))
        for name,h in extra["outputs"].items():
            self.assertEqual(sha(HERE/name),h)
        with (HERE/"last.tsv").open(encoding="utf8") as f:
            entries=[r for r in csv.DictReader(f,delimiter="\t") if r["role"]==r["scene"]==r["change"]=="all"]
        self.assertEqual(len(entries),162)
        self.assertEqual(len({r["n"] for r in entries}),1)
        for r in entries:
            self.assertEqual(int(r["correct"])+int(r["wrong_at_time"]),int(r["exact_time"]))
            self.assertLessEqual(int(r["relations_full"]),int(r["correct"]))


if __name__=="__main__":
    unittest.main()
