"""Exercise both the original HTTP replay and the paired counts without model files."""
import gzip
import io
import json
import unittest
from PIL import Image

import view_check as v


class ViewCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f = v.FRAME_IDS[0]
        source = v.snapshot("Q", "r5", [f], False)[f]["runs"][2]
        cls.group = v.s.choose_groups(source["record"]["result"]["nodes"], 12)[0]
        cls.cfg = source["config"]
        cls.png = (v.OUT/(f+".png")).read_bytes()
        cls.photo = Image.open(io.BytesIO(cls.png)).convert("RGB")
        with gzip.open(v.OUT/("Q-"+f+".jsonl.gz")) as stream:
            cls.records = [json.loads(next(stream)), json.loads(next(stream))]

    def test_payload_both_views(self):
        for view, record in zip(v.VIEWS, self.records):
            req, img = v.request("Q", view, self.photo, self.png, self.group)
            result = v.replay(record, "Q", self.group, self.cfg, req, img, True)
            self.assertEqual(result["status"], record["outcome"] if record["outcome"] != "invalid" else "duplicate")
            with self.assertRaisesRegex(ValueError, "HTTP request"):
                v.replay(record, "Q", self.group, self.cfg, req, img+b" ", True)

    def test_swapped_or_edited_data(self):
        req, raw = v.request("Q", "global", self.photo, self.png, self.group)
        record = self.records[0]
        for key in ("input_sha","output_sha","raw","response","payload","request","server"):
            with self.assertRaises(ValueError):
                v.replay(dict(record, **{key: record[key]+"x"}), "Q", self.group, self.cfg, req, raw, True)
        other, raw = v.request("Q", "global", self.photo, self.png, self.group[::-1])
        with self.assertRaisesRegex(ValueError, "request reconstruction"):
            v.replay(record, "Q", self.group, self.cfg, other, raw, True)

    def test_invalid_is_not_empty(self):
        node = dict(id=self.group[0]["id"], label="box", kind="container")
        blank = dict(node, label="  ")
        for rows, kind in [([], "ok"), ([node], "ok"), ([blank], "blank"), ([node,node], "duplicate"),
                           ([node, blank], "both"), ([dict(node,kind="unsupported")], "other")]:
            text = json.dumps(dict(nodes=rows,edges=[]))
            result, data = v.decode("Q", self.group, text, "stop")
            self.assertEqual(result, kind)
            self.assertEqual(data.get("_outcome","ok"), "ok" if kind == "ok" else "invalid")
        self.assertEqual(v.decode("Q", self.group, "broken", "length")[0], "truncated")
        self.assertEqual(v.decode("Q", self.group, "broken", "stop")[0], "other")

    def test_pair_directions(self):
        records = []
        for g, l in [("ok","blank"),("both","ok"),("duplicate","ok"),("ok","ok"),("other","truncated")]:
            row = dict(global_status=g,local_status=l)
            row.update({m+"_"+k: 0 for m in v.VIEWS for k in ("prompt","tokens","us","nodes","edges","empty")})
            records.append(row)
        result = v.summarize(records)
        self.assertEqual([result[k] for k in ("gain","loss","both_ok","neither")], [2,1,1,1])

    def test_nonempty_pairs(self):
        pairs = [dict(global_status=g, local_status=l, global_nodes=a, local_nodes=b,
                      global_edges=0, local_edges=int(b > 1)) for g, l, a, b in [
                          ("ok","ok",1,2), ("ok","ok",0,1), ("ok","ok",1,0),
                          ("ok","duplicate",1,2), ("blank","ok",2,0)]]
        self.assertEqual(v.transitions(pairs, "nodes"),
                         dict(field="nodes", pairs=5, both=1, gain=1, loss=2, neither=1))
        self.assertEqual(v.transitions(pairs, "edges"),
                         dict(field="edges", pairs=5, both=0, gain=1, loss=0, neither=4))

    def test_incomplete_snapshot(self):
        with self.assertRaisesRegex(ValueError, "wrong source"):
            v.frame_rows("Q", v.FRAME_IDS[0], dict(record={"result": {"nodes": self.group}},
                         image=v.s.digest(self.png)), self.png, self.records[:1], True)


if __name__ == "__main__":
    unittest.main()
