"""Check routing without submitting anything or loading a model."""
import unittest
from unittest.mock import patch

import prepare
from gpu_choice import KAGGLE_GPU,allowed_cards,gpu_family,selection

class Selection(unittest.TestCase):
    def test_device_names(self):
        for actual,expected in [("Tesla T4","T4"),("NVIDIA L4","L4"),("NVIDIA A100-SXM4-40GB","A100"),
                                ("NVIDIA A100 80GB PCIe","A100"),("NVIDIA A100-PCIE-40GB","A100")]:
            self.assertEqual(gpu_family(actual),expected)
        self.assertTrue(allowed_cards(["Tesla T4","Tesla T4"]))
        for label in ["", "NVIDIA H100", "NVIDIA L40S", "NVIDIA A1000", "NVIDIA RTX A1000"]:
            self.assertFalse(allowed_cards(["Tesla T4",label]))

    def test_default_and_fixed_trials(self):
        for stage in ("stage-tum","stage-ego","dino-rest","ego-dino-sample"):
            self.assertEqual(selection(stage),"NvidiaTeslaT4")
        self.assertEqual(selection("rank-ego"),"None")
        self.assertEqual(selection("media"),"None")
        with self.assertRaises(ValueError):selection("speed")
        with self.assertRaises(ValueError):
            prepare.prepare("speed","sg018-invalid","example","NvidiaTeslaT4",["x/a/1"])

    def test_single_tail_resume(self):
        kw=dict(stage="stage-tum",run_id="sg018-test-tail",owner="example",shape=None,
                parent=["x/a/1","x/b/1","x/c/1"],media_run="sg018-tum-inputs-20261230-a1",
                media_sha256="98824f71086bea812c08a3408c5817db68c4deab59a9d5731008d112c7cf79b7",
                jobs=[944],continuation=["sg018-stage-tum-20261231-a3"],tail_resume=True)
        with patch("prepare.freeze",lambda spec,body,*a:spec):
            spec=prepare.prepare(**kw)
            self.assertEqual((spec["work_s"],spec["reserve_s"],spec["timeout_seconds"]),(290,70,630))
            self.assertEqual(spec["continuations"],[944])
            self.assertEqual(spec["machine_shape"],"NvidiaTeslaT4")
            normal=prepare.prepare(**{**kw,"tail_resume":False,"short_resume":True})
            self.assertEqual(normal["timeout_seconds"],1200)
            for broken in ({"jobs":[944,1363]},{"short_resume":True},{"jobs":[938]},
                           {"continuation":[]},{"stage":"media"},{"work_s":120},{"reserve_s":1}):
                with self.subTest(broken=broken),self.assertRaises(ValueError):
                    prepare.prepare(**{**kw,**broken})

    def test_frozen_workers(self):
        for shape in [None,*KAGGLE_GPU]:
            for stage in ["stage-tum","dino-sample"]:
                with self.subTest(shape=shape,stage=stage),patch("prepare.freeze",lambda spec,body,*a:(spec,body)):
                    params=dict(media_run="sg018-tum-inputs-test",media_sha256="1"*64)
                    if stage=="stage-tum":params.update(jobs=[1363],work_s=600)
                    spec,body=prepare.prepare(stage,"sg018-trial","example",shape,["x/a/1","x/b/2"],**params)
                    self.assertEqual(spec["machine_shape"],shape or "NvidiaTeslaT4")
                    m={"SPEC":spec,"__name__":"dry"}
                    exec(compile((prepare.PREV/"worker.py").read_text("utf8")+"\n"+body,"worker.py","exec"),m)
                    self.assertEqual(m["GPU_ORDER"][0],"T4")
                    self.assertTrue(m["allowed_cards"](["NVIDIA A100-SXM4-80GB"]))
                    self.assertFalse(m["allowed_cards"](["NVIDIA H100"]))

if __name__=="__main__":
    unittest.main()
