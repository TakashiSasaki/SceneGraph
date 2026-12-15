"""Exercise the actual 015 HTTP decoder with a byte-for-byte stubbed response."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import json
import unittest
import stage_v2 as v2
from stage_v2 import staged as s


class CheckStage(unittest.TestCase):
    def invoke(self, model, size, new=True, finish="stop"):
        raw = b"test"
        spec = s.visual_request(model, "objects", raw, 24)
        spec["stage"] = "objects"
        reply = dict(nodes=[dict(label="tea strainer", text="", kind="item", color="silver",
                                 bbox=[10,20,110,220]) for _ in range(size)], more=False)
        response = dict(choices=[dict(finish_reason=finish, message=dict(content=json.dumps(reply)))])
        with TemporaryDirectory() as d:
            srv = (v2.InventoryServer if new else s.v.Server)(model, Path(d))
            srv.url = "test"
            srv.client.post = Mock(return_value=Mock(ok=True, status_code=200, content=s.packed(response),
                                                    json=lambda: response))
            result = srv.call(Path(d), spec, raw, "objects")
            return result, srv.client.post.call_args.kwargs["data"]

    def test_old_and_new_wire(self):
        for model in ("Q","G"):
            old, before = self.invoke(model, 1, False)
            fixed, after = self.invoke(model, 1)
            self.assertEqual(before, after)
            self.assertEqual(old["_outcome"], "invalid")
            self.assertNotIn("_outcome", fixed)
            out = s.normalize_items(fixed["data"],"objects",model,[0,0,100,100],[100,100],24)
            self.assertEqual(out["items"][0]["label"], "tea strainer")

    def test_limit(self):
        for n in (13,24):
            result,_ = self.invoke("Q", n)
            out = s.normalize_items(result["data"],"objects","Q",[0,0,100,100],[100,100],24)
            self.assertEqual(out["hit_limit"], n==24)
        value,_ = self.invoke("G", 25)
        with self.assertRaisesRegex(ValueError,"length"):
            s.normalize_items(value["data"],"objects","G",[0,0,100,100],[100,100],24)

    def test_stopped_early(self):
        result,_ = self.invoke("Q", 1, finish="length")
        self.assertEqual(result["_outcome"],"truncated")

    def test_registration(self):
        original = s.v.Server
        old = s.SCRIPTS
        with v2.inventory_mode():
            self.assertIs(s.v.Server, v2.InventoryServer)
            self.assertEqual(s.SCRIPTS, [*old,Path(v2.__file__)])
        self.assertIs(s.v.Server, original)
        self.assertIs(s.SCRIPTS, old)


if __name__ == "__main__":
    unittest.main()
