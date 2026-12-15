"""Freeze rankings before loading any annotation. Reconstruct full-photo controls verbatim."""
import argparse
from collections import defaultdict
import gzip
import json

from capture import (HERE,EXP,MEDIA,PRIOR,CROPS,ANGLES,area,item,geometry,legacy,regions,digest,
                     sha,packed,read,rows,keep,zipdata,unzip,require)
import readcuts
from common import normalize, questions
from rank import rank,BRANCHES

BASES=("en2","en3","union")
OLD_PASSES={"en2":("en2",),"en3":("en3",),"union":BRANCHES["all"]+tuple(x[0] for x in legacy.FAMILIES)}
CUTS=("all","small","item","item10","item_d40","item_ocr60","item_0","item_90","item_270")
FUSE=("all","item","item10")
MODES=("keep","prefer","require")


def baseline():
    """No invocation of the old runners. Check both archived OCR passes and the original word digest."""
    seal=read(CROPS/"complete.json")
    require(sha(CROPS/"tasks.json")==seal["tasks"] and sha(CROPS/"ranks.jsonl")==seal["rankings"],
            "full-photo plan/rank drift")
    require(sha(MEDIA/"ocr.json.gz")==read(MEDIA/"frozen.json")["ocr.json.gz"],"original OCR changed")
    words=unzip(MEDIA/"ocr.json.gz")["words"]
    tasks=read(CROPS/"tasks.json")["tasks"]
    require(len(tasks)==len(seal["raw"])==192,"missing full-photo pass")
    for t in tasks:
        f=CROPS/"tsv"/(t["name"]+".tsv")
        require(sha(f)==seal["raw"][f.name],"full-photo TSV changed")
        words.extend(legacy.restore(f.read_bytes().decode("utf8"),t))
    require(digest(words)==seal["words"] and len(words)==17085,"whole-photo OCR drift")
    return words


def prior_rankings():
    meta=read(PRIOR/"complete.json")
    require(sha(PRIOR/"rankings.jsonl.gz")==meta["rankings"] and
            sha(CROPS/"ranks.jsonl")==meta["inputs"] and
            sha(MEDIA/"questions.tsv")==meta["questions"],"previous region trial drift")
    out={}
    with gzip.open(PRIOR/"rankings.jsonl.gz","rb") as stream:
        for raw in stream:
            row=json.loads(raw)
            if row["method"].split("/")[2] in BASES:
                key=(row["method"],row["id"])
                require(key not in out,"duplicate reference ranking")
                out[key]=digest(row["ranked"])
    require(len(out)==9*len(BASES)*2*3*24,"missing prior policy")
    return out


def selected_crops(group,frames,plan,kind):
    require(kind in CUTS,"wrong crop selection")
    pad=10 if kind=="item10" else 0
    keys=set()
    selected=0
    for image,result in frames.items():
        for n in result["nodes"]:
            if kind=="small" and area(n)>.4:
                continue
            if kind.startswith("item") and not item(n):
                continue
            if kind=="item_d40" and n["score"]<.4:
                continue
            keys.add(plan["by_role"][f"{group}/{image}/{n['id']}/{pad}"])
            selected+=1
    return keys,selected


def select_words(by_crop, keys, kind):
    angle={f"item_{k}":k for k in ANGLES}.get(kind)
    return [w for k in sorted(keys) for w in by_crop[k]
            if (angle is None or w["angle"]==angle) and (kind!="item_ocr60" or w["conf"]>=60)]


def pool_for_trial(group,frames,plan,by_crop):
    selections={}
    stats={}
    for kind in CUTS:
        keys,selected=selected_crops(group,frames,plan,kind)
        sel=select_words(by_crop,keys,kind)
        selections[kind]=sel
        stats[kind]=dict(proposals=selected,crops=len(keys),candidates=len(sel),
                         readings=len(keys)*(1 if kind in ("item_0","item_90","item_270") else 3))
    return selections,stats


def index_by_term(words,terms):
    by_term=defaultdict(list)
    for w in words:
        k=normalize(w["raw"])
        if k in terms:
            by_term[k].append(w)
    return by_term


def ids(words):
    return [w["uid"] for w in words]


