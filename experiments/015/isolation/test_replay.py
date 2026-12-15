"""Offline fault injection, independent of logs, servers, images and runtime arguments."""
from types import SimpleNamespace
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as r


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.src = dict(id="n1", label="dog", bbox=[.1, .2, .4, .6])
        self.nodes = [dict(self.src, uid="OQ/n1", origin="OQ"),
                      dict(self.src, id="n2", uid="OQ/n2", origin="OQ", label="horse")]

    def test_disguised_source(self):
        values = {"Q/objects/i": dict(nodes=[self.src])}
        r.check_pool("i", values, "OQ", self.nodes[:1])
        with self.assertRaisesRegex(ValueError, "source node"):
            r.check_pool("i", values, "OQ", [dict(self.nodes[0], bbox=[0, 0, 1, 1])])
        with self.assertRaisesRegex(ValueError, "unexpected candidate"):
            r.check_pool("i", values, "OQ", [dict(self.nodes[0], uid="OG/n1")])

    def test_actual_candidate_text_and_display(self):
        spec, image, meta = r.g.scoped_request("Q", "i", b"raw", self.nodes, "F", None)
        r.check_shown("t", self.nodes, spec, meta, "F")
        with self.assertRaisesRegex(ValueError, "visible label"):
            r.check_shown("t", self.nodes, dict(spec, prompt=spec["prompt"].replace("dog", "cat")), meta, "F")
        with self.assertRaisesRegex(ValueError, "cache scope"):
            r.check_shown("t", self.nodes, dict(spec, source_scope=["OG"]), meta, "F")
        meta["display"]["n1"] = "OG/n1"
        with self.assertRaisesRegex(ValueError, "display"):
            r.check_shown("t", self.nodes, spec, meta, "F")

    def test_injected_crop_and_body(self):
        spec = r.v.request("Q", "test", b"raw")
        result = dict(payload_sha256=r.payload_sha(spec, b"raw"))
        raw = Mock()
        raw.read_bytes.return_value = b"changed"
        with self.assertRaisesRegex(ValueError, "changed crop"):
            r.check_vlm("t", "P", spec, b"raw", result, {"crop.jpg": raw}, {})
        with self.assertRaisesRegex(ValueError, "sent payload"):
            r.check_vlm("t", "P", spec, b"other", result, {}, {})

    def test_mislabeled_server_projection_response(self):
        name = "Q-0123456789ab"
        q, proj, g, bad = [w["path"] for w in r.v.WEIGHTS]
        cmd = [str(r.v.BINARY), "-m", q, "--mmproj", proj]
        props = dict(model_path=q)
        r.check_server("Q", name, cmd, props, q)
        with self.assertRaisesRegex(ValueError, "server weights"):
            r.check_server("Q", name, cmd[:-1] + [bad], props, q)
        with self.assertRaisesRegex(ValueError, "response model"):
            r.check_server("Q", name, cmd, props, g)

    def test_raw_normalization(self):
        spec = r.v.request("G", "test", b"raw", {"type": "object"})
        data = {"nodes": [dict(label="dog", bbox=[200, 100, 600, 400])]}
        raw = {"choices": [dict(message=dict(content=r.json.dumps(data)), finish_reason="stop")]}
        result = dict(payload_sha256=r.payload_sha(spec, b"raw"), http_status=200,
                      finish_reason="stop", text=r.json.dumps(data), data=data, nodes=[self.src])
        r.check_vlm("t", "objects", spec, b"raw", result, {}, raw)
        result["nodes"] = r.v.normalize("Q", data, False)
        with self.assertRaisesRegex(ValueError, "normalized candidates"):
            r.check_vlm("t", "objects", spec, b"raw", result, {}, raw)

    def test_nested_producer_cycle_image(self):
        tasks = {k: dict(unit_id="i") for k in ("graph", "base", "link", "producer")}
        tr = SimpleNamespace(tasks=tasks, models={"link": "Q", "producer": "Q"},
                             parents={"graph": ["base", "link"], "base": ["link"], "link": ["producer"]})
        r.trace(tr, "graph", tasks, "i", {"Q"})
        tr.models["producer"] = "G"
        with self.assertRaisesRegex(ValueError, "other model"):
            r.trace(tr, "graph", tasks, "i", {"Q"})
        tr.models["producer"] = "Q"
        tasks["producer"]["unit_id"] = "j"
        with self.assertRaisesRegex(ValueError, "other image"):
            r.trace(tr, "graph", tasks, "i", {"Q"})
        tasks["producer"]["unit_id"] = "i"
        tr.parents["producer"] = ["base"]
        with self.assertRaisesRegex(ValueError, "cycle"):
            r.trace(tr, "graph", tasks, "i", {"Q"})

    def test_s7_keep_and_remove(self):
        c = next(c for c in r.g.FIXED if c["condition_id"] == "C-VQ")
        key = r.g.link_id("Q", "P", "i", "OQ", self.nodes)
        base = "graph/A-OQ-FQ/i"
        src = "Q/objects/i"
        tasks = {k: dict(outcome="ok") for k in (key, src, base)}
        tasks[key]["meta"] = dict(display={"A": "OQ/n1", "B": "OQ/n2"})
        j = r.Replay(SimpleNamespace(tasks=tasks))
        edge = dict(subject_id="OQ/n1", object_id="OQ/n2", predicate="on", task_id="original")
        j.values[base] = dict(edges=[edge], issues=[], failed=[])
        for predicate, decision in (("on", "keep"), ("holding", "remove"), (None, "missing")):
            if predicate:
                j.values[key] = dict(data=dict(edges=[dict(subject_id="A", object_id="B", predicate=predicate)]))
            else:
                j.values.pop(key)
            deps, out = r.g.summarize(j, c, "i", {"OQ": self.nodes})
            self.assertEqual(deps, [src, base, key])
            self.assertEqual(out["verification"][0]["decision"], decision)
            self.assertEqual(out["edges"], [dict(edge, verification_task_id=key)] if decision == "keep" else [])


if __name__ == "__main__":
    unittest.main()
