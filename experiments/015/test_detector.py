"""CPU-only regression checks, no model loading and no calls to Detector."""
import json
import hashlib
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import detector as d
import detector_extras as extra


def historical_predictions(image, saved):
    for q in saved["queries"]:
        data = q["native"]
        rows = [{"xyxy": x, "score": y, "decoded": {"0.25": z}, "index": j}
                for j, (x, y, z) in enumerate(zip(data["boxes"], data["scores"],
                                                  data["text_labels"], strict=True))]
        yield dict(query=q["prompt"], image_sha256=image["sha256"],
                   width=image["width"], height=image["height"], rows=rows,
                   min_box_threshold=0.30)


class TestDetector(unittest.TestCase):
    def test_replay_historical_images(self):
        base = d.ROOT / "experiments/003"
        rows = (base / "images.jsonl").read_text(encoding="utf8").splitlines()
        self.assertEqual(len(rows), 40)
        for image in map(json.loads, rows):
            saved = json.loads((base / "runs/dino" / (image["id"] + ".json")).read_text(
                encoding="utf8"))
            predictions = list(historical_predictions(image, saved))
            expected = [dict(n, bbox=[min(1, max(0, x)) for x in n["bbox"]])
                        for n in saved["nodes"]]
            self.assertEqual(d.d00(predictions), expected, image["id"])
            self.assertEqual(d.baseline(predictions)["before_cap"],
                             saved["candidate_count_before_cap"])
            with self.assertRaises(ValueError):
                d.select(predictions, d.CLASSES, box=0.20)
            with self.assertRaises(ValueError):
                d.d00(predictions[:-1])

    def test_raw_roundtrip_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "query.npz"
            values = {"query": np.asarray("a dog."), "logits": np.array([0., -np.inf])}
            digest = d._save_arrays(path, values)
            with self.assertRaises(FileExistsError):
                d._save_arrays(path, {"query": np.asarray("a horse.")})
            self.assertEqual(d._digest(path), digest)
            with np.load(path, allow_pickle=False) as saved:
                self.assertEqual(saved["query"], "a dog.")


def stub_prediction(data, query):
    """A pixel-aligned center box. No image understanding or model used."""
    with Image.open(io.BytesIO(data)) as image:
        w, h = image.size
    labels = {str(t): query.rstrip(".") for t in (.15, .25, .35)}
    row = {"xyxy": [w/4, h/4, 3*w/4, 3*h/4], "score": .84, "decoded": labels, "index": 4}
    return dict(query=query, image_sha256=hashlib.sha256(data).hexdigest(),
                width=w, height=h, rows=[row], min_box_threshold=.20)


class TestExtras(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (d.ROOT / "experiments/001/images/synthetic/synthetic_11.png").read_bytes()
        cls.preds = [stub_prediction(cls.data, q) for q in d.QUERIES]

    def test_variants_and_query_counts(self):
        seen = set()

        def infer(key, data, query):
            self.assertNotIn(key, seen)
            seen.add(key)
            return stub_prediction(data, query)

        sweeps = extra.sweeps(self.preds)
        self.assertEqual(len(sweeps["D05-flag"]["nodes"]), 10)
        self.assertEqual(len(sweeps["D05-suppress"]["nodes"]), 1)
        self.assertEqual(len(sweeps["D06-06"]["nodes"]), 6)
        text = extra.text_variants(self.data, self.preds, infer)
        self.assertEqual(len(seen), 14)
        self.assertEqual(text["D01-forward"]["nodes"], [])
        self.assertEqual(text["D01-forward"]["trace"][0]["state"], "ambiguous_or_unknown")
        self.assertIn("bicycle", {x["label"] for x in text["D02-bike"]["nodes"]})
        tile = extra.tile_variants(self.data, self.preds, infer)
        self.assertEqual(len(seen), 54)
        self.assertEqual(tile["D07-tiles"]["nodes"][0]["bbox"], [.15, .15, .45, .45])
        self.assertEqual(tile["D07-full-tiles"]["before_cap"], 50)
        self.assertEqual(len(tile["D07-full-tiles"]["nodes"]), 12)
        review = extra.recheck(self.data, self.preds, infer)
        self.assertEqual(len(seen), 58)
        self.assertEqual(len(review["leaders"][0]["conflicts"]), 9)
        json.dumps([tile, text, sweeps, review], allow_nan=False)

    def test_tile_duplicate_and_bounds(self):
        row = d.select([self.preds[0]], ["person"])
        region = [("a", [0, 0, 60, 60], row), ("b", [0, 0, 60, 60], row)]
        merged = extra.merge_tiles(region, (100, 100))
        self.assertEqual(len(merged["nodes"]), 1)
        self.assertEqual(merged["trace"][1]["state"], "tile_duplicate")
        self.assertEqual(extra.tile_rectangles((101, 51))[-1], (40, 20, 101, 51))
        bad = dict(self.preds[0], rows=[dict(self.preds[0]["rows"][0], xyxy=[-3, 0, 50, 50])])
        selected = d.select([bad], ["person"])
        self.assertEqual(selected["status"], "invalid")
        self.assertEqual(selected["nodes"], [])

    def test_rules_use_direction_and_position(self):
        person = dict(id="n1", label="person", bbox=[.1, .1, .7, .9])
        hat = dict(id="n2", label="hat", bbox=[.2, .1, .5, .2])
        decoy = dict(id="n3", label="hat", bbox=[.2, .7, .5, .8])
        results = extra.rules([hat, decoy, person])
        self.assertEqual(len(results["V00"]["geometry"]), 6)
        self.assertEqual(len(results["V01"]["edges"]), 2)
        self.assertEqual(results["V02"]["edges"], [
            dict(subject_id="n1", predicate="wearing", object_id="n2")])

    def test_ambiguity_and_distinct_assignment(self):
        self.assertEqual(extra._assignment({5: .9}, {5: .8})["score"], 0.)
        alt = extra._assignment({1: .8, 2: .7}, {1: .9, 2: .6})
        self.assertEqual((alt["score"], alt["example_rows"]), (.7, [2, 1]))
        self.assertEqual(extra._assignment({1: .9, 2: .8}, {3: .6})["best_count"], 2)

    def test_v03_raw_phrase_contrast(self):
        # Two distinct nodes, the same two predicted boxes in every query.
        a = dict(id="n1", label="person", bbox=[.00, .00, .50, 1.])
        b = dict(id="n2", label="wine glass", bbox=[.50, .00, 1., 1.])
        with tempfile.TemporaryDirectory() as tmp:
            def infer(key, data, query):
                pred = stub_prediction(data, query)
                # Character-level tokens force alignment of multiword noun spans.
                offsets = [[i, i+1] for i in range(len(query))]
                logits = np.full((2, len(query)), -10.)
                value = 4. if query == "a person holding a wine glass." else 0.
                logits[0, query.index("person")] = value
                logits[1, query.index("glass")] = value
                raw = Path(tmp) / (key + ".npz")
                pred["raw_sha256"] = d._save_arrays(raw, dict(
                    query=np.asarray(query), image_sha256=np.asarray(pred["image_sha256"]),
                    logits=logits, offset_mapping=np.asarray(offsets),
                    pred_boxes=np.asarray([[.25, .5, .50, 1.], [.75, .5, .50, 1.]])))
                return pred, raw

            output = extra.v03("test", self.data, [b, a], infer)
            self.assertEqual(len(list(Path(tmp).glob("*.npz"))), 10)
            self.assertEqual(output["edges"], [
                dict(subject_id="n1", predicate="holding", object_id="n2")])
            json.dumps(output, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
