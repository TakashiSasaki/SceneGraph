"""Reconcile review responses and describe overlap of proposed boxes without scoring correctness."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import unicodedata

from tum_lookup import DEST, EX, check, read_rows, sha, tsv, unique, write_or_verify

P = EX/"stage_audit/reports/tum"


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())


def iou(a,b):
    width=min(a[2],b[2])-max(a[0],b[0])
    height=min(a[3],b[3])-max(a[1],b[1])
    if width<=0 or height<=0:
        return 0.
    area=width*height
    denominator=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-area
    return area/denominator


def geometry(frame):
    nodes=frame["nodes"]
    names=[normalized(n["label"]) for n in nodes]
    index=unique(nodes,"id")
    parents=defaultdict(set)
    for e in frame["edges"]:
        a,b=e["subject_id"],e["object_id"]
        check((a,) in index and (b,) in index,"unmatched relation")
        parents[a].add(b)
    for n in nodes:
        a,b,c,d=n["bbox"]
        check(0<=a<c<=1 and 0<=b<d<=1,"box dimensions")
    touched=set()
    close=set()
    diff=set()
    near={}
    pair=0
    for i,j in combinations(range(len(nodes)),2):
        ratio=iou(nodes[i]["bbox"],nodes[j]["bbox"])
        if ratio<0.5:
            continue
        touched.update((i,j))
        if ratio>=0.85:
            close.update((i,j))
            pair+=1
            if names[i]!=names[j]:
                diff.update((i,j))
        for a,b in ((i,j),(j,i)):
            if a not in near or near[a][0]<ratio:
                near[a]=(ratio,b)
    stats=dict(labels=len(set(names)),children=len(parents),
               multiple_parents=sum(len(p)>1 for p in parents.values()),
               overlap50=len(touched),overlap85=len(close),different85=len(diff),pairs85=pair)
    detail=[]
    for i,(ratio,j) in sorted(near.items()):
        n,m=nodes[i],nodes[j]
        detail.append(dict(node=n["id"],name=n["label"],neighbor=m["id"],other=m["label"],
                           iou=f"{ratio:.8f}",same_label=int(names[i]==names[j]),
                           any85=int(i in close),other_label85=int(i in diff),
                           box=json.dumps(n["bbox"],separators=(",",":")),
                           other_box=json.dumps(m["bbox"],separators=(",",":"))))
    return stats,detail


def inspect(tasks, observations):
    for line,t in enumerate(tasks,1):
        if t["stage"]!="review":
            continue
        run=t["run"]
        check(run in ("tum-staged-Q-v2","tum-staged-G-v2") and t["state"]=="finished","review id")
        mode,phase,group,frame=t["task"].split("/")
        check(mode in ("r1-global","r1-local") and phase=="review" and frame==t["id"], "review key")
        condition="R1-"+run.split("-")[2]+"-staged-"+mode.split("-")[1]
        old=observations[(condition+"-relations",frame)]
        current=observations[(condition,frame)]
        aid=t["attempt"]
        check(len(aid)==32 and all(c in "0123456789abcdef" for c in aid), "review attempt")
        prefix="raw/"+aid[:2]+"/"+aid+"/"
        check(t["source_ref"]==prefix+"output.json","wrong output")
        directory=EX/"runs"/run/prefix
        stored={}
        for file in ("input.json","response.bin","output.json"):
            data=(directory/file).read_bytes()
            check(sha(data)==t["files"][file],"changed "+file)
            stored[file]=json.loads(data)
        response=stored["response.bin"]["choices"][0]
        result=stored["output.json"]["result"]
        text=response["message"]["content"]
        check(text==result["text"] and response["finish_reason"]==result["finish_reason"]
              and t["outcome"]==stored["output.json"]["outcome"]=="ok", "review text")
        parsed=json.loads(text)
        def edge_set(rows):
            return Counter(json.dumps(v,sort_keys=True) for v in rows)
        check(len(parsed["nodes"])==len(result["nodes"])==t["nodes"] and
              len(result["edges"])==t["edges"] and
              edge_set(parsed["edges"])==edge_set(result["edges"]+result["issues"]), "response accounting")
        yield dict(run=run,condition=condition,image=frame,group=group,stage_status=old["outcome"],
                   final_status=current["outcome"],review=t["outcome"],raw_nodes=len(parsed["nodes"]),
                   raw_edges=len(parsed["edges"]),empty=int(not parsed["edges"] and not parsed["nodes"]),
                   kept_edges=t["edges"],excluded_edges=len(result["issues"]),stop=response["finish_reason"],tokens=t["tokens"],attempt=aid,task_line=line,
                   response=prefix+"response.bin",response_sha256=t["files"]["response.bin"])


def tables():
    audit=json.loads((P/"audit.json").read_bytes())
    for f in ("tasks.jsonl.gz","observations.jsonl.gz"):
        check(sha((P/f).read_bytes())==audit["files"][f],"stage record "+f)
    raw=read_rows(P,"observations")
    by=unique(raw,"condition","id")
    check(len(raw)==144 and len({r["id"]for r in raw})==6,"six TUM images")
    tasks=read_rows(P,"tasks")
    checks=list(inspect(tasks,by))
    by_review=defaultdict(list)
    for r in checks:
        by_review[r["condition"],r["image"]].append(r)
    stats,details,reviews=[],[],[]
    seen=set()
    for i,r in enumerate(raw,1):
        if r["level"]=="reading":
            continue
        condition,image=r["condition"],r["id"]
        check(r["outcome"]=="ok" or (not r["nodes"] and not r["edges"]), "mixed partial output")
        key=dict(condition=condition,image=image,level=r["level"],observation_line=i)
        measures,neighbors=geometry(r)
        stats.append(dict(**key,status=r["outcome"],nodes=len(r["nodes"]),edges=len(r["edges"]),
                          excluded=r.get("partial_nodes",0),**measures))
        details.extend(dict(**key,**pair) for pair in neighbors)
        if r["level"]=="final" and condition.startswith("R1-"):
            pre=by[condition+"-relations",image]
            check(pre["sha256"]==r["sha256"] and pre["level"]=="relations","frame mismatch")
            group=by_review[(condition,image)]
            seen.add((condition,image))
            reviews.append(dict(**key,previous=pre["outcome"],current=r["outcome"],
                 both_ok=int(pre["outcome"]==r["outcome"]=="ok"),groups=len(group),
                 empty_replies=sum(v["empty"]for v in group),before=len(pre["nodes"]),after=len(r["nodes"]),
                 edges_before=len(pre["edges"]),edges_after=len(r["edges"])))
    check(len(stats)==120 and len(reviews)==24 and set(by_review)==seen and len(checks)==64, "scope")
    for name,state in audit["states"].items():
        if state["level"]=="reading":
            continue
        parts=[r for r in stats if r["condition"]==name]
        check(len(parts)==6 and Counter(r["status"] for r in parts)==state["outcomes"] and
              all(sum(r[k] for r in parts)==state[k] for k in ("nodes","edges")) and
              sum(r["excluded"]for r in parts)==state["excluded_partial"],"condition "+name)
    return {"frames.tsv":tsv(stats),"neighbors.tsv.gz":tsv(details),
            "reviews.tsv":tsv(reviews),"review-responses.tsv":tsv(checks)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    write_or_verify(DEST,tables(),args.save)
