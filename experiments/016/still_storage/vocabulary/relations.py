"""Model-free proposals from boxes. No reference frames, question words or annotations."""
from collections import defaultdict

CONTAINERS={"box","bin","basket","suitcase","bag","tray","container","jar","drawer","compartment"}
SUPPORTS={"shelf","desk","table","pallet"}


def area(b):
    return (b[2]-b[0])*(b[3]-b[1])


def possible(n,d):
    x,y,r,b=n["bbox"]
    u,v,w,z=d["bbox"]
    if n["id"]==d["id"]:
        return None
    width=max(0,min(w,r)-max(x,u))
    height=max(0,min(z,b)-max(y,v))
    fraction=width*height/area(n["bbox"])
    center=u<(x+r)/2<w and v<(y+b)/2<z
    larger=area(d["bbox"])>area(n["bbox"])
    label=d["label"]
    if fraction>=.80 and center and larger:
        if ((n["label"]=="compartment" and label in ("box","bin","container")) or
            (n["label"]=="shelf" and label in ("rack","bookshelf"))):
            return 0,0,"part_of"
        if label in CONTAINERS:
            return 1,0,"inside"
    if label in SUPPORTS and width>=.5*(r-x) and (y+b)/2<(v+z)/2:
        if abs(v-b)<=.08 or (label in ("desk","table","pallet") and center and b<=z):
            return 2,abs(v-b),"on"
    if label=="room" and n["label"]!="room" and fraction>=.95 and larger:
        return 3,0,"located_in"
    return None


def neighbor(n,nodes):
    if n["label"]!="book":
        return None
    x,y,r,b=n["bbox"]
    books=[]
    for d in nodes:
        if d["id"]==n["id"] or d["label"]!="book":
            continue
        u,v,w,z=d["bbox"]
        if (min(b,z)-max(y,v)>=max(b-y,z-v)/2 and u+w>x+r and -.02<=u-r<=.06):
            books.append((abs(u-r),d["id"]))
    return min(books)[1] if books else None


def spatial(nodes):
    edges=[]
    parents={}
    trace=defaultdict(list)
    for node in nodes:
        key=node["id"]
        choices=[]
        for d in nodes:
            candidate=possible(node,d)
            if candidate is not None:
                priority,distance,p=candidate
                choices.append((priority,distance,area(d["bbox"]),d["id"],p))
        for priority,distance,size,dest,p in sorted(choices):
            check=dest
            while check in parents:
                check=parents[check]
            reason="cycle" if check==key else "other_parent" if key in parents else "chosen"
            trace[key].append(dict(object_id=dest,predicate=p,priority=priority,distance=distance,
                                   area=size,reason=reason))
            if reason=="chosen":
                parents[key]=dest
                edges.append(dict(subject_id=key,object_id=dest,predicate=p,basis="geometry_rules"))
        right=neighbor(node,nodes)
        if right:
            edges.append(dict(subject_id=key,object_id=right,predicate="left_of",basis="geometry_rules"))
    return edges,dict(trace)


def fuse(existing,outputs,mode,cut,recognizer):
    if mode=="fixed":
        outputs=[dict(p,rows=[dict(x,decoded={"0.25":p["query"].strip().rstrip(".")}) for x in p["rows"]])
                 for p in outputs]
    if not outputs:
        if mode!="base":
            raise ValueError("missing detector queries")
        return list(existing)
    extra,_=recognizer.detector_nodes(outputs,threshold=cut)
    if {n["label"] for n in existing}&{n["label"] for n in extra}:
        raise ValueError("overlapping detector terms")
    return list(existing)+[dict(n,id="x"+str(i+1),origin="D-"+mode) for i,n in enumerate(extra)]
