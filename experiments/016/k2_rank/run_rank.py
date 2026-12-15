"""CPU-only ranking on immutable K2 development outputs."""
import argparse
import gzip
import io
import json
import re
from sources import DEFAULT,LOCAL,HERE,EXP,ROOT,np,enc,read,packed,lines,digest,read_run,sha,require
from candidates import make_partitions,encoder_input,ranked

REPORTS=HERE/"reports"
ENCODERS={"e5":384,"captions":768,"images":768}
LEDGER=("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","load.jsonl")


def address(name):
    require(re.fullmatch(r"[a-z][a-z0-9-]{0,64}",name),"invalid run name")
    return REPORTS/name,LOCAL/"runs"/name


def prepared(args):
    source=read_run(args["source"],args["conditions"],args["local"],args["require_full"])
    parts=make_partitions(source,args["midpoint"])
    plan=encoder_input(source,parts)
    selected={f for p in parts for f in p["info"]["retained_frames"]}
    records=[r for r in source["observed"] if r["frame_id"] in selected]
    files=[HERE/n for n in ("sources.py","candidates.py","run_rank.py")]
    files+=[EXP/n for n in ("rerank.py","bridge.py","history.py","recognition.py","staged.py","frames.py",
                              "local_compare/run.py","local_compare/records.py","local_compare/paired.py")]
    files+=[EXP.parent/"015/sg_log.py",enc.META]
    cfg=dict(args=args,version=1,split="development",ground_truth=False,cpu=True,
             inputs={k:len(v) for k,v in plan["inputs"].items()},batch=enc.BATCH,
             code={p.relative_to(ROOT).as_posix():sha(p) for p in files},evidence=digest(records),
             groups=digest(parts),plan=digest(plan),models=read(enc.META),
             provenance={k:v for k,v in source.items() if k not in ("metadata","observed")})
    return source,records,parts,plan,cfg


def frozen(path,contents):
    blob=contents if isinstance(contents,bytes) else packed(contents)+b"\n"
    if path.exists():
        require(sha(path)==digest(blob),"immutable file changed: "+path.name)
    else:
        enc.write(path,blob)


def check_vectors(plan,vec):
    require(set(vec)==set(ENCODERS),"unexpected vectors")
    for kind,width in ENCODERS.items():
        v=vec[kind]
        require(v.dtype==np.float32 and v.shape==(len(plan["inputs"][kind]),width),"wrong embedding shape")
        require(np.isfinite(v).all() and np.allclose(np.linalg.norm(v,axis=1),1,atol=1e-4),"invalid embeddings")


def rerank(groups,plan,vectors):
    check_vectors(plan,vectors)
    rows=[r for g in groups for r in ranked(g,plan,vectors)]
    require(len(rows)==2*sum(g["info"]["question_count"] for g in groups)>0,"missing ranks")
    keys={(r["condition"],r["id"],r["level"]) for r in rows}
    require(len(keys)==len(rows),"duplicate ranking")
    return rows


def archive(rows):
    return gzip.compress(lines(rows),mtime=0)


def rows_from(path):
    with gzip.open(path,"rb") as f:
        return [json.loads(line) for line in f]


def build(name,args):
    path,folder=address(name)
    with enc.lock(folder/"writer.lock"):
        require(not (path/"receipt.json").exists(),"completed run. Use replay or a new name")
        source,records,parts,plan,cfg=prepared(args)
        for model in cfg["models"]:
            for f in model["files"]:
                require(sha(ROOT/f["path"])==f["sha256"],"local weight changed")
        print(name,cfg["inputs"],flush=True)
        fp=digest(cfg)
        frozen(folder/"manifest.json",dict(run_id=name,config_sha256=fp,config=cfg,split="development"))
        # Save all encoder inputs, candidate lists and query orders before loading a model.
        frozen(path/"registry.json",cfg)
        frozen(path/"observations.jsonl.gz",archive(records))
        frozen(path/"groups.jsonl.gz",archive(parts))
        frozen(path/"plan.json.gz",gzip.compress(packed(plan),mtime=0))
        j=enc.Journal(folder,fp)
        vectors=enc.dispatch(j,source["frames"],plan["inputs"])
        for kind,width in ENCODERS.items():
            if not plan["inputs"][kind]:
                vectors[kind]=np.empty((0,width),dtype=np.float32)
        rows=rerank(parts,plan,vectors)
        for task in j.tasks.values():
            require(task.get("outcome")=="ok","bad encoder outcome")
            j.verify(task)
        for f in plan["inputs"]["images"]:
            require(sha(ROOT/source["frames"][f["id"]]["path"])==f["image_sha256"],"image changed")
        buffer=io.BytesIO()
        np.savez_compressed(buffer,**vectors)
        frozen(path/"vectors.npz",buffer.getvalue())
        frozen(path/"ranks.jsonl.gz",archive(rows))
        files=("registry.json","observations.jsonl.gz","groups.jsonl.gz","plan.json.gz","vectors.npz","ranks.jsonl.gz")
        receipt=dict(name=name,config_sha256=fp,utc=enc.utc(),rows=len(rows),tasks=len(j.tasks),attempts=len(j.done),
                     files={k:sha(path/k) for k in files},ledger={k:sha(folder/k) for k in LEDGER},
                     seconds_including_load=sum(d.get("duration_s") or 0. for d in j.done.values()),
                     loads=list(enc.stream_rows(folder/"load.jsonl")))
        frozen(path/"receipt.json",receipt)
        print("completed",name,receipt["rows"],receipt["tasks"],flush=True)


