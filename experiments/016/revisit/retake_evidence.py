"""Replay each CPU forward from its recorded tensors and each graph from the frozen responses."""
from collections import Counter
from pathlib import Path
import sys

from detect import RUN, SCHEDULE, HERE, D, sampling, cpu, r, sha, digest, require, read
import replay_dino
from render import FOLDER, verify_plan, one
from changes import objects
sys.path.insert(0, str(HERE.parent/"render3d_eval"))
from reference import Archive, pixel_stats
import numpy as np
from PIL import Image


def ground_truth(meta, spec, receipt):
    key = meta["id"]
    require(one(meta,spec,False) == receipt, "changed receipt "+key)
    with Image.open((r.ROOT/receipt["path"]).with_suffix(".mask.png")) as im:
        mask = np.array(im)
    truth = pixel_stats(mask, objects(spec))
    require(receipt["visible"] == [dict(id=k,pixels=o["pixels"],bbox=o["rect"]) for k,o in truth.items()],
            "different visible rectangles "+key)
    require(sum(o["role"]=="area" for o in truth.values()) == 1 and truth["room"]["role"] == "area",
            "wrong background")
    return {k:o for k,o in truth.items() if o["role"]!="area"}


def all_truth():
    todo = verify_plan()
    rows = list(r.stream_rows(FOLDER/"receipts.jsonl"))
    for (meta,spec),receipt in zip(todo,rows,strict=True):
        yield meta, ground_truth(meta,spec,receipt)


def requested(sources):
    for row in sources:
        key = row["id"]
        inputs = [row["sha256"]]
        parents = [f"D/{key}/{k}" for k in range(5)]
        for tid,q in zip(parents,r.VOCAB,strict=True):
            yield dict(task_id=tid,condition_id="R2-D",stage="detection",unit_id=key,replicate=0,
                       parent_task_ids=[],input_artifact_ids=inputs,meta={"query":q})
        for c in D:
            yield dict(task_id=c+"/"+key,condition_id=c,stage="record",unit_id=key,replicate=0,
                       parent_task_ids=parents,input_artifact_ids=inputs,meta={})


def check_plan(folder=RUN, fresh=False):
    plan = sampling("v1")
    require(read(SCHEDULE)==plan, "different photo schedule")
    man = read(folder/"manifest.json")
    cfg = man["config"]
    require(man["run_id"]==folder.name==plan["run"] and man["split"]=="development" and
            digest(cfg)==man["config_sha256"] and cfg["sources"]==plan["photos"] and
            cfg["conditions"]==D and cfg["queries"]==r.VOCAB and cfg["device"]=="cpu" and
            cfg["threads"]==2 and cfg["dataset"]=="revisits" and
            cfg["selection"]=="fixed_"+digest(plan)[:20] and cfg["assets"]==sha(cpu.ASSETS),
            "changed run configuration")
    scripts = [Path(cpu.__file__), Path(r.__file__), HERE/"detect.py",
               HERE.parent.parent/"015/sg_log.py", HERE.parent.parent/"015/detector.py"]
    require({p.name:sha(p) for p in scripts}==cfg["code"]==
            {p.name:sha(folder/"recipe"/p.name) for p in scripts}, "code drift")
    planned = list(requested(plan["photos"]))
    events = list(r.stream_rows(folder/"tasks.jsonl"))
    require(len(planned)==1440 and len(events)>=len(planned), "incomplete ledger")
    for i,(e,w) in enumerate(zip(events[:1440],planned,strict=True),1):
        require(e["state"]=="planned" and e["event_seq"]==i and e["run_id"]==folder.name and
                e["config_sha256"]==man["config_sha256"] and all(e[k]==v for k,v in w.items()),
                "ledger order or source mismatch at "+str(i))
    require(all(e["state"]!="planned" for e in events[1440:]), "late registration")
    if fresh:
        require(len(events)==1440 and not (folder/"attempts.jsonl").exists(), "already started")
    return man["config_sha256"]


def open_evidence():
    fp = check_plan()
    arc = Archive(RUN)
    require(fp==arc.fp and len(arc.tasks)==1440 and len(arc.pred)==640 and
            all(t["outcome"]=="ok" and t["state"] in ("finished","reused") for t in arc.tasks.values()),
            "unfinished tasks")
    env = [row["environment"] for row in arc.rows("model")]
    require(env and all(e["device"]=="cpu" and e["threads"]==2 and e["asset"]==read(cpu.ASSETS)
                        for e in env), "different device or weights")
    for record in read(cpu.ASSETS)["files"]:
        require(sha(cpu.WEIGHTS/record["name"])==record["sha256"],"changed weights "+record["name"])
    import torch
    from transformers import AutoProcessor
    torch.set_num_threads(2)
    require(not torch.cuda.is_initialized(), "unexpected accelerator")
    return arc, AutoProcessor.from_pretrained(cpu.WEIGHTS,local_files_only=True)


