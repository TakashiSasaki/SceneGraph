"""Read-only verification. Test draft values stay in memory."""
import json
import unittest
from unittest.mock import patch

import bindings as b


class Bindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def forbidden(*a, **kw):
            raise AssertionError("No execution, writer, detector or server")
        with patch.object(b.core,"prepare",forbidden), patch.object(b.core,"Journal",forbidden), \
             patch.object(b.vision,"Server",forbidden), patch.object(b.detector.d,"Detector",forbidden), \
             patch.object(b.core,"shell",forbidden):
            cls.proof, cls.rows, cls.scopes = b.bindings(weights=False)

    def test_reproduce_immutable_inputs(self):
        self.assertEqual(b.read(b.RECEIPT), self.proof)
        self.assertNotIn("test_extensions", self.proof)
        self.assertFalse(self.proof["independent_execution_authorized"])
        evidence = self.proof["bundle"]
        self.assertEqual(evidence["parent"]["planned"], dict(base=360,detector=660,graph=2160))
        self.assertEqual(evidence["factorial"]["independent_conditions_added"], 0)
        self.assertEqual(evidence["negative_rosters"]["test"]["relation"]["blank"], 83)

    def test_weight_and_projector_drift(self):
        with patch.object(b.core,"check_model_files",return_value={}):
            with self.assertRaisesRegex(ValueError,"DLL or model"):
                b.startup(True)

    def test_no_extra_evaluation_or_path_metadata(self):
        item = b.core.select("test")[0]
        for extra in (dict(group="hidden"), dict(path="dataset/evaluation/annotations.jsonl"), dict(bytes=1)):
            with self.assertRaises(ValueError):
                b.clean_source(dict(item, **extra))

    def test_foreign_parent_or_extra_nodes(self):
        p = b.Planner()
        src = dict(id="im", sha256="a", path="a.jpg")
        b.core.plan_sources(p, [src])
        k = "graph/A-OQ-PQ/im"
        b.validate_task(k,p.tasks[k],src,"graph")
        for edit in (dict(unit="im2"), dict(parents=["G/objects/im"]),
                     dict(meta={"nodes":"OG","method":"P"}), dict(inputs=["x"])):
            with self.assertRaises(ValueError):
                b.validate_task(k, dict(p.tasks[k], **edit), src, "graph")
        with self.assertRaisesRegex(ValueError,"duplicate task"):
            b.core.plan_sources(p, [src])

    def test_d00_reordered_input(self):
        p = b.Planner()
        src = dict(id="im", sha256="a", path="a.jpg")
        parents = b.detector._base_plan(p, src)
        p.plan("D00/im","D00","dino_postprocess","im",parents=parents[::-1])
        with self.assertRaisesRegex(ValueError,"D00 order"):
            b.validate_task("D00/im", p.tasks["D00/im"], src, "detector")

    def test_unbound_draft_and_changed_review_scope(self):
        # Exercise the *already public* pending-review preview. Do not create any decision file.
        choice = dict(mode="pending_review", sample_ids=self.scopes["sample20"], **b.register.ext.PENDING)
        def inspect(draft):
            return b.inspect(draft, self.proof, self.rows, self.scopes)
        draft = dict(test_extensions=choice)
        short = inspect(draft)
        self.assertEqual(len(short["unbound"]), 5)
        self.assertFalse(short["review_scope_explicit"])
        pinned = dict(draft, **short["expected_sha256"], review_scope="all")
        self.assertEqual(inspect(pinned)["unbound"], [])
        self.assertFalse(inspect(pinned)["independent_execution_authorized"])
        for fields in (dict(review_scope="sample20"), dict(pretest_sha256="changed"),
                       dict(parent_config_sha256="replaced"), dict(child_outputs_sha256="old")):
            with self.assertRaisesRegex(ValueError,"stale proposal"):
                inspect(dict(pinned, **fields))
        with self.assertRaises(ValueError):
            inspect(dict(test_extensions=dict(choice, sample_ids=choice["sample_ids"][::-1])))

    def test_duplicate_draft_fields(self):
        with self.assertRaisesRegex(ValueError,"duplicate JSON field"):
            json.loads('{"a":{"scope":"x","scope":"y"}}',object_pairs_hook=b.unique)


if __name__ == "__main__":
    unittest.main()
