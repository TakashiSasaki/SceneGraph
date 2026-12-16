"""Offline direction controls. No new inputs to the recognizers or the shared graph store."""
import argparse
from collections import Counter, defaultdict
import gzip
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"visibility"))
from detail import c,m,require,packed,sha,digest,save_or_check,load

VARIANTS=("original","reverse","on","area")


def transform(graph,mode):
    require(mode in VARIANTS,"unsupported mode")
    area={}
    for o in graph["nodes"]:
        x,y,r,b=o["bbox"]
        area[o["id"]]=(r-x)*(b-y)
    edges,changed=[],[]
    for i,e in enumerate(graph["edges"]):
        a,p,b=e["subject_id"],e["predicate"],e["object_id"]
        if (mode=="reverse" or (mode=="on" and p=="on") or
                (mode=="area" and p in m.PARENTS and area[a]>area[b])):
            changed.append(i)
            e=dict(e,subject_id=b,object_id=a)
        edges.append(e)
    return dict(graph,edges=edges),changed


def controls(before,after,mode):
    for field in "nodes typed box official_hit found found3 all_edges where lists opaque".split():
        require(before["counts"].get(field,0)==after["counts"].get(field,0),"unexpected change "+field)
    def ranks(r):
        return [(a["id"],a.get("candidate_order")) for a in r["answers"]]
    require(ranks(before)==ranks(after),"changed ranking")
    if mode=="reverse":
        for a,b in zip(before["objects"],after["objects"],strict=True):
            require(a["id"]==b["id"] and (a.get("hit"),a.get("reverse"))==
                    (b.get("reverse"),b.get("hit")),"reversal changed support")
    if mode=="original":
        require(packed(before)==packed(after),"baseline drift")


def evaluate(section):
    graphs,old,source=load(section)
    refs,qs=c.refs()
    grouped=defaultdict(list)
    for q in qs:
        grouped[q["image"]].append(q)
    records,items,stats=[],[],defaultdict(Counter)
    heads="n ok edges all_edges both hits reverse other_parent multiple cyclic found guide first full needs_review wrong_chain lists listed count_ok members_ok list_hits claims".split()
    for g in graphs:
        k,i=g["condition"],g["id"]
        baseline=old[i,k]
        for mode in VARIANTS:
            other,changed=transform(g,mode)
            require(len(other["edges"])==len(g["edges"]) and other["nodes"]==g["nodes"],"candidate change")
            result=m.score(other,refs[i],grouped[i])
            controls(baseline,result,mode)
            x=result["counts"]
            subset={field:x.get(field,0) for field in heads}
            subset.update(predicates=x["refs_typed"],questions=x["where"],changed=len(changed))
            stats[result["medium"],k,mode].update(subset)
            prev={x["id"] for x in baseline["objects"] if x.get("hit")}
            curr={x["id"] for x in result["objects"] if x.get("hit")}
            meta=dict(image=i,medium=result["medium"],condition=k,variant=mode)
            items.append(dict(**meta,**subset,gain="|".join(sorted(curr-prev)) or "-",
                              loss="|".join(sorted(prev-curr)) or "-"))
            records.append(dict(**meta,original=baseline["source"],graph=result["source"],
                                edge_indices=changed,answers=result["answers"],matched=sorted(curr)))
    totals=[dict(medium=medium,condition=k,variant=v,**values) for (medium,k,v),values in sorted(stats.items())]
    files={"summary.tsv":c.as_tsv(totals),"images.tsv":c.as_tsv(items),
           "details.jsonl.gz":gzip.compress(b"".join(packed(r)+b"\n" for r in records),mtime=0)}
    proof=dict(section=section,code=sha(Path(__file__)),plan=sha(HERE/"PROTOCOL.md"),
               source=sha(source/"receipt.json"),graphs=len(graphs),evaluations=len(items),
               files={k:digest(v) for k,v in files.items()})
    files["receipt.json"]=packed(proof)+b"\n"
    return files


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("section",choices=("all","transfer"))
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    results=evaluate(args.section)
    for k,v in results.items():
        save_or_check(HERE/"reports"/args.section/k,v,args.save)
    print(args.section,digest(results["receipt.json"]))
