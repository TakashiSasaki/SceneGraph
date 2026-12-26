"""Closed ranking evidence, cohort pairing and safe failure on malformed records."""
import json
from pathlib import Path
import tempfile
import unittest
from household_lookup import ledger, reader, side_files
from household_pairs import pairs


class PairedTests(unittest.TestCase):
    def test_same_evidence(self):
        rows = {"a":{0:False,1:True,2:False,3:True,4:False},
                "b":{0:True,1:True,2:False,3:False,4:True}}
        self.assertEqual(list(pairs({"metric":"top1"},rows,5)),[
            dict(metric="top1",a="a",b="b",both=1,only_a=1,only_b=2,neither=1,n=5,b_minus_a=1)])

    def test_missing_or_different_units(self):
        for b in ({0:True},{0:True,2:True}):
            with self.assertRaises(ValueError):
                list(pairs({},{"a":{0:False,1:True},"b":b},2))

    def test_side_files_are_disjoint(self):
        a,b = [set(side_files(k)) for k in ("mix","solo")]
        self.assertEqual((len(a),len(b),len(a&b)),(10,10,0))

    def test_partial_line_is_never_repaired(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/"tasks.jsonl"
            raw = b'{"id":0}\n{"id":1}'
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"unterminated"):
                list(ledger(p))
            self.assertEqual(p.read_bytes(),raw)

    def test_attempts_bound_to_request_and_folder(self):
        with tempfile.TemporaryDirectory() as root:
            d = Path(root)
            def put(k,rows):
                (d/(k+".jsonl")).write_text("".join(json.dumps(x)+"\n" for x in rows),encoding="utf8")
            put("tasks",[dict(run_id=d.name,task_id="t",event_seq=1,config_sha256="x")])
            for key in (".."+"a"*30,"a"*32):
                start = dict(run_id=d.name,task_id="t",attempt_id=key,event="start",request_sha256="r")
                put("attempts",[start,dict(start,event="end",request_sha256="changed")])
                with self.assertRaisesRegex(ValueError,"different attempt|unexpected end"):
                    reader(d,"x")


if __name__=="__main__":
    unittest.main()
