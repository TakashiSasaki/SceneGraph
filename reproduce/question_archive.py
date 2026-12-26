"""Verify saved response and timing evidence, then optionally freeze a dedicated snapshot."""
import argparse
import gzip
import json
from pathlib import Path
import re

import compare_repetition as rep
import requery_audit as probe
import recognition_archive as archive
import replay_recognition as visual
from build_evidence import require, rows, sha
from extend_evidence import extend
from restore import catalog

chain = archive.chain
audit = chain.audit


def verify_repeat(group,folder,pixels):
    protocol = rep.check_plan(False)[group]
    require(folder.name==protocol["run"] and folder.resolve()==folder,"wrong repeat location")
    meta = audit.read(folder/"manifest.json")
    cfg = meta["config"]
    require(meta["run_id"]==folder.name and meta["config_sha256"]==chain.digest(cfg)
            and meta["experiment"]=="016" and meta["split"]=="exploratory" and cfg["mode"]=="repeat"
            and len(cfg["conditions"])==8 and set(cfg["conditions"])==audit.REPEATS
            and {p.name:sha(p) for p in (folder/"recipe").glob("*.py")}==cfg["code"],"trial manifest")
    ids = rep.SAMPLES[group][2]
    require(sorted(x["id"] for x in cfg["sources"])==sorted(ids),"wrong paired images")
    table = list(audit.inspect(folder,"base",strict=True,pixels=pixels))
    staged = rep.OUT/group
    audit.compare(staged,{"tasks.tsv":audit.tsv(table)})
    rep.report(group,protocol,decode=True)
    history = list(rows(folder/"tasks.jsonl"))
    tasks = {x["task_id"]:x for x in history}
    require(readable(folder) and len(tasks)==8*len(ids) and all(
        x["event_seq"]==i and x["config_sha256"]==meta["config_sha256"] and
        x["run_id"]==folder.name for i,x in enumerate(history,1)),"incomplete repeat tasks")
    ends,files = chain.closed_attempts(folder,tasks,history)
    with gzip.open(staged/"responses.jsonl.gz","rb") as stream:
        replies = {r["task"]:r for r in map(json.loads,stream)}
    require(replies.keys()==tasks.keys(),"missing repeat response")
    predicted = []
    for source in cfg["sources"]:
        for cond in cfg["conditions"]:
            tid = cond+"/"+source["id"]
            task = tasks[tid]
            require(task["state"]=="finished" and not task["parent_task_ids"] and
                    task["input_artifact_ids"]==[source["sha256"]],"not independent")
            req = dict(visual.direct_request(cond),image_sha256=source["sha256"])
            stored,path = chain.attempt(folder,task,req,ends,files,tasks)
            response = replies[tid]
            require(response["attempt"]==task["selected_attempt_id"] and req==response["request"]
                    and stored["payload_sha256"]==response["payload"] and
                    (path/"response.bin").read_bytes()==response["raw"].encode(),"wrong response")
            got = chain.visual(path,req,stored,task["outcome"]) or {}
            predicted.append(dict(schema_version=1,run_id=folder.name,
                                  **{key:source[key] for key in chain.EXPORTED},task_id=tid,condition=cond,
                                  source_ref=(path/"output.json").relative_to(folder).as_posix(),
                                  outcome=task["outcome"],nodes=got.get("nodes",[]),edges=got.get("edges",[]),
                                  text=got.get("text","") if cond.startswith("R0") else ""))
    require(predicted==list(rows(folder/"predictions.jsonl")),"changed export")
    print(folder.name,len(predicted),"predictions match selected attempts")


def readable(folder):
    return audit.read(folder/"summary.json")["first_open"] is None


def verify(group,folder,pixels):
    if group in rep.SAMPLES:
        verify_repeat(group,folder,pixels)
    else:
        require(readable(folder),"requery is still open")
        ctx = probe.registration(folder)
        requests = probe.freeze(group,*ctx,folder,pixels,False)
        probe.replay(group,ctx,folder,requests,False)