def verify_raw(folder,cfg,receipt,plan,vec):
    require(receipt["ledger"]=={k:sha(folder/k) for k in LEDGER},"encoder journal changed")
    manifest=read(folder/"manifest.json")
    require(manifest==dict(config=cfg,run_id=receipt["name"],config_sha256=digest(cfg),split="development"),
            "encoder manifest differs")
    tasks={t["task_id"]:t for t in enc.stream_rows(folder/"tasks.jsonl")}
    require(len(tasks)==receipt["tasks"],"task cardinality")
    seen=set()
    for kind,items in plan["inputs"].items():
        for start in range(0,len(items),cfg["batch"]):
            batch=items[start:start+cfg["batch"]]
            tid=f"encode/{kind}/{start}"
            task=tasks[tid]
            aid=task["selected_attempt_id"]
            raw=folder/"raw"/aid[:2]/aid
            req=read(raw/"input.json")
            output=read(raw/"output.json")
            require(req["kind"]==kind and req["items"]==batch and task["input_artifact_ids"]==[digest(b) for b in batch]
                    and digest([digest(cfg),req])==task["request_sha256"]==output["request_sha256"]
                    and output["outcome"]==task["outcome"]=="ok","encoder input mismatch")
            ar=raw/"embeddings.npy"
            require(sha(ar)==output["result"]["sha256"] and
                    np.array_equal(np.load(ar,allow_pickle=False),vec[kind][start:start+len(batch)]),"raw vector differs")
            seen.add(tid)
    require(seen==tasks.keys(),"unexpected encoder tasks")


def replay(name,original=False):
    path,folder=address(name)
    receipt=read(path/"receipt.json")
    require(receipt["name"]==name and all(sha(path/k)==v for k,v in receipt["files"].items()),"report changed")
    cfg=read(path/"registry.json")
    require(digest(cfg)==receipt["config_sha256"],"registry changed")
    parts=rows_from(path/"groups.jsonl.gz")
    plan=json.loads(gzip.decompress((path/"plan.json.gz").read_bytes()))
    require(digest(parts)==cfg["groups"] and digest(plan)==cfg["plan"]
            and digest(rows_from(path/"observations.jsonl.gz"))==cfg["evidence"],"changed plan")
    with np.load(path/"vectors.npz",allow_pickle=False) as zipped:
        vec=dict(zipped)
    rows=rerank(parts,plan,vec)
    require(receipt["rows"]==len(rows) and packed(rows)==packed(rows_from(path/"ranks.jsonl.gz")),"rank mismatch")
    if original:
        require(prepared(cfg["args"])[-1]==cfg,"different inputs or program")
        verify_raw(folder,cfg,receipt,plan,vec)
    return cfg,parts,rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cli=parser.add_subparsers(dest="command",required=True)
    build_cli=cli.add_parser("build")
    build_cli.add_argument("name")
    build_cli.add_argument("--source",required=True)
    build_cli.add_argument("--local")
    build_cli.add_argument("--conditions",nargs="+",default=DEFAULT,choices=DEFAULT)
    build_cli.add_argument("--require-full",action="store_true")
    build_cli.add_argument("--midpoint",action="store_true")
    replay_cli=cli.add_parser("replay")
    replay_cli.add_argument("names",nargs="+")
    replay_cli.add_argument("--original",action="store_true")
    command=vars(parser.parse_args())
    if command.pop("command")=="build":
        name=command.pop("name")
        command["conditions"]=list(command["conditions"])
        build(name,command)
    else:
        for name in command["names"]:
            _,parts,rows=replay(name,command["original"])
            print("verified",name,len(parts),len(rows))


if __name__=="__main__":
    main()
