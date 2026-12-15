"""Replay the existing lexical-v1 input stage under a read boundary. No answer file is needed."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ARCHIVE = EXP/"render_tracks/reports/lexical-v1"


def allowed(rel):
    name = str(rel).replace("\\","/").lower()
    if name.endswith((".py",".pyc",".pyd",".dll",".pyi")):
        return "code"
    if name in ("render3d_queries/queries.jsonl","render3d_queries/paraphrases.jsonl"):
        return "questions"
    if re.fullmatch(r"\.local/render3d-v2/r\d\d_\d{8}\.png",name):
        return "rgb"
    if re.fullmatch(r"render_tracks/reports/all-(d|low)-v1/blind\.json",name):
        return "blind_track_control"
    if re.fullmatch(r"runs/render(-pilot)?-v1/(manifest\.json|[a-z_]+\.jsonl)",name):
        return "run_ledger"
    if re.fullmatch(r"runs/render(-pilot)?-v1/raw/[0-9a-f]{2}/[0-9a-f]{32}/"
                    r"(input\.json|output\.json|raw\.npz)",name):
        return "raw_scores" if name.endswith("raw.npz") else "run_evidence"
    return None


class Boundary:
    def __init__(self):
        self.active = False
        self.opened = {}
        self.denied = []

    def __call__(self,event,args):
        if not self.active or event!="open" or not isinstance(args[0],(str,bytes)):
            return
        path = Path(os.path.abspath(os.fsdecode(args[0])))
        if not path.is_relative_to(EXP):
            return
        key = path.relative_to(EXP).as_posix()
        reason = allowed(key)
        if not reason or path.resolve()!=path or args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC):
            self.denied.append(key)
            raise PermissionError("outside 016 input boundary: "+key)
        if reason!="code":
            self.opened[key] = reason


def save(path,data,create):
    if path.resolve()!=path or not path.is_relative_to(HERE):
        raise ValueError("unexpected audit destination")
    if create:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes()!=data:
        raise ValueError("changed input proof")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    sys.path.insert(0,str(EXP/"render_tracks"))
    guard = Boundary()
    sys.addaudithook(guard)
    guard.active = True
    try:
        import lexical_rank as lr
        generated = lr.build()
    finally:
        guard.active = False
    counts = Counter(guard.opened.values())
    lr.require(not guard.denied and counts["rgb"]==144 and counts["raw_scores"]==720
               and counts["questions"]==2,"incomplete isolated replay")
    for name,content in generated.items():
        lr.require((ARCHIVE/name).read_bytes()==content,"different archived "+name)
    report = dict(scope="016 python open events during import and lexical_rank.build; CPU only",
                  restricted_inputs=counts,reads_sha256=lr.digest(guard.opened),denied=guard.denied,
                  lock=lr.sha(ARCHIVE/"frozen.json"),scripts={"verify_inputs.py":lr.sha(__file__)},
                  matching={k:lr.digest(v) for k,v in generated.items()})
    save(HERE/"reports"/"input_proof.json",
         (json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),args.save)
    print("matching archived inputs",counts,report["lock"])


if __name__=="__main__":
    main()