def forward(arc, processor, key, size=(960,640)):
    src = arc.sources[key]
    arc.raw(key)
    pairs, payloads, trace = [], [], []
    for k,q in enumerate(r.VOCAB):
        tid = f"D/{key}/{k}"
        req, p, ref, duration = arc.evidence(tid)
        task = arc.tasks[tid]
        require(req==dict(device="cpu",model="Grounding DINO Tiny",query=q,
                image_sha256=src["sha256"],weights_manifest_sha256=sha(cpu.ASSETS),detector_format=1)
                and (p["width"],p["height"])==size, "different image or query "+tid)
        tok = processor.tokenizer(q,return_offsets_mapping=True)
        require(p["input_ids"]==tok["input_ids"] and p["offset_mapping"]==list(map(list,tok["offset_mapping"])),
                "token mismatch "+tid)
        original = arc.art[task["response_artifact_id"]]
        raw, = [arc.art[a] for a in task["output_artifact_ids"] if arc.art[a]["path"].endswith("/raw.npz")]
        require((arc.folder/raw["path"]).stat().st_size==p["raw_bytes"], "wrong tensor size")
        pairs.append(dict(original=original,raw=raw))
        payloads.append(p)
        trace.append(dict(task=tid,state=task["state"],attempt=task["selected_attempt_id"],
                          response=ref,raw=raw["path"],duration_s=duration,forward_s=p["forward_s"],
                          rows=len(p["rows"])))
    decoded = replay_dino.decode_image(processor,arc.folder,pairs,r.VOCAB,src,(.15,.25,.35))
    for got,p in zip(decoded["products"],payloads,strict=True):
        require(got=={k:p[k] for k in got}, "response does not match all decoded labels")
    return decoded, trace


def graph(arc,key,c,products):
    tid = c+"/"+key
    row = arc.row(tid)
    req, ans, ref, duration = arc.evidence(tid)
    parents = arc.tasks[tid]["parent_task_ids"]
    opts = dict(threshold=.20 if c=="R2-low" else .30,cap=12 if c=="R2-cap12" else None)
    require(req==dict(condition=c,**opts,inputs=[arc.tasks[t]["response_artifact_id"] for t in parents]),
            "different detector inputs "+tid)
    nodes, trace = r.detector_nodes(products,**opts)
    edges = r.geometry(nodes) if c=="R2-geo" else []
    require(ans==dict(nodes=nodes,edges=edges,trace=trace), "graph replay mismatch "+tid)
    return row, dict(task=tid,source=ref,duration_s=duration,pre_nms=len(trace),
                     retained=len(nodes),edges=len(edges))


def summary(arc):
    arc.check_pin()
    attempts = list(arc.rows("attempts"))
    starts = {a["attempt_id"]:a for a in attempts if a["event"]=="start"}
    require(len(attempts)==2*len(starts) and starts.keys()==arc.ends.keys(), "open attempt")
    previous = {}
    failures = []
    for aid,a in starts.items():
        end = arc.ends[aid]
        tid = a["task_id"]
        require(all(end[k]==a[k] for k in ("task_id","request_sha256","attempt_no","retry_of")),
                "different attempt "+aid)
        prior = previous.get(tid)
        require(a["retry_of"]==prior and
                (not prior or (arc.ends[prior]["retryable"] and arc.ends[prior]["outcome"]!="ok"))
                and a["attempt_no"]==(1 if not prior else starts[prior]["attempt_no"]+1)
                and a["request_sha256"]==arc.tasks[tid]["request_sha256"],"wrong retry "+tid)
        previous[tid]=aid
        if end["outcome"]=="ok":
            require(aid==arc.tasks[tid]["selected_attempt_id"],"unselected success "+tid)
            continue
        origin=arc.folder/"raw"/aid[:2]/aid
        for artifact in end["output_artifact_ids"]:
            rec=arc.art[artifact]
            raw=(arc.folder/rec["path"]).resolve()
            require(raw.parent==origin and rec["attempt_id"]==aid and rec["task_id"]==tid
                    and digest([aid,rec["path"]])==artifact and sha(raw)==rec["sha256"]
                    and raw.stat().st_size==rec["size"],"failed attempt artifact "+tid)
        req=read(origin/"input.json")
        out=read(origin/"output.json")
        require(req==arc.evidence(tid)[0] and digest([arc.fp,req])==out["request_sha256"]==a["request_sha256"]
                and out["outcome"]==end["outcome"] and out["duration_s"]==end["duration_s"],
                "different failed request "+tid)
        failures.append(dict(task=tid,attempt=aid,outcome=end["outcome"],began=a["utc"],
                             recorded=end["utc"],duration_s=end["duration_s"],ref=end["log_ref"],
                             selected=arc.tasks[tid]["selected_attempt_id"]))
    require(len(arc.verified)==1440 and all(arc.tasks[t]["selected_attempt_id"]==a for t,a in previous.items()),
            "not all tasks verified")
    return dict(files=arc.pin, config=arc.fp, plan=sha(SCHEDULE), records=len(arc.pred),
                states=Counter(t["state"] for t in arc.tasks.values()),
                attempts=Counter(e["outcome"] for e in arc.ends.values()),
                retries=sum(a["attempt_no"]>1 for a in starts.values()),failures=failures,
                events={name:sha(RUN/(name+".jsonl")) for name in ("model","checks")})


if __name__=="__main__":
    print("preflight",check_plan(fresh=True))
