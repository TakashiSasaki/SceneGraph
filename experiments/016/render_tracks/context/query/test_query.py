import unittest

import query_rank as qr


class SearchTests(unittest.TestCase):
    def test_all_requests(self):
        spec, requests = qr.register()
        self.assertEqual(len(spec["conditions"]), 16)
        self.assertEqual(len(requests), 30720)
        self.assertEqual(len({x[0] for x in requests}), 240)
        self.assertEqual(len({x[1] for x in requests}), 2)
        self.assertEqual(sum(qr.OPTIONS[x[3]][-1]=="off" for x in requests), 7680)

    def test_only_text_changed(self):
        meta = dict(frame_id="x", t_ms=0, sha256="y")
        n = dict(bbox=[.1,.2,.3,.4], category="jar", text="")
        original = [dict(**meta, nodes={"n1":n}, condition="R2-D")]
        candidate = dict(key="n1", text="f7", bbox=n["bbox"])
        frames = [dict(**meta, nodes=[candidate])]
        result = qr.views(original, frames, "R2-D-crop", "crop")
        self.assertEqual(result[0]["nodes"]["n1"],dict(n,text="f7"))
        self.assertEqual(original[0]["nodes"]["n1"]["text"],"")
        with self.assertRaises(ValueError):
            qr.views(original,frames,"R2-D","off")
        candidate["bbox"] = [0,0,.1,.1]
        with self.assertRaises(ValueError):
            qr.views(original,frames,"R2-D-crop","crop")


if __name__ == "__main__":
    unittest.main()
