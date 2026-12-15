import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import group as g
from test_record import Detector


class GroupTest(unittest.TestCase):
    def test_labels(self):
        for style in g.b.QUERIES:
            parts=g.chunks(style)
            self.assertEqual([len(x) for x in parts.values()],[5,2,1,1])
            for k,x in parts.items():
                words=[w.strip()+"." for w in " ".join(x).split(".") if w.strip()]
                self.assertEqual(words,g.b.QUERIES[style][::-1] if k=="reverse" else g.b.QUERIES[style])
        self.assertEqual(len(g.comparisons([s+"-"+k for s in g.b.QUERIES for k in g.MODES])),26)

    def test_integration(self):
        with TemporaryDirectory() as td:
            root=Path(td).resolve()
            raw=b"temporary mock"
            (root/"tmp.jpg").write_bytes(raw)
            row=dict(id="test",sha256=g.digest(raw),path="tmp.jpg",width=20,height=10)
            cfg=dict(sources=[row])
            jobs=list(g.plan([row]))
            self.assertEqual(len({q["query"] for q in jobs}),18)
            folder=root/"mock"
            with patch.object(g.b,"MEDIA",root),patch.object(g.b,"VER",g.RECIPE):
                j=g.b.reserve(folder,cfg,jobs)
                for task in jobs:
                    g.b.submit(j,task,raw,Detector)
                data,states,_=g.re.audit(folder,cfg,jobs,False)
            self.assertEqual(len(states),18)
            out=g.one(row,"article","ten",{},data)
            self.assertEqual(out["status"],"ok")
            self.assertFalse(out["nodes"])
            self.assertEqual(len(out["ambiguous"]),1)
            data[out["requests"][0]]["rows"][0]["decoded"]["0.25"]="a shelf."
            resolved=g.one(row,"article","ten",{},data)
            self.assertEqual(resolved["nodes"][0]["label"],"shelf")
            self.assertEqual(g.one(row,"article","ten",{},{})["status"],"upstream_failed")


if __name__=="__main__":
    unittest.main()
