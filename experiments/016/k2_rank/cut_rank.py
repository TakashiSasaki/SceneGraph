"""Isolate prefix-only K2 frame selection from filtering the published full-clip K2."""
import argparse
import gzip
import io
from pathlib import Path
from PIL import Image
from sources import D,HERE,EXP,ROOT,Source,source_catalog,detector,read,digest,packed,sha,enc,np,require
from run_rank import address,LEDGER,archive,encoder_input,frozen,make_partitions,rerank,replay,verify_raw
import complement
import frames


def choose(rows,clip,limit):
    eligible=[dict(r) for r in rows if r["t_ms"]<=limit]
    full={r["frame_id"] for r in eligible if "K2" in r["selected"]}
    require(eligible and [r["number"] for r in eligible]==list(range(len(eligible))),"not a continuous prefix")
    frames.select(eligible,clip,{})
    selected={r["frame_id"]:r for r in eligible if "K2" in r["selected"]}
    details=dict(limit=limit,total=len(eligible),last=eligible[-1]["t_ms"],offline_count=len(full),
                 selected_count=len(selected),in_both=sorted(full & selected.keys()),
                 offline_only=sorted(full-selected.keys()),prefix_only=sorted(selected.keys()-full))
    return selected,details


def prepare(limit):
    clip,ref=complement.frozen()
    selected,detail=choose(ref,clip,limit)
    first=Source("box-k2-v1")
    fill=Source("box-gap-v1")
    catalog,_,questions=source_catalog("ego")
    qs=[dict(q,at_ms=limit,query_id=q["query_id"]+"-prefix") for q in questions if q["segment"]==clip["clip_id"]]
    require(all(limit<=q["at_ms"] for q in questions if q["segment"]==clip["clip_id"]) and qs,"bad time")
    expected={r["id"]:r for r in catalog.values() if r["clip_id"]==clip["clip_id"]}
    gap=read(complement.DATA/"box-gap.json")
    require(gap["sources"]==sha(complement.MOVIES) and gap["timeline"]==sha(complement.INDEX)
            and first.sources==expected and fill.sources=={s["id"]:s for s in gap["images"]},"different captures")
    by_frame={s["frame_id"]:(src,s) for src in (first,fill) for s in src.sources.values()}
    require(len(by_frame)==len(first.sources)+len(fill.sources)==len(ref) and
            by_frame.keys()=={f["frame_id"] for f in ref},"not a disjoint cover")
    chosen={}
    records=[]
    for fid,f in selected.items():
        src,s=by_frame[fid]
        require(s["t_ms"]==f["t_ms"] and s["clip_id"]==clip["clip_id"] and s["time_s"]==s["t_ms"]/1000,
                "timestamp or segment mismatch")
        with Image.open(io.BytesIO(src.raw(s["id"]))) as im:
            require(digest(im.convert("RGB").tobytes())==f["rgb_sha256"],"pixels changed")
        chosen[s["id"]]=s
        records.extend(detector(src,s["id"],condition) for condition in D)
    first.check_pin()
    fill.check_pin()
    source=dict(dataset="ego",source="causal-k2",local=None,conditions=list(D),catalog_count=len(ref),
                complete_set=False,expected={clip["clip_id"]:len(selected)},selection=detail,
                source_pins={a.name:a.pin for a in (first,fill)},frames=chosen,questions=qs,
                metadata=selected,observed=records)
    parts=make_partitions(source)
    plan=encoder_input(source,parts)
    files=[HERE/n for n in ("sources.py","candidates.py","run_rank.py","cut_rank.py")]
    files+=[EXP/n for n in ("rerank.py","bridge.py","history.py","recognition.py","frames.py",
                            "local_compare/records.py","complement.py","queries/ego.jsonl")]
    files+=[EXP.parent/"015/sg_log.py",enc.META,complement.MOVIES,complement.INDEX,complement.DATA/"box-gap.json"]
    cfg=dict(args=dict(limit=limit),version="reselect-1",split="development",ground_truth=False,cpu=True,
             inputs={k:len(v) for k,v in plan["inputs"].items()},batch=enc.BATCH,
             code={p.relative_to(ROOT).as_posix():sha(p) for p in files},evidence=digest(records),
             groups=digest(parts),plan=digest(plan),models=read(enc.META),
             provenance={k:v for k,v in source.items() if k not in ("metadata","observed")})
    return source,parts,plan,cfg


def build(name,limit):
    path,folder=address(name)
    with enc.lock(folder/"writer.lock"):
        require(not (path/"receipt.json").exists(),"completed run")
        source,parts,plan,cfg=prepare(limit)
        for model in cfg["models"]:
            for f in model["files"]:
                require(sha(ROOT/f["path"])==f["sha256"],"local weight changed")
        fp=digest(cfg)
        print(name,cfg["inputs"],source["selection"]["selected_count"],flush=True)
        frozen(folder/"manifest.json",dict(run_id=name,config_sha256=fp,config=cfg,split="development"))
        frozen(path/"registry.json",cfg)
        frozen(path/"observations.jsonl.gz",archive(source["observed"]))
        frozen(path/"groups.jsonl.gz",archive(parts))
        frozen(path/"plan.json.gz",gzip.compress(packed(plan),mtime=0))
        j=enc.Journal(folder,fp)
        vectors=enc.dispatch(j,source["frames"],plan["inputs"])
        if not plan["inputs"]["images"]:
            vectors["images"]=np.empty((0,768),dtype=np.float32)
        rows=rerank(parts,plan,vectors)
        for t in j.tasks.values():
            require(t.get("outcome")=="ok","bad encoder outcome")
            j.verify(t)
        buf=io.BytesIO()
        np.savez_compressed(buf,**vectors)
        frozen(path/"vectors.npz",buf.getvalue())
        frozen(path/"ranks.jsonl.gz",archive(rows))
        files=("registry.json","observations.jsonl.gz","groups.jsonl.gz","plan.json.gz","vectors.npz","ranks.jsonl.gz")
        receipt=dict(name=name,config_sha256=fp,utc=enc.utc(),rows=len(rows),tasks=len(j.tasks),attempts=len(j.done),
                     files={k:sha(path/k) for k in files},ledger={k:sha(folder/k) for k in LEDGER},
                     seconds_including_load=sum(d.get("duration_s") or 0. for d in j.done.values()),
                     loads=list(enc.stream_rows(folder/"load.jsonl")))
        verify_raw(folder,cfg,receipt,plan,vectors)
        frozen(path/"receipt.json",receipt)
        print("completed",name,receipt["rows"],receipt["tasks"])


def verify(name):
    path,folder=address(name)
    cfg,_,rows=replay(name)
    _,_,plan,again=prepare(cfg["args"]["limit"])
    require(again==cfg,"prefix inputs changed")
    with np.load(path/"vectors.npz",allow_pickle=False) as data:
        verify_raw(folder,cfg,read(path/"receipt.json"),plan,dict(data))
    print("verified",name,len(rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("build","verify"))
    parser.add_argument("name")
    parser.add_argument("--limit",type=int,default=9483)
    opts=parser.parse_args()
    if opts.action=="verify":
        verify(opts.name)
    else:
        build(opts.name,opts.limit)
