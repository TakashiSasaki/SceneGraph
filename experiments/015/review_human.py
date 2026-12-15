"""Blinded offline review. No automated claim of validity for unreviewed predictions."""
import argparse
from collections import Counter,defaultdict
import json
import random
import sys
import re
from pathlib import Path
from datetime import datetime
from evaluate_core import Snapshot
from sg_log import ROOT,HERE,sha,digest,write,packed,read,stream_rows
from catalog import FIXED

VERDICT=["正しい","誤り","不明"]
VERSION="015-blind-v1"
SEED=20261215


def case_key(source,edge,lookup):
    a,b=[lookup[edge[k]] for k in ("subject_id","object_id")]
    if a["uid"]==b["uid"]:
        raise ValueError("self edge")
    return dict(sha256=source["sha256"],a={k:a[k] for k in ("label","bbox")},predicate=edge["predicate"],
                b={k:b[k] for k in ("label","bbox")})


def build(folder,out):
    s=Snapshot(folder)
    if out.exists():
        raise FileExistsError(out)
    grouped=defaultdict(dict)
    mappings=defaultdict(list)
    sources=list(s.config["sources"])
    checks={}
    no_edges=Counter()
    missing=Counter()
    for r in sources:
        ident=r["id"]
        grouped[ident]
        for c in FIXED:
            cid=c["condition_id"]
            tid="graph/"+cid+"/"+ident
            status=s.status(tid,False)
            if status in ("planned","running","unplanned"):
                raise ValueError("wait for assembly: "+tid)
            graph=s.result(tid,False)
            if graph is None:
                missing[cid]+=1
                continue
            if not graph["edges"] and not graph["failed"]:
                no_edges[cid]+=1
            lookup={n["uid"]:n for n in graph["nodes"]}
            for e in graph["edges"]:
                key=case_key(r,e,lookup)
                uid=digest([VERSION,key])[:24]
                grouped[ident][uid]=dict(case_id=uid,a=key["a"],b=key["b"],predicate=key["predicate"])
                mappings[uid].append(dict(graph=tid,edge=e,condition=cid,unit_id=ident,source=r["sha256"]))
            checks[tid]=s.tasks[tid]["response_artifact_id"]
    rng=random.Random(SEED)
    rng.shuffle(sources)
    public=[]
    for r in sources:
        src=ROOT/r["path"]
        if sha(src)!=r["sha256"]:
            raise ValueError("changed image")
        items=list(grouped[r["id"]].values())
        rng.shuffle(items)
        alias=digest([VERSION,r["sha256"]])[:16]+".jpg"
        if items:
            write(out/"blind"/alias,src.read_bytes())
        for item in items:
            public.append(dict(image=alias,**item))
    summary=dict(schema_version=1,protocol=VERSION,seed=SEED,run_id=folder.name,
                 planned_images=len(sources),input_graphs=len(checks),empty=dict(no_edges),
                 missing=dict(missing),unique=len(public),predictions=sum(map(len,mappings.values())),
                 per_image={k:len(g) for k,g in grouped.items()},reviewed=0,graph_hash=digest(checks))
    write(out/"audit"/"summary.json",summary)
    write(out/"audit"/"mapping.json",mappings)
    write(out/"blind"/"cases.json",public)
    data=json.dumps(public,ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
    page=(HERE/"review.html").read_text("utf8").replace("/*ITEMS*/[]",data)
    write(out/"blind"/"index.html",page.encode("utf8"))
    return summary


def verdict(row):
    v=[row[k] for k in ("subject","object","relation")]
    if any(x not in VERDICT for x in v):
        raise ValueError("incomplete assessment")
    return "誤り" if "誤り" in v else "不明" if "不明" in v else "正しい"


def tabulate(packet,files):
    mapping=read(packet/"audit"/"mapping.json")
    records=defaultdict(dict)
    for f in files:
        for row in stream_rows(f):
            case=row["case_id"]
            if case not in mapping or row["protocol"]!=VERSION or not row["reviewer"].strip():
                raise ValueError("reviewer, protocol or id invalid")
            person=row["reviewer"]
            stamp=datetime.fromisoformat(row["time"])
            if stamp.tzinfo is None:
                raise ValueError("timezone missing")
            code=verdict(row)
            prior=records[person].get(case)
            if prior is not None and stamp==prior[0] and code!=prior[1]:
                raise ValueError("ambiguous revision")
            if prior is None or stamp>prior[0]:
                records[person][case]=(stamp,code)
    rows={}
    for person,r in records.items():
        counts={row["condition_id"]:Counter() for row in FIXED}
        for key,origins in mapping.items():
            for origin in origins:
                counts[origin["condition"]][r.get(key,(None,"未審査"))[1]]+=1
        for c,v in counts.items():
            total=sum(v.values())
            if v["未審査"] or not total:
                continue
            den=v["正しい"]+v["誤り"]
            counts[c]=dict(v,precision=v["正しい"]/den if den else None,unknown=v["不明"]/total,
                           lower=v["正しい"]/total,upper=(v["正しい"]+v["不明"])/total)
        rows[person]=dict(completed=len(r),unreviewed=len(mapping)-len(r),conditions=counts)
    from itertools import combinations
    agreement=[]
    for a,b in combinations(records,2):
        overlap=set(records[a])&set(records[b])
        pairs=Counter(records[a][i][1]+" / "+records[b][i][1] for i in overlap)
        agreement.append(dict(reviewers=[a,b],paired=len(overlap),counts=dict(pairs)))
    return dict(protocol=VERSION,unique=len(mapping),reviewers=rows,agreement=agreement)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run_id")
    p.add_argument("packet",type=Path)
    p.add_argument("--judgments",type=Path,nargs="*")
    a=p.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+",a.run_id):
        raise ValueError("invalid run id")
    result=(build(HERE/"runs"/a.run_id,a.packet) if a.judgments is None
            else tabulate(a.packet,a.judgments))
    print(json.dumps(result,ensure_ascii=False,indent=2))
