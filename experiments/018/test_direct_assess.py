"""Validate the registered pair mapping and reject altered PC inputs without a GPU."""
import copy
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import direct_assess as a
from verify import queue

class Replay(unittest.TestCase):
    def test_label_flags(self):
        from direct import label_issues
        node=dict(id="n1",label="tape",kind="item")
        result=dict(error="duplicate id or malformed label",data={"nodes":[node,dict(node,id="n2",label=" ")]})
        self.assertEqual(label_issues(result),dict(blank_label=1,duplicate_id=0,unknown_kind=0))
        result["data"]["nodes"].append(dict(node,kind="invalid"))
        self.assertEqual(label_issues(result),dict(blank_label=1,duplicate_id=1,unknown_kind=1))
        self.assertFalse(label_issues({"error":"invalid box or id"}))

    def test_exact_file_reference(self):
        import direct
        with tempfile.TemporaryDirectory() as d:
            model=r"C:\LocalLLM\models\gemma-4-E4B-it-Q4_K_M.gguf"
            def store(path):
                direct.save(Path(d)/"raw.gz",direct.pack({"text":direct.pack({"model":path}).decode()}))
            with self.assertRaisesRegex(ValueError,"review before"):store(model+".private")
            store(model)

    def test_compare_native_compression(self):
        with tempfile.TemporaryDirectory() as tmp:
            a1=Path(tmp)/"first"
            a2=Path(tmp)/"second"
            name="answers.json.gz"
            for folder,level in ((a1,1),(a2,9)):
                folder.mkdir()
                raw=gzip.compress(b"[1,2,3]",compresslevel=level,mtime=0)
                (folder/name).write_bytes(raw)
                (folder/"hashes.json").write_bytes(a.packed({name:a.sha(raw),"metrics.tsv":"same"}))
            a.assess.compare_reports(a1,a2,[name,"hashes.json"])
            (a2/name).write_bytes(gzip.compress(b"[1,2,4]"))
            with self.assertRaisesRegex(ValueError,"changed report content"):
                a.assess.compare_reports(a1,a2,[name])
            (a2/"hashes.json").write_bytes(a.packed({"metrics.tsv":"different"}))
            with self.assertRaisesRegex(ValueError,"changed report provenance"):
                a.assess.compare_reports(a1,a2,["hashes.json"])

    def test_pairs(self):
        q=queue()
        groups=[list(a.plan(q,n)) for n in a.JOBS]
        self.assertEqual([n for g in groups for n,_,_ in g],list(range(650,678)))
        self.assertEqual(len({str(p) for g in groups for _,_,p in g}),14)
        with self.assertRaises(ValueError):list(a.plan(q,651))
        wrong=copy.deepcopy(q)
        wrong[651]["command"]=q[655]["command"]
        with self.assertRaises(ValueError):list(a.plan(wrong,650))

    def test_missing_block(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(a.direct,"DEST",Path(tmp)):
            self.assertFalse(a.blocks(queue(),650))

    def test_clip(self):
        q=queue()
        n=650
        files=a.blocks(q,n)
        self.assertTrue(files)
        with tempfile.TemporaryDirectory() as tmp,patch.object(a.direct,"LIVE",Path(tmp)/"absent"):
            spec=a.extract(q,n,files,Path(tmp).resolve(),False)
            self.assertEqual(spec,a.read(a.receipt(n))["source"])
            self.assertEqual(spec["frames"],168)
        with gzip.open(files[0][0],"rb") as f:
            row=next(r for r in map(json.loads,f) if r["task"]["task_id"].startswith("R1-Q/ego_98db41049fc1_"))
        tid=row["task"]["task_id"]
        src=next(x for x in a.direct.manifest(gzip.decompress(a.BASE.read_bytes())) if x["id"]==tid.split("/")[1])
        a.direct.examine(row,src,tid)
        row["trials"][-1]["artifacts"][-1]["text"]+=" "
        with self.assertRaisesRegex(ValueError,"bad sealed bytes"):a.direct.examine(row,src,tid)

if __name__=="__main__":unittest.main()
