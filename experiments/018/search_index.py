"""K2 question-level index for paired comparisons across recorded recognition methods."""
import csv
import gzip
import io
import json
from collections import Counter,defaultdict
from capture import HERE,ROOT,require

BASE=ROOT/"experiments/016"

def reports(jobs):
    for num,command in sorted(jobs.items()):
        args=command.split()
        if args[-1]!="--save":continue
        direct=args[0]=="016/frame_one/assess.py" and args[3]=="base"
        detector=args[0]=="016/frame_mix/lookup.py" and args[3]=="D"
        if not (direct or detector):continue
        require(jobs.get(num+1)==" ".join(args[:-1]),"missing replay")
        ds,clip=args[1:3]
        if direct:
            arm="R1-"+args[4]
            if "--kind" in args:arm+="-"+args[args.index("--kind")+1]
            folder=BASE/"frame_one/reports"/clip/arm/"base"
        else:
            folder=BASE/"frame_mix/reports"/clip/"D"
        require(folder.resolve().is_relative_to(BASE),"unexpected report location")
        packets=json.loads(gzip.decompress((folder/"answers.json.gz").read_bytes()))
        with (folder/"metrics.tsv").open(encoding="utf-8-sig",newline="") as f:
            metrics=list(csv.DictReader(f,delimiter="\t"))
        for row in metrics:
            if row["method"]!="K2":continue
            mode=row["association"]
            if detector:
                arm=row["arm"]
                answers,=[x["answers"] for x in packets if
                          (x["arm"],x["method"],x["mode"])==(arm,"K2",mode)]
            else:answers=packets["K2/"+mode]
            yield num,ds,clip,arm,mode,folder,row,answers

def index(jobs):
    rows=[]
    queries={}
    for ds in ("ego","tum"):
        with (BASE/"queries"/(ds+".jsonl")).open(encoding="utf8") as f:
            for q in map(json.loads,f):
                key=ds,q["segment"],q["query_id"]
                require(key not in queries,"duplicate question")
                queries[key]=q
    seen=set()
    frames={}
    for num,ds,clip,arm,mode,folder,metrics,answers in reports(jobs):
        require(mode in ("features","independent"),"unknown association")
        require(len(answers)==10 and sum(bool(a["ranked"]) for a in answers)==int(metrics["returned"])
                and sum(a["state"]=="ambiguous" for a in answers)==int(metrics["ambiguous"]),
                "query totals differ")
        require(frames.setdefault((ds,clip),metrics["frames"])==metrics["frames"],"K2 size mismatch")
        source=(folder/"answers.json.gz").relative_to(ROOT).as_posix()
        for a in answers:
            qid=a["query_id"]
            q=queries[ds,clip,qid]
            key=ds,clip,qid,mode,arm
            require(key not in seen and a["at_ms"]==q["at_ms"] and
                    all(x["last_seen_ms"]<=q["at_ms"] for x in a["ranked"]),"duplicate or wrong cutoff")
            seen.add(key)
            first=a["ranked"][0] if a["ranked"] else None
            rows.append(dict(dataset=ds,clip=clip,query_id=qid,question=q["text"],at_ms=q["at_ms"],
                 association=mode,arm=arm,state=a["state"],candidates=len(a["ranked"]),
                 top_last_seen_ms=first["last_seen_ms"] if first else "-",
                 top_path_depth=len(first["path"]) if first else "-",
                 top_issues=",".join(first["issues"]) if first and first["issues"] else "-",
                 top_entity=first["entity_id"] if first else "-",level=a["level"],
                 save_job=num,replay_job=num+1,source=source))
    keys=("dataset","clip","query_id","association","arm")
    return sorted(rows,key=lambda r:tuple(r[k] for k in keys))

def overlap(rows):
    """Count candidate availability for matched questions, never treat missing methods as misses."""
    groups=defaultdict(lambda:defaultdict(dict))
    for r in rows:
        dest=groups[r["dataset"],r["clip"],r["association"]][r["arm"]]
        key=(r["query_id"],r["at_ms"],r["question"])
        require(key not in dest,"duplicate comparison")
        dest[key]=int(r["candidates"])>0
    for (ds,clip,mode),arms in sorted(groups.items()):
        if "R2-D" not in arms:continue
        d=arms["R2-D"]
        for method,v in sorted(arms.items()):
            if not method.startswith("R1-"):continue
            require(d.keys()==v.keys() and len(d)==10,"different questions or cutoffs")
            c=Counter((d[k],v[k]) for k in d)
            yield dict(dataset=ds,clip=clip,association=mode,arm=method,questions=len(d),
                       both=c[True,True],dino_only=c[True,False],vlm_only=c[False,True],
                       neither=c[False,False],either=len(d)-c[False,False])

def save(rows,name,write):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    out=HERE/"paired"/name
    data=buf.getvalue().encode()
    if write:out.write_bytes(data)
    require(out.read_bytes()==data,"changed K2 search table "+name)

def table(jobs,write=False):
    rows=index(jobs)
    require(rows and all(r["arm"].startswith(("R1-","R2-")) for r in rows),"missing recognized answers")
    save(rows,"k2-search.tsv",write)
    save(list(overlap(rows)),"k2-overlap.tsv",write)
    return rows

if __name__=="__main__":
    with (HERE/"completed.tsv").open(encoding="utf-8-sig",newline="") as f:
        jobs={int(x["number"]):x["command"] for x in csv.DictReader(f,delimiter="\t")}
    rows=table(jobs)
    print(len(rows),"answer rows,",len({(r["dataset"],r["clip"],r["query_id"]) for r in rows}),"questions")
    print("association, arm and question counts",Counter((r["association"],r["arm"]) for r in rows))
