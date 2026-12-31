"""What kind of location evidence survives in the box video? No accuracy labels."""
import argparse
from collections import Counter,defaultdict
import gzip
import json

from box_refinement import CLIP,EGO,GAP,HERE,KINDS,output,read_table,require
from capture import sha
from refine_checkpoint import PINS

# The same predicates as experiments/016/history.py PARENTS. Count held_by separately.
PARENTS={"on","inside","located_in","part_of"}
KEYS="edges parents on inside located_in part_of held_by other two_hops nested multi_parent cycle".split()


def properties(nodes,edges):
    """Count directed edges and distinct node triples. A two-edge return is not a path to a grandparent."""
    ids={n["id"] for n in nodes}
    require(len(ids)==len(nodes),"duplicate object")
    triples={(e["subject_id"],e["predicate"],e["object_id"]) for e in edges}
    require(len(triples)==len(edges) and all({s,t}<=ids and s!=t for s,_,t in triples),
            "invalid accepted relationship")
    counts=Counter(edges=len(edges))
    parents=defaultdict(set)
    inside=defaultdict(set)
    for s,p,t in triples:
        counts[p if p in PARENTS or p=="held_by" else "other"]+=1
        if p in PARENTS:
            parents[s].add(t)
            counts["parents"]+=1
        if p=="inside":inside[s].add(t)
    for name,adjacent in (("two_hops",parents),("nested",inside)):
        counts[name]=sum(1 for s,targets in adjacent.items() for t in targets
                         for u in adjacent.get(t,()) if u!=s)
    counts["multi_parent"]=sum(len(v)>1 for v in parents.values())
    # Topological removal detects cycles of any length without accepting a loop as a hierarchy.
    incoming=Counter(t for targets in parents.values() for t in targets)
    free=list(ids-incoming.keys())
    visited=0
    while free:
        s=free.pop()
        visited+=1
        for t in parents.get(s,()):
            incoming[t]-=1
            if incoming[t]==0:free.append(t)
    counts["cycle"]=int(visited!=len(ids))
    return {k:counts[k] for k in KEYS}


def graphs(source):
    out={}
    def add(arm,unit,graph,ref):
        key=unit,arm
        require(key not in out,"duplicate accepted graph")
        out[key]=properties(graph["nodes"],graph["edges"]),ref.name
    if source.dino.exists():
        raw=gzip.decompress(source.dino.read_bytes())
        require(sha(raw)==PINS[source.number][2],"wrong DINO data")
        for r in map(json.loads,raw.splitlines()):
            if r["clip_id"]!=CLIP:continue
            require(r["outcome"]=="ok" and r["task_id"]=="R2-D/"+r["id"]
                    and all(e["basis"]=="geometry_only" for e in r["edges"]),"DINO provenance")
            add("R2-D",r["id"],r,source.dino)
    for m in "QG":
        for p in sorted(source.dest.glob(m+"-*.jsonl.gz")):
            with gzip.open(p,"rb") as f:
                for r in map(json.loads,f):
                    task=r["task"]
                    if task["outcome"]!="ok" or not task["task_id"].startswith("R1-"+m+"/"+CLIP+"_"):continue
                    a=r["trials"][-1]
                    require(a["end"]["attempt_id"]==task["selected_attempt_id"],"wrong direct attempt")
                    graph,=[json.loads(x["text"])["result"] for x in a["artifacts"]
                            if x["metadata"]["kind"]=="response"]
                    add("R1-"+m,task["unit_id"],graph,p)
        for p in sorted(source.refinement.glob("verify"+m+"-*.jsonl.gz")):
            with gzip.open(p,"rb") as f:
                header=json.loads(next(f))
                require(header["config"]==source.config and header["model"]==m,"wrong comparison")
                for r in map(json.loads,f):
                    graph=r["prediction"]
                    if graph["outcome"]!="ok" or graph["clip_id"]!=CLIP:continue
                    # Empty requests are carried as ok by the executor. No model saw that image.
                    if any(x["metadata"]["kind"]=="raw" for x in r["artifacts"]):
                        add(graph["condition"],graph["id"],graph,p)
    return out


def table(write=False):
    refs={str(s.number):graphs(s) for s in (EGO,GAP)}
    inputs=read_table(HERE/"paired/box-refinement.tsv")
    require([(r["frame"],r["model"]) for r in inputs]==[(str(i),m) for i in range(570) for m in "QG"],
            "wrong coverage or order")
    totals=defaultdict(Counter)
    rows=[]
    for r in inputs:
        m=r["model"]
        choices={"R1-"+m:(r["direct_outcome"],r["direct_edges"])}
        if m=="Q":
            choices["R2-D"]=("ok" if r["dino_nodes"]!="-" else "pending",None)
        choices.update({k+"-"+m:(r[k+"_outcome"],r[k+"_edges"]) for k in KINDS})
        for arm,(state,size) in choices.items():
            record=refs[r["job"]].pop((r["frame_id"].replace(":","_"),arm),None)
            require((state=="ok")==bool(record),"graph coverage differs")
            if record:
                counts,part=record
                require(size is None or counts["edges"]==int(size),"inconsistent edge count")
                rows.append(dict(frame=r["frame"],t_ms=r["t_ms"],frame_id=r["frame_id"],
                                 job=r["job"],arm=arm,checkpoint=part,**counts))
            for select in (r["selection"],"all"):
                c=totals[select,arm]
                c["frames"]+=1
                c[state]+=1
                if record:
                    c.update(counts)
                    c.update({"with_"+k:int(v>0) for k,v in counts.items()})
    summary=[]
    for (selection,arm),v in sorted(totals.items()):
        fields=["with_"+k for k in KEYS]+KEYS
        require(v["edges"]==v["parents"]+v["held_by"]+v["other"] and
                v["with_nested"]<=v["with_two_hops"]<=v["with_parents"]<=v["ok"],"edge totals")
        summary.append(dict(selection=selection,arm=arm,frames=v["frames"],sealed=v["frames"]-v["pending"],
                            ok=v["ok"],**{k:v[k] for k in fields}))
    require(len(summary)==33 and not any(refs.values()),"unmatched graph")
    output("box-paths.tsv",rows,write)
    output("box-path-counts.tsv",summary,write)
    return summary


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    for row in table(cli.parse_args().write):
        if row["selection"]=="all":
            print(*(row[k] for k in ("arm","sealed","ok","with_parents","with_inside","with_nested","with_cycle")))
