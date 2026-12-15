"""Post-hoc test of recording one room ID per clip. No physical ID or visual box for the tag."""
from pathlib import Path
from collections import Counter,defaultdict
from copy import deepcopy
import argparse
import render_search as s
from render_search import HERE,QUERIES,stream_rows,read,sha,digest,packed,stored,require
from render_repair import repair
from find_history import locate


FURNITURE={"desk","sofa","chair","shelf","bookshelf","rack","cabinet"}
TAG="@session"
ROOT=HERE/".local/room-context-v1"
SOURCE=HERE/".local/search3d-all-d-v1"
PLAN=s.spec(["R2-D","R2-low","R2-geo","R2-cap12"],"all")


def support(scenes):
    """Nested rectangle or footprint on a desk. Derived only from candidate type and geometry."""
    rows=deepcopy(scenes)
    for r in rows:
        nodes=r["nodes"]
        r["links"].clear()
        for nid,n in nodes.items():
            if n["category"] in FURNITURE|{"room"}:
                continue
            l,t,u,b=n["bbox"]
            x,y=(l+u)/2,(t+b)/2
            parents=[]
            for pid,p in nodes.items():
                a,c,d,e=p["bbox"]
                if pid==nid or (d-a)*(e-c)<=(u-l)*(b-t):
                    continue
                if p["category"] in {"box","tray","bag","drawer","jar"} and a<x<d and c<y<e:
                    parents.append((0,(d-a)*(e-c),pid,"inside"))
                if p["category"] in {"desk","sofa"} and a<x<d and c-.05<=b<=e:
                    parents.append((1,(d-a)*(e-c),pid,"on"))
            if parents:
                _,_,parent,edge=min(parents)
                r["links"][nid]=[[edge,parent]]
    return rows


def session(answer,clip):
    result=deepcopy(answer)
    for h in result["ranked"]:
        path=h["path"]
        if h["issue"] or not path or path[0]["category"] not in FURNITURE or path[0]["relation"]:
            continue
        path[0]["relation"]="located_in"
        path.insert(0,dict(id=TAG,category="room",relation=None,source="recording",recording=clip))
    return result


def queries():
    for clip,cond,qs in s.batches(PLAN):
        raw=s.graph(clip,cond)
        fingerprint=digest(raw)
        require({x["graph"] for x in stream_rows(SOURCE/(clip+"_"+cond+".jsonl"))}=={digest(raw)},
                "source changed")
        for method,scenes in [("stored",raw),("support",support(raw))]:
            for form,q in qs:
                at=q["at_ms"]
                ans=locate(scenes,q["text"],at,4)
                require(ans==locate([r for r in scenes if r["t_ms"]<=at],q["text"],at,4),"future input")
                yield dict(id=q["query_id"],clip=clip,form=form,condition=cond,method=method,
                           source=fingerprint,answer=ans,tagged=session(ans,clip))


def sealed(check):
    program=[Path(__file__),HERE/"render_search.py",HERE/"find_history.py",HERE/"render_repair.py"]
    cfg=dict(code={f.name:sha(f) for f in program},trials=PLAN,origin=sha(SOURCE/"complete.json"))
    blob=b"".join(packed(row)+b"\n" for row in queries())
    cfg["sha256"]=digest(blob)
    path=ROOT/"rankings.jsonl"
    if check:
        require(read(ROOT/"seal.json")==cfg and path.read_bytes()==blob,"rankings changed")
    else:
        stored(path,blob)
        stored(ROOT/"seal.json",packed(cfg)+b"\n")
    print("rankings",len(blob.splitlines()),cfg["sha256"])


def compare(r,ans,truth,frames,mapping):
    meta={k:r[k] for k in ["id","clip","form","condition"]}
    scores=[]
    for state in ("none","correct","wrong"):
        tagged=ans if state=="none" else session(ans,r["clip"])
        maps=mapping if state=="none" else {fid:{**ids,TAG:("room" if state=="correct" else "other-room")}
                                            for fid,ids in mapping.items()}
        value=s.assess(dict(meta,**tagged),truth,frames,maps)
        scores.append({k:value[k] for k in ("item_1","when_1","exact_1","exact_3")})
    return dict(meta,method=r["method"],scores=dict(zip(["none","correct","wrong"],scores)))


def score():
    prompts={form:{x['query_id']:x['text'] for x in stream_rows(QUERIES/(form+'.jsonl'))} for form in PLAN['questions']}
    truth={x["query_id"]:x for x in stream_rows(QUERIES/"script_answers.jsonl")}
    baselines={(x["id"],x["form"],x["condition"]):x for x in stream_rows(SOURCE/"assessments.jsonl")
               if x["level"]==4 and "item_1" in x}
    details=[]
    histories={}
    for row in stream_rows(ROOT/"rankings.jsonl"):
        key=row["id"],row["form"],row["condition"]
        if key not in baselines:
            continue
        q=truth[key[0]]
        group=row["clip"],row["condition"]
        if group not in histories:
            graph=s.graph(*group)
            frames=s.reference(group[0])
            mapping={g["frame_id"]:s.correspondence(g,frames[g["frame_id"]]) for g in graph}
            possible=repair(graph,frames,mapping,"class+print+links")
            histories[group]=(frames,mapping,possible)
        frames,mapping,possible=histories[group]
        require(all(list(o["inv"]).count("room")==1 and o["inv"]["room"]["parent"] is None
                    for o in frames.values()),"not single-room truth")
        first=compare(row,row["answer"],q,frames,mapping)
        details.append(first)
        if row["method"]=="stored":
            require(all(baselines[key][k]==v for k,v in first["scores"]["none"].items()),"baseline")
            text=prompts[key[1]][key[0]]
            diagnostic=locate(possible,text,q["at_ms"],4)
            details.append(compare(dict(row,method="diagnostic"),diagnostic,q,frames,mapping))
    require(len(details)==3*len(baselines)==2880,"missing questions")
    counts=defaultdict(Counter)
    for row in details:
        c=counts["/".join([row["condition"],row["form"],row["method"]])]
        c["n"]+=1
        for state,d in row["scores"].items():
            for k,v in d.items():
                c[state+"_"+k]+=int(v)
        a,b=[row["scores"][s]["exact_1"] for s in ("none","correct")]
        c["gained"]+=int(b and not a)
        c["lost"]+=int(a and not b)
    blob=b"".join(packed(r)+b"\n" for r in details)
    stored(ROOT/"details.jsonl",blob)
    report=dict(seal=sha(ROOT/"seal.json"),details=digest(blob),scores=counts,
                truth=sha(QUERIES/"script_answers.jsonl"),baseline=sha(SOURCE/"assessments.jsonl"),
                boundary="Single-room clip context after ranking. Diagnostic uses matched truth. Wrong tag negative control.")
    stored(HERE/"measurements/room-context-v1.json",packed(report)+b"\n")
    for k,c in counts.items():
        if "/queries/" in k:
            print(k,*[c[s] for s in ["n","none_item_1","none_exact_1","correct_exact_1","wrong_exact_1","gained","lost"]])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("step",choices=["rank","score"])
    a=parser.parse_args()
    sealed(a.step=="score")
    if a.step=="score":

        score()
