"""Reproduce the two 015 score views using the 017 journals and graph JSON on CPU.

Requires the minimal evaluation environment. Neither the workers archived by
Kaggle nor the executables used for inference are loaded.
"""
import argparse
import gzip
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from compare_dev8 import file_hash
from verify import HERE, check, read, sha, verify

sys.path.insert(0,str(HERE.parent/"015"))
import evaluate_core as evaluator


def rescore(folder,archive):
    check(folder.parent.resolve()==(HERE/"records").resolve() and
          re.fullmatch(r"sg017-gpu-[a-z0-9-]+",folder.name),"unexpected trial")
    check(verify(folder)=="verified","unverified trial")
    expected=read(folder/"result.json")["outputs"]["archive"]
    check(archive.stat().st_size==expected["size"] and file_hash(archive)==expected["sha256"],
          "wrong GPU archive")
    saved=json.loads(gzip.decompress((folder/"scores.json.gz").read_bytes()))
    with TemporaryDirectory() as tmp,ZipFile(archive) as z:
        check(len(z.namelist())==len(set(z.namelist())),"repeated archive path")
        root=Path(tmp)/folder.name
        root.mkdir()
        for name in ("manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl","gpu.jsonl"):
            (root/name).write_bytes(z.read(name))
        snapshot=evaluator.Snapshot(root)
        for rec in snapshot.artifacts.values():
            name=rec["path"]
            if not name.endswith(("/input.json","/output.json")):
                continue
            check(re.fullmatch(r"raw/[0-9a-f]{2}/[0-9a-f]{32}/(input|output)\.json",name),
                  "unexpected artifact path")
            data=z.read(name)
            check(len(data)==rec["size"] and sha(data)==rec["sha256"],"artifact mismatch")
            dest=root/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
        actual=json.loads(evaluator.packed(evaluator.evaluate(root)))
    check(actual.keys()==saved.keys() and actual["complete"],"report structure")
    for key in saved:
        check(saved[key]==actual[key],"score report differs at "+key)
    for view in ("first","selected"):
        rows=actual[view]["rows"]
        print(view,sum(len(group) for group in rows.values()),"graphs,",
              sum(r["hit"] for group in rows.values() for r in group),"hits")
    print("Verified complete report, including detectors, comparisons and costs")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True)
    p.add_argument("--gpu-archive",type=Path,required=True)
    args=p.parse_args()
    rescore(HERE/"records"/args.run,args.gpu_archive)
