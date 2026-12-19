"""Synthetic local logs only. The video plan test reads the frozen queue and manifests."""
from pathlib import Path
import json
import tempfile
import unittest

import startup


class StartupTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def at(self,t):
        return f"2026-12-01T00:00:{t:02d}+00:00"

    def row(self,file,t,**kw):
        with (self.root/file).open("a",encoding="utf8") as f:
            f.write(json.dumps(dict(run_id=self.root.name,utc=self.at(t),**kw))+"\n")

    def check(self,stage,a,b=None,**kw):
        self.row("checks.jsonl",a,stage=stage,event="start")
        if b is not None:
            self.row("checks.jsonl",b,stage=stage,event="end",**kw)

    def server(self,key,t,ready=True,closed=True):
        p=Path("servers")/key
        (self.root/p).mkdir(parents=True)
        self.row(p/"start.json",t)
        if ready:
            self.row(p/"ready.json",t+1,seconds=1.0)
        if closed:
            self.row(p/"stop.json",t+3)

    def test_distinct_legs_and_active_server(self):
        self.check("propose",0,5)
        self.check("D",6,30)
        self.check("verify",31)
        self.server("Q-a",1)
        self.row("model.jsonl",18,model="Grounding DINO Tiny",environment={"load_seconds":1.25})
        self.server("Q-b",32,closed=False)
        a,d,v=startup.stages(self.root,"Q")
        self.assertEqual([x["issues"] for x in (a,d,v)],[[],[],[]])
        self.assertEqual(a["server_s"],3)
        self.assertEqual((d["d_setup_s"],d["startup_s"]),(12,1.25))
        self.assertEqual((v["status"],v["measured"],v["stage_s"]),("unclosed",1,None))

    def test_repeated_stage_and_missing_evidence(self):
        self.check("verify",1,7)
        self.check("verify",8,16)
        self.server("Q-a",2,ready=False)
        self.server("Q-b",9)
        self.server("Q-c",12)
        a,b=startup.stages(self.root,"Q")
        self.assertIn("missing load evidence",a["issues"])
        self.assertEqual(a["measured"],0)
        self.assertEqual(b["loads"],2)
        self.assertEqual(b["issues"],["repeated stage","extra load"])

    def test_reuse_should_never_load(self):
        self.check("project",0,10,queries_reused=7)
        row,=startup.stages(self.root,"G")
        self.assertEqual((row["reused"],row["loads"],row["issues"]),(7,0,[]))
        self.server("G-c",1)
        row,=startup.stages(self.root,"G")
        self.assertIn("extra load",row["issues"])

    def test_unmatched_load_is_not_silently_dropped(self):
        self.check("verify",0,5)
        self.server("G-d",6)
        with self.assertRaisesRegex(ValueError,"outside"):
            startup.stages(self.root,"G")

    def test_video_workers(self):
        rows=startup.video()
        self.assertEqual([rows[k]["jobs"] for k in ("one","stage","mix","dino")],[80,112,84,40])
        self.assertEqual(min(r["min"] for r in rows.values()),37)
        self.assertEqual(sum(r["frames"] for r in rows.values()),120704)


if __name__=="__main__":
    unittest.main()
