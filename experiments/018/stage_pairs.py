"""Compare the same registered images on Qwen and Gemma, with two finalized graph records each."""
from collections import defaultdict
import csv
import gzip
import io
import json
from statistics import median

from capture import HERE,RECORDS,require,read

def inputs(folder,num,model):
    records=defaultdict(dict)
    calls=defaultdict(list)
    with gzip.open(folder/f"graphs-{num:04d}.jsonl.gz","rt",encoding="utf8") as f:
        for x in map(json.loads,f):
            arm=x["condition"].split("-")[-1]
            require(arm in ("local","global") and x["condition"]==f"R1-{model}-staged-{arm}" and
                    arm not in records[x["id"]],"graph identity")
            records[x["id"]][arm]=x
    with gzip.open(folder/f"calls-{num:04d}.tsv.gz","rt",encoding="utf8") as f:
        for x in csv.DictReader(f,delimiter="\t"):
            require(x["model"]==model,"wrong model")
            calls[x["frame"]].append(x)
    return {k:(v,calls[k]) for k,v in records.items() if len(v)==2}

def paired(data):
    for key in sorted(data["Q"].keys() & data["G"].keys()):
        refs={(g["frame_id"],g["sha256"],g["clip_id"],g["t_ms"])
              for m in "QG" for g in data[m][key][0].values()}
        require(len(refs)==1 and all(data[m][key][1] for m in "QG"),"different source or missing calls")
        for m in "QG":
            graphs,calls=data[m][key]
            capped=[x for x in calls if x["generated_tokens"]=="4096"]
            seconds=lambda items:sum(float(x["duration_s"]) for x in items)
            yield dict(model=m,frame=key,sha256=next(iter(refs))[1],calls=len(calls),
                       request_s=seconds(calls),limit_calls=len(capped),limit_s=seconds(capped),
                       periodic=sum(int(x["repeat_period_at_limit"])>0 for x in capped),
                       tokens=sum(int(x["generated_tokens"] or 0) for x in calls),
                       generation_s=sum(float(x["predicted_ms"] or 0) for x in calls)/1000,
                       ok=sum(x["outcome"]=="ok" for x in graphs.values()),
                       nonempty=sum(x["outcome"]=="ok" and bool(x["nodes"]) for x in graphs.values()))

def table(write=False):
    groups=defaultdict(dict)
    # Each continuation ZIP includes its predecessor. Take the last verified archive for each job.
    with (HERE/"stage-times.tsv").open(encoding="utf8") as f:
        for x in csv.DictReader(f,delimiter="\t"):
            folder=RECORDS/x["run"]
            num=int(x["number"])
            ds,clip,part,model=read(folder/f"stage-{num:04d}.json")["args"]
            require(model==x["model"],"model identity")
            groups[ds,clip,part][model]=(folder,num)
    detail=[]
    total=[]
    for (ds,clip,part),arms in sorted(groups.items()):
        if set(arms)!={"Q","G"}:continue
        data={m:inputs(*arms[m],m) for m in "QG"}
        matched=list(paired(data))
        if not matched:continue
        for m,(folder,n) in sorted(arms.items()):
            rows=[r for r in matched if r["model"]==m]
            label=dict(dataset=ds,clip=clip,part=part,number=n,run=folder.name)
            detail.extend(dict(**label,**r) for r in rows)
            sums={k:sum(r[k] for r in rows) for k in ("calls","request_s","limit_calls","limit_s",
                  "periodic","tokens","generation_s","ok","nonempty")}
            total.append(dict(**label,model=m,frames=len(rows),**sums,
                              mean_s=sums["request_s"]/len(rows),median_s=median(r["request_s"] for r in rows),
                              at_limit_pct=100*sums["limit_s"]/sums["request_s"],
                              tok_s=sums["tokens"]/sums["generation_s"] if sums["generation_s"] else "-"))
    for name,rows in [("staged-frames",detail),("staged-timing",total)]:
        out=HERE/"paired"/(name+".tsv")
        require(rows,"no matching staged frames")
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
        w.writeheader()
        for row in rows:w.writerow({k:round(v,4) if isinstance(v,float) else v for k,v in row.items()})
        content=buf.getvalue().encode()
        if write:out.write_bytes(content)
        require(out.read_bytes()==content,"stale "+name)
    return total

if __name__=="__main__":
    for x in table():
        print(x["clip"],x["model"],x["frames"],"frames",round(x["mean_s"],2),"s/frame")
