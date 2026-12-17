"""Fixed post-hoc comparisons of joint label, position and visual similarity."""
from itertools import product
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import associate_marks as am
from associate_marks import pd, rm, tr, packed, digest, require, sha, stable

GATES = ("label","kind","any")
MEASURES = ("position_rgb","rgb","histogram","combined")
READING = ("none","strict","bonus")
POLICIES = list(product(GATES, MEASURES, READING))


def register(save=False):
    sources, *_ = rm.checked()
    proof = pd.read(am.DEST/"proof.json")
    require(sha(am.DEST/"features.jsonl.gz") == proof["files"]["features.jsonl.gz"] and
            sha(am.OUT/"receipt.json") == proof["ocr"] and sha(Path(am.__file__)) == proof["script"],
            "unverified features")
    rows = [(name,cid,*policy) for name,db in sources.items() for cid in db["clips"] for policy in POLICIES]
    require(len(rows)==len(set(rows))==1728, "missing comparison")
    data = "detector\tclip\tgate\tmeasure\treading\n" + "".join("\t".join(row)+"\n" for row in rows)
    meta = dict(jobs=len(rows),conditions=72,plan=digest(data.encode()),features=sha(am.DEST/"proof.json"),
                inputs=sha(rm.HERE/"registration.json"),script=sha(Path(__file__)),numpy=np.__version__,
                protocol=sha(HERE/"PLAN.md"),gap_ms=tr.WINDOW,bonus=.20,confidence=70,margin=.03)
    stable(HERE/"plan.tsv",data.encode(),save)
    stable(HERE/"plan.json",packed(meta)+b"\n",save)
    return sources, rows


if __name__=="__main__":
    _, rows = register("--save" in sys.argv)
    print(len(rows),sha(HERE/"plan.json"))
