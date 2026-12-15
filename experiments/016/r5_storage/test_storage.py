"""Temporary CPU-only contracts against the actual stage_v2, Journal and detector query code."""
from collections import Counter
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check
import crops
import demonstrate as demo
import policy
import run as worker

HERE = Path(__file__).resolve().parent


class Sharing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.source,self.data = demo.first("tum")

    def trial(self,n=2):
        return demo.Trial(self.base,self.source,self.data,n)

    def test_simulation_replay(self):
        saved = json.loads((HERE/"simulation.json").read_bytes())
        self.assertEqual(saved["words"],demo.WORDS)
        self.assertEqual(saved["sensitivity"],demo.sensitivity())
        for dataset,row in zip(("tum","ego"),saved["trials"],strict=True):
            self.assertEqual(demo.demonstration(dataset),row)

    def test_resume_interrupted_after_link(self):
        trial = self.trial()
        with self.assertRaises(KeyboardInterrupt):
            trial.run(stop=4)
        index,pending = policy.audit(trial.folder,trial.marker)
        self.assertEqual(pending,1)
        self.assertEqual(sum(index.counts.values()),2)
        self.assertEqual(len(index.counts),1)
        self.assertEqual(trial.run(),3)
        self.assertEqual(len(trial.results()),6)
        self.assertEqual(trial.measure()["files"],5)     # includes first, interrupted attempt
        self.assertEqual(trial.measure()["distinct_files"],2)
        self.assertEqual(trial.run(),0)
        history = list(policy.ledger_rows(trial.folder/"attempts.jsonl"))
        self.assertEqual(sum(x.get("outcome")=="interrupted" for x in history),1)

    def test_missing_and_corrupt(self):
        trial = self.trial()
        trial.run()
        sample = next((trial.folder/"raw").glob("*/*/crop.jpg"))
        raw = sample.read_bytes()
        # This intentionally corrupts only hardlinked synthetic-run data in our temporary directory.
        sample.write_bytes(b"X"+raw[1:])
        with self.assertRaisesRegex(ValueError,"corrupt crop"):
            policy.audit(trial.folder,trial.marker)
        with self.assertRaisesRegex(ValueError,"corrupt output"):
            trial.results()
        sample.unlink()
        with self.assertRaises(ValueError):
            policy.audit(trial.folder,trial.marker)

    def test_unrelated_link_and_no_adoption(self):
        trial = self.trial()
        trial.run(linked=False)
        with self.assertRaisesRegex(ValueError,"D already started"):
            trial.run()
        sample = next((trial.folder/"raw").glob("*/*/crop.jpg"))
        outside = self.base/"foreign-attempt.jpg"
        os.link(sample,outside)
        with self.assertRaisesRegex(ValueError,"outside the run"):
            policy.audit(trial.folder,trial.marker)

    def test_storage_failure_never_a_model_outcome(self):
        trial = self.trial()
        with patch.object(crops.Index,"write",side_effect=OSError("no links")):
            with self.assertRaises(worker.StorageAbort):
                trial.run()
        prior = list(policy.ledger_rows(trial.folder/"attempts.jsonl"))
        self.assertFalse(any(r.get("outcome")=="failed" for r in prior))
        self.assertEqual(trial.run(),4)
        self.assertEqual(len(trial.results()),6)

    def test_cap_and_no_overwrite_or_foreign_path(self):
        root = self.base/"run"
        root.mkdir()
        index = crops.Index(root,limit=2)
        raw = b"repeated bytes"
        def target(folder,n):
            p = crops.aid_path(folder,f"{n:032x}")
            p.parent.mkdir(parents=True)
            crops.publish(p.with_name("input.json"),crops.encoded(dict(model=crops.DINO,detector_format=1,
                                                                    image_sha256=crops.digest(raw))))
            return p
        p,q,r = [target(root,n) for n in range(3)]
        for name in (p,q,r):
            index.write(name,raw)
        self.assertTrue(p.samefile(q))
        self.assertFalse(p.samefile(r))
        self.assertEqual(index.summary(4096)["rounded_saved"],4096)
        with self.assertRaisesRegex(ValueError,"existing"):
            index.write(p,raw)
        with self.assertRaises(FileExistsError):
            crops.publish(p,b"changed")
        self.assertEqual(p.read_bytes(),raw)
        foreign = target(self.base/"other",4)
        with self.assertRaisesRegex(ValueError,"outside"):
            index.write(foreign,raw)
        self.assertFalse(foreign.exists())
        fresh = target(root,5)
        with patch.object(crops.os,"link",side_effect=OSError("unsupported")):
            with self.assertRaisesRegex(OSError,"unsupported"):
                index.write(fresh,raw)
        self.assertFalse(fresh.exists())
        self.assertEqual(r.read_bytes(),raw)

    def test_donor_changed_before_write(self):
        trial = self.trial()
        trial.run()
        index,_ = policy.audit(trial.folder,trial.marker)
        sha,(prior,_) = next(iter(index.donor.items()))
        data = prior.read_bytes()
        new = crops.aid_path(trial.folder,"a"*32)
        new.parent.mkdir(parents=True)
        crops.publish(new.with_name("input.json"),crops.encoded(dict(model=crops.DINO,detector_format=1,
                                                              image_sha256=sha)))
        prior.write_bytes(b"Y"+data[1:])
        with self.assertRaisesRegex(ValueError,"donor bytes"):
            index.write(new,data)
        self.assertFalse(new.exists())

    def test_estimate_uses_room_only_inside_this_run(self):
        trial = self.trial()
        trial.run()
        index,_ = policy.audit(trial.folder,trial.marker)
        projection = check.Projection(index,4096)
        bill,_ = projection.frame(trial.image,trial.words,{(1,1)},lambda _:5,
                                  {5:dict(mean=36864,high=36864)},4096)
        receipt = projection.apply(bill)
        self.assertEqual(receipt["paths"],3)
        self.assertEqual(receipt["new_copies"],0)
        self.assertEqual(receipt["shared_rounded"],0)
        wrong = Counter(bill)
        wrong["jpeg_rounded"] += 1
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            projection.apply(wrong)

    def test_check_real_post_proposal_inputs(self):
        name = "tum-k2-r5-Q-v2"
        root = self.base/"runs"/name
        cfg = policy.pre_d.config(name)
        cfg["sources"] = [self.source]
        fp = demo.s.digest(cfg)
        marker = dict(run=name,original=dict(config=fp))
        trial = self.trial(n=3)
        journal = demo.s.Journal(root,fp)
        frame = demo.s.Frame(journal,cfg,self.source,self.data)
        vocab = frame.reduce("r5-words","vocabulary",[],trial.words)
        frame.reduce("proposed","checkpoint",[vocab],dict(stage="propose"))
        prices = {5:dict(mean=36864,high=36864)}
        with patch.object(policy,"settings",return_value=(root,cfg,marker)), \
                patch.object(policy,"HERE",self.base/"audit"), \
                patch.object(policy.pre_d,"RUNS",root.parent), \
                patch.object(policy.pre_d,"npz_cost",return_value=(prices,{})):
            response = check.estimate(name,1.5,20*2**30)
        self.assertEqual(response["jpeg"]["paths"],6)
        self.assertEqual(response["jpeg"]["new_copies"],2)
        self.assertEqual(response["bill"]["remaining"],9)
        self.assertEqual(response["original"]["base_estimate_bytes"]-response["linked"]["base_estimate_bytes"],
                         response["jpeg"]["estimated_saved"])
        self.assertGreater(response["jpeg"]["estimated_saved"],0)
        self.assertFalse((self.base/"audit").exists())

    def test_activation_and_hashes(self):
        root = self.base/"run"
        root.mkdir()
        side = self.base/"side"
        cfg = dict(run="run",version=1)
        with patch.object(crops.os,"link",side_effect=OSError("unsupported")):
            with self.assertRaisesRegex(OSError,"unsupported"):
                policy.marker_check(root,side,cfg,activate=True)
        self.assertFalse((side/"activation.json").exists())
        self.assertTrue(policy.marker_check(root,side,cfg,activate=True))
        with self.assertRaisesRegex(ValueError,"drift"):
            policy.marker_check(root,side,dict(cfg,version=2))
        with self.assertRaisesRegex(ValueError,"approved"):
            policy.folder_of("ego-pilot-v1")
        self.assertEqual(sum(len(policy.settings(n)[1]["sources"]) for n in policy.PINS),4200)
        with patch.object(policy,"design",return_value={"modified":True}):
            with self.assertRaisesRegex(ValueError,"unregistered"):
                policy.settings(next(iter(policy.PINS)))


if __name__=="__main__":
    unittest.main()