def attach(old,cut):
    for i,w in enumerate(old):
        w["uid"]="f"+str(i)
    for i,w in enumerate(cut):
        w["uid"]="c"+str(i)
    by_crop=defaultdict(list)
    for w in cut:
        by_crop[w["source"]].append(w)
    return by_crop


def simulate(groups,plan,old,cut,prior):
    terms=questions()
    by_crop=attach(old,cut)
    lookup=index_by_term(old,set(terms.values()))
    originals={(name,t):rank(lookup[t],t,p) for name,p in OLD_PASSES.items() for t in set(terms.values())}
    by_group={}
    output=[]
    verified=0
    for group,frames in groups.items():
        selections,stats=pool_for_trial(group,frames,plan,by_crop)
        by_group[group]=stats
        reduced={tag:index_by_term(ws,set(terms.values())) for tag,ws in selections.items()}
        for ident,t in terms.items():
            pred={}
            for base in BASES:
                original=originals[base,t]
                for side in ("all","item"):
                    for policy in MODES:
                        order=regions.rerank(original,frames,side,policy)
                        name=f"{group}/{base}/{side}/{policy}"
                        clean=[{k:v for k,v in w.items() if k!="uid"} for w in order]
                        require(prior[name,ident]==digest(clean),"baseline policy differs "+name+" "+ident)
                        verified+=1
                        pred[f"{base}/{side}/{policy}"]=ids(order)
            for tag,words in reduced.items():
                raw=words[t]
                pred["cut/"+tag]=ids(rank(raw,t,("cut",)))
                if tag not in FUSE:
                    continue
                for base in BASES:
                    # Rerun token NMS globally on unsuppressed full-photo and crop detections.
                    pooled=rank(lookup[t]+raw,t,OLD_PASSES[base]+("cut",))
                    pred[f"pool/{base}/{tag}"]=ids(pooled)
            require(len(pred)==36,"unexpected number of methods")
            output.append(dict(group=group,id=ident,ranks=pred))
    require(verified==len(prior)==3888 and len(output)==216,"missing query trials")
    return output,by_group


def dependencies():
    return {str(p.relative_to(EXP).as_posix()):sha(p) for p in
            (HERE/"ranking.py",HERE/"readcuts.py",HERE/"capture.py",
             HERE/"plan.json",HERE/"ocr-lock.json",HERE/"words.json.gz",HERE/"crops.json.gz",HERE/"regions.json.gz",
             MEDIA/"rank.py",MEDIA/"common.py",MEDIA/"questions.tsv",EXP/"book_regions.py",EXP/"book_crops.py",
             CROPS/"complete.json",PRIOR/"complete.json")}


def exclude_flagged(cut):
    warnings=read(HERE/"warnings.json")
    require(warnings["ocr"]==sha(HERE/"ocr-lock.json") and not warnings["outside"],"warning scope")
    flagged={(r["key"],r["angle"]) for r in warnings["flagged"]}
    return [w for w in cut if (w["source"],w["angle"]) not in flagged]


def execute(create,clean):
    groups,plan=geometry()
    cut=readcuts.words()
    stem="clean-" if clean else ""
    if clean:
        cut=exclude_flagged(cut)
    old=baseline()
    prior=prior_rankings()
    ranks,stats=simulate(groups,plan,old,cut,prior)
    zipdata(HERE/"whole.json.gz",packed(old),create)
    zipdata(HERE/(stem+"rankings.json.gz"),packed(ranks),create)
    keep(HERE/(stem+"policy-counts.json"),packed(stats)+b"\n",create)
    seal=dict(results={k:sha(HERE/k) for k in (stem+"rankings.json.gz","whole.json.gz",stem+"policy-counts.json")},
              inputs=dependencies(),verified_legacy_ranks=len(prior),total=sum(len(r["ranks"]) for r in ranks))
    if clean:
        seal["results"]["warnings.json"]=sha(HERE/"warnings.json")
    frozen=HERE/(stem+"frozen.json")
    keep(frozen,packed(seal)+b"\n",create)
    print(seal["total"],"rankings,",len(prior),"previous rankings reproduced",sha(frozen))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    cli.add_argument("--clean",action="store_true",help="sensitivity excluding readings with native stderr on replay")
    opt=cli.parse_args()
    execute(opt.save,opt.clean)
