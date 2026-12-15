import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import detect as d
from test_record import Detector


class TestUniform(unittest.TestCase):
    def test_synthetic_resume_and_audit(self):
        with TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            run=root/"simulation"
            sample=root/"copy.jpg"
            raw=b"mock only"
            sample.write_bytes(raw)
            rows=[dict(id=f"clip_{n:06d}",clip="clip",frame=n,t_us=n*33333,sha256=d.digest(raw),width=20,
                       height=10,path=sample.name) for n in (0,30)]
            cfg=dict(sources=rows)
            jobs=list(d.schedule(rows))
            with patch.object(d.base,"MEDIA",root),patch.object(d.base,"VER",d.RECIPE):
                j=d.base.reserve(run,cfg,jobs)
                for t in jobs[:5]:
                    d.submit(j,t,raw,Detector())
                with self.assertRaises(ValueError):
                    d.replay.audit(run,cfg,jobs,False)
                j=d.base.reserve(run,cfg,jobs)
                for t in jobs:
                    d.submit(j,t,raw,Detector())
                data,states,receipts=d.replay.audit(run,cfg,jobs,False)
                self.assertEqual(len(receipts),20)
                self.assertEqual(len({x["attempt"] for x in receipts}),20)
                pred=list(d.predict(rows,data,states))
                self.assertEqual(len(pred),8)
                self.assertEqual(len(pred[2]["nodes"]),5)
                states[jobs[5]["task_id"]]="invalid"
                outputs=list(d.predict(rows,data,states))
                self.assertEqual([i for i,r in enumerate(outputs) if r["status"]!="ok"],[2,3])
                data[jobs[1]["task_id"]]["query"]="wrong"
                with self.assertRaises(ValueError):
                    list(d.predict(rows,data,states))


if __name__=="__main__":
    unittest.main()
