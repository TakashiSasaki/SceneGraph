"""Regression tests for workload reconstruction and the offline reuse sensitivity check."""
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

import cut_metrics as cm
import cut_workload as work
import cut_reuse as reuse


class WorkloadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lookup=work.observations()
        cls.idx=work.rt.inputs()[2]
        cls.box=[job for job in cm.plan() if job["clip"]==cm.BOX]
        with redirect_stdout(io.StringIO()):
            cls.summary,cls.hits,cls.effect=reuse.scan([cm.BOX])

    def test_quarters_and_batch_sizes(self):
        pairs=[(j,v) for j in self.box for v in (("causal","control") if j["quarter"]<4 else ("causal",))]
        data=[work.prepare(j,self.idx,self.lookup,v,verify=True) for j,v in pairs]
        self.assertEqual(len({r["trial"] for r in data}),7)
        self.assertEqual([sum(t[k] for t in data) for k in ("batches","texts","captions","crops")],
                         [86,344,70,519])
        self.assertEqual(sum(x["requests"] for x in self.summary),933)
        for t in data:
            self.assertEqual(t["batches"],sum((t[k]+11)//12 for k in ("texts","captions","crops")))

    def test_earlier_clock_and_frame_change(self):
        j=self.box[0]
        for row in (dict(j,at_ms=j["at_ms"]-1),dict(j,causal=set())):
            with self.assertRaisesRegex(ValueError,"selected frames"):
                work.prepare(row,self.idx,self.lookup,"causal",verify=False)

    def test_invalid_condition_order(self):
        with patch.object(work.rt,"D",tuple(reversed(work.rt.D))):
            with self.assertRaisesRegex(ValueError,"different cut"):
                work.prepare(self.box[0],self.idx,self.lookup,"control",verify=False)

    def test_image_key_has_geometry_and_source(self):
        record=dict(id="clip_00000000",image_sha256="a"*64,bbox=[0,0,1,1])
        key=reuse.token(record)
        self.assertEqual(key,reuse.token(dict(reversed(list(record.items())))))
        for k,v in {"id":"clip_00000001","image_sha256":"b"*64,"bbox":[0,1,1,2]}.items():
            self.assertNotEqual(key,reuse.token(dict(record,**{k:v})))
        self.assertNotEqual(reuse.token("本"),reuse.token("本 "))

    def test_same_inputs_and_order_effects(self):
        counts={q["kind"]:q for q in reuse.group(self.summary) if q["dataset"]=="all"}
        self.assertEqual([counts[k]["repeated"] for k in reuse.KINDS],[246,60,262])
        self.assertEqual(len(self.hits),568)
        self.assertTrue(all(p["first_trial"]!=p["trial"] for p in self.hits))
        self.assertEqual(len(self.effect),1120)
        by_method={q["ranker"]:q for q in reuse.effects(self.effect) if q["dataset"]=="all"}
        self.assertEqual(set(by_method),set(cm.METHODS))
        self.assertTrue(all(q["rows"]==280 and q["changed_order"]==q["changed_top"]==0
                            for q in by_method.values()))
        self.assertEqual(by_method["lexical"]["changed_scores"],0)
        self.assertGreater(by_method["siglip"]["changed_scores"],0)
        for r in self.effect:
            self.assertEqual(bool(r["changed_order"]),r["first_difference"]!="-")

    def test_order_prefixes(self):
        def sample(n,first="-"):
            return dict(dataset="ego",clip="fixture",ranker="fusion",candidates=n,first_difference=first,
                        changed_top=int(first==1),changed_order=int(first!="-"))
        entries=[sample(0),sample(1),sample(2,1),sample(4,3),sample(7,4),sample(45,12)]
        total,subset=reuse.prefixes(entries)
        self.assertEqual((total["empty"],total["one_two"],total["three_plus"]),(1,2,3))
        self.assertEqual([total["changed_top"+str(k)] for k in (1,3,5,10)],[1,2,3,3])
        self.assertEqual(total["first_difference"],1)
        self.assertEqual(subset["changed_order"],4)
        for bad in [sample(3,3),sample(0,1),sample(3,0),dict(sample(4,2),changed_top=1),
                    dict(sample(4,2),changed_order=0)]:
            with self.assertRaises(ValueError):
                list(reuse.prefixes([bad]))
        for r in reuse.prefixes(self.effect):
            self.assertEqual(r["rows"],r["empty"]+r["one_two"]+r["three_plus"])
            self.assertEqual((r["changed_top3"],r["first_difference"]),(0,"-"))

    def test_invalid_chronology(self):
        with patch.object(cm,"plan",return_value=iter(self.box[1:])):
            with self.assertRaisesRegex(ValueError,"schedule order changed"):
                reuse.scan([cm.BOX])


if __name__=="__main__":
    unittest.main()
