"""Join the EgoViz 8-frame pilot, lexical indexes, saved vectors and all 80 Japanese questions."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

from tum_lookup import (RANKERS, EX, check, fingerprint, grouped, rank_row, read_rows, sha,
                        single_line, summarize, tsv, unique, write_or_verify)

DEST=Path(__file__).resolve().parent/"inventory/ego-search"
LEX=EX/"index_compare/reports/ego-v1"
RANK=EX/"k2_rank/reports"
OLD=RANK/"ego-v1"
NEW=RANK/"ego-vlm-v1"
SOURCE="ego-pilot-v1"
DINO={"R2-D","R2-geo"}
BASE={"R1-Q","R1-G","R3-Q","R3-G","R4-Q","R4-G",*DINO,
      *("R6-"+t+"-"+m for t in ("noD","withD")for m in "QG")}
JOIN={c.rsplit("-",1)[0]+"-"+k for c in BASE if c.startswith("R6") for k in ("both","union")}
CAPTIONS={"R0-Q","R0-G"}


def get(p):
    return json.loads(p.read_bytes())


def questions():
    lines=[json.loads(l) for l in (EX/"queries/ego.jsonl").read_text(encoding="utf-8").splitlines()]
    qs=unique(lines,"query_id")
    clips=Counter(q["segment"]for q in lines)
    check(len(clips)==8 and len(qs)==80 and set(clips.values())=={10},"8 clips, 10 questions each")
    return qs


def lex_lookup(samples,qmap):
    spec=get(LEX/"summary.json")["spec"]
    parts=read_rows(LEX,"indexes")
    check(spec["dataset"]=="ego" and spec["run"]==SOURCE and spec["subset"]=="pilot"
          and spec["samples"]==["K2"] and spec["images"]==8 and spec["rows"]==4000
          and len(parts)==spec["partitions"]==112 and fingerprint(parts)==spec["index_sha256"],
          "wrong lexical evidence")
    by_key=unique(parts,"condition","clip")
    check({k for k,c in by_key}==BASE|CAPTIONS,"lexical sources")
    data=read_rows(LEX,"questions")
    check(len(data)==4000,"lexical coverage")
    output=[]
    for pos,r in enumerate(data,1):
        q=r["question"]
        k,c,v=r["condition"],r["clip"],r["level"]
        task,=by_key[k,c]["tasks"]
        f=samples[c,]
        check(q==qmap[q["query_id"],] and q["segment"]==c and task["frame_id"]==f["frame_id"]
              and task["t_ms"]==f["t_ms"]<=q["at_ms"] and r["sample"]=="K2","query scope")
        check(v in ((0,)if k in CAPTIONS else (1,2,3,4)) and
              r["selected"]==("native"if v==4 else "find"),"intent")
        a=r[r["selected"]]
        ranked=a["ranked"]
        top=ranked[0] if ranked else {}
        check(r["top"]["item"]==top.get("entity_id") and r["top"]["state"]==a["state"] and
              r["top"]["depth"]==len(top.get("path",[])) and
              all(link["frame_id"]==f["frame_id"] and link["t_ms"]==f["t_ms"] for h in ranked for link in h["links"]),
              "top or timestamp")
        path=top.get("path",[])
        output.append(dict(condition=k,clip=c,question=q["query_id"],text=q["text"],level="I"+str(v),
                    intent="caption"if v==0 else "last"if v==4 else "find",observation=task["outcome"],
                    frame=f["frame_id"],seen_ms=f["t_ms"],query_ms=q["at_ms"],state=a["state"],
                    native_state=r["native"]["state"],returned=int(bool(ranked)),candidates=len(ranked),
                    first=top.get("entity_id","-"),label=single_line(top.get("name","-")),
                    depth=len(path),path=json.dumps(path,ensure_ascii=False,separators=(",",":")),
                    issues="|".join(top.get("issues",[]))or "-",source_row=pos))
    groups=grouped(output,["condition","level"])
    check(len(groups)==50 and all(unique(g,"question").keys()==qmap.keys()for g in groups.values()),
          "lexical grid")
    return output


def rank_set(folder,expected,qmap):
    cfg=get(folder/"registry.json")
    receipt=get(folder/"receipt.json")
    check(receipt["name"]==folder.name and receipt["config_sha256"]==fingerprint(cfg),"rank registry")
    for name in ("registry.json","groups.jsonl.gz","ranks.jsonl.gz","plan.json.gz","vectors.npz",
                 "observations.jsonl.gz"):
        check(sha((folder/name).read_bytes())==receipt["files"][name],"changed "+name)
    p=cfg["provenance"]
    frames=unique(p["frames"].values(),"clip_id")
    check(p["dataset"]=="ego" and p["source"]==SOURCE and p["catalog_count"]==sum(p["expected"].values())==915
          and not cfg["ground_truth"]and not p["complete_set"]and len(frames)==8 and
          unique(p["questions"],"query_id")==qmap and set(p["conditions"])==expected,"wrong pilot")
    evidence=read_rows(folder,"observations")
    groups=read_rows(folder,"groups")
    index={(g["info"]["condition"],g["info"]["clip"]):g for g in groups}
    check(fingerprint(groups)==cfg["groups"]and fingerprint(evidence)==cfg["evidence"]and
          len(groups)==len(index)==len(evidence)==8*len(expected),"ranking evidence")
    observations=unique(evidence,"condition","frame_id")
    ranks=read_rows(folder,"ranks")
    check(len(ranks)==receipt["rows"]==160*len(expected) and {r["condition"]for r in ranks}==expected,
          "ranking scope")
    mapping=unique(ranks,"condition","id","level")
    values=[]
    for n,r in enumerate(ranks,1):
        k,c=r["condition"],r["clip"]
        frame=frames[c,]
        o=observations[k,frame["frame_id"]]
        for method in RANKERS:
            row=rank_row(r,index[k,c],o,qmap[r["id"],],frame,method,folder.name,n)
            values.append(row)
    return frames,mapping,values


def joined(rows,lexical):
    index=unique(lexical,"condition","question","level")
    combined=0
    for r in rows:
        if r["condition"]not in BASE or r["ranker"]!="lexical":
            continue
        a=index[r["condition"],r["question"],r["level"]]
        check(all(a[f]==r[f]for f in ("text","frame","seen_ms","query_ms","clip","intent","observation",
                                      "native_state","returned"))and
              a["first"]==r["top_entity"] and a["candidates"]==r["ranked"] and a["state"]==r["lexical_state"],
              "lexical disagreement")
        combined+=1
    check(combined==1920,"expected exactly 12 × 80 × 2 matches")


def overlap(prior,current):
    for key,a in sorted(prior.items()):
        b=current[key]
        check(all(a[k]==b[k] for k in a if k not in ("e5","siglip"))and a.keys()==b.keys(),
              "DINO rank or candidate drift")
        result=dict(condition=key[0],question=key[1],level=key[2],matching_orders=4)
        for name in ("e5","siglip"):
            errors=[abs(x-y)for x,y in zip(a[name],b[name],strict=True)]
            result[name+"_max_diff"]=max(errors,default=0.)
            result[name+"_values"]=len(errors)
        yield result


def pairs(rows):
    by=grouped(rows,["level","ranker","condition"])
    indices={k:unique(o,"question")for k,o in by.items()}
    for level in ("I2","I4"):
        for method in RANKERS:
            for left,right in combinations(sorted(BASE|JOIN),2):
                a,b=(indices[level,method,k]for k in (left,right))
                check(len(a)==80 and a.keys()==b.keys(),"mismatched questions")
                count=Counter()
                changed=0
                for q,l in a.items():
                    r=b[q]
                    check(all(l[x]==r[x] for x in ("frame","query_ms","seen_ms","text","clip")),"different input")
                    count[l["returned"],r["returned"]]+=1
                    # Node ids can be reused between methods. Compare displayed labels only.
                    if l["returned"] and r["returned"]:
                        changed+=int(l["label"]!=r["label"])
                yield dict(left=left,right=right,level=level,ranker=method,questions=80,
                           both=count[1,1],left_only=count[1,0],right_only=count[0,1],neither=count[0,0],
                           first_label_changed=changed)


def tables():
    qs=questions()
    old,prior,_=rank_set(OLD,DINO,qs)
    frames,current,rows=rank_set(NEW,BASE|JOIN,qs)
    check(old==frames,"different pilot inputs")
    lexical=lex_lookup(frames,qs)
    joined(rows,lexical)
    check(len(unique(rows,"level","condition","ranker","question"))==10240,"duplicate ranking")
    return {"lexical.tsv.gz":tsv(lexical),"by-question.tsv.gz":tsv(rows),
            "methods.tsv":tsv(summarize(rows,clips=8)),"pairs.tsv":tsv(list(pairs(rows))),
            "overlap.tsv":tsv(list(overlap(prior,current)))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    write_or_verify(DEST,tables(),a.save)


if __name__=="__main__":
    main()
