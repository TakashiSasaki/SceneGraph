"""Frame-time, language and candidate-count controls on artificial inputs only."""
import unittest
import numpy as np
import probe_video_rank as vr
from probe_segments import segment
import probe_translate as ts
import probe_long as tl


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.frames=[dict(clip_id=c,t_ms=t) for c,t in [
            ("b",5000),("a",1000),("a",2000),("a",3000),("a",5000)]]
        self.ref=dict(clip_id="a",t_ms=5000,group_id="ua")

    def item(self,order):
        return vr.measure(dict(method="o",query_id="q1",form="text",order=order),self.frames,self.ref)

    def test_scope(self):
        r=self.item(list(range(5)))
        self.assertFalse(r["flags"]["clip@1"])
        self.assertTrue(r["flags"]["clip@3"])
        self.assertFalse(r["flags"]["thin0/within1000@3"])
        self.assertTrue(r["flags"]["thin3000/within1000@3"])
        self.assertTrue(r["flags"]["thin0/within3000@3"])
        self.assertEqual(r["rank"],5)

    def test_abstain(self):
        r=self.item([])
        self.assertFalse(any(r["flags"].values()))
        self.assertEqual(vr.aggregate([r])["mrr_1s"],0)

    def test_bound(self):
        self.assertTrue(vr.hit(dict(self.ref,t_ms=4000),self.ref,1000))
        self.assertFalse(vr.hit(dict(self.ref,t_ms=3999),self.ref,1000))
        self.assertFalse(vr.hit(dict(self.ref,clip_id="b"),self.ref,1000))

    def test_paired(self):
        items=[dict(self.item([4]),group=str(i//4),query_id=str(i)) for i in range(36)]
        misses=[dict(self.item([]),group=str(i//4),query_id=str(i)) for i in range(36)]
        delta=vr.paired(misses,items)["thin0/within1000@1"]
        self.assertEqual(delta["cells"],{"gain":36})
        self.assertEqual(delta["ci"],[1,1])
        self.assertRaises(ValueError,vr.paired,misses,items[:-1])

    def test_longer(self):
        item=dict(prompt="青い箱はどこにありましたか？")
        a,b=ts.spec("G",item),tl.long_spec("G",item)
        self.assertEqual(a["settings"].pop("max_tokens"),128)
        self.assertEqual(b["settings"].pop("max_tokens"),512)
        self.assertEqual(a,b)
        self.assertIsNone(a["image_sha256"])

    def test_segments(self):
        q="棚の箱のA-32と部品一式"*12
        chunks=segment(q,lambda s:1+len(s.encode()))
        self.assertEqual(q,"".join(chunks))
        self.assertTrue(all(len(s.encode())<64 for s in chunks))


if __name__=="__main__":
    unittest.main()
