import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
import action as a
from test_record import Response


class ActionTest(unittest.TestCase):
    def test_edges(self):
        seq=[dict(frame=n) for n in (0,15,30,45,60,75,90,97)]
        windows=list(a.windows(seq))
        self.assertEqual([d["frame"] for d in windows[0][1]],[0,0,15,30,45,60,75,90])
        self.assertEqual([d["frame"] for d in windows[1][1]],[75,90,97,97,97,97,97,97])
        with self.assertRaises(ValueError):
            list(a.windows(seq[1:]))

    def test_events(self):
        ex=dict(view=1,action="pretend",item="pen",container="bag",x=10,y=20)
        self.assertEqual(a.events(dict(events=[ex])),[ex])
        for changed in [dict(view=7),dict(x=True),dict(x=1001),dict(container=""),dict(action="closed"),dict(item="box")]:
            with self.assertRaises(ValueError):
                a.events(dict(events=[ex|changed]))

    def test_archive(self):
        with TemporaryDirectory() as td:
            root=Path(td).resolve()
            with (patch.object(a,"HERE",root),patch.object(a,"MEDIA",root),patch.object(a.base,"MEDIA",root),
                  patch.object(a.base,"VER",a.VERSIONS)):
                raw=a.jpeg(Image.new("RGB",(64,48)))
                (root/"origin.jpg").write_bytes(raw)
                inputs=[dict(frame=k,id="i"+str(k),clip="clip",pts=k,t_us=k*30000,sha256=a.digest(raw),
                             time_base="1/30",path="origin.jpg") for k in (0,15,30,45,60,75,90)]
                rows=list(a.sheets(inputs,True))
                detections={i["id"]:dict(i,status="ok",nodes=[dict(label="book",bbox=[0,.1,.2,.3])]) for i in inputs}
                self.assertIn("book",a.hints(rows[0],detections))
                jobs=list(a.jobs_for(rows,"solo"))
                self.assertEqual(len(jobs),4)
                self.assertEqual({t["query"] for t in jobs},{a.PROMPT})
                cfg=dict(sources=rows,scope="solo")
                run=a.folder("solo")
                j=a.base.reserve(run,cfg,jobs)
                for job in jobs:
                    server=a.r.v.Server(job["stage"],run)
                    server.url="http://127.0.0.1:0"
                    response=Response()
                    content='{"events":[{"action":"out","item":"book","container":"bag","view":3,"x":100,"y":212}]}'
                    response.content=a.packed(dict(choices=[dict(finish_reason="stop",message=dict(content=content))]))
                    raw=a.base.frame_bytes(next(x for x in rows if x["id"]==job["unit"]))
                    spec=a.spec(job,raw)
                    with patch.object(server.client,"post",return_value=response):
                        j.execute(job["task_id"],spec,lambda path:a.invoke(server,path,spec,raw),cacheable=False)
                result=a.derive(cfg,jobs,True)
                self.assertEqual(len(result),4)
                self.assertEqual(result[0]["events"][0]["evidence"]["frame"],30)
                self.assertEqual(result,a.derive(cfg,jobs,False))
                (next(run.rglob("response.bin"))).write_bytes(b"broken")
                with self.assertRaises(ValueError):
                    a.derive(cfg,jobs,False)


if __name__=="__main__":
    unittest.main()
