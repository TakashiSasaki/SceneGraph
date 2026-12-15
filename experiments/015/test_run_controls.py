"""CPU only. Use private temporary files and mock model responses."""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import run_controls as c
import sg_log as log
from test_detector import stub_prediction


class Model:
    def __init__(self,m,folder):
        self.m = m
        self.tried = False

    def running(self):
        return contextlib.nullcontext(self)

    def call(self,folder,spec,raw,stage):
        if self.m!=spec["model"] or spec["image_sha256"]!=log.digest(raw) or spec["settings"]["cache_prompt"]:
            raise ValueError("wrong model or image")
        if stage in ("F","P"):
            if self.m=="Q" and not self.tried:
                self.tried = True
                raise TimeoutError("controlled retry")
            if stage=="F":
                return {"data":{"edges":[]}}
            e = dict(subject_id="A",object_id="B",predicate="on")
            return {"data":{"edges":[e,dict(e,subject_id="B",object_id="A"),dict(e,object_id="A")]}}
        with Image.open(io.BytesIO(raw)) as image:
            level = image.getpixel((0,0))[0]
        if level==0 and self.m=="G" and stage=="objects":
            return {"_outcome":"truncated"}
        if level!=255:
            return {"nodes":[],"data":{"edges":[]}}
        nodes = [dict(id="n1",label="person",bbox=[.2,.2,.6,.6]),
                 dict(id="n2",label="person",bbox=[.6,.6,.9,.9])]
        return {"nodes":nodes,"data":{"edges":[dict(subject_id="n1",object_id="n2",predicate="on")]}}


class Detector:
    environment = {"mock":True}

    def predict(self,raw,query,path):
        reply = stub_prediction(raw,query)
        np.savez_compressed(path,query=np.array(query))
        if query in c.OLD_PROMPTS:
            historical = next(r["outputs"] for r in log.read(c.OLD)["runs"] if
                              r["prompt"]==query and r["box_threshold"]==.25)
            # Replay actual recorded CPU test data without model loading.
            reply["rows"] = [dict(score=score,xyxy=historical["boxes"][i],
                                  decoded={"0.25":historical["text_labels"][i]},index=i)
                             for i,score in enumerate(historical["scores"])]
        elif query=="a cup.":
            reply["rows"][0]["score"] = .35
        else:
            reply["rows"] = []
        return reply


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        with patch.object(c,"OUT",cls.base),patch.object(c.vision,"Server",Model), \
                patch.object(c.detector,"Detector",Detector),patch("sg_log.os.fsync"), \
                patch.object(c.run_core,"monitor",lambda *a:contextlib.nullcontext()), \
                contextlib.redirect_stdout(io.StringIO()):
            cls.folders,cls.reports = {},{}
            for kind,phase in (("blank",None),("gold","dev8")):
                folder = c.destination("isolated",kind)
                config,files = c.prepare(kind,phase)
                cls.folders[kind] = folder
                cls.reports[kind] = c.run(folder,config,files)

    def test_original_pixels_and_historical_replay(self):
        controls,files = c.blank_inputs()
        self.assertEqual(controls[0]["png"]["sha256"],c.WHITE_HASH)
        self.assertEqual(len(files),6)
        replay = self.reports["blank"]["first"]["replay_002"]
        self.assertEqual(len(replay),12)
        self.assertTrue(all(row["matches_reference"] for row in replay))
        self.assertEqual(replay[0]["count"],4)

    def test_blank_scope_and_missing(self):
        r = self.reports["blank"]
        self.assertEqual(r["scheduled_requests"],45)
        self.assertEqual(r["cost"]["reused"],0)
        summaries = r["first"]["conditions"]
        self.assertEqual(summaries["BLANK-D00-0.30"]["false_image_classes"],3)
        self.assertEqual(summaries["BLANK-D00-0.40"]["false_image_classes"],0)
        self.assertEqual(summaries["BLANK-D00-0.30"]["measured_image_classes"],30)
        self.assertEqual(summaries["BLANK-Q-joint"]["edges"],1)
        self.assertEqual(summaries["BLANK-Q-joint"]["boxes"],2)
        self.assertEqual(summaries["BLANK-Q-joint"]["false_image_classes"],1)
        g = summaries["BLANK-G-objects"]
        self.assertEqual(g["missing_image_classes"],10)
        self.assertEqual(g["measured_image_classes"],20)
        self.assertEqual(g["normal_empty"],1)
        self.assertEqual(g["states"]["truncated"],1)

    def test_role_free_input(self):
        lookup = {r["id"]:r for r in log.stream_rows(c.GOLD)}
        for source in c.gold_inputs("dev40"):
            gt = lookup[source["id"]]
            rev = dict(gt,subject=gt["object"],object=gt["subject"],predicate="forbidden",
                       group="forbidden")
            self.assertEqual(source["nodes"],c.locked_nodes(rev))
            self.assertEqual(set(source),{"id","path","sha256","nodes"})
            raw = c.run_detector._read(source)
            for _,mode,spec,image,meta in c.requests_for("gold",source,"Q",{}):
                self.assertNotIn("forbidden",str(spec))
                self.assertNotIn(gt["id"],spec["prompt"])
                self.assertEqual(set(meta["display"].values()),{n["uid"] for n in source["nodes"]})
                if mode=="F":
                    self.assertEqual(image,raw)
                else:
                    self.assertEqual(meta["margin"],.05)
        with self.assertRaises(ValueError):
            c.prepare("gold","test")
        with self.assertRaises(ValueError):
            c.prepare("blank","dev8")
        with self.assertRaises(ValueError):
            c.destination("../runs","gold")
        with self.assertRaises(ValueError):
            c.locked_nodes(dict(gt,object=gt["subject"]))

    def test_gold_first_and_selected(self):
        report = self.reports["gold"]
        self.assertEqual(report["scheduled_requests"],32)
        self.assertFalse(report["training"])
        self.assertFalse(report["normal_condition"])
        self.assertEqual(report["cost"]["retries"],1)
        self.assertEqual(report["cost"]["reused"],0)
        self.assertEqual(report["first"]["conditions"]["GOLD-Q-F"]["normal_empty"],7)
        self.assertEqual(report["selected"]["conditions"]["GOLD-Q-F"]["normal_empty"],8)
        self.assertEqual(len(report["first"]["comparisons"]),4)
        for m in "QG":
            p = report["first"]["conditions"][f"GOLD-{m}-P"]
            self.assertEqual(p["hits"],4)
            self.assertEqual(p["reverse"],4)
            self.assertEqual(p["strict_hits"],0)
            self.assertEqual(p["issues"]["self"],8)

    def test_read_only_replay_and_no_overwrite(self):
        for folder in self.folders.values():
            with self.assertRaises(FileExistsError):
                c.run(folder,{}, {})
            old = {p:p.stat().st_mtime_ns for p in folder.rglob("*") if p.is_file()}
            self.assertEqual(c.evaluate(folder),log.read(folder/"report.json"))
            self.assertEqual(old,{p:p.stat().st_mtime_ns for p in folder.rglob("*") if p.is_file()})

    def test_tamper_is_detected(self):
        folder = self.folders["blank"]
        artifact = next(folder.rglob("raw.npz"))
        original = artifact.read_bytes()
        try:
            artifact.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"raw artifact"):
                c.evaluate(folder)
        finally:
            artifact.write_bytes(original)


if __name__=="__main__":
    unittest.main()
