"""Compare rankings on one box sequence, matching the observations of each search."""
import argparse
from collections import Counter
from itertools import combinations

import box_history as box
import cut_metrics as cut
import ego_lookup as ego
from tum_lookup import check,unique,read_rows,sha,tsv,write_or_verify,single_line


def lexical(folder,conditions):
    blocks=read_rows(folder,"indexes")
    spec=ego.get(folder/"summary.json")["spec"]
    ref,frames,_,_=box.inputs()
    qmap=unique(ref["questions"],"query_id")
    names=("K0","K1","K2","K4")
    numbers={"K0":19,"K1":45,"K2":60,"K4":60}
    check(spec["subset"]==box.CLIP and spec["run"]==box.SOURCE and spec["images"]==60 and
          set(spec["conditions"])==set(conditions) and tuple(spec["samples"])==names and
          len(blocks)==spec["partitions"]==len(conditions)*4 and
          spec["index_sha256"]==ego.fingerprint(blocks),"wrong registered indexes")
    bmap=unique(blocks,"sample","condition")
    out=[]
    for c in sorted(conditions):
        for sample in names:
            b=bmap[sample,c]
            chosen=[f for f in frames if sample in f["selected"]]
            if sample=="K4":
                chosen.sort(key=lambda x:x["k4_order"])
            check([x["frame_id"]for x in b["tasks"]]==[x["frame_id"]for x in chosen] and
                  sum(b["outcomes"].values())==len(chosen)==numbers[sample] and
                  b["tracking"]==("independent" if sample=="K4" else "features"),"sampling or tracking")
            records=b["index"]["entities"]
            events=sum(map(len,records.values()))
            linked=sum(bool(x.get("accepted")) for x in b["associations"])
            if sample=="K4":
                check(not linked and events==len(records) and
                      len(b["associations"])==b["problems"].get("multiple_parents",0) and
                      all(set(x)=={"frame_id","local_id","conflicts"} and len(x["conflicts"])>1
                          for x in b["associations"]),"K4 association")
            out.append(dict(sample=sample,condition=c,frames=len(chosen),tracking=b["tracking"],
                            usable=b["outcomes"].get("ok",0),events=events,tracks=len(records),accepted=linked,
                            index_sha256=ego.fingerprint(b)))
    results=read_rows(folder,"questions")
    questions=[]
    for pos,a in enumerate(results,1):
        c,s,t=a["condition"],a["sample"],a["level"]
        b=bmap[s,c]
        question=a["question"]["query_id"]
        ans=a[a["selected"]]
        top=a["top"]
        line=ans["ranked"]
        identity=[r["entity_id"]for r in line]
        first=line[0] if line else {}
        check(a["clip"]==box.CLIP and a["question"]==qmap[question,] and
              t in ((0,)if c in ego.CAPTIONS else (1,2,3,4)) and
              a["selected"]==("native"if t==4 else "find") and len(identity)==len(set(identity)) and
              ans["index_id"]==b["index"]["index_id"] and top["item"]==first.get("entity_id") and
              top["seen"]==first.get("last_seen_ms") and top["state"]==ans["state"],"question evidence")
        check(t not in (1,2,3) or a["native"]["state"]=="unsupported","invalid last-seen request")
        allowed={x["frame_id"]:x["t_ms"]for x in b["tasks"]}
        check(all(z["frame_id"]in allowed and z["t_ms"]==allowed[z["frame_id"]]<=box.prior.DUE
                  for hit in line for z in hit["links"]),"citation outside selected frames")
        questions.append(dict(condition=c,sample=s,level="I"+str(t),question=question,
            text=single_line(a["question"]["text"]),intent="last" if t==4 else "find",
            state=top["state"],native_state=a["native"]["state"],returned=int(bool(first)),
            count=len(identity),entity=top["item"] or "-",name=single_line(first.get("name","-")),
            seen_ms=top["seen"] if line else "-",depth=top["depth"],cited="|".join(top["cited"])or "-",
            ordered_entities_sha256=ego.fingerprint(identity),line=pos))
    check(len(unique(questions,"condition","sample","level","question"))==spec["rows"]==
          sum(1 if c in ego.CAPTIONS else 4 for c in conditions)*40,"lexical coverage")
    return out,questions


