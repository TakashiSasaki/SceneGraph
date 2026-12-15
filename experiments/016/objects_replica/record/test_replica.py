"""Exercise replica scheduling and the real journal using only CPU mock tensors."""
import copy
from contextlib import nullcontext, redirect_stdout
import gzip
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import replica as r
from replica import g


class FakeDetector:
    environment = {"source":"mock"}

    def __init__(self,row):
        self.tokenizer = r.tensors.native_tokenizer(g.d)
        self.size = [row["width"],row["height"]]

    def predict(self,raw,query,path):
        enc = self.tokenizer.encode(query)
        logits = np.full((900,256),-np.inf,np.float32)
        logits[:,:len(enc.ids)] = -20.
        logits[0,1] = 0.
        boxes = np.zeros((900,4),np.float32)
        boxes[0] = [.5,.5,1.,1.]
        aux = dict(query=query,image_sha256=g.digest(raw),image_size_wh=self.size,
                   attention_mask=enc.attention_mask,token_type_ids=enc.type_ids,
                   input_ids=enc.ids,offset_mapping=enc.offsets)
        arrays = {k:np.asarray(v) for k,v in aux.items()}
        digest = g.d._save_arrays(path,dict(logits=logits,pred_boxes=boxes,**arrays))
        thresholds = ["0.25"] if query.count(".")==1 else ["0.15","0.25","0.35"]
        words = {key:self.tokenizer.decode([enc.ids[1]],skip_special_tokens=False) for key in thresholds}
        return dict(query=query,image_sha256=g.digest(raw),width=self.size[0],height=self.size[1],
                    raw_sha256=digest,raw_bytes=path.stat().st_size,input_ids=enc.ids,
                    offset_mapping=[list(p) for p in enc.offsets],min_box_threshold=.2,
                    rows_format="pixel xyxy",pred_boxes_format="normalized cxcywh",
                    rows=[dict(index=0,score=.5,xyxy=[0.,0.,*map(float,self.size)],decoded=words)])


