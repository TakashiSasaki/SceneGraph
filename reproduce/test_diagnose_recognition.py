"""Unit checks for the response and timing audit. No GPU or model files needed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import diagnose_recognition as d


class DiagnosticChecks(unittest.TestCase):
    def test_repeated_description(self):
        f = d.features("A b C d, a B c D.",False)
        self.assertEqual((f["top4"],f["ngrams"],f["top_edge"]),(2,5,0))

    def test_partial_relation(self):
        edge = dict(subject_id="n4",predicate="on",object_id="n4")
        wire = json.dumps(dict(edges=[edge,edge,edge]))[:-8]
        f = d.features(wire,True)
        self.assertEqual((f["complete_edges"],f["top_edge"],f["self_edges"],f["labels"]),(2,2,2,0))

    def test_empty_duplicate(self):
        wire = json.dumps(dict(nodes=[dict(id="n1",label=""),dict(id="n1",label=" ")]))
        f = d.features(wire,True)
        self.assertEqual((f["blank"],f["labels"],f["duplicate_ids"]),(2,2,1))

    def test_server_and_score_denominators(self):
        common = dict(run="example",condition="R1-Q",seconds=3.2,kind="reply",outcome="ok",server="Q-a",
                      ready_s=4.0,state="finished",nodes=2,edges=1,issues=0,**d.features("",True))
        block = [common,dict(common,nodes=0,edges=0),dict(common,nodes="",edges="",issues="",outcome="truncated")]
        for state in ("upstream_failed","no_candidates","reused","running"):
            block.append(dict(common,kind=state,state=state,seconds="",nodes="",edges="",issues="",server=""))
        row, = d.summarize(block)
        self.assertEqual((row["planned"],row["replies"],row["ok"],row["empty"],row["nodes"]),(7,3,2,1,2))
        self.assertEqual((row["pending"],row["upstream"],row["reused"],row["no_candidates"]),(1,1,1,1))
        self.assertEqual(row["truncated_s"],3.2)
        self.assertEqual(row["seconds"],9.6)
        self.assertEqual(list(d.servers(block)),[dict(run="example",server="Q-a",ready_s=4.0)])
        with self.assertRaises(ValueError):
            list(d.servers([common,dict(common,ready_s=3.)]))

    def test_duplicate_row_and_nonempty_counts(self):
        row = dict(run="example",task="R1-G/a",condition="R1-G",state="finished",kind="reply",
                   seconds=1.0,ready_s=1.0,outcome="ok",response="a"*64,nodes=1,edges=0,issues=1,
                   **d.features("",True))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"t.tsv"
            path.write_bytes(d.tsv([row]))
            self.assertEqual(d.from_table(path),[row])
            for bad in ([row,row],[dict(row,nodes="")],[dict(row,seconds=-1)],[dict(row,outcome="invalid")]):
                path.write_bytes(d.tsv(bad))
                with self.assertRaises(ValueError):
                    d.from_table(path)

    def test_pixels_and_prompt(self):
        with TemporaryDirectory() as tmp,patch.object(d,"ROOT",Path(tmp).resolve()):
            im = d.ROOT/"file.png"
            im.write_bytes(b"abc")
            src = dict(path=im.name,sha256=d.digest(b"abc"))
            req = dict(image_sha256=src["sha256"],prompt="original",settings={"seed":1},schema=None)
            msg = [{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,YWJj"}},
                   {"type":"text","text":"original"}]
            payload = d.digest(dict(model="local",messages=[dict(role="user",content=msg)],seed=1))
            d.verify_pixels(src,req,payload)
            with self.assertRaises(ValueError):
                d.verify_pixels(src,dict(req,prompt="changed"),payload)
            im.write_bytes(b"def")
            with self.assertRaises(ValueError):
                d.verify_pixels(src,req,payload)

    def test_unfinished_tail_and_existing_output(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            f = p/"live.jsonl"
            f.write_bytes(b'{"n":1}\n{"n":')
            self.assertEqual(list(d.rows(f)),[{"n":1}])
            with self.assertRaises(ValueError):
                d.compare(p,{f.name:b"other"},True)
            self.assertEqual(f.read_bytes(),b'{"n":1}\n{"n":')
        for k in ("..","../escape","x\\run","C:/run","../.local"):
            with self.assertRaises(ValueError):
                d.run_path(k)


if __name__=="__main__":
    unittest.main()