def ranks(folder,conditions):
    registered=ego.get(folder/"registry.json")
    r=ego.get(folder/"receipt.json")
    for filename in ("registry.json","plan.json.gz","groups.jsonl.gz","observations.jsonl.gz","vectors.npz","ranks.jsonl.gz"):
        check(sha((folder/filename).read_bytes())==r["files"][filename],"rank report changed "+filename)
    spec=registered["provenance"]
    ref,frames,sources,_=box.inputs()
    observed=read_rows(folder,"observations")
    groups=read_rows(folder,"groups")
    check(r["name"]==folder.name and r["config_sha256"]==ego.fingerprint(registered)
          and spec["source"]==box.SOURCE and spec["expected"]=={box.CLIP:60} and
          spec["frames"]=={x["id"]:x for x in sources} and spec["questions"]==sorted(ref["questions"],key=lambda x:x["query_id"])
          and not registered["ground_truth"] and set(spec["conditions"])==conditions and
          ego.fingerprint(groups)==registered["groups"] and ego.fingerprint(observed)==registered["evidence"],
          "ranking inputs changed")
    table={g["info"]["condition"]:g for g in groups}
    check(len(observed)==len(conditions)*60 and set(table)==conditions and len(table)==len(groups),
          "ranking coverage")
    om=unique(observed,"condition","frame_id")
    ids=[v["frame_id"]for v in frames]
    for k,g in table.items():
        info=g["info"]
        check(info["retained_frames"]==ids and info["expected_k2"]==info["source_frames"]==60 and
              info["at_ms"]==box.prior.DUE and info["pool_sha256"]==ego.fingerprint(g["regions"]),"changed frame set")
        check(all(om[k,f]["source_run"]==box.SOURCE for f in ids) and
              all(om[k,o["frame_id"]]["outcome"]=="ok" for o in g["regions"]),"unavailable candidate")
    raw=read_rows(folder,"ranks")
    check(r["rows"]==len(raw)==len(conditions)*20,"incorrect rank count")
    job=dict(dataset="ego",clip=box.CLIP,quarter=4,at_ms=box.prior.DUE,questions=unique(ref["questions"],"query_id"),end=ids)
    answers=[]
    for pos,a in enumerate(raw,1):
        k=a["condition"]
        group=table[k]
        for m in cut.METHODS:
            row=cut.top(a,group,job,"end",m,folder.name,conditions=conditions)
            row["name"]=single_line(row["name"])
            regions=group["regions"]
            ids_ranked=[regions[i]["entity"]for i in a["orders"][m]]
            hits=[regions[i] for i in a["orders"][m]]
            row.update(entity=ids_ranked[0] if hits else "-",ordered_entities_sha256=ego.fingerprint(ids_ranked),
                       previous=hits[0]["previous"] or "-" if hits else "-",line=pos)
            answers.append(row)
    check(len(unique(answers,"condition","level","question","ranker"))==len(conditions)*80,"duplicate ranks")
    return answers,unique(raw,"condition","level","id")


def align(answers,lex,coverage):
    lookup=unique([r for r in lex if r["sample"]=="K2"],"condition","level","question")
    counter=0
    for row in answers:
        if row["ranker"]!="lexical" or row["condition"] not in ego.BASE:
            continue
        key=tuple(row[k]for k in ("condition","level","question"))
        before=lookup[key]
        check(all(row[k]==before[k]for k in ("text","returned","seen_ms","entity","ordered_entities_sha256"))
              and row["lexical_state"]==before["state"]and row["candidates"]==before["count"],
              "lexical orders differ "+str(key))
        counter+=1
    check(counter==coverage*20,"missing lexical pairs")
    return counter


def checks(previous,new):
    check(len(previous)==40 and previous.keys()<=new.keys(),"detector coverage")
    for (c,level,question),a in sorted(previous.items()):
        b=new[c,level,question]
        check(all(a[k]==b[k] for k in ("pool","clip","query","lexical","at_ms","condition","level")),
              "detector candidates or request changed")
        for method in cut.METHODS:
            va,vb=a["orders"][method],b["orders"][method]
            check(set(va)==set(vb),"candidate drift")
            yield dict(condition=c,level=level,question=question,ranker=method,
                       same_order=int(va==vb),same_top=int(va[:1]==vb[:1]),
                       same_scores=int(method=="lexical" or a[method]==b[method]))