def package_media():
    """Keep the two clips and the six TUM pilot PNGs optional and separately attributable."""
    from evidence_layout import REQUERY_CLIPS
    from restore import destination, restore
    from zipfile import ZipFile
    import av

    root = archive.ROOT
    items = []
    for group, label, manifest, n in [("desk","freiburg1_desk","tum",613),
                                      ("box","ego_7115c084e3af","ego",570)]:
        meta = root/"experiments/016"/(manifest+"_sources.json")
        spec, = (r for r in archive.read(meta)["clips"] if r["clip_id"]==label)
        cfg = archive.read(probe.FOLDERS[group]/"manifest.json")["config"]
        require(cfg["clip"]==spec and sha(meta)==cfg["sources_sha256"],"wrong source metadata")
        video = (meta.parent/spec["path"]).resolve()
        rel = video.relative_to(root).as_posix()
        require(rel in REQUERY_CLIPS and video==destination(root,rel)
                and sha(video)==spec["sha256"] and video.stat().st_size==spec["bytes"],"wrong replay video")
        with av.open(str(video)) as source:
            require(len(source.streams)==1 and source.streams[0].type=="video" and
                    source.streams[0].frames==n,"unexpected stream or frame count")
        items.append((video,spec["sha256"],spec["bytes"]))
    cfg = archive.read(audit.run_path("tum-repeat-v1")/"manifest.json")["config"]
    require(len(cfg["sources"])==6 and {s["id"] for s in cfg["sources"]}==set(rep.SAMPLES["tum"][2]),
            "expected six repeat frames")
    for frame in cfg["sources"]:
        key = frame["path"]
        path = destination(root,key)
        require(re.fullmatch(r"\.local/data/tum016/K2/[a-z0-9_]+\.png",key)
                and sha(path)==frame["sha256"],"unexpected pilot frame")
        items.append((path,frame["sha256"],path.stat().st_size))
    key = "016-requery-media"
    archive.make(key,items)
    meta = archive.read(archive.OUT/(key+".json"))
    zpath = archive.OUT/(key+".zip")
    require(not (archive.OUT/(key+".review")).exists() and meta["files"]==8,"review media")
    restore(zpath,meta,root,verify=True)
    with ZipFile(zpath) as z:
        require(json.loads(z.read("index.json"))==[[p.relative_to(root).as_posix(),h,n] for p,h,n in items],
                "stale media index")
    return key,meta,[]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sets",nargs="+",choices=tuple(rep.SAMPLES)+tuple(probe.FOLDERS))
    cli.add_argument("--original",action="store_true",help="read experiment runs instead of release snapshots")
    cli.add_argument("--images",action="store_true",help="requires original media and decoded input images")
    cli.add_argument("--tag",help="maintainer only")
    cli.add_argument("--output",type=Path)
    opt = cli.parse_args()
    require(len(set(opt.sets))==len(opt.sets) and bool(opt.tag)==bool(opt.output),"duplicate set or missing tag")
    if opt.tag:
        require(opt.original and opt.images and re.fullmatch("evidence-requery-[0-9]{8}",opt.tag)
                and not opt.output.exists(),"new tag, original images and unused catalog required")
    additions = []
    for group in opt.sets:
        if group in rep.SAMPLES:
            folder = audit.run_path(group+"-repeat-v1")
            name = "016-repeat"
        else:
            folder = probe.FOLDERS[group]
            name = "016-requery"
        public = chain.SNAPSHOTS/folder.name
        verify(group,folder if opt.original else public,opt.images)
        if opt.tag:
            additions.extend(archive.package_records(folder,name))
            verify(group,public,False)
    if opt.tag:
        if {"desk","box","tum"} <= set(opt.sets):
            additions.append(package_media())
        data = extend(catalog(),opt.tag,additions)
        with opt.output.open("x",encoding="utf8",newline="\n") as f:
            json.dump(data,f,indent=2)
            f.write("\n")


if __name__=="__main__":
    main()
