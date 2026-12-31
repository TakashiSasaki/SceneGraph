"""Audit the planned global/local pairs before inference. Standard library and Git alone."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from capture import HERE, ROOT, RECORDS, require, sha, read

PLANS={610:"pc-base-a1/609",613:"pc-base-a1/612",618:"pc-ego-local-a1/617"}

def load(folder,name):
    return gzip.decompress((folder/(name+".gz")).read_bytes())

def selections(number,sizes):
    path=RECORDS/PLANS[number]
    man=json.loads(load(path,"manifest.json"))
    cfg=man["config"]
    require(cfg["batch"]==4 and cfg["max_depth"]==2 and cfg["limit"] is None and
            cfg["modes"]==["global-group","local"] and cfg["models"]==["Q","G"],"plan")
    p=load(path,"pools.jsonl")
    r=load(path,"requests.jsonl")
    require(sha(p)==cfg["pool_sha256"] and sha(r)==cfg["requests_sha256"],"input changed")
    pool=iter(map(json.loads,p.splitlines()))
    jobs=iter(map(json.loads,r.splitlines()))
    stats={arm:Counter() for arm in cfg["top"]}
    records={}
    for src in cfg["sources"]:
        w,h=sizes[src["frame_id"]]
        for arm in cfg["top"]:
            s=stats[arm]
            x=next(pool)
            a,b=next(jobs),next(jobs)
            require(x["source_task"]==arm+"/"+src["id"] and
                    a["groups"]==b["groups"] and a["pool_sha256"]==b["pool_sha256"]==x["pool_sha256"],
                    "arms did not share the same candidates and crop plan")
            for row,mode in [(a,"global-group"),(b,"local")]:
                require(row["task_id"]==f"{arm}-{mode}/"+src["id"] and row["state"]=="planned" and
                        row["unit_id"]==src["id"] and row["source_task"]==x["source_task"] and
                        row["missing"]==x["missing"], "source provenance")
            ids=[v["id"] for v in x["nodes"]]
            require(len(set(ids))==len(ids) and ids==[k for g in a["groups"] for k in g["primary"]],"coverage")
            s.update(frames=1,upstream_failed=int(bool(x["missing"])),candidates=len(ids),
                     one_shot_ok=int(x["source_outcome"]=="ok"),empty=int(not ids and not x["missing"]))
            for g in a["groups"]:
                x0,y0,x1,y1=g["rect"]
                require(0<=x0<x1<=w and 0<=y0<y1<=h and 1<=len(g["primary"])<=cfg["batch"] and
                        set(g["primary"])<=set(g["scope"])<=set(ids),"crop or subject")
                area=(x1-x0)*(y1-y0)/(w*h)
                s.update(groups=1,calls_before_splits=2,full_frame_fallbacks=int(area==1),
                         cropped=int(area<1),context_nodes=len(g["scope"])-len(g["primary"]),area=area)
            records[arm,src["id"]]=(src["sha256"],x["pool_sha256"],a["groups"],x["missing"])
    require(next(pool,None) is None and next(jobs,None) is None,"unmatched plan")
    for arm,s in stats.items():
        require(all(s[k]==v for k,v in cfg["stats"][arm].items()),"different registered counts")
    return man["run_id"],stats,records,man["config_sha256"]

def table(write=False):
    sizes={}
    for dataset in ("tum","ego"):
        with (ROOT/"experiments/016"/(dataset+"_frames.jsonl")).open("rb") as f:
            for x in map(json.loads,f):sizes[x["frame_id"]]=x["size"]
    plans={n:selections(n,sizes) for n in PLANS}
    rows=[]
    checks=read(RECORDS/"local-recheck-20261231.json")["checks"]
    require(len(checks)==len(PLANS) and {v["n"] for v in checks}==set(PLANS),"source PC observations")
    for n,(name,stats,records,config) in plans.items():
        check,=[v for v in checks if v["n"]==n]
        require(check["tag"]==name and check["config"]==config and check["pools"]==len(records)
                and check["requests"]==len(records)*2 and check["frames"]*len(stats)==len(records)
                and check["seconds"]>0 and check["calls"]=={k:s["calls_before_splits"] for k,s in stats.items()},
                "source PC and frozen plan differ")
        for arm,s in stats.items():
            same=0
            if n==618:
                for k,v in plans[610][2].items():
                    if k[0]==arm and records.get(k)==v:same+=1
            rows.append(dict(number=n,run=name,arm=arm,frames=s["frames"],unavailable=s["upstream_failed"],
                             no_candidates=s["empty"],candidates=s["candidates"],pairs=s["groups"],
                             cropped=s["cropped"],same_rectangle=s["full_frame_fallbacks"],
                             mean_local_area=round(s["area"]/s["groups"],6) if s["groups"] else "",
                             context_nodes=s["context_nodes"],before_split_calls=s["calls_before_splits"],
                             same_plan_as_610=same if n==618 and arm.startswith("R4-") else "-"))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=rows[0],delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    target=HERE/"paired/local-plans.tsv"
    if write:target.write_bytes(buf.getvalue().encode())
    require(target.read_bytes()==buf.getvalue().encode(),"stale crop plan comparison")
    return rows

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--write",action="store_true")
    rows=table(cli.parse_args().write)
    for n in PLANS:
        print(n,{k:sum(r[k] for r in rows if r["number"]==n) for k in
                 ("pairs","cropped","same_rectangle","before_split_calls")})
