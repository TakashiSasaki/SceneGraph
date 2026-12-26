"""Small offline checks for the candidate pools, replay and isolated release paths."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import recognition_chain as c
from restore import destination, RECOGNITION

SRC = {"sha256":"0"*64}
BOX = dict(id="n5",label="book",bbox=[.1,.2,.7,.8])
OTHER = dict(id="n8",label="cup",bbox=[.1,.2,.7,.8])


class PoolTests(unittest.TestCase):
    def test_detector_manifest_checkout(self):
        data = c.detector.ASSETS.read_bytes().replace(b"\r\n",b"\n")
        crlf = data.replace(b"\n",b"\r\n")
        with TemporaryDirectory() as d:
            p = Path(d)/"model.json"
            for raw in (data,crlf):
                p.write_bytes(raw)
                self.assertEqual(c.valid_scoring.detector_request_digest(p),
                                 "3fec8603d1027bd9a3e3b74746a6a56cac74999446ba1658b5c56e1736c377f7")
                self.assertEqual(p.read_bytes(),raw)
            for raw in (data+b" ",crlf.replace(b"\r\n",b"\n",1),data[:-1]):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):
                    c.valid_scoring.detector_request_digest(p)

    def test_unboxing_completion(self):
        import nested_archive as study
        self.assertEqual(c.audit.run_path("nested-v1"),study.RUN)
        self.assertEqual(c.KNOWN["nested-v1"],("nested",30))
        counts = dict(ok=373,invalid=15,truncated=17,upstream_failed=75)
        predictions = [{"outcome":k} for k,n in counts.items() for _ in range(n)]
        summary = dict(run_id="nested-v1",first_open=None,logical_tasks=630,attempts=555,attempt_ends=555,
                       states=dict(finished=555,upstream_failed=75),
                       outcomes=dict(ok=523,invalid=15,truncated=17,pending=75))
        study.terminal(summary,predictions)
        with self.assertRaises(ValueError):
            study.terminal(dict(summary,first_open="Q/image"),predictions)
        with self.assertRaises(ValueError):
            study.terminal(summary,predictions[:-75])
        with self.assertRaises(ValueError):
            study.terminal(summary,predictions[:-1]+[dict(outcome="pending")])

    def test_direct(self):
        for name in c.audit.DIRECT:
            spec = c.input_for(name,SRC,[])
            self.assertEqual(spec["model"],name[-1])
            self.assertNotIn("trace",spec)
            self.assertNotIn("source_scope",spec)
            self.assertEqual(spec["image_sha256"],SRC["sha256"])

    def test_no_parent_and_no_candidates(self):
        parents = [("R1-Q/i",None),("R2-D/i",dict(nodes=[BOX]))]
        self.assertIsNone(c.input_for("R4-Q",SRC,parents))
        empty = c.input_for("R3-Q",SRC,[("R2-D/i",dict(nodes=[]))])
        self.assertEqual(empty,dict(no_candidates=True,parents=["R2-D/i"]))
        with TemporaryDirectory() as d:
            stored = dict(nodes=[],edges=[],trace=[])
            self.assertEqual(c.visual(Path(d),empty,stored,"ok"),stored)
            with self.assertRaises(ValueError):
                c.visual(Path(d),empty,dict(stored,nodes=[BOX]),"ok")

    def test_pool_priority(self):
        parents = [("R1-Q/i",dict(nodes=[BOX])),("R1-G/i",dict(nodes=[dict(BOX,label="Book")])),
                   ("R2-D/i",dict(nodes=[OTHER]))]
        spec = c.input_for("R6-withD-G",SRC,parents)
        self.assertEqual(spec["source_scope"],["R1-Q","R1-G","R2-D"])
        self.assertEqual([x["kept"] for x in spec["trace"]],[True,False,True])
        self.assertEqual([x["origin"] for x in spec["trace"]],spec["source_scope"])
        self.assertEqual(self.shown(spec),[dict(BOX,id="n1"),dict(OTHER,id="n2")])
        self.assertEqual(self.shown(c.input_for("R6-noD-G",SRC,parents[:2])),[dict(BOX,id="n1")])

    def shown(self,spec):
        return json.loads(spec["prompt"].split("Input boxes use xyxy at 0..1. ")[1])

    def test_thresholds_and_cap(self):
        for condition in c.DINO:
            spec = c.input_for(condition,SRC,[])
            self.assertEqual(spec["threshold"],.20 if condition=="R2-low" else .30)
            self.assertEqual(spec["cap"],12 if condition=="R2-cap12" else None)


class SnapshotTests(unittest.TestCase):
    def test_household_files(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            prefix = ".local/data/household016/"
            for name in ("sources/classes.txt","sources/LICENSE","labels/mask/y049_00000300_000003.png",
                         "labels/mask_visib/y059_00000624_000005.png"):
                self.assertEqual(destination(root,prefix+name),root/prefix/name)
            for name in ("sources/LICENSE.json","sources/classes.txt/a.json","labels/mask/extra.png",
                         "labels/mask/y049_00000300_000006.png","labels/mask/y060_00000300_000003.png",
                         "sources/new.txt","labels/../sources/classes.txt"):
                with self.assertRaises(ValueError,msg=name):
                    destination(root,prefix+name)

    def test_lookup_files(self):
        from evidence_layout import LOOKUP_FILES
        self.assertEqual(len(set(LOOKUP_FILES)),20)
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            for key in LOOKUP_FILES:
                self.assertEqual(destination(root,key),root/key)
                for extra in (".json","/extra.gz"):
                    with self.assertRaises(ValueError):
                        destination(root,key+extra)

    def test_render_targets(self):
        from evidence_layout import RENDER_VIEWS
        self.assertEqual(len(set(RENDER_VIEWS)),222)
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            for key in RENDER_VIEWS:
                self.assertEqual(destination(root,key),root/key)
            for key in ("overhead-v1/r23_00000006.png","second-pass-v1/r16_00000011.png",
                        "overhead-v1/receipts.jsonl.py","second-pass-v1/r22_00000024.png/b.png"):
                with self.assertRaises(ValueError):
                    destination(root,"experiments/016/.local/"+key)

    def test_question_targets(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for run in ("box-requery-v2","i5-tum-q03-v1","render-repeat-v1","tum-repeat-v1",
                        "household-repeat-v1"):
                prefix = RECOGNITION+run+"/"
                shared = ["manifest.json","servers/Q-1d20b9caa001/start.json",
                          "raw/a1/a1"+"0"*30+"/response.bin"]
                specific = ["answers.jsonl","recipe/requery.py"] if "repeat" not in run else [
                            "predictions.jsonl","recipe/extended.py"]
                for path in shared+specific:
                    self.assertEqual(destination(root,prefix+path),root/(prefix+path))
                for path in ["recipe/run_new.py","raw/a1/ff"+"0"*30+"/response.bin","extra.log",
                             "raw/aa/"+"a"*32+"/response.bin.exe",
                             "servers/G-1d20b9caa001/other.log","../../untrusted.json",
                             "answers.jsonl" if "repeat" in run else "predictions.jsonl"]:
                    with self.assertRaises(ValueError):
                        destination(root,prefix+path)

    def test_scoped_targets(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            for s in ("scene-v1/summary.json","storage-v1/recipe/recognition.py",
                      "scene-v1/search/search-v1/e5_ja.npy","household-common-v1/raw/01/01"+"f"*30+"/input.json"):
                self.assertEqual(destination(root,RECOGNITION+s),root/RECOGNITION/s)
            for s in ("scene-v1/other.py","storage-v1/recipe/evil.py","unknown-v1/summary.json",
                      "scene-v1/raw/ff/01"+"f"*30+"/response.bin","storage-v1/search/search-v1/e5_ja.npy",
                      "scene-v1/../summary.json","storage-v1/servers/G-000000000000/notes.json"):
                with self.assertRaises(ValueError,msg=s):
                    destination(root,RECOGNITION+s)


if __name__=="__main__":
    unittest.main()
