"""Synthetic branch and replay checks for the fixed-area analysis."""
from copy import deepcopy
import gzip
import json
import unittest

import region_depth as rd


class RegionDepth(unittest.TestCase):
    def setUp(self):
        self.frame = "photo"
        self.rect = [0,0,640,480]
        self.task = "objects/0/photo"
        self.calls = {}
        self.add(self.task,self.rect,["areas/photo"],"truncated")
        for i, part in enumerate(rd.s.tiles(self.rect)):
            self.add(f"objects/0.{i}/photo",part,[self.task],"ok")

    def add(self,key,rect,parents,outcome):
        self.calls[key] = dict(task=key,rect=rect,parents=parents,
                                record=dict(outcome=outcome,result=dict(items=[{"label":key}],hit_limit=False)))

    def inspect(self,depth):
        return rd.tree(self.calls,"objects",self.frame,[self.rect],depth)

    def test_cut_preserves_failure(self):
        used, missed = self.inspect(0)
        self.assertEqual(rd.entries(used), [])
        self.assertEqual(missed, [dict(task=self.task,reason="limit_at_max_depth")])
        used, missed = self.inspect(1)
        self.assertEqual(len(used),5)
        self.assertEqual(missed,[])
        self.assertEqual([k for k,_ in rd.entries(used)], [f"objects/0.{i}/photo" for i in range(4)])

    def test_complete_capped_parent_can_contribute(self):
        self.calls[self.task]["record"].update(outcome="ok")
        self.calls[self.task]["record"]["result"]["hit_limit"] = True
        self.assertEqual(len(rd.entries(self.inspect(1)[0])),5)
        self.assertEqual(len(rd.entries(self.inspect(0)[0])),1)
        self.assertEqual(len(self.inspect(0)[1]),1)

    def test_do_not_create_extra_branches(self):
        self.calls[self.task]["record"].update(outcome="ok")
        used,missed = self.inspect(2)
        self.assertEqual([c["task"] for c in used],[self.task])
        self.assertEqual(missed,[])

    def test_broken_chain(self):
        child = "objects/0.1/photo"
        self.calls[child]["parents"] = ["wrong"]
        with self.assertRaisesRegex(ValueError,"wrong crop"):
            self.inspect(2)
        self.calls.pop(child)
        with self.assertRaisesRegex(ValueError,"missing branch"):
            self.inspect(2)

    def test_archive_hash_and_text(self):
        data = json.loads(gzip.decompress((rd.OUT/"Q-inputs.json.gz").read_bytes()))
        c = deepcopy(data["calls"][0])
        rd.verify_call("Q",c)
        c["record"]["result"]["text"] = "{}"
        with self.assertRaisesRegex(ValueError,"record hash"):
            rd.verify_call("Q",c)
        c["output"] = rd.s.digest(rd.s.packed(c["record"])+b"\n")
        with self.assertRaisesRegex(ValueError,"wrong text"):
            rd.verify_call("Q",c)

    def test_warning_without_looking_forward(self):
        self.assertIsNone(rd.first_warning('"'+("x"*255)))
        self.assertEqual(rd.first_warning('"'+("x"*300)),257)
        self.assertIsNone(rd.first_warning("x"*300))


if __name__ == "__main__":
    unittest.main()
