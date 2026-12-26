"""The I5 and unassisted I6 requests share payloads but have independent attempts."""
import json
import unittest

import requery_audit as qa


class Probes(unittest.TestCase):
    def test_request(self):
        q = {"question":{"text":"箱を最後に見た場所"},"aliases":["box"]}
        frame = dict(frame_id="f0")
        for model in "QG":
            a = qa.request(q,frame,"I5-"+model,qa.digest(b"rgb"))
            b = qa.request(q,frame,"I6-"+model,qa.digest(b"rgb"))
            d = qa.request(q,frame,"I6-D-"+model,qa.digest(b"rgb"),[dict(id="d5",bbox=[0,0,1,1])])
            self.assertNotEqual(a,b)
            self.assertEqual(qa.payload(a,b"rgb"),qa.payload(b,b"rgb"))
            self.assertNotEqual(qa.payload(d,b"rgb"),qa.payload(b,b"rgb"))
            self.assertNotEqual(qa.payload(a,b"rgb"),qa.payload(b,b"changed"))
            with self.assertRaises(ValueError):
                qa.request(q,frame,"I6-D-"+model,"hash",[])

    def test_paired(self):
        a = dict(method="I5-Q",frame="f1",attempt=1,wire="p1",status="ok",text="first",
                 finish="stop",normalized="same",observations=1)
        b = dict(a,method="I6-Q",attempt=2,text="second")
        self.assertEqual(qa.pair(a,b)["same_list"],1)
        self.assertEqual(qa.pair(a,b)["same_text"],0)
        self.assertEqual(qa.pair(a,dict(b,status="invalid"))["same_list"],"NA")
        for changed in (dict(wire="other"),dict(attempt=1),dict(frame="f2"),dict(method="I6-G")):
            with self.assertRaises(ValueError):
                qa.pair(a,dict(b,**changed))

    def test_last_seen(self):
        cases = [dict(method="I5-Q",frame="f1",time=100,status="ok",observations=1,parents=0,
                      overflow=0,seconds=.1),dict(method="I5-Q",frame="f2",time=110,status="invalid",
                                                 observations=0,parents=0,overflow=0,seconds=.3)]
        result = dict(method="I5-Q",ranked=[dict(last={"t_ms":100},sightings=1)],scope_frames=2,
                      failed_seed_frames=["missing"],state="incomplete",selected_attempt_seconds=.1)
        counts = qa.per_method(cases,result)
        self.assertEqual((counts["invalid"],counts["nonempty"],counts["latest_ms"]),(1,1,100))
        self.assertEqual((counts["seconds"],counts["ranked_attempt_s"],counts["rejected_vlm_s"]),(.4,.1,.3))
        guided = [dict(x,method="I6-D-Q") for x in cases]
        times = qa.per_method(guided,dict(result,method="I6-D-Q",selected_attempt_seconds=.6),.5)
        self.assertEqual((times["all_requests_s"],times["ranked_attempt_s"],times["detector_s"]),(.9,.6,.5))
        with self.assertRaises(ValueError):
            qa.per_method(cases,result,.3)
        for changed in (dict(state="candidate"),dict(ranked=[]),dict(scope_frames=1),
                        dict(selected_attempt_seconds=.4)):
            with self.assertRaises(ValueError):
                qa.per_method(cases,dict(result,**changed))

    def test_reporting_never_repairs(self):
        items = [
            dict(label="box",parent="rack",predicate="inside",parent_bbox=[0,0,0,0]),
            dict(label="",parent="shelf",predicate="unknown",parent_bbox=[0,0,0,0]),
            dict(label="box",parent="",predicate="on",parent_bbox=[0,2,1,4],bbox=[0,0,0,0]),
            dict(label="carton",parent=" ",predicate="unknown",parent_bbox=[0,0,0,0])]
        raw = json.dumps(dict(items=items,more=False))
        msg = dict(choices=[dict(message={"content":raw},finish_reason="stop")])
        r = qa.features(msg)
        self.assertEqual((r["listed"],r["named_parent"],r["parent_zero"]),(4,2,2))
        self.assertEqual((r["unknown_with_parent"],r["uncoupled_parent"],r["missing_label"],r["zero_child"]),
                         (1,1,1,1))
        self.assertEqual(qa.decoded(msg,"Q",None)[0],"invalid")
        self.assertEqual(raw,msg["choices"][0]["message"]["content"])
        msg["choices"][0]["finish_reason"] = "length"
        self.assertEqual(sum(qa.features(msg).values()),0)

    def test_raw(self):
        def msg(items,finish="stop",more=False):
            text = json.dumps(dict(items=items,more=more))
            return dict(choices=[dict(finish_reason=finish,message=dict(content=text))])
        item = dict(label="box",text="",color="red",location="",parent="",predicate="unknown",
                    parent_bbox=[0,0,0,0],bbox=[100,200,300,400])
        self.assertEqual(qa.decoded(msg([item],"length"),"G",None)[0],"truncated")
        self.assertEqual(qa.decoded(msg([dict(item,label="")]),"Q",None)[0],"invalid")
        self.assertEqual(qa.decoded(msg([item]),"G",None)[1]["observations"][0]["bbox"],[.2,.1,.4,.3])
        self.assertTrue(qa.decoded(msg([],more=True),"Q",None)[1]["overflow"])
        self.assertEqual(qa.decoded(msg([]),"G",None),("ok",dict(observations=[],overflow=False)))
        cand = [dict(id="d1",bbox=[.1,.1,.9,.9])]
        self.assertEqual(qa.decoded(msg([dict(item,id="d2")]),"Q",cand)[0],"invalid")
        self.assertEqual(qa.decoded(msg([dict(item,id="d1")]),"Q",cand)[1]["observations"][0]["bbox"],
                         cand[0]["bbox"])


if __name__=="__main__":
    unittest.main()
