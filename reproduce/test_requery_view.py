"""The timeline is a view of existing observations, including empty and failed replies."""
from collections import Counter
from copy import deepcopy
import json
import unittest

import requery_view as viewer


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = {k:viewer.inspect(k)[0] for k in ("box","desk")}

    def test_status_counts(self):
        for name, expected in (("box",dict(item=346,empty=97,invalid=2135,truncated=2)),
                               ("desk",dict(item=199,empty=38,invalid=122,truncated=3))):
            rows = self.groups[name]["frames"]
            self.assertEqual(Counter(v[0] for f in rows for v in f["cells"].values()),expected)
            self.assertTrue(all(bool(v[3])==(v[0]=="item") for f in rows for v in f["cells"].values()))
            self.assertEqual(len({v[1] for f in rows for v in f["cells"].values()}),sum(expected.values()))

    def test_final_desk(self):
        d = self.groups["desk"]
        self.assertEqual(d["pairs"],[[181,19,4,3]])
        self.assertEqual(d["last"],[180,180])
        last = d["frames"][180]
        self.assertEqual((last["id"],last["t"]),("freiburg1_desk:00000390",13000))
        q,g = [last["cells"][m][3][0] for m in d["methods"]]
        self.assertEqual((q["color"],g["color"]),("white","brown"))
        self.assertEqual(viewer.qa.overlap(q["bbox"],g["bbox"]),0)

    def test_comparable_frames(self):
        d = self.groups["box"]
        self.assertEqual(d["pairs"],[[570,21,15,15],[570,0,0,0],[150,21,15,15]])
        for i,f in enumerate(d["frames"]):
            self.assertEqual(set(f["cells"]),set(d["methods"][:4 if i<420 else 6]))
            if i>=420:
                for model in "QG":
                    a,b = [f["cells"][c+"-"+model] for c in ("I5","I6")]
                    self.assertEqual((a[0],a[3]),(b[0],b[3]))
                    self.assertNotEqual(a[1],b[1])

    def test_escaped_model_text(self):
        d = deepcopy(self.groups["desk"])
        danger = "</script><script>alert(1)</script>"
        d["frames"][-1]["cells"]["I5-G"][3][0]["label"]=danger
        stored = viewer.render(d)
        self.assertNotIn(danger.encode(),stored)
        self.assertEqual(json.loads(stored.split(b'application/json">',1)[1].split(b"</script>",1)[0]), d)

    def test_sample_selection(self):
        d = self.groups
        self.assertEqual(d["desk"]["samples"],[178,180])
        self.assertEqual(d["box"]["samples"],[281,457,483,550])
        for g in d.values():
            self.assertTrue(set(g["last"]) <= set(g["samples"]))


if __name__=="__main__":
    unittest.main()