def summary(data):
    for c in sorted({r["condition"]for r in data}):
        for level in ("I2","I4"):
            for ranker in cut.METHODS:
                jobs=[r for r in data if (r["condition"],r["level"],r["ranker"])==(c,level,ranker)]
                check(len(unique(jobs,"question"))==10,"rank coverage")
                selected=[x for x in jobs if x["returned"]]
                yield dict(condition=c,level=level,ranker=ranker,queries=10,pool=jobs[0]["pool"],
                           returned=len(selected),lexical=sum(x["literal"]for x in jobs),
                           lexical_top=sum(x["lexical_top"]for x in selected),
                           outside_lexical_top=sum(not x["lexical_top"]for x in selected),
                           tied=sum(x["tied"]>1 for x in selected),with_previous=sum(x["previous"]!="-"for x in selected),
                           with_path=sum(x["depth"]>0 for x in selected) if level=="I4"else "-")


def pairs(data):
    index=unique(data,"condition","level","ranker","question")
    for l,r in combinations(sorted({row["condition"]for row in data}),2):
        for level in ("I2","I4"):
            for m in cut.METHODS:
                counts=Counter()
                for q in sorted({x["question"]for x in data}):
                    a,b=index[l,level,m,q],index[r,level,m,q]
                    if a["returned"] and b["returned"]:
                        counts["both"]+=1
                        counts["later"]+=b["seen_ms"]>a["seen_ms"]
                        counts["earlier"]+=b["seen_ms"]<a["seen_ms"]
                        counts["same_frame"]+=a["frame"]==b["frame"]
                        counts["same_name"]+=a["name"]==b["name"]
                        counts["same_bbox_frame"]+=a["frame"]==b["frame"] and a["bbox"]==b["bbox"]
                    else:
                        counts["left_only" if a["returned"] else "right_only" if b["returned"]else "neither"]+=1
                check(counts["later"]+counts["earlier"]+counts["same_frame"]==counts["both"],"different clocks")
                yield dict(left=l,right=r,level=level,ranker=m,
                           **{k:counts[k]for k in ("both","left_only","right_only","neither","later","earlier",
                                                     "same_frame","same_name","same_bbox_frame")})


def tables():
    old_indexes,old_queries=lexical(LEX_OLD,set(box.DINO))
    old_rows,old=ranks(box.BASELINE,set(box.DINO))
    align(old_rows,old_queries,2)
    indexes,lex=lexical(box.LEX,ego.BASE|ego.CAPTIONS)
    data,now=ranks(box.NOW,ego.BASE|ego.JOIN)
    align(data,lex,12)
    check(all(r in indexes for r in old_indexes),"different detector indexes")
    direct=[r for r in lex if r["condition"] in box.DINO]
    check([{k:v for k,v in r.items()if k!="line"} for r in direct]==
          [{k:v for k,v in r.items()if k!="line"} for r in old_queries],"different lexical answers")
    lookup=unique([r for r in lex if r["sample"]=="K2" and r["level"] in ("I0","I4")],"condition","question")
    for r in box.collect(read_rows(box.DEST,"predictions"))[1]:
        if r["selection"]=="all" and r["condition"] in ego.BASE|ego.CAPTIONS:
            answer=lookup.pop((r["condition"],r["question"]))
            check(r["state"]==answer["state"] and r["top"]==answer["entity"] and r["seen_ms"]==answer["seen_ms"]
                  and r["depth"]==answer["depth"],"different retained-frame answer")
    check(not lookup,"missing retained-frame answer")
    return {"indexes.tsv":tsv(indexes),"lexical.tsv.gz":tsv(lex),"orders.tsv.gz":tsv(data),
            "ranking.tsv":tsv(list(summary(data))),"pairs.tsv":tsv(list(pairs(data))),
            "repeated-orders.tsv":tsv(list(checks(old,now)))}


LEX_OLD=box.LEX.with_name("box-d-v1")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--detector",action="store_true")
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    if opts.detector:
        check(not opts.save,"control only")
        _,lex=lexical(LEX_OLD,set(box.DINO))
        data,old=ranks(box.BASELINE,set(box.DINO))
        print("matched",align(data,lex,2),"lexical rankings")
        print(tsv(list(summary(data))).decode())
    else:
        write_or_verify(box.DEST,tables(),opts.save)
