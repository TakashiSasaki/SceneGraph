"""Follow all 20 typed inside links in the real panel from candidates to unambiguous edges."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

from transfer import PAN,OUT,s,require,publish,decode,score,tsv

ROOT=PAN.parents[2]/"still_storage"
FAMILIES={"labels":(PAN,"matches",36),"vocabulary":(ROOT/"vocabulary/reports/comparison","details",16),
          "order":(ROOT/"subject_order/reports","details",36)}


def sources(name,path,stem):
    archive=path/"graphs.jsonl.gz"
    evidence=path/(stem+".jsonl.gz")
    receipt=s.read(path/("assessment.json" if name=="labels" else "receipt.json"))
    inputs=s.read(path/"source.json" if name=="labels" else path/"evidence.json") if name!="order" else receipt
    require(s.sha(archive)==inputs["files"][archive.name] and
            s.sha(evidence)==receipt.get("files",receipt.get("sha256"))[evidence.name],"unverified archive")
    graphs={}
    for r in decode(archive.read_bytes()):
        g=r.get("graph",r)
        k=g["condition"],r.get("variant","-"),g["id"]
        require(k not in graphs,"duplicate graph")
        graphs[k]=g
    for r in decode(evidence.read_bytes()):
        k=r["condition"],r.get("variant","-"),r["id"]
        g=graphs.pop(k)
        require(s.digest(g)==r["source"] and r["threshold"]==.5,"invalid mapping")
        if r["medium"]=="real":
            yield k,g,r
    require(not graphs,"unpaired output")


def detail(ref,g):
    truth={r["id"]:r for r in ref["objects"]}
    nodes={x["id"]:x for x in g["nodes"]}
    edges={(x["subject_id"],x["predicate"],x["object_id"]) for x in g["edges"]}
    for a in truth.values():
        if a["predicate"]!="inside" or "both" not in a:
            continue
        b=truth[a["target"]]
        i,j=a["typed"],b["typed"]
        u,v=a["matched"],b["matched"]
        require(all(k in nodes for k in (i,j,u,v) if k),"unlisted node")
        outgoing=sorted((p,y) for x,p,y in edges if x==i and p in score.metric.PARENTS)
        hit=bool(i and j and ("inside",j) in outgoing)
        reverse=bool(i and j and (j,"inside",i) in edges)
        require(bool(i and j)==a["both"] and a["hit"]==hit and a["reverse"]==reverse,"edge drift")
        def label(node):
            return nodes[node]["label"] if node else None
        stats=dict(n=1,located_child=int(bool(u)),located_parent=int(bool(v)),located=int(bool(u and v)),
                   typed_child=int(bool(i)),typed_parent=int(bool(j)),both=int(bool(i and j)),
                   hit=int(hit),reverse=int(reverse),one=int(hit and not reverse and len(outgoing)==1))
        yield dict(child=a["id"],parent=b["id"],category=a["category"],container=b["category"],
                   position=[u,v],names=[label(u),label(v)],typed=[i,j],outgoing=outgoing,counts=stats)


def run(save):
    expected=None
    records=[]
    totals=[]
    pins={}
    for name,(path,stem,n) in FAMILIES.items():
        sets=defaultdict(set)
        c=defaultdict(Counter)
        photos=Counter()
        pins[name]=[s.sha(path/f) for f in ("graphs.jsonl.gz",stem+".jsonl.gz")]
        for (cond,variant,image),graph,ref in sources(name,path,stem):
            photos[cond,variant]+=1
            for r in detail(ref,graph):
                k=(image,r["child"],r["parent"],r["category"],r["container"])
                sets[cond,variant].add(k)
                records.append(dict(family=name,condition=cond,variant=variant,image=image,source=ref["source"],
                                    scene=ref["scene"],outcome=ref["status"],**r))
                c[cond,variant].update(r["counts"])
        require(len(photos)==n and set(photos.values())=={16} and len(c)==n,"missing images")
        for k in sorted(c):
            if expected is None:
                expected=sets[k]
            require(len(sets[k])==c[k]["n"]==20 and sets[k]==expected,"reference changed")
            totals.append(dict(family=name,condition=k[0],variant=k[1],**c[k]))
    require((len(records),len(totals))==(1760,88),"coverage")
    content={"inside.tsv":tsv(totals),"inside.jsonl.gz":score.compressed(records)}
    seal=dict(inputs=pins,code=s.sha(Path(__file__)),files={k:s.digest(v) for k,v in content.items()})
    for k,v in content.items():
        publish(OUT/k,v,save)
    publish(OUT/"inside.json",s.packed(seal)+b"\n",save)
    print(len(records),len(totals),s.digest(seal))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
