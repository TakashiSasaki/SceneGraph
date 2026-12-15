"""Exercise the real request builder, response archive and reader using ephemeral data."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import json

import record as r
import replay as score


class Detector:
    def predict(self, raw, query, path):
        box = np.asarray([[.5,.5,1.,1.]])
        output = dict(logits=np.asarray([[0.]]),pred_boxes=box,input_ids=np.asarray([1]),
                      query=np.asarray(query),image_sha256=np.asarray(r.digest(raw)),offset_mapping=np.asarray([[0,1]]),
                      image_size_wh=np.asarray([20,10]))
        checksum = r.d._save_arrays(path,output)
        return dict(raw_sha256=checksum,width=20,height=10,query=query,image_sha256=r.digest(raw),
                    input_ids=[1],offset_mapping=[[0,1]],min_box_threshold=.2,
                    rows=[dict(index=0,score=.5,xyxy=[0,0,20,10],decoded={"0.25":query})])


class Response:
    ok = True
    status_code = 200
    content = r.packed(dict(choices=[dict(finish_reason="stop",message=dict(content='{"nodes":[],"edges":[]}'))]))

    def json(self):
        return json.loads(self.content)


class TestTransfer(unittest.TestCase):
    def row(self):
        return dict(id="a",sha256=r.digest(b"test"),width=20,height=10,path="a.jpg")

    def test_queries(self):
        tasks = list(r.plan([self.row()]))
        self.assertEqual(len(tasks),22)
        self.assertEqual(len({x["task_id"] for x in tasks}),22)
        self.assertEqual([x["query"] for x in tasks[10:20]], [k+"." for k in r.LABELS])
        self.assertTrue(all(x["query"] is None for x in tasks[-2:]))

    def test_absent_input(self):
        pred=r.detections(self.row(),{})
        self.assertEqual(len(pred),10)
        self.assertEqual({v["status"] for v in pred.values()},{"upstream_failed"})

    def test_replay(self):
        row=self.row()
        jobs=list(r.plan([row]))
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            (path/"a.jpg").write_bytes(b"test")
            with patch.object(r,"MEDIA",path):
                folder=path/"mock"
                cfg=dict(sources=[row],mock=True)
                j=r.reserve(folder,cfg,jobs)
                for t in jobs[:20]:
                    r.submit(j,t,b"test",Detector)
                _,states,_=score.audit(folder,cfg,jobs,False)
                self.assertEqual(len(states),20)
                with self.assertRaises(ValueError):
                    score.audit(folder,cfg,jobs,True)
                for t in jobs[20:]:
                    server=r.r.v.Server(t["stage"],folder)
                    server.url="http://127.0.0.1:0"
                    with patch.object(server.client,"post",return_value=Response()):
                        r.submit(j,t,b"test",server)
                    server.client.close()
                result,states,receipts=score.audit(folder,cfg,jobs,True)
                self.assertEqual(set(states.values()),{"ok"})
                self.assertEqual(len(receipts),22)
                final=r.all_conditions(row,result,states,True)
                self.assertEqual(len(final),16)
                self.assertEqual(len(final["article-original-12"]["nodes"]),10)
                self.assertEqual(len(final["Q+article-original-12"]["nodes"]),10)
                self.assertEqual(len(r.reserve(folder,cfg,jobs).tasks),22)
                self.assertEqual(len(j.done),22)
                next(folder.glob("raw/*/*/response.bin")).write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    score.audit(folder,cfg,jobs,True)

    def test_out_of_frame(self):
        row=self.row()
        data={}
        for name,words in r.QUERIES.items():
            for k,q in enumerate(words):
                data[r.tid(name,"a",k)] = dict(query=q,image_sha256=row["sha256"],width=20,height=10,
                    min_box_threshold=.2,rows=[dict(index=0,score=.5,xyxy=[-.2,0,20,10],decoded={"0.25":q})])
        results=r.detections(row,data)
        self.assertEqual(results["article-original-12"]["status"],"invalid")
        self.assertEqual(results["article-clip1px-12"]["status"],"ok")
        self.assertEqual(results["article-clip1px-12"]["nodes"][0]["bbox"],[0,0,1,1])
        data[r.tid("bare","a",0)]["query"]="other"
        with self.assertRaises(ValueError):
            r.detections(row,data)

    def test_duplicates(self):
        node=dict(id="n1",label="box",bbox=[0,0,1,1])
        v=dict(status="ok",nodes=[node])
        merged=r.add(v,dict(status="ok",nodes=[node,dict(node,label="book",id="n2")]))
        self.assertEqual([n["id"] for n in merged["nodes"]],["n1","D.n2"])
        self.assertEqual(r.add(v,dict(status="invalid",nodes=[]))["status"],"upstream_failed")

    def test_vocabulary(self):
        self.assertEqual(r.canonical("BOXES"),"box")
        self.assertEqual(r.canonical("shelves"),"shelf")
        self.assertIsNone(r.canonical("container"))
        self.assertIsNone(r.canonical("book-shelf"))


if __name__=="__main__":
    unittest.main()
