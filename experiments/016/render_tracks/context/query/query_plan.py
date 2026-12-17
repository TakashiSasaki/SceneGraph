"""Register equivalent search requests on identical detectors with four text settings."""
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import associate_marks as am
from associate_marks import rm, pd, packed, digest, require, sha, stable
import lexical_rank as lr
from lexical_rank import search

BASE = pd.folder("lexical-v1")
OPTIONS = {c if source == "off" else c+"-"+source: (raw,c,source)
           for raw in ("R2-D","R2-low") for c in (raw,lr.GEOMETRY[raw]) for source in rm.MODES}


def register(save=False):
    require(sha(BASE/"frozen.json") == "66744f23b4f54e29a71382f3a64280722fb353f51b81ea17bb10b002e2ab653a",
            "changed base")
    sources = [BASE/"frozen.json", HERE/"PLAN.md", Path(__file__), Path(am.__file__),
               rm.HERE/"registration.json", Path(lr.__file__)]
    spec = search.spec(list(OPTIONS),"all")
    trial = [(q["query_id"], form, cid, method, level, q["at_ms"]) for cid,method,qs in search.batches(spec)
             for form,q in qs for level in range(1,5)]
    require(len(trial) == len(set(trial)) == 30720, "different roster")
    body = "id\tform\tclip\tcondition\tlevel\tat_ms\n"+"".join("\t".join(map(str,r))+"\n" for r in trial)
    blob = gzip.compress(body.encode(), mtime=0)
    proof = dict(spec=spec, settings=OPTIONS, requests=len(trial), roster=digest(blob),
                 scripts={p.relative_to(pd.ROOT).as_posix():sha(p) for p in sources})
    stable(HERE/"plan.tsv.gz", blob, save)
    stable(HERE/"plan.json", packed(proof)+b"\n", save)
    return spec,trial


if __name__=="__main__":
    spec, trials = register("--save" in sys.argv)
    print(len(spec["conditions"]), len(trials), sha(HERE/"plan.json"))
