"""Compare an independent CPU trial with the original GPU trial for image 1d8e4b82ae2b7cf6."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

from restore import ROOT, require, sha

BASE = ROOT/"experiments/015"
sys.path.insert(0,str(BASE))
from detector import iou
import evaluate_core as score
from sg_log import digest, read, stream_rows

STAGES = {"objects","joint","description","F","P","text"}


def pair_nodes(reference, new):
    """Maximum same-label match count at IoU >= .50, then maximum total IoU."""
    if not reference or not new:
        return {}
    overlap = np.array([[iou(a["bbox"],b["bbox"]) if score.norm(a["label"])==score.norm(b["label"])
                         else 0. for b in new] for a in reference])
    bonus = min(overlap.shape)+1
    quality = np.where(overlap>=.5, bonus+overlap, 0.)
    pairs = zip(*linear_sum_assignment(quality, maximize=True), strict=True)
    return {new[j]["uid"]:reference[i]["uid"] for i,j in pairs if quality[i,j]>0}


def edge_set(edges, ids):
    return Counter((ids[e["subject_id"]], score.norm(e["predicate"],predicate=True), ids[e["object_id"]])
                   for e in edges if e["subject_id"] in ids and e["object_id"] in ids)


def compare_graphs(reference, new):
    if reference is None or new is None:
        return None
    mapping = pair_nodes(reference["nodes"],new["nodes"])
    original = edge_set(reference["edges"],{n["uid"]:n["uid"] for n in reference["nodes"]})
    matched = edge_set(new["edges"],mapping)
    return dict(gpu_nodes=len(reference["nodes"]),cpu_nodes=len(new["nodes"]),
                matched_nodes=len(mapping),gpu_edges=len(reference["edges"]),
                cpu_edges=len(new["edges"]),matched_edges=sum((original & matched).values()),
                gpu_failed=len(reference["failed"]),cpu_failed=len(new["failed"]))


def messages(snap):
    # Each selected physical call contributes once. Cached aliases do not add observations.
    from isolation.replay import payload_sha
    by_stage = defaultdict(Counter)
    image, = snap.config["sources"]
    full = (ROOT/image["path"]).read_bytes()
    require(digest(full)==image["sha256"],"input photo changed")
    for tid,t in snap.tasks.items():
        if t["stage"] not in STAGES or t["state"]!="finished" or t["outcome"]!="ok":
            continue
        selected = t["selected_attempt_id"]
        path = snap.folder/"raw"/selected[:2]/selected
        require(bool(re.fullmatch("[0-9a-f]{32}",selected)) and path.resolve()==path,
                "unverified attempt path")
        inp = read(path/"input.json")
        out = read(path/"output.json")
        require(digest([snap.fp,inp])==out["request_sha256"]==t["request_sha256"],"changed request")
        answer = out["result"]
        raw = full if t["stage"]!="text" else None
        if t["stage"]=="P":
            raw = (path/"crop.jpg").read_bytes()
        require(inp["image_sha256"]==(digest(raw) if raw is not None else None) and
                payload_sha(inp,raw)==answer["payload_sha256"],"different HTTP request")
        require(sha(path/"response.bin")==answer["response_sha256"],"changed HTTP response")
        text = json.loads((path/"response.bin").read_bytes())["choices"][0]["message"]["content"]
        require(text==answer["text"] and isinstance(text,str),"different generated text")
        require(answer["server"].startswith(inp["model"]+"-"),"response model mismatch")
        group = inp["model"]+"/"+t["stage"]
        by_stage[group][answer["payload_sha256"],text]+=1
    return by_stage


def compare_messages(left,right):
    def prompts(items):
        result = Counter()
        for (prompt,_),count in items.items():
            result[prompt]+=count
        return result
    return dict(gpu_ok=sum(left.values()),cpu_ok=sum(right.values()),
                same_request=sum((prompts(left)&prompts(right)).values()),
                same_request_and_text=sum((left&right).values()))


def forward(snap, tid):
    task = snap.tasks[tid]
    aid = task["selected_attempt_id"]
    require(re.fullmatch("[0-9a-f]{32}",aid), "invalid detector attempt")
    path = snap.folder/"raw"/aid[:2]/aid
    require(path.resolve()==path, "redirected detector path")
    spec = read(path/"input.json")
    reply = read(path/"output.json")
    require(reply["request_sha256"]==digest([snap.fp,spec])==task["request_sha256"],
            "different detector request")
    require(sha(path/"raw.npz")==reply["result"]["raw_sha256"],"different detector arrays")
    with np.load(path/"raw.npz",allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def compare_dino(gpu,cpu,image):
    stats = []
    for i in range(10):
        tid = f"D00/{image['id']}/{i}"
        if gpu.status(tid,False)!="ok" or cpu.status(tid,False)!="ok":
            stats.append(dict(index=i,unavailable=True))
            continue
        a,b = forward(gpu,tid),forward(cpu,tid)
        for key in ("image_sha256","query","image_size_wh","input_ids","offset_mapping"):
            require(np.array_equal(a[key],b[key]),"different detector input "+key)
        require(a["image_sha256"].item()==image["sha256"],"different detector photo")
        row = dict(index=i, query=a["query"].item())
        for key in ("logits","pred_boxes"):
            u,v = a[key],b[key]
            require(u.shape==v.shape and not np.isnan(u).any() and not np.isnan(v).any(),"invalid array")
            # Padding logits contain -inf. Only compare positions with a finite value.
            keep = np.isfinite(u)
            require(np.array_equal(keep,np.isfinite(v)) and np.array_equal(u[~keep],v[~keep]),
                    "different padding mask")
            row[key+"_max_abs"] = float(np.abs(u[keep].astype(float)-v[keep]).max())
        mask = lambda x: x["logits"].max(axis=-1).astype(float)>np.log(.20/.80)
        row["changed_above_020"] = int(np.count_nonzero(mask(a)!=mask(b)))
        stats.append(row)
    return stats


def analyze(folder):
    gpu,cpu = score.Snapshot(BASE/"runs/smoke-v1"),score.Snapshot(folder)
    require(cpu.config["device"]=="cpu" and cpu.config["phase"]==gpu.config["phase"]=="smoke" and
            cpu.config["sources"]==gpu.config["sources"] and len(gpu.config["sources"])==1, "image mismatch")
    conditions = [c for c in gpu.config["conditions"] if c["scope"]=="core"]
    require(len(conditions)==36 and cpu.config["conditions"]==conditions, "different methods")
    gpu_report = score.evaluate(gpu.folder)
    cpu_report = score.evaluate(cpu.folder)
    require(gpu_report==read(BASE/"measurements/smoke-v1.json") and
            cpu_report==read(cpu.folder/"repeat-score.json") and cpu_report["complete"], "different score")
    image = gpu.config["sources"][0]
    pairs = {}
    for item in conditions:
        name = item["condition_id"]
        tid = "graph/"+name+"/"+image["id"]
        g,c = gpu.result(tid,False),cpu.result(tid,False)
        info = compare_graphs(g,c)
        row = {"pool":item["nodes"],"comparison":info}
        for device,report in [("gpu",gpu_report),("cpu",cpu_report)]:
            source, = report["selected"]["rows"][name]
            row[device] = {k:source[k] for k in ("state","endpoints","both","hit","reverse","e")}
            if info is not None:
                require(source["e"]==info[device+"_edges"],"edge count")
        pairs[name] = row
    a,b = messages(gpu),messages(cpu)
    groups = {k:compare_messages(a[k],b[k]) for k in sorted(a.keys()|b.keys())}
    return dict(image=image, gpu=gpu.fp, cpu=cpu.fp, conditions=pairs, messages=groups,
                detector=compare_dino(gpu,cpu,image))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--output",type=Path,help="write the results to a new JSON file")
    cli.add_argument("--compare",type=Path,help="check against a saved JSON file")
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}",args.label),"invalid label")
    folder = ROOT/".local/cpu-still"/("cpu-"+args.label)
    require(folder.resolve()==folder,"redirected trial")
    result = analyze(folder)
    if args.compare:
        require(read(args.compare)==result,"different comparison")
    if args.output:
        with args.output.open("x",encoding="utf8",newline="\n") as f:
            json.dump(result,f,indent=2,ensure_ascii=False,sort_keys=True)
            f.write("\n")
    print("method\tpool\tGPU nodes\tCPU nodes\tmatched nodes\tGPU edges\tCPU edges\tmatched edges")
    for name,row in result["conditions"].items():
        c = row["comparison"]
        values = [c[k] for k in ("gpu_nodes","cpu_nodes","matched_nodes","gpu_edges",
                                  "cpu_edges","matched_edges")] if c else ["unavailable"]
        print(name,row["pool"],*values,sep="\t")
    for name,d in result["messages"].items():
        print(name,d)
    print("comparison",digest(result))


if __name__=="__main__":
    main()
