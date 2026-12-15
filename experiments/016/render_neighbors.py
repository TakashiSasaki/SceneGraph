"""Physical support and horizontal neighbours are distinct relations. Development 3D stills only."""
import argparse
from collections import Counter,defaultdict
import gzip
from pathlib import Path
import statistics
import render_search as s
from render_search import HERE,read,packed,require,sha,digest,stream_rows,stored
from render_room import support,FURNITURE
from detector import iou

NAME="neighbors-v1"
ROOT=HERE/".local"/NAME
SOURCE=HERE/".local/search3d-all-d-v1"
COND=["R2-D","R2-low","R2-cap12","R2-geo"]
SHELVES={"r01","r02","r03","r13","r14","r15"}
MODES=["flat","row","row_nms"]


def edges(graph):
    return sorted([child,pred,parent] for child,links in graph["links"].items()
                  for pred,parent in links if pred in ("on","inside","part_of","located_in"))


def neighbours(nodes,mode,orientation):
    """No level count, storage links, question terms, camera poses, or labels from the script."""
    require(mode in MODES and orientation in ("front","unknown"),"bad method")
    items=[]
    for h in sorted(nodes.values(),key=lambda o:(-o["score"],o["id"])):
        l,t,r,b=h["bbox"]
        if h["category"] in FURNITURE or r-l>.35 or b-t>.7:
            continue
        if mode=="row_nms" and any(iou(h["bbox"],j["bbox"])>=.50 for j in items):
            continue
        items.append(dict(id=h["id"],bbox=h["bbox"],x=(l+r)/2,b=b,h=b-t))
    clusters=[]
    for o in sorted(items,key=lambda a:(a["b"],a["x"],a["id"])):
        if not clusters or mode!="flat" and o["b"]-statistics.median(
                k["b"] for k in clusters[-1])>.35*statistics.median(k["h"] for k in clusters[-1]+[o]):
            clusters.append([])
        clusters[-1].append(o)
    groups=[[h["id"] for h in sorted(c,key=lambda a:(a["x"],a["id"]))] for c in clusters]
    proposals=[]
    for rank,group in enumerate(groups,1):
        for a,b in zip(group,group[1:]):
            if orientation=="unknown":
                a,b=sorted([a,b])
            proposals.append([a,"next_to" if orientation=="unknown" else "left_neighbour",b,rank])
    # Prevent the order of the members from implying a physical direction when camera orientation is absent.
    if orientation=="unknown":
        groups=[sorted(g) for g in groups]
    return dict(rows=groups,pairs=proposals)


def prediction_rows():
    seal=read(SOURCE/"complete.json")
    for clip in s.SETS["all"]:
        for c in COND:
            graph=s.graph(clip,c)
            src=SOURCE/(clip+"_"+c+".jsonl")
            require(sha(src)==seal["files"][src.name] and
                    {r["graph"] for r in stream_rows(src)}=={digest(graph)},"changed DINO source")
            for g,h in zip(graph,support(graph),strict=True):
                nearby={}
                if clip in SHELVES:
                    nearby={m+"/"+o:neighbours(g["nodes"],m,o) for m in MODES for o in ["front","unknown"]}
                yield dict(clip=clip,frame=g["frame_id"],t_ms=g["t_ms"],condition=c,source=digest(graph),
                           nodes=g["nodes"],stored=edges(g),support=edges(h),nearby=nearby)


def freeze(check):
    cfg=dict(code={n:sha(HERE/n) for n in ["render_neighbors.py","render_room.py","render_search.py","find_history.py"]},
             source=sha(SOURCE/"complete.json"),conditions=COND,clips=s.SETS["all"],methods=MODES,
             shelf_study=sorted(SHELVES),assumptions=["front","unknown"],scope="scripted development images")
    records=list(prediction_rows())
    require(len(records)==len({(r["frame"],r["condition"]) for r in records})==576,"missing graph")
    blob=gzip.compress(b"".join(packed(k)+b"\n" for k in records),mtime=0)
    seal=packed(dict(config=cfg,predictions=digest(blob)))+b"\n"
    if check:
        require((ROOT/"lock.json").read_bytes()==seal and (ROOT/"graphs.jsonl.gz").read_bytes()==blob,"prediction drift")
    else:
        stored(ROOT/"graphs.jsonl.gz",blob)
        stored(ROOT/"lock.json",seal)
    return records


def layout(spec):
    """First non-text body defines physical centre along the shelf. Include even invisible objects."""
    origin,target,_=spec["camera"]
    require(origin[1]<target[1] and spec["scene"] in (0,4),"no front-view convention")
    inv={o["id"]:o for o in spec["inventory"]}
    xz={}
    for kind,k,(x,y,z),*rest in spec["parts"]:
        if kind!="text" and k not in xz:
            xz[k]=(x,z)
    levels=sorted([o for o in inv.values() if o["category"]=="shelf"],key=lambda h:-xz[h["index"]][1])
    rows={}
    for rank,level in enumerate(levels,1):
        members=[(xz[h["index"]][0],h["id"]) for h in inv.values()
                 if h["parent"]==level["id"] and h["relation"]=="on"]
        require(len(members)==len({x for x,i in members})>0,"duplicate/empty slots")
        for j,(_,ident) in enumerate(sorted(members)):
            rows[ident]=(rank,j)
    return rows


