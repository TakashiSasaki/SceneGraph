"""I5-only CLI. prepare and check are CPU-only. Q/G run only by explicit selection."""
import argparse
from collections import Counter
from unittest.mock import patch

import plan
from plan import HERE, ARMS, METHODS, archive, Segment, configure, digest, read, require, rq


def path(name):
    # Delegate syntax checks to the legacy routine without writing its output location.
    folder = HERE/".local/runs"/rq.folder(name).name
    require(folder.resolve()==folder,"linked storage directory")
    return folder


def build(args):
    src = archive(args.source)
    seg = Segment(src.cfg["dataset"],args.clip,args.through_ms)
    cfg = configure(src,seg,args.arm,args.view,args.question,args.pilot,args.methods)
    weights = src.cfg.get("assets",src.cfg.get("weights"))
    require(isinstance(weights,dict) and bool(weights),"missing model pins")
    return dict(cfg,weights=weights)


def pending(cfg):
    for q in cfg["plans"]:
        print(q["question"]["query_id"],q["question"]["text"],
              f"K2={q['before']['usable']}/{q['before']['required']}",
              f"anchors={len(q['anchors'])}",dict(Counter(k for k,_ in rq.tasks(q,cfg["methods"]))) or "no_seed")


def check(folder,decode=False):
    cfg = rq.check_stage(folder,False)
    meta = cfg["bridge"]
    require(meta["code"]==plan.recipes() and cfg["methods"] and set(cfg["methods"])<=set(METHODS),"foreign plan")
    # Rebuild all registered queries and their exact deadline-specific prefix before dispatch.
    deadline, = {q["question"]["at_ms"] for q in cfg["plans"]}
    keys = [q["question"]["query_id"] for q in cfg["plans"]]
    rebuilt = build(argparse.Namespace(source=meta["source"],clip=cfg["clip"]["clip_id"],arm=meta["arm"],
                    through_ms=deadline,view=meta["view"],question=keys,pilot=meta["mode"]=="pilot",methods=cfg["methods"]))
    fingerprint = digest(cfg)
    require(digest(rebuilt)==fingerprint,"changed source, program, question or evidence")
    planned = {rq.tid(q,m,fid):(m,fid,q["question"]["query_id"]) for q in cfg["plans"]
               for m,fid in rq.tasks(q,cfg["methods"])}
    tasks = {}
    for seq,item in enumerate(rq.stream_rows(folder/"tasks.jsonl"),1):
        require(item["event_seq"]==seq and item["config_sha256"]==fingerprint,"task mismatch")
        tasks[item["task_id"]] = item
    units = {k for k,t in tasks.items() if t["condition_id"] not in ("probe","I4")}
    require(units==set(planned),"request list changed")
    for key,(method,fid,qid) in planned.items():
        task = tasks[key]
        require(task["condition_id"]==method and task["parent_task_ids"]==["probe/"+qid,"I4/"+qid]
                and task["input_artifact_ids"]==[cfg["frames"][fid]["rgb_sha256"]],"wrong request metadata")
    if decode:
        needed = {t[1] for t in planned.values()}
        seen = {f["frame_id"] for f,_ in rq.chronological(needed,cfg)}
        require(seen==needed,"unreproducible frames")
    pending(cfg)
    print("I5 journal",dict(Counter(tasks[k]["state"] for k in units)))
    return cfg


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="stage",required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("run")
    prepare.add_argument("source",help="016/runs/NAME recognition or staged output")
    prepare.add_argument("clip")
    prepare.add_argument("arm",choices=list(ARMS))
    prepare.add_argument("--question",nargs="+",required=True,help="verbatim Japanese or q01..q10")
    prepare.add_argument("--methods",choices=METHODS,nargs="+",default=list(METHODS))
    prepare.add_argument("--view",choices=("global","local"),default="global")
    prepare.add_argument("--through-ms",type=int)
    prepare.add_argument("--pilot",action="store_true",help="allow missing K2 frames, marked incomplete")
    prepare.add_argument("--dry-run",action="store_true")
    sub.add_parser("check").add_argument("run")
    sub.add_parser("status").add_argument("run")
    for name in ("Q","G"):
        p = sub.add_parser(name)
        p.add_argument("run")
        p.add_argument("--budget",type=int)
    args = parser.parse_args()
    folder = path(args.run)
    if args.stage=="prepare":
        require(not folder.exists(),"choose a fresh name")
        cfg = build(args)
        pending(cfg)
        if not args.dry_run:
            rq.register_run(folder,cfg)
            check(folder,True)
    elif args.stage=="check":
        check(folder,True)
    elif args.stage=="status":
        print(read(folder/"answer_status.json"))
    else:
        cfg = check(folder)
        require("I5-"+args.stage in cfg["methods"],"unplanned method")
        # requery.execute owns model-file verification, the GPU lock, dispatch, retries and final ranking.
        # Only the output directory differs. No permanent changes to that module or any source run.
        with patch.object(rq,"folder",return_value=folder):
            rq.execute(args)


if __name__=="__main__":
    cli()
