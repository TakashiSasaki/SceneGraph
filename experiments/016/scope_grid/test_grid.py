from collections import Counter
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import score as audit
import grid
import project
from design import Trial,TRIALS,MODES,s,EXP
from test_stage_audit import demo,StubServer


class Grid(unittest.TestCase):
    def test_design_and_pairs(self):
        cfg,_ = grid.settings()
        self.assertEqual(len(cfg),24)
        self.assertEqual(sum(len(t.conditions) for t in TRIALS),72)
        self.assertEqual(sum(len(t.conditions) for t in TRIALS if t.reused),8)
        rows = []
        for t in TRIALS:
            if t.threshold==30:
                self.assertEqual(cfg[t.name]["parent_config"],s.digest(cfg[project.parent(t).name]))
            for mode,c in zip(t.modes,t.conditions,strict=True):
                for i in grid.FRAME_IDS:
                    rows.append(dict(**t.parameters(),id=i,mode=mode,condition=c,
                                     status="ok",counts=Counter(),objects=[]))
        self.assertEqual(len(audit.summary(rows)),72)
        self.assertEqual(Counter(r["axis"] for r in audit.contrasts(rows)),
                         dict(threshold=144,local=216,depth=288,tiles=216,model=216,R5=144))
        self.assertEqual(len(grid.queue().splitlines()),len(set(grid.queue().splitlines())))

    def test_limit_and_replay(self):
        for model in "QG":
            with self.subTest(model=model),demo(model) as (arc,row):
                audit.replay.replay(arc)
                for k in ("packages","weights","code"):
                    arc.cfg[k] = {}
                child = Trial(model,False,1,30)
                cfg = dict(arc.cfg,modes=child.modes,conditions=child.conditions,box=.3,parent_config=arc.fp)
                dest = arc.folder.parent/"child"
                s.register(dest,cfg)
                j = s.Journal(dest,s.digest(cfg))
                stub = StubServer(dest,model,None)
                frame = s.Frame(j,cfg,row,arc.raw(row["id"]),stub,None)
                self.assertGreater(project.derive(frame,arc),0)
                frame.verify()
                s.export(j,cfg)
                restored = audit.replay.Archive(dest)
                with patch.object(audit,"verify_source",return_value=arc):
                    events = audit.projected(restored,child)
                self.assertFalse(any(ev["stage"] in ("zones","names","grounding") for ev in events))
                self.assertEqual(len(restored.pred),2)
                self.assertEqual(arc.evidence("r5-pool/demo")[1],restored.evidence("r5-pool/demo")[1])
                self.assertEqual(len(restored.tasks),len(events))

    def test_threshold_strictness(self):
        with demo() as (arc,row):
            pred = arc.evidence("r5-pool/demo")[1]
            self.assertTrue(pred["nodes"])
            cfg = dict(arc.cfg,box=.50)
            projected,used = project.Subset(arc,cfg,row).compute()
            self.assertFalse(projected["nodes"])
            self.assertGreater(len(used),1)
            with self.assertRaisesRegex(ValueError,"detector"):
                key = next(k for k in used if k.startswith("dino/"))
                arc.tasks[key]["meta"]["query"] = "altered"
                project.Subset(arc,cfg,row).compute()

    def test_image_references(self):
        refs = audit.references()
        self.assertEqual(list(refs),grid.FRAME_IDS)
        self.assertEqual(sum(len(x["nodes"]) for x in refs.values()),72)


if __name__=="__main__":
    unittest.main()
