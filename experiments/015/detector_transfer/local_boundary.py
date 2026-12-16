"""Post-hoc H09 analysis of selected object boxes, using the stored 209 local detections only."""
import argparse
from collections import Counter
import io
from pathlib import Path
import sys

from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import boundary as b
import combinations as co
import detector as d
from sg_log import HERE, digest, packed, read, sha, stream_rows
from summary_solo import check, table
from evaluate_core import detect
from vision import crop

RUN=HERE/"runs/dev40-v1"
OUT=HERE/"detector_transfer/reports/h09"
POLICIES=("source","original","omit","clip1px","crop")


def retrieve():
    manifest=read(RUN/"manifest.json")
    tasks={}
    for t in stream_rows(RUN/"tasks.jsonl"):
        if t["event_seq"]>176290:
            break
        key=t["task_id"]
        if key.startswith(("Q/objects/","G/objects/","combo/H09/D/")) or (key.startswith("D00/") and key.count("/")==1):
            check(t["config_sha256"]==manifest["config_sha256"],"unexpected setup")
            tasks[t["task_id"]]=t
    local=[k for k in tasks if k.startswith("combo/")]
    check(len(tasks)==329 and len(local)==209,"missing H09 requests or source detections")
    files={t["response_artifact_id"] for t in tasks.values()}
    artifacts={a["artifact_id"]:a for a in stream_rows(RUN/"artifacts.jsonl") if a["artifact_id"] in files}
    data={}
    for k,t in tasks.items():
        a=artifacts[t["response_artifact_id"]]
        f=RUN/a["path"]
        check(a["attempt_id"]==t["selected_attempt_id"] and sha(f)==a["sha256"],k)
        obj=read(f)
        check(t["outcome"]==obj["outcome"]=="ok" and t["request_sha256"]==obj["request_sha256"],k)
        if k in local:
            check(digest([t["config_sha256"],read(f.with_name("input.json"))])==t["request_sha256"],k)
            check(sha(f.with_name("raw.npz"))==obj["result"]["raw_sha256"],k)
        data[k]=obj["result"]
    return manifest["config"]["sources"],tasks,data


def policy(src,wh,rule):
    if rule not in POLICIES[1:]:
        raise ValueError(rule)
    if rule!="crop":
        result=b.clean(src,"local",wh,rule,"",[])
        if rule=="original":
            b.check_original(result,src)
        return result
    w,h=wh
    rows=[]
    for x in b._ranked(src["trace"]):
        raw=[min(limit,max(0.,q)) for q,limit in zip(x["xyxy"],(w,h,w,h),strict=True)]
        box=d._normalized(raw,w,h)
        if box is not None:
            rows.append(dict(source=x["source"],bbox=box,score=x["score"],label=x["label"]))
    return d._result(rows,None)


def score(gt,nodes):
    r={}
    for h in (30,50,70):
        a=detect(gt,nodes,h/100)
        for k in ("endpoints","both"):
            r[k+str(h)]=int(a[k])
    return r


