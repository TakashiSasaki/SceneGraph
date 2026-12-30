"""Check stability across paired K2/K4 frames and identical questions, without ground-truth claims."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
import math
from capture import HERE, ROOT, RECORDS, read, require, sha

EXP=ROOT/"experiments/016"
ARMS=("R2-D","R2-geo")

def overlap(a,b):
    def area(x):return max(0,x[2]-x[0])*max(0,x[3]-x[1])
    inter=area((max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])))
    union=area(a)+area(b)-inter
    return inter/union if union else 0.

def cardinality(a,b,threshold):
    # Maximum cardinality bipartite matching. A detection can be used only once.
    adj=[[j for j,y in enumerate(b) if x["label"]==y["label"] and
          overlap(x["bbox"],y["bbox"])>=threshold] for x in a]
    assigned={}
    def search(i,visited):
        for j in adj[i]:
            if j in visited:continue
            visited.add(j)
            if j not in assigned or search(assigned[j],visited):
                assigned[j]=i
                return True
        return False
    return sum(search(i,set()) for i in range(len(a)))

def graph(ds,run,h):
    require(run.replace("-","").replace("_","").isalnum(),"invalid run")
    raw=gzip.decompress((RECORDS/"graphs"/ds/(run+".jsonl.gz")).read_bytes())
    require(sha(raw)==h,"graph pin")
    for line in raw.splitlines():
        p=json.loads(line)
        if p["condition"] in ARMS:yield p

def lookups(ds,clip,answers):
    for arm in ARMS:
        methods={r["method"]:r["answers"] for r in answers if r["arm"]==arm and r["mode"]=="independent"}
        for x,y in zip(methods["K2"],methods["K4"],strict=True):
            require((x["query_id"],x["at_ms"])==(y["query_id"],y["at_ms"]),"different question")
            t=[r["ranked"][0]["last_seen_ms"] if r["ranked"] else None for r in (x,y)]
            require(all(v is None or v<=x["at_ms"] for v in t),"future leakage")
            yield dict(dataset=ds,clip=clip,arm=arm,query=x["query_id"],at_ms=x["at_ms"],
                       state_k2=x["state"],state_k4=y["state"],top_ms_k2=t[0],top_ms_k4=t[1],
                       both=int(None not in t),same_top_ms=int(t[0]==t[1] and None not in t))

def pairs(ds):
    clips=[c["clip_id"] for c in read(EXP/(ds+"_sources.json"))["clips"]]
    frames=[]
    answers=[]
    base={}
    for c in clips:
        path=EXP/"frame_mix/reports"/c/"D"
        proof=read(path/"proof.json")
        def data(name):
            f=(path/name).read_bytes()
            require(sha(f)==proof["files"][name],"altered report")
            return json.loads(gzip.decompress(f))
        origins=data("origins.json.gz")
        answers.extend(lookups(ds,c,data("answers.json.gz")))
        for name,h in proof["source"].items():
            if not (name.endswith("-shuffle") or name.endswith("-k2-v1")):continue
            if name not in base:
                raw=list(graph(ds,name,h["predictions.jsonl"]))
                pred={r["task_id"]:r for r in raw}
                require(len(pred)==len(raw),"duplicate task")
                base[name]=(h["predictions.jsonl"],pred)
            require(base[name][0]==h["predictions.jsonl"],"graph mismatch")
        for fid in sorted(origins["True"]):
            pair=[]
            for fresh in ("False","True"):
                nodes=[]
                for arm in ARMS:
                    run,task,ref,outcome=origins[fresh][fid][arm]
                    row=base[run][1][task]
                    require(row["frame_id"]==fid and row["run_id"]==run and row["condition"]==arm and
                            row["outcome"]==outcome and row["clip_id"]==c and
                            run.endswith("-shuffle")==(fresh=="True"),"different task")
                    nodes.append(row["nodes"])
                require(nodes[0]==nodes[1],"different DINO proposals across arms")
                pair.append(row)
            x,y=pair
            require(x["sha256"]==y["sha256"] and x["t_ms"]==y["t_ms"] and
                    x["outcome"]==y["outcome"]=="ok","not two valid matched records")
            a,b=x["nodes"],y["nodes"]
            require(all(len(n["bbox"])==4 and all(math.isfinite(u) for u in n["bbox"]) for n in a+b),
                    "wrong box")
            common=sum((Counter(n["label"] for n in a)&Counter(n["label"] for n in b)).values())
            m50,m90=[cardinality(a,b,t) for t in (.5,.9)]
            require(0<=m90<=m50<=common<=min(len(a),len(b)),"match invariant")
            frames.append(dict(dataset=ds,clip=c,frame=fid,t_ms=x["t_ms"],k2=len(a),k4=len(b),
                 labels_common=common,iou50=m50,iou90=m90,same_nodes=int(a==b),
                 same_count=int(len(a)==len(b)),same_labels=int(len(a)==len(b)==common),
                 all_paired50=int(len(a)==len(b)==m50)))
    require(len(frames)==dict(tum=1185,ego=915)[ds] and len({x["frame"] for x in frames})==len(frames)
            and len(answers)==20*len(clips),"paired coverage")
    return frames,answers

def audit(ds,write=False):
    frames,answers=pairs(ds)
    for rows,kind in ((frames,"frames"),(answers,"answers")):
        out=io.StringIO()
        w=csv.DictWriter(out,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        p=HERE/"paired"/f"{ds}-{kind}.tsv"
        if write:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(out.getvalue().encode())
        require(p.read_bytes()==out.getvalue().encode(),"stale comparison "+p.name)
    counts={k:sum(x[k] for x in frames) for k in list(frames[0])[4:]}
    print(ds,len(frames),counts)
    for arm in ARMS:
        rows=[x for x in answers if x["arm"]==arm]
        print(arm,len(rows),"queries, both returned",sum(x["both"] for x in rows),"same top time",
              sum(x["same_top_ms"] for x in rows),"same state",sum(x["state_k2"]==x["state_k4"] for x in rows))

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset",choices=("tum","ego"))
    cli.add_argument("--write",action="store_true")
    a=cli.parse_args()
    audit(a.dataset,a.write)
