"""Combine prior DINO proposals only. No query, truth, or GPU at prediction time."""
from pathlib import Path
import argparse
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import apply as a
from apply import PRIOR,PANEL,d,c,packed,digest,sha,freeze,read,zipped,require,relations

OPTIONS=("base","group","one","fixed")
PLAN=HERE/"design.json"
RESULT=HERE/"graphs.jsonl.gz"


def design(create=False):
    p=read(a.PLAN)
    det=read(a.EVIDENCE)
    vocab=read(PRIOR/"evidence.json")
    require(det["design"]==sha(a.PLAN) and sha(a.GRAPHS)==det["files"][a.GRAPHS.name]
            and sha(PRIOR/a.GRAPHS.name)==vocab["files"][a.GRAPHS.name],"changed graphs")
    tasks=[f"{opt}-{job}" for job in p["tasks"] for opt in OPTIONS]
    require(len(tasks)==len(set(tasks))==3456,"wrong plan size")
    files=[HERE/"PLAN.md",Path(__file__),HERE/"evaluate.py",a.PLAN,a.EVIDENCE,
           PRIOR/"evidence.json",Path(relations.__file__),Path(d.base.__file__),
           Path(a.__file__),Path(d.__file__),Path(c.__file__),PANEL/"metric.py"]
    settings=dict(tasks=tasks,files={p.relative_to(d.ROOT).as_posix():sha(p) for p in files})
    freeze(PLAN,packed(settings)+b"\n",create)
    return tasks


def fuse(photo,vocab,origin,option,rule):
    require(photo["id"]==vocab["id"]==origin["id"] and photo["image"]==vocab["image"]==origin["image"]
            and photo["outcome"]==vocab["outcome"]==origin["outcome"]=="ok","unpaired input")
    old=origin["nodes"]
    require(vocab["nodes"][:len(old)]==old and vocab["receipts"][:6]==origin["receipts"]
            and len(origin["receipts"])==6 and photo["receipts"]==origin["receipts"][:5],"changed parent")
    extra=vocab["nodes"][len(old):]
    require(len(vocab["receipts"])==6+dict(base=0,group=2,one=14,fixed=14)[option]
            and (not extra or option!="base")
            and all(x["origin"]=="D-"+option for x in extra),"wrong detector")
    require(not {n["label"] for n in photo["nodes"]}&{n["label"] for n in extra},"label collision")
    nodes=photo["nodes"]+extra
    require(len(nodes)==len({n["id"] for n in nodes}),"ID collision")
    edges,why=relations.spatial(nodes) if rule=="relations" else (d.base.geometry(nodes),{})
    if option=="base":
        require(nodes==photo["nodes"] and edges==photo["edges"],"label control")
    if "-native-full-" in photo["condition"]:
        require(nodes==vocab["nodes"] and edges==vocab["edges"],"vocabulary control")
    return dict(id=photo["id"],image=photo["image"],condition=option+"-"+photo["condition"],
                outcome="ok",nodes=nodes,edges=edges,receipts=photo["receipts"]+vocab["receipts"][6:]),why


def predict(save=False):
    tasks=design()
    bank={(g["id"],g["condition"]):g for g in c.unpack(PRIOR/"graphs.jsonl.gz")}
    require(len(bank)==384,"vocabulary coverage")
    graphs=[]
    traces=[]
    for p in c.unpack(a.GRAPHS):
        image=p["id"]
        cut,_,_,rule=p["condition"].split("-")
        base=bank[image,f"base-{cut}-{rule}"]
        for m in OPTIONS:
            v=bank[image,f"{m}-{cut}-{rule}"]
            g,trace=fuse(p,v,base,m,rule)
            key=g["condition"]+"/"+image
            require(tasks[len(graphs)]==key,"wrong comparison order")
            graphs.append(g)
            traces.append(dict(task=key,source=digest(g),first=digest(p),second=digest(v),
                               base=digest(base),added=len(v["nodes"])-len(base["nodes"]),choices=trace))
    require(len(graphs)==len(tasks),"missing tasks")
    data={RESULT.name:zipped(graphs),"trace.jsonl.gz":zipped(traces)}
    audit=dict(plan=sha(PLAN),jobs=len(graphs),files={k:digest(v) for k,v in data.items()})
    for k,v in data.items():
        freeze(HERE/k,v,save)
    freeze(HERE/"source.json",packed(audit)+b"\n",save)
    print(audit)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("register","predict"))
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    if args.action=="register":
        print(len(design(args.save)))
    else:
        predict(args.save)