def replay():
    sources,tasks,data=retrieve()
    gt={r["id"]:r for r in stream_rows(HERE/"dataset/evaluation/dev40-annotations.jsonl")}
    check(set(gt)=={x["id"] for x in sources} and len(gt)==40,"wrong sample")
    seen,allrows,details,summary,bad=set(),[],[],[],[]
    for src in sources:
        i=src["id"]
        raw=co._read(src)
        with Image.open(io.BytesIO(raw)) as im:
            size=im.size
        def nodes(key,origin):
            return [dict(n,uid=origin+"/"+n["id"],origin=origin) for n in data[key+i]["nodes"]]
        dinos=nodes("D00/","D")
        for m in "QG":
            om=nodes(m+"/objects/","O"+m)
            local=co._unmatched(om,dinos)
            processed={}
            for x in local:
                key=co._dkey(i,m,x)
                check(key not in seen,key)
                seen.add(key)
                meta=tasks[key]["meta"]
                result=data[key]
                img,rect,_=crop(raw,[x],.20)
                check(meta["query"]==result["query"]=="a "+x["label"]+"." and x["uid"]==meta["uid"]
                      and meta["rect"]==list(rect) and digest(img)==meta["image_sha256"]==result["image_sha256"],key)
                wh=(result["width"],result["height"])
                check(wh==(rect[2]-rect[0],rect[3]-rect[1]),key)
                sel=d.select([result],[x["label"]],cap=None)
                outputs={r:policy(sel,wh,r) for r in POLICIES[1:]}
                processed[x["uid"]]=outputs,rect
                errors=[]
                for y in b._ranked(sel["trace"]):
                    if y["bbox"] is None:
                        _,px=b.corrected(y["xyxy"],*wh,"original")
                        errors.append(px)
                        bad.append(dict(task=key,rank=y["rank"],pixel=y["xyxy"],size=wh,max_error_px=px))
                check(bool(errors)==(sel["status"]!="ok"),key)
                updated={}
                for r,item in outputs.items():
                    if item["status"]!="ok":
                        updated[r]="-"
                    else:
                        z,_=co._local_candidate(x,item["nodes"],rect,size,"D")
                        updated[r]=int(z["bbox"]!=x["bbox"])
                details.append(dict(task=key,attempt=tasks[key]["selected_attempt_id"],model=m,id=i,
                        label=x["label"],invalid_boxes=len(errors),max_error_px=max(errors,default=0),
                        **updated))
            base=score(gt[i],om)
            for r in POLICIES:
                out=[]
                for x in om:
                    if r=="source" or x["uid"] not in processed:
                        out.append(x)
                        continue
                    choices,rect=processed[x["uid"]]
                    item=choices[r]
                    if item["status"]=="ok":
                        out.append(co._local_candidate(x,item["nodes"],rect,size,"D")[0])
                ok=int(len(out)==len(om))
                if not ok:
                    out=[]
                s=score(gt[i],out)
                changed=sum(x["bbox"]!=y["bbox"] for x,y in zip(om,out)) if ok else 0
                allrows.append(dict(model=m,policy=r,id=i,group=gt[i]["group"],requests=len(local),
                        valid=ok,changed=changed,changed_images=int(changed>0),**s,
                        gained=int(s["both50"]>base["both50"]),lost=int(s["both50"]<base["both50"]),
                        candidates_hash=digest(out)))
    check(seen=={k for k in tasks if k.startswith("combo/")},"unvisited queries")
    for m in "QG":
        for r in POLICIES:
            chunk=[t for t in allrows if t["model"]==m and t["policy"]==r]
            check(len(chunk)==40,"missing photo")
            stats=Counter()
            for t in chunk:
                stats.update({k:v for k,v in t.items() if isinstance(v,int)})
            summary.append(dict(model=m,policy=r,**stats))
    return {"summary.tsv":table(summary),"images.tsv":table(allrows),"queries.tsv":table(details),
            "invalid.jsonl":b"".join(packed(z)+b"\n" for z in bad)}


def verify_graphs():
    import csv
    report=read(HERE/"measurements/dev40-v1-extras.json")
    check(report["complete"] and report["run_id"]=="dev40-v1","not the completed cohort")
    with (OUT/"images.tsv").open(encoding="utf8") as f:
        ref={(t["model"],t["id"]):t for t in csv.DictReader(f,delimiter="\t") if t["policy"]=="original"}
    nodes={}
    for t in stream_rows(RUN/"tasks.jsonl"):
        if t["task_id"].startswith(("graph/H09-Q-D/","graph/H09-G-D/")):
            nodes[t["condition_id"].split("-")[1],t["unit_id"]]=t
    check(len(ref)==80 and ref.keys()==nodes.keys(),"missing graphs")
    for m in "QG":
        for x in report["first"]["rows"][f"H09-{m}-D"]:
            i=x["id"]
            t=nodes[m,i]
            y=ref[m,i]
            check((t["state"]=="upstream_failed")== (y["valid"]=="0"),i)
            if y["valid"]=="1":
                a=t["selected_attempt_id"]
                pred=read(RUN/"raw"/a[:2]/a/"output.json")["result"]["nodes"]
                check(digest(pred)==y["candidates_hash"],"different candidates "+i)
            check(int(x["both"])==int(y["both50"]) and int(x["endpoints"])==int(y["endpoints50"]),i)
    print("80 original H09 comparisons match")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--check-graphs",action="store_true")
    a=p.parse_args()
    for name,content in replay().items():
        f=OUT/name
        if a.save and not f.exists():
            OUT.mkdir(parents=True,exist_ok=True)
            with f.open("xb") as s:
                s.write(content)
        check(f.read_bytes()==content,"unexpected change "+name)
    print(sha(OUT/"summary.tsv"))
    if a.check_graphs:
        verify_graphs()
