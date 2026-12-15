import tempfile
import unittest
from pathlib import Path
from sg_log import HERE,ROOT,Journal,digest,write,read,packed,stream_rows
from review_human import build,tabulate,VERSION,FIXED


class BlindTest(unittest.TestCase):
    def test_duplicate_review_and_correction(self):
        src=next(stream_rows(HERE.parent/"003/images.jsonl"))
        src.update(path=(HERE.parent/"003"/src["path"]).relative_to(ROOT).as_posix())
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"dummy"
            cfg={"sources":[src]}
            write(folder/"manifest.json",dict(run_id="dummy",config=cfg,config_sha256=digest(cfg)))
            j=Journal(folder,digest(cfg))
            for c in FIXED:
                cid=c["condition_id"]
                tid="graph/"+cid+"/"+src["id"]
                j.plan(tid,cid,"graph",src["id"])
                pair=[dict(uid=cid+"/1",label="person",bbox=[0,.1,.9,.7]),
                      dict(uid=cid+"/2",label="chair",bbox=[0,.2,.4,.9])]
                edge=dict(subject_id=pair[0]["uid"],predicate="on",object_id=pair[1]["uid"])
                j.execute(tid,dict(condition=c),lambda f:dict(nodes=pair,edges=[edge],failed=[]))
            dest=Path(tmp)/"packet"
            summary=build(folder,dest)
            self.assertEqual(summary["predictions"],36)
            self.assertEqual(summary["unique"],1)
            data=read(dest/"blind"/"cases.json")
            self.assertNotIn("A-OQ-FQ",(dest/"blind"/"index.html").read_text("utf8"))
            row=dict(case_id=data[0]["case_id"],reviewer="fake-test",protocol=VERSION,
                     subject="正しい",object="正しい",relation="不明",time="2026-01-01T00:00:00Z")
            log=Path(tmp)/"test.jsonl"
            write(log,row)
            result=tabulate(dest,[log])
            self.assertIsNone(result["reviewers"]["fake-test"]["conditions"]["C-JQ"]["precision"])
            with log.open("ab") as f:
                f.write(packed(dict(row,relation="正しい",time="2026-01-02T01:00:00Z"))+b"\n")
            self.assertEqual(tabulate(dest,[log])["reviewers"]["fake-test"]["conditions"]["C-JQ"]["precision"],1)


if __name__=="__main__":
    unittest.main()
