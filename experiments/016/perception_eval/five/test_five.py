"""CPU tests with artificial arrays, no official labels or detector measurements."""
from contextlib import ExitStack, redirect_stdout
import gzip
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import run_five as f


class Synthetic:
    def __init__(self, empty=False):
        self.calls = 0
        self.empty = empty

    def predict(self, raw, query, path):
        self.calls += 1
        encoded = f.tensors.native_tokenizer(f.base.d).encode(query)
        n = len(encoded.ids)
        logits = np.full((900, 256), -np.inf, dtype=np.float32)
        logits[:, :n] = -8.
        boxes = np.zeros((900, 4), dtype=np.float32)
        boxes[0] = [.5, .5, 1., 1.]
        boxes[1] = boxes[2] = [.5, .5, .25, .25]
        rows = []
        # Third row exceeds the box cutoff but decodes to no text at .25.
        if not self.empty:
            for j, (name, logit) in enumerate((("box", 0.), ("book", -1.), ("pen", -1.2))):
                logits[j, encoded.tokens.index(name)] = logit
                score = float(np.float32(1./(1.+np.exp(-logit))))
                rows.append(dict(index=j, score=score, xyxy=[0.,0.,16.,8.] if j==0 else [6.,3.,10.,5.],
                                 decoded={str(x): name if score > x else "" for x in (.15,.25,.35)}))
        data = dict(query=query, image_sha256=f.digest(raw), input_ids=encoded.ids,
                    offset_mapping=[list(k) for k in encoded.offsets])
        f.base.d._save_arrays(path, dict(**data, attention_mask=encoded.attention_mask,
                                          token_type_ids=encoded.type_ids, image_size_wh=[16,8],
                                          logits=logits, pred_boxes=boxes))
        return dict(**data, width=16, height=8, rows=rows, raw_sha256=f.sha(path), raw_bytes=path.stat().st_size,
                    min_box_threshold=.20, pred_boxes_format="normalized cxcywh", rows_format="pixel xyxy")


class TestFive(unittest.TestCase):
    def test_registered(self):
        before = f.original()
        folder = f.HERE/"registration"
        cfg = f.read(folder/"config.json")
        self.assertEqual(cfg["sources"], before["sources"])
        self.assertEqual(cfg["queries"], {"five":["book. bag. box. bottle. pen."]})
        self.assertEqual((cfg["n"], cfg["outputs"]), (620,1240))
        with f.five():
            jobs = list(f.old.schedule(cfg["sources"]))
            self.assertEqual(jobs, list(f.stream_rows(folder/"tasks.jsonl")))
        self.assertEqual({r["condition"] for r in f.stream_rows(folder/"predictions.jsonl")}, {"five-30","five-20"})
        self.assertEqual(f.digest(cfg), "f3ab4b97a296e623f1b709ae710db8a8776cdc13fb3d2741afedf5d5116fb3fb")

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory(dir=f.HERE))).resolve()
        stack.enter_context(patch.multiple(f, RUN=root/"run", PRED=root/"predictions"))
        stack.enter_context(patch.object(f.old, "MEDIA", root))
        stack.enter_context(patch.object(f.base, "VER", f.RECIPE))
        stack.enter_context(redirect_stdout(io.StringIO()))
        self.raw = b"identical synthetic content"
        self.engine = Synthetic()
        (root/"same.jpg").write_bytes(self.raw)
        rows = [dict(id=f"clip_{i:06d}", frame=i, clip="clip", t_us=i*33333, sha256=f.digest(self.raw),
                     width=16, height=8, path="same.jpg") for i in (0,30)]
        with f.five():
            self.jobs = list(f.old.schedule(rows))
        units = [dict(id=x["id"], condition="five-"+str(c)) for x in rows for c in f.CUTS]
        self.cfg = dict(sources=rows, run=f.RUN.name, n=2, outputs=4, requests=f.digest(self.jobs),
                        units=f.digest(units), code={p.name:f.sha(p) for p in f.RECIPE})

    def process(self, count=2):
        with f.five():
            j = f.base.reserve(f.RUN, self.cfg, self.jobs)
            for t in self.jobs[:count]:
                f.old.submit(j, t, self.raw, self.engine)
            return j

    def replay(self, save=False):
        return f.derive(self.cfg, self.jobs, save)

    def test_independent_resume_and_schema(self):
        self.process(1)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.replay()
        j = self.process()
        self.assertEqual(self.engine.calls, 2)
        self.assertEqual(len(j.done), 2)
        self.assertTrue(all(not r["cacheable"] for r in j.tasks.values()))
        rows = self.replay(True)
        self.assertEqual(self.replay(), rows)
        self.assertEqual([x["condition"] for x in rows], ["five-30", "five-20"]*2)
        self.assertEqual([n["label"] for n in rows[0]["nodes"]], ["box"])
        self.assertEqual([n["label"] for n in rows[1]["nodes"]], ["box","book"])
        self.assertEqual(rows[1]["edges"][0]["predicate"], "inside")
        self.assertEqual(set(rows[0]), set("clip frame id t_us condition status requests nodes trace edges".split()))
        info = f.read(f.PRED/"receipt.json")
        self.assertEqual(set(info), set("job tasks attempts seconds outputs hashes".split()))
        self.assertEqual(info["outputs"], {"ok":4})
        self.assertEqual(info["tasks"], {"ok":2})
        with gzip.open(f.PRED/"candidates.jsonl.gz", "rb") as fp:
            self.assertEqual(list(map(json.loads,fp)), rows)
        for filename, value in info["hashes"].items():
            self.assertEqual(f.sha(f.PRED/filename), value)

    def test_interrupted(self):
        with patch.object(self.engine, "predict", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.process()
        self.process()
        self.replay(True)
        info = f.read(f.PRED/"receipt.json")
        self.assertEqual(info["attempts"], 3)
        self.assertEqual(info["tasks"], {"ok":2})

    def test_zero_vs_failed(self):
        with patch.object(self.engine, "predict", side_effect=ValueError("invalid")):
            self.process(1)
        self.engine.empty = True
        self.process()
        rows = self.replay(True)
        self.assertEqual([x["status"] for x in rows], ["upstream_failed"]*2+["ok"]*2)
        self.assertTrue(all(not x["nodes"] for x in rows))

    def test_reject_bad_native_label(self):
        fn = self.engine.predict
        def altered(*a):
            result = fn(*a)
            result["rows"][0]["decoded"]["0.25"] = "pen"
            return result
        with patch.object(self.engine, "predict", side_effect=altered):
            self.process()
        with self.assertRaisesRegex(ValueError, "decoded phrases"):
            self.replay(True)
        self.assertFalse(f.PRED.exists())

    def test_no_overwrite(self):
        self.process()
        self.replay(True)
        p = f.PRED/"receipt.json"
        p.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed file"):
            self.replay(True)
        self.assertEqual(p.read_bytes(), b"changed")

    def test_reject_bad_tensor(self):
        j = self.process()
        path = next(f.RUN/a["path"] for a in j.artifacts.values() if a["kind"]=="raw")
        path.write_bytes(b"bad array")
        with self.assertRaisesRegex(ValueError, "artifact mismatch"):
            self.replay()


if __name__ == "__main__":
    unittest.main()
