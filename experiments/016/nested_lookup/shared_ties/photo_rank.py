"""Re-rank identical leading lexical matches with the 30 archived full-photo vectors."""
import argparse
from collections import defaultdict
import gzip
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LOOKUP = HERE.parent
EXP = LOOKUP.parent
PREVIOUS = EXP/"nested_ties"
OUT = HERE/"reports"
ALL = LOOKUP/"reports"/"all-v1"
sys.path.insert(0,str(PREVIOUS))
import inputs
from inputs import old,sha,read,digest,packed,require,gzrows
from ties import arrange

METHODS = ("id","full_name","full_english","full_ja","full_wrap")
D = inputs.CONDITIONS
ARMS = tuple(old.base.CONDITIONS)
ROWS = 12*len(ARMS)*len(METHODS)


def photos():
    # The old archive combines full photos and crops. Only return the 30 full-image keys.
    config,_,vectors,language = inputs.replay()
    wide = {}
    for fid,f in config["captures"].items():
        rect = inputs.rectangles(f,None)
        key = digest([f["sha256"],rect])
        require(config["regions"][key]==dict(frame_id=fid,rect=rect),"wrong full photo")
        wide[fid] = vectors[key]
    require(len(wide)==30 and len(language)==12,"wrong embedding coverage")
    return wide,language


def filter_rows(rows):
    return [r for r in rows if (r["scope"],r["form"],r["rule"])==("library","text","container")]


def load(kind,raw=False):
    require(kind in ("all","d"),"unknown scope")
    directory = ALL if kind=="all" else inputs.D
    arms = ARMS if kind=="all" else D
    if raw:
        old.run(kind,"rank",False)
    spec,frames = old.plan(kind)
    old.freeze(LOOKUP/"plans"/(kind+".json"),packed(spec)+b"\n",False)
    require(tuple(spec["conditions"])==arms and len(ARMS)==16,"unexpected conditions")
    req = {q["id"]:q for q in spec["requests"] if q["form"]=="text"}
    observations = gzrows(directory/"observations.jsonl.gz")
    by_condition = defaultdict(list)
    capture = {f["frame_id"]:f for f in frames}
    seen = set()
    for r in observations:
        fid,cond = r["frame_id"],r["condition"]
        stamp = (fid,cond)
        require(stamp not in seen and cond in arms and all(r[k]==capture[fid][k]
                for k in ("sha256","clip_id","t_ms","id")) and r["task_id"]==cond+"/"+r["id"],
                "different or repeated observation")
        seen.add(stamp)
        by_condition[cond].append(r)
    require(len(seen)==len(arms)*30 and len(req)==12,"partial trial")
    ranked = gzrows(directory/"rankings.jsonl.gz")
    parents = filter_rows(ranked)
    require(len(ranked)==spec["planned"] and len(parents)==len(arms)*12 and
            {(r["condition"],r["id"]) for r in parents}=={(c,q) for c in arms for q in req},
            "missing, duplicated or different parent")
    for row in parents:
        question = req[row["id"]]
        require(all(row[k]==v for k,v in question.items()),"wrong query")
        hits = [h for item in by_condition[row["condition"]] for h in old.evidence(item,question,"container")]
        require(old.order(hits,"library")==row["hits"],"lexical ranking drift")
    return parents


def word(hit,caption):
    if caption:
        require(hit["label"] is None and hit["object_id"] is None and hit["bbox"] is None,
                "unexpected object in caption")
        return inputs.signature(dict(hit,label=""))
    require(isinstance(hit["label"],str) and hit["object_id"] is not None,"missing object in graph")
    return inputs.signature(hit)


def rerank(parent,wide,language):
    # The functions that choose the score use only approved wording and full-image vectors.
    hits = parent["hits"]
    head = inputs.leading(hits)
    n = len(head)
    require(head==hits[:n],"non-contiguous top score")
    words = [word(h,parent["condition"].startswith("R0-")) for h in head]
    txt = language[parent["id"]]
    for method in METHODS:
        key = method.removeprefix("full_")
        if key=="wrap" and parent["intent"]!="container":
            key = "english"
        values = [0. if key=="id" else float(wide[h["frame_id"]]@txt[key]) for h in head]
        require(all(isfinite(x) for x in values),"invalid similarity")
        leading,possible = arrange(words,values,"word")
        order = leading+list(range(n,len(hits)))
        require(sorted(order)==list(range(len(hits))) and [hits[i]["score"] for i in order]==
                [h["score"] for h in hits] and [words[i] for i in leading]==words and
                (method!="id" or order==list(range(len(hits)))),"moved a forbidden candidate")
        yield dict(condition=parent["condition"],id=parent["id"],policy="word",method=method,
                   parent=digest(parent),order=order,possible=possible,values=values)


def check_legacy(rows):
    index = read(inputs.REPORT/"sealed.json")
    require(index["code"]==sha(PREVIOUS/"ties.py") and
            index["index"]==sha(inputs.REPORT/"index.json") and
            index["rankings"]==sha(inputs.REPORT/"rankings.jsonl.gz"),"changed prior tie study")
    expected = [r for r in gzrows(inputs.REPORT/"rankings.jsonl.gz")
                if r["policy"]=="word" and r["method"] in METHODS]
    observed = [r for r in rows if r["condition"] in D]
    require(len(expected)==240 and packed(expected)==packed(observed),
            "DINO source, values or permutation differ")
    return digest(observed)


def compute(kind="all",raw=False):
    parents = load(kind,raw)
    images,text = photos()
    rows = [r for parent in parents for r in rerank(parent,images,text)]
    require(len(rows)==len(parents)*len(METHODS) and
            len({(r["condition"],r["id"],r["method"]) for r in rows})==len(rows),"incomplete expansion")
    return parents,rows,check_legacy(rows)


def verify(save=False,raw=False):
    parents,rows,proof = compute(raw=raw)
    require(len(rows)==ROWS==960,"missing comparisons")
    paths = [Path(__file__),HERE/"PLAN.md",LOOKUP/"plans/all.json",LOOKUP/"rank.py",
             ALL/"rankings.jsonl.gz",ALL/"observations.jsonl.gz",ALL/"tasks.json",
             PREVIOUS/"inputs.py",PREVIOUS/"ties.py",inputs.REPORT/"index.json",
             inputs.REPORT/"sealed.json",inputs.REPORT/"vectors.npz",
             inputs.CUES/"complete.json",inputs.ENGLISH/"complete.json"]
    data = old.lines(rows)
    receipt = dict(scope="development",methods=list(METHODS),conditions=list(ARMS),
                   new_inference=0,only_full_images=True,policy="word",parents=digest(parents),
                   rankings=digest(data),count=len(rows),prior_dino_equal=240,dino_digest=proof,
                   inputs={p.relative_to(EXP).as_posix():sha(p) for p in paths})
    old.freeze(OUT/"rankings.jsonl.gz",data,save)
    old.freeze(OUT/"sealed.json",packed(receipt)+b"\n",save)
    return parents,rows


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--raw",action="store_true",help="verify parent recognition journal too")
    p.add_argument("--d-only",action="store_true",help="dry run on the original DINO archive only")
    a = p.parse_args()
    if a.d_only:
        require(not a.save and not a.raw,"read-only diagnostic")
        print(len(compute("d")[1]),"DINO rankings reproduced")
    else:
        print(len(verify(a.save,a.raw)[1]),"rankings verified")