class TestReplica(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=r.HERE)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root/"mock"
        self.row = next(g.stream_rows(g.b.INPUT))
        self.raw = g.b.frame_bytes(self.row)
        image = self.root/self.row["path"]
        image.parent.mkdir(parents=True)
        image.write_bytes(self.raw)
        self.jobs,self.units = r.schedule([self.row])
        self.cfg = dict(sources=[self.row],code=r.recipe(),source="test",calls=len(self.jobs),
                        jobs=g.digest(self.jobs),units=g.digest(self.units),outputs=len(self.units))

    def test_image_constraints(self):
        r.check_images([self.row],[],self.root)
        for bad in (dict(self.row,extra="unallowed"),dict(self.row,path="../other.jpg"),
                    dict(self.row,width=1),dict(self.row,sha256="0"*64)):
            with self.assertRaises(ValueError):
                r.check_images([bad],[],self.root)
        with self.assertRaises(ValueError):
            r.check_images([self.row],[self.row],self.root)
        with self.assertRaises(ValueError):
            r.check_images([self.row,self.row],[],self.root)

    def test_queries_and_missing(self):
        self.assertEqual([len(q) for q in r.WORDING.values()],[10,5,2,1])
        self.assertEqual(len(self.jobs),18)
        self.assertEqual([s["condition"] for s in self.units],r.METHODS)
        for k,queries in r.WORDING.items():
            self.assertEqual(" ".join(queries)," ".join(g.b.QUERIES["bare"]))
        missing = r.aggregate([self.row],{})[self.row["id"]]
        for record in missing.values():
            self.assertEqual(record["status"],"upstream_failed")
            self.assertFalse(record["nodes"])
        results = {j["task_id"]:dict(image_sha256=j["image"],query=j["query"],
                   width=self.row["width"],height=self.row["height"],min_box_threshold=.2,rows=[])
                   for j in self.jobs}
        del results[self.jobs[0]["task_id"]]
        partial = r.aggregate([self.row],results)[self.row["id"]]
        self.assertEqual([x["status"] for x in partial.values()],["upstream_failed","ok","ok","ok"])
        self.assertTrue(all(not x["nodes"] for x in partial.values()))

    def test_isolation(self):
        original = g.RUN,g.RECIPE,g.b.MEDIA
        def guard(cfg,jobs):
            self.assertEqual((g.RUN,g.RECIPE,g.b.MEDIA),(r.RUN,r.RECIPE,r.MEDIA))
            self.assertEqual((cfg,jobs),(self.cfg,self.jobs))
        with patch.object(g,"run",side_effect=guard):
            r.run(self.cfg,self.jobs)
        self.assertEqual((g.RUN,g.RECIPE,g.b.MEDIA),original)

    def test_npz_rejects_phrase_and_score(self):
        path = self.root/"raw.npz"
        engine = FakeDetector(self.row)
        job = self.jobs[-1]
        result = engine.predict(self.raw,job["query"],path)
        spec = g.re.expected(job,self.raw)
        rebuilt,_ = r.tensors.from_npz(path,result,spec,engine.tokenizer,g.sha)
        self.assertEqual(rebuilt["rows"],result["rows"])
        for field,v in (("decoded",{"0.25":"chair"}),("score",.21),("index",1),("xyxy",[0,0,1,1])):
            fake = copy.deepcopy(result)
            fake["rows"][0][field] = v
            with self.assertRaises(ValueError):
                r.tensors.from_npz(path,fake,spec,engine.tokenizer,g.sha)

    def test_batch_loop_and_score_interface_in_temporary_workspace(self):
        # Both lock paths and every output are isolated. No GPU monitor/engine or real run.
        reports = self.root/"reports"
        with patch.object(r,"RUN",self.folder),patch.object(r,"MEDIA",self.root), \
             patch.object(g,"ROOT",self.root),patch.object(r,"REPORT",reports), \
             patch.object(g.r,"monitor",return_value=nullcontext()), \
             patch.object(g.d,"Detector",return_value=FakeDetector(self.row)) as engine, \
             patch.object(r,"config",return_value=(self.cfg,self.jobs)),redirect_stdout(io.StringIO()):
            r.run(self.cfg,self.jobs)
            r.run(self.cfg,self.jobs)
            self.assertEqual(engine.call_count,1)
            first = r.verify(True)
            self.assertEqual(r.verify(),first)
            self.assertEqual(g.read(reports/"receipt.json"),first[1])
            self.assertEqual(first[1]["calls"],18)
            (reports/"arrays.jsonl.gz").write_bytes(b"changed mock")
            with self.assertRaises(ValueError):
                r.verify()

    def test_recovery_full_audit_and_tamper(self):
        model = FakeDetector(self.row)
        with patch.object(g.b,"VER",r.RECIPE):
            reserve = lambda:g.b.reserve(self.folder,self.cfg,self.jobs)
            j = reserve()
            self.assertEqual(len(j.tasks),18)
            g.b.submit(j,self.jobs[0],self.raw,lambda:model)
            with patch.object(model,"predict",side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
                g.b.submit(j,self.jobs[1],self.raw,lambda:model)
            with self.assertRaises(ValueError):
                r.export(self.folder,self.cfg,self.jobs,self.root)
            j = reserve()
            for t in self.jobs[1:]:
                g.b.submit(j,t,self.raw,lambda:model)
            self.assertEqual(len(reserve().done),19)
        files,archive,receipt = r.export(self.folder,self.cfg,self.jobs,self.root)
        self.assertEqual((receipt["attempts"],receipt["npz"],receipt["missing_durations"]),(19,18,1))
        self.assertEqual(receipt["outcomes"],{"ok":18})
        outputs = list(map(json.loads,gzip.decompress(files["records.jsonl.gz"]).splitlines()))
        self.assertEqual(outputs,list(r.flatten(archive)))
        # The mock fires only on token 1. "bookcase" starts with "book", so B has
        # a same-label duplicate at the same coordinates. S keeps its fixed label.
        self.assertEqual([len(x["nodes"]) for x in outputs],[10,4,2,1])
        self.assertEqual(outputs[1]["states"]["nms"],1)
        self.assertEqual(r.export(self.folder,self.cfg,self.jobs,self.root)[0],files)
        next(self.folder.glob("raw/*/*/raw.npz")).write_bytes(b"changed mock")
        with self.assertRaises(ValueError):
            r.export(self.folder,self.cfg,self.jobs,self.root)


if __name__ == "__main__":
    unittest.main()
