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