def assess_nearby(pred,mapping,rows,visible):
    levels={h:k for k,group in enumerate(pred["rows"],1) for h in group}
    inverse={v:k for k,v in mapping.items()}
    counts=Counter(frames=1,proposed=len(pred["pairs"]),visible=len(set(rows)&visible))
    levels_out=[]
    for item,(level,position) in rows.items():
        nid=inverse.get(item)
        if nid in levels:
            counts["assigned"]+=1
            counts["level_ok"]+=int(levels[nid]==level)
            levels_out.append([nid,item,level,levels[nid]])
    by_pos={pos:k for k,pos in rows.items()}
    for i,(rank,j) in rows.items():
        right=by_pos.get((rank,j+1))
        if i in visible and right in visible:
            counts["eligible"]+=1
            counts["both_boxes"]+=int(i in inverse and right in inverse)
    outcomes=[]
    for a,pred_name,b,rank in pred["pairs"]:
        l,r=mapping.get(a),mapping.get(b)
        if l is None or r is None:
            result="unresolved"
        elif l not in rows or r not in rows:
            result="non_member"
        elif rows[l][0]!=rows[r][0]:
            result="different_rows"
        elif abs(rows[l][1]-rows[r][1])!=1:
            result="nonconsecutive"
        elif pred_name=="left_neighbour" and rows[l][1]>=rows[r][1]:
            result="reversed"
        else:
            result="ok"
            counts["ok_level"]+=int(rows[l][0]==rank)
        counts[result]+=1
        outcomes.append([a,b,l,r,result])
    require(counts["ok"]<=counts["both_boxes"]<=counts["eligible"],"invalid pair count")
    require(sum(counts[k] for k in ("ok","different_rows","reversed","non_member","nonconsecutive","unresolved"))==
            counts["proposed"],"pair count")
    return dict(counts=counts,details=outcomes,levels=levels_out)


def assess_parent(proposed,mapping,frame):
    inv=frame["inv"]
    visible=set(frame["boxes"])
    paired=set(mapping.values())
    counts=Counter(frames=1,proposed=len(proposed))
    for child in visible:
        obj=inv[child]
        parent=obj["parent"]
        if parent in visible:
            counts["eligible"]+=1
            counts["visible_"+obj["relation"]]+=1
            counts["both_boxes"]+=int(child in paired and parent in paired)
    details=[]
    for a,p,b in proposed:
        c,u=mapping.get(a),mapping.get(b)
        if c is None or u is None:
            tag="unresolved"
        elif inv[c]["parent"]!=u:
            tag="wrong_parent"
        elif inv[c]["relation"]!=p:
            tag="wrong_relation"
        else:
            tag="ok"
            counts["ok_"+p]+=1
        counts[tag]+=1
        details.append([a,p,b,c,u,tag])
    require(sum(counts[k] for k in ("ok","wrong_parent","wrong_relation","unresolved"))==len(proposed),"parent count")
    return dict(counts=counts,details=details)


def score(records):
    truth={k:s.reference(k) for k in s.SETS["all"]}
    ref=read(HERE/"measurements/search3d-all-d-v1.json")
    require({k:digest(v) for k,v in truth.items()}==ref["frames"],"script drift")
    counts=defaultdict(Counter)
    cases=[]
    for r in records:
        clip,c=r["clip"],r["condition"]
        f=truth[clip][r["frame"]]
        mapping=s.correspondence(r,f)
        require(f["time"]==r["t_ms"],"clock")
        methods={m:assess_parent(r[m],mapping,f) for m in ("stored","support")}
        if r["nearby"]:
            index=sorted(v["time"] for v in truth[clip].values()).index(f["time"])
            spec=read(s.DATA/f"{clip}_{index:08d}.json")
            levels=layout(spec)
            for k,result in r["nearby"].items():
                methods[k]=assess_nearby(result,mapping,levels,set(f["boxes"]))
        cases.append(dict(clip=clip,frame=r["frame"],condition=c,match=mapping,methods=methods))
        for m,v in methods.items():
            for group in ["all","scene"+str((int(clip[1:])-1)//3+1),("near" if r["t_ms"]%1000 else "wide")]:
                counts["/".join([c,m,group])].update(v["counts"])
    blob=gzip.compress(b"".join(packed(x)+b"\n" for x in cases),mtime=0)
    report=dict(counts=counts,truth=ref["frames"],lock=sha(ROOT/"lock.json"),details=digest(blob),
                note="One-to-one geometry on visible mask boxes. Clipped physical rows are not renumbered for scoring.")
    stored(ROOT/"cases.jsonl.gz",blob)
    stored(HERE/"measurements"/(NAME+".json"),packed(report)+b"\n")
    for k,c in counts.items():
        if k.endswith("/all") and k.startswith("R2-low/") and "/unknown/" not in k:
            print(k,dict(c))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("stage",choices=["predict","score"])
    args=ap.parse_args()
    records=freeze(args.stage=="score")
    if args.stage=="score":
        score(records)
