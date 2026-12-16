import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import live


class LiveTest(unittest.TestCase):
    def render(self, rows, mode, phase=None, subset=None, config=None):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            if config is not None:
                (folder/"manifest.json").write_text(json.dumps({"config":config}))
            for name in ("tasks","attempts"):
                payload = bytearray()
                for r in rows:
                    rec = dict(utc="2026-12-15T15:00:00+00:00",event="end",outcome="ok",**r)
                    payload.extend(json.dumps(rec,separators=(",",":")).encode()+b"\n")
                (folder/(name+".jsonl")).write_bytes(payload+b'{"incomplete":')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                live.tasks(folder,mode,phase,subset)
            return output.getvalue()

    def test_latest_event_and_first_unfinished_image(self):
        result = self.render([dict(task_id="link/G/P/1",state=s) for s in ("planned","running","finished")]
                             +[dict(task_id="graph/x",state="planned")], "budget")
        self.assertIn("終端 1  登録 1",result)
        self.assertIn("0/1",result)
        self.assertIn("12/16 00:00:00",result)
        self.assertNotIn("100.0%",result)

    def test_phase_filter(self):
        rows = [dict(task_id=k,state="finished",meta=dict(parent="link/G/P/image",phase=k))
                for k in ("main","relay")]
        result = self.render(rows,"order","main")
        self.assertIn("main G  1/1",result)
        self.assertNotIn("relay",result)

    def test_do_not_show_another_stages_response(self):
        rows = [dict(task_id=k,state="finished",stage=k) for k in ("Q","old")]
        for mode,subset in (("objects",None),("subset",{"Q"})):
            result = self.render(rows,mode,"Q",subset)
            self.assertIn("1/1",result)
            self.assertNotIn("old",result)

    def test_partial_registration_uses_signed_totals(self):
        cfg={"by_group":{"main/Q/F":1,"main/Q/P":5,"main/G/F":2,"dino/Q/P":8}}
        result=self.render([dict(task_id="a",state="finished",meta=dict(parent="link/Q/F/im",phase="main"))],
                           "order","main",config=cfg)
        self.assertIn("main Q  終端 1/6  登録 1/6",result)
        self.assertIn("main G  終端 0/2  登録 0/2",result)
        self.assertNotIn("100.0%",result)

    def test_crop_counts_changed_orders_by_model_once(self):
        rows=[dict(task_id="H05-Q-D-recrop/i/a+b",state=s) for s in ("planned","finished")]
        rows.append(dict(task_id="H05-G-mean-recrop/i/a+c",state="running"))
        result=self.render(rows,"crop",config={"changed_pairs":{"Q":1,"G":2}})
        self.assertIn("候補順 Q  1/1 (100.0%)",result)
        self.assertIn("候補順 G  終端 0/2  登録 1/2",result)

    def test_partial_duplicate_and_unrelated_lines(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"manifest.json").write_text(json.dumps(dict(config=dict(sources=[dict(id=i) for i in "ab"]))))
            (p/"log").write_bytes(b"Combinations Q a 30\nCombinations Q a 30\nCombinations G c 29\n"
                                  b"Solo inference G a 34\r\nCombinations Q b 30")
            self.assertEqual(live.image_counts(p,p/"log",["combineQ","combineG","soloG","soloAssemble"]),
                             {"combineQ":(1,2),"combineG":(0,2),"soloG":(1,2)})

    def test_previous_check_is_not_new_invocation(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            event=dict(job=["extra","dev","dev","combineG"],utc="2026-12-16T00:00:00+00:00",event="start")
            for dt,expected in (("2026-12-15T23:59:59+00:00",True),("2026-12-16T00:00:09+00:00",False)):
                (p/"checks.jsonl").write_text(json.dumps(dict(stage="combineG",utc=dt))+"\n")
                output=io.StringIO()
                with contextlib.redirect_stdout(output):
                    live.extra_status(p,event)
                self.assertEqual("開始記録前" in output.getvalue(),expected)


if __name__=="__main__":
    unittest.main()
