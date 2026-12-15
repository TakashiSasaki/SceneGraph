"""CPU only. Simulate forward, transient error, resume and archive verification in isolation."""
from contextlib import nullcontext
import os
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_dense as worker
import replay
from dense_post import reduce_photo


class Simulated:
    environment = {"simulated":True,"load_seconds":0}

    def __init__(self):
        self.calls = 0

    def predict(self,raw,query,path):
        self.calls += 1
        if self.calls==1:
            raise OSError("test retry")
        image = worker.digest(raw)
        arrays = dict(logits=np.asarray([[0.]]),pred_boxes=np.asarray([[.5,.5,1.,1.]]),
                      input_ids=np.asarray([1]),offset_mapping=np.asarray([[0,1]]),
                      image_size_wh=np.asarray([1280,720]),image_sha256=np.asarray(image),query=np.asarray(query))
        checksum = worker.d._save_arrays(path,arrays)
        return dict(query=query,width=1280,height=720,raw_sha256=checksum,image_sha256=image,
                    input_ids=[1],offset_mapping=[[0,1]],min_box_threshold=.2,
                    rows=[dict(index=0,score=.5,xyxy=[0,0,1280,720],decoded={"0.25":query})])


class DenseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = worker.inputs()

    def test_pins(self):
        cfg = worker.manifest()
        jobs = worker.registration(cfg)
        self.assertEqual((len(jobs),len(worker.ARMS)),(160,72))
        self.assertEqual([j["query"] for j in jobs[:5]],
                         ["bottle.","box.","can.","pouch.","bottle. box. can. pouch."])
        self.assertEqual(len(list(worker.outputs(self.rows))),2304)
        self.assertEqual(len({(j["image"],j["query"]) for j in jobs}),160)
        with self.assertRaises(ValueError):
            worker.frame_bytes(dict(self.rows[0],id=self.rows[1]["id"]))

    def test_mock_worker_and_replay(self):
        rows = self.rows[:1]
        cfg = dict(simulation=True,sources=rows)
        jobs = list(worker.jobs(rows))
        mock = Simulated()
        work = worker.HERE/".local"
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as folder:
            path = Path(folder)/"simulated"
            with (patch.object(worker,"FOLDER",path),patch.object(worker,"registration",return_value=jobs),
                  patch.object(worker.record,"lock",return_value=nullcontext()) as locks,
                  patch.object(worker.record.r,"monitor",return_value=nullcontext()),
                  patch.object(worker.d,"Detector",return_value=mock)):
                worker.launch(cfg)
                worker.launch(cfg)
                self.assertEqual(mock.calls,6)
                self.assertEqual(locks.call_args_list[0].args[0],worker.ROOT/".local/scenegraph.gpu.lock")
                with worker.original_worker():
                    results,states,receipts = replay.audit(path,cfg,jobs,False)
                    self.assertEqual(len(receipts),6)
                    self.assertEqual(sum(r["selected"] for r in receipts),5)
                    data,_ = reduce_photo(rows[0],results,states)
                    self.assertEqual(len(data[worker.MAIN[0]]["nodes"]),4)
                    self.assertEqual(data[worker.MAIN[1]]["ambiguous"],1)
                    states[jobs[0]["task_id"]] = "failed"
                    data,_ = reduce_photo(rows[0],results,states)
                    self.assertEqual(data[worker.MAIN[0]]["status"],"upstream_failed")
                    self.assertEqual(data[worker.MAIN[1]]["status"],"ok")
                    next(path.glob("raw/*/*/raw.npz")).write_bytes(b"bad")
                    with self.assertRaises(ValueError):
                        replay.audit(path,cfg,jobs,False)

    def test_clipping_suppression_and_cap(self):
        row = self.rows[0]
        jobs = list(worker.jobs([row]))
        states = {j["task_id"]:"ok" for j in jobs}
        boxes = [[-.4,0,40,40],[40,0,80,40],[40,0,80,40]]+[
                 [i*40,0,i*40+40,40] for i in range(2,28)]
        detections = [dict(index=i,score=.8-i/100,xyxy=b,decoded={"0.25":"box"})
                      for i,b in enumerate(boxes)]
        results = {j["task_id"]:dict(query=j["query"],image_sha256=row["sha256"],
                   width=1280,height=720,min_box_threshold=.2,rows=detections if j==jobs[-1] else [])
                   for j in jobs}
        data,trace = reduce_photo(row,results,states)
        self.assertEqual(len(trace),8)
        self.assertEqual(data["joint-b30-nms50-original-all"]["status"],"invalid")
        self.assertEqual(len(data["joint-b30-nms50-omit-all"]["nodes"]),27)
        self.assertEqual(len(data["joint-b30-nms50-clip1px-all"]["nodes"]),28)
        self.assertEqual(len(data["joint-b30-raw-clip1px-all"]["nodes"]),29)
        self.assertEqual(len(data["joint-b30-nms50-clip1px-24"]["nodes"]),24)
        self.assertEqual(len(data["joint-b30-nms50-clip1px-12"]["nodes"]),12)
        self.assertEqual(data["joint-b30-nms50-clip1px-all"]["changes"][0]["action"],"clip")
        self.assertEqual(data[worker.MAIN[0]]["status"],"ok")
        self.assertEqual(data[worker.MAIN[0]]["nodes"],[])


if __name__=="__main__":
    unittest.main()
