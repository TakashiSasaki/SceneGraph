"""Sensitivity only. Merge highly overlapping annotations within a photo, without altering official labels."""
from collections import Counter,defaultdict
from itertools import combinations
import argparse
import gzip
import json
from pathlib import Path

from transfer import HERE,PREV,g,m,packed,digest,read,sha,check

CUTS=(.80,.90,.95)


def together(boxes,cut):
    coords=[m.coords(x) for x in boxes]
    groups=[]
    for j in range(len(coords)):
        for cluster in groups:
            if all(m.overlap(coords[i],coords[j])>=cut for i in cluster):
                cluster.append(j)
                break
        else:
            groups.append([j])
    return groups


def compare_groups(group,boxes,nodes):
    coords=[m.coords(n) for n in nodes]
    table=[[max((m.overlap(m.coords(boxes[j]),p) for j in ids
                 if boxes[j]["label"] in n["names"]),default=0.) for p,n in zip(coords,nodes)] for ids in group]
    return m.assign(table,.5)


def run(save):
    folder=HERE/"reports"
    info=read(folder/"receipt.json")
    check(all(sha(folder/k)==v for k,v in info["files"].items()) and sha(g.re.TRUTH)==info["truth"],"drift")
    refs={x["id"]:x["boxes"] for x in g.stream_rows(g.re.TRUTH)}
    clusters={(k,cut):together(r,cut) for k,r in refs.items() for cut in CUTS}
    merged=[dict(image=k,cut=cut,ids=" ".join(str(i+1) for i in a),
                 labels=" ".join(refs[k][i]["label"] for i in a),
                 min_overlap=round(min(m.overlap(m.coords(refs[k][i]),m.coords(refs[k][j]))
                                 for i,j in combinations(a,2)),6))
            for (k,cut),lists in clusters.items() for a in lists if len(a)>1]
    results=defaultdict(Counter)
    with gzip.open(folder/"predictions.jsonl.gz") as f:
        for x in map(json.loads,f):
            k=x["image"]
            for cut in CUTS:
                groups=clusters[k,cut]
                assigned=compare_groups(groups,refs[k],x["items"])
                results[x["condition"],cut,x["mode"]].update(images=1,groups=len(groups),matched=len(assigned),
                    all_groups=int(len(assigned)==len(groups)>0))
    check(len(results)==96 and all(v["images"]==56 for v in results.values()),"incomplete comparisons")
    rows=[dict(condition=c,group_iou=t,mode=mode,**a) for (c,t,mode),a in sorted(results.items())]
    files={"groups.tsv":m.encode(merged),"counts.tsv":m.encode(rows)}
    files["receipt.json"]=packed(dict(script=sha(Path(__file__)),source=sha(folder/"receipt.json"),
               outputs={k:digest(v) for k,v in files.items()}))+b"\n"
    g.re.store(files,HERE/"sensitivity",save)
    print(digest(files["receipt.json"]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    run(p.parse_args().save)
