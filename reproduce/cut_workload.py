"""Rebuild the complete set of scheduled deadline encoder requests from Git without running a model."""
import argparse
import json
import math

import cut_metrics as cm
import cut_replay as replay
from tum_lookup import check,tsv,write_or_verify

import sources  # cut_replay installs the registered K2 module paths.

rt=replay.rt
rank=rt.rank


def observations():
    table={}
    for ds in ("tum","ego","tum-gap","ego-gap"):
        for r in cm.data.stream(cm.data.DEST/ds/"predictions.jsonl.gz"):
            if r["condition"] not in cm.CONDITIONS:
                continue
            key=r["frame_id"],r["condition"]
            check(key not in table,"repeated K2 result")
            table[key]=sources.compact(r,r["run_id"])
    check(len(table)==2*2277,"K2 input count")
    box={}
    for cut in (1,2,3,4):
        for variant in ("causal","control") if cut<4 else ("causal",):
            base,_=cm.case(cm.BOX,cut,variant)
            for r in cm.data.stream(base/"observations.jsonl.gz"):
                key=r["frame_id"],r["condition"]
                check(box.setdefault(key,r)==r,"box history changed")
    check(len(box)==72*2 and len(set(box)&set(table))==60*2,"box input scope")
    for key in set(box)&set(table):
        check(all(table[key][k]==box[key][k]for k in ("nodes","edges","outcome","frame_id","task_id")),
              "overlapping detections disagree")
    table.update(box)
    return table


def prepare(item,index,lookup,v,*,verify):
    room,n=item["clip"],item["quarter"]
    job=index[room][n-1]
    chosen=job[v]
    check(job["cut"]==n and job["at"]==item["at_ms"] and set(chosen)==item[v],"selected frames")
    meta=item["frames"]
    inputs={meta[f]["id"]:meta[f] for f in chosen}
    records=[lookup[f,c] for f in chosen for c in rt.D]
    queries=[dict(q,query_id=q["query_id"]+("-prefix"if n!=4 else ""))for q in job["queries"]]
    s=dict(metadata=chosen,observed=records,questions=queries,frames=inputs,
           conditions=list(rt.D),expected={room:len(chosen)})
    parts=rank.make_partitions(s)
    plan=rank.encoder_input(s,parts)
    check(tuple(rt.D)==cm.CONDITIONS and tuple(g["info"]["condition"] for g in parts)==cm.CONDITIONS and all(set(g["info"]["retained_frames"])==set(chosen)
          and g["info"]["at_ms"]==job["at"] for g in parts),"different cut")
    check(all(r["id"]in inputs and r["image_sha256"]==inputs[r["id"]]["sha256"]
              and inputs[r["id"]]["t_ms"]<=job["at"] for r in plan["inputs"]["images"]),"foreign crop")
    p,_=cm.case(room,n,v)
    if verify:
        cfg=json.loads((p/"registry.json").read_bytes())
        receipt=json.loads((p/"receipt.json").read_bytes())
        check(receipt["config_sha256"]==rank.digest(cfg) and
              receipt["files"]["registry.json"]==rank.sha(p/"registry.json"),"wrong registry")
        check(cfg["plan"]==rank.digest(plan) and cfg["batch"]==rank.enc.BATCH and
              cfg["inputs"]=={k:len(a)for k,a in plan["inputs"].items()},"input mismatch "+p.name)
        recorded=list(cm.data.stream(p/"groups.jsonl.gz"))
        for a,b in zip(recorded,parts,strict=True):
            check({k:x for k,x in a.items()if k!="info"}=={k:x for k,x in b.items()if k!="info"},
                  "different tracking, candidates or queries "+p.name)
            for k in ("at_ms","condition","pool_sha256","retained_frames"):
                check(a["info"][k]==b["info"][k],"different "+k)
        orig=list(cm.data.stream(p/"observations.jsonl.gz"))
        check(cm.unique(records,"task_id")==cm.unique(orig,"task_id"),"different observations "+p.name)
        check(receipt["tasks"]==sum(math.ceil(len(x)/cfg["batch"]) for x in plan["inputs"].values()),"jobs")
    nk={k:len(x)for k,x in plan["inputs"].items()}
    return dict(dataset=item["dataset"],clip=room,quarter=n,variant=v,trial=p.name,at_ms=item["at_ms"],
                frames=len(chosen),detections=sum(len(t["nodes"])for t in records if t["condition"]=="R2-D"),
                tracks_d=len(parts[0]["regions"]),tracks_geo=len(parts[1]["regions"]),
                texts=nk["e5"],captions=nk["captions"],crops=nk["images"],
                batches=sum(math.ceil(k/rank.enc.BATCH)for k in nk.values()),
                plan_sha256=rank.digest(plan))


def schedule(verify=True,only=None):
    selected=set(only or ())
    lookup=observations()
    index=rt.inputs()[2]
    out=[]
    for item in cm.plan():
        if selected and item["clip"] not in selected:
            continue
        for v in ("causal","control")if item["quarter"]!=4 else ("causal",):
            row=prepare(item,index,lookup,v,verify=verify)
            out.append(row)
        if item["quarter"]==4:
            print(item["clip"],sum(x["batches"]for x in out[-7:]),"batches",flush=True)
    check(len(cm.unique(out,"trial"))==(7*len(selected) if selected else 98),"schedule incomplete")
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--clip")
    g.add_argument("--first",action="store_true")
    p.add_argument("--save",action="store_true")
    p.add_argument("--plan-only",action="store_true",help="build requests without reading the later trial results")
    a=p.parse_args()
    scope=cm.FIRST if a.first else ([a.clip] if a.clip else None)
    rows=schedule(not a.plan_only,scope)
    if a.plan_only or scope:
        check(not a.save,"cannot publish a subset or unverified schedule")
        print(tsv(rows).decode(),end="")
    else:
        write_or_verify(cm.DEST,{"schedule.tsv":tsv(rows)},a.save)
