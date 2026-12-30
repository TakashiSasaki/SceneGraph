"""Small offline negative controls. Never load model code or submit a job."""
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from compare_dev8 import pairing, payload_hash, speed, utilization, review_rows
from inspect_tum import array_offset, questions
from verify import HERE, interval, read, sha, verify, verify_pairs, verify_trace, replay_counts


def example(stage="linksQ",image="photo",payload="key",kind="P",seconds=1):
    return dict(stage=stage,kind=kind,image=image,payload=payload,http_s=seconds,attempt="abc",
                outcome="ok",answer="text",completion_tokens=1,prompt_tokens=2)


class Tests(unittest.TestCase):
    def test_replay_integrity(self):
        folder=HERE/"records/sg017-rank-20261230-a2"
        rows=list(map(json.loads,gzip.decompress((folder/"ranks.jsonl.gz").read_bytes()).splitlines()))
        digest=read(folder/"result.json")["outputs"]["files"]["rank.zip"]["sha256"]
        report=read(folder/"replay-numpy254.json")
        replay_counts(report,rows,digest)
        with self.assertRaises(ValueError):
            replay_counts(report,rows[:-1],digest)
        with self.assertRaises(ValueError):
            replay_counts(report,rows,"wrong file")
        with self.assertRaises(ValueError):
            replay_counts(dict(report,top5_set_changes=[]),rows,digest)
        report["max_abs_difference"]["siglip"]=0.01
        with self.assertRaises(ValueError):
            replay_counts(report,rows,digest)

    def test_missing_and_idle_gpu_polls_are_distinct(self):
        def poll(v):
            return dict(fields=["MiB","percent","C"],values=v)
        stats=utilization([poll("5000, 90, 42\n3200, 0, 40"),
                           poll("5200, [N/A], 41\n3200, 22, 41"),dict(error="unavailable")])
        self.assertEqual(stats["failed_polls"],1)
        a,b=stats["devices"]
        self.assertEqual((a["util_samples"],a["mean_pct"],a["zero_samples"]),(1,90,0))
        self.assertEqual((b["util_samples"],b["mean_pct"],b["zero_samples"]),(2,11,1))

    def test_tum_reference(self):
        q=questions()
        self.assertEqual(len(q),60)
        self.assertEqual(len({r["segment"] for r in q.values()}),6)

    def test_vector_bytes(self):
        raw=b"{'descr':'<f4','fortran_order':False,'shape':(2,3)}\n"
        binary=b"\x93NUMPY\x01\x00"+struct.pack("<H",len(raw))+raw+bytes(2*3*4)
        self.assertEqual(array_offset(binary,2,3),len(raw)+10)
        for invalid in (binary[:-1],binary.replace(b"<f4",b"<i4"),binary.replace(b"False",b"True ")):
            with self.assertRaises(ValueError):
                array_offset(invalid,2,3)
        with self.assertRaises(ValueError):
            array_offset(binary,3,2)

    def test_never_multiply_repeated_messages(self):
        self.assertEqual(pairing([example(),example()],[example()]),[])
        self.assertEqual(pairing([example()],[example(),example()]),[])
        for variant in (example(image="different"),example(kind="F"),example(stage="linksG"),
                        example(payload="changed"),example(seconds=None),dict(example(),outcome="truncated")):
            self.assertEqual(pairing([example()],[variant]),[])
        first=example()
        second=dict(example(seconds=2),answer="different")
        result=speed(pairing([first],[second]))["linksQ"]
        self.assertEqual(result["matched"]["ratio"],2)
        self.assertEqual(result["same_text"]["n"],0)
        self.assertEqual(result["equal_tokens"]["n"],1)

    def test_input_hash(self):
        spec=dict(settings={"seed":1},prompt="known",image_sha256=sha(b"sample"),schema=None)
        correct=payload_hash(spec,b"sample")
        with self.assertRaises(ValueError):
            payload_hash(spec,b"different")
        self.assertNotEqual(correct,payload_hash(dict(spec,prompt="different"),b"sample"))

    def test_interval(self):
        a=datetime(2026,12,30,tzinfo=timezone.utc)
        b=a+timedelta(seconds=10)
        interval(a.isoformat(),b.isoformat(),10.01,"test")
        for left,right,seconds in ((b,a,10),(a,b,3),(a,b,-2)):
            with self.assertRaises(ValueError):
                interval(left.isoformat(),right.isoformat(),seconds,"test")

    def test_score_pair_coverage(self):
        ref=read(HERE.parent/"015/measurements/dev8-v1.json")
        fields=("hit","both","endpoints","reverse","e","normal_empty","missing")
        pairs=[]
        for c,rows in ref["selected"]["rows"].items():
            for r in rows:
                values={k:r[k] for k in fields}
                pairs.append(dict(image=r["id"],condition=c,source=values,kaggle=values.copy()))
        totals=dict(graphs=288,all_fields_match=288,per_field_match=dict.fromkeys(fields,288))
        verify_pairs(ref,pairs,ref,totals)
        with self.assertRaises(ValueError):
            verify_pairs(ref,pairs[:-1]+pairs[:1],ref,totals)
        pairs[0]["kaggle"]["hit"]=not pairs[0]["kaggle"]["hit"]
        with self.assertRaises(ValueError):
            verify_pairs(ref,pairs,ref,totals)

    def test_review_table_has_one_row_per_case(self):
        folder=HERE/"records/sg017-gpu-20261230-a1"
        cases=json.loads(gzip.decompress((folder/"calls.json.gz").read_bytes()))["graphs"]
        self.assertEqual(review_rows(folder,cases[::-1]),(folder/"graphs.tsv").read_bytes())
        with self.assertRaises(ValueError):
            review_rows(folder,cases[:-1]+cases[:1])
        cases[0]["kaggle_hit"]=not cases[0]["kaggle_hit"]
        with self.assertRaises(ValueError):
            review_rows(folder,cases)

    def test_wrong_bytes_and_status(self):
        source=HERE/"records"/"sg017-assets-20261230-a1"
        with TemporaryDirectory() as d:
            local=Path(d)/source.name
            local.mkdir()
            for file in source.iterdir():
                (local/file.name).write_bytes(file.read_bytes())
            self.assertEqual(verify(local),"verified")
            for name in ("verified-assets.json","result.json","worker.py.gz"):
                path=local/name
                original=path.read_bytes()
                data=gzip.compress(gzip.decompress(original)+b"\n") if name.endswith(".gz") else original+b" "
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    verify(local)
                path.write_bytes(original)
            path=local/"terminal.json"
            state=read(path)
            state["scheduler_status"]="RUNNING"
            path.write_text(json.dumps(state),encoding="utf-8")
            with self.assertRaises(ValueError):
                verify(local)

    def test_observed_overlap_and_messages(self):
        folder=HERE/"records/sg017-speed-20261230-a2"
        out=read(folder/"result.json")["outputs"]
        content=gzip.decompress((folder/"trace.json.gz").read_bytes())
        raw=gzip.decompress((folder/"responses.b64.gz").read_bytes()).splitlines()
        verify_trace(json.loads(content),raw,out)
        for key,value in [("payload","wrong"),("model","G"),("attempt","forged")]:
            trace=json.loads(content)
            trace["rows"][2][key]=value
            with self.assertRaises(ValueError):
                verify_trace(trace,raw,out)
        trace=json.loads(content)
        trace["blocks"][2]["overlap_s"]=0
        with self.assertRaises(ValueError):
            verify_trace(trace,raw,out)
        raw[0],raw[1]=raw[1],raw[0]
        with self.assertRaises(ValueError):
            verify_trace(json.loads(content),raw,out)


if __name__=="__main__":
    unittest.main()
