"""Explain one missed container on study 016 using the recorded images, candidates and replies."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

from restore import require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDY = ROOT/"experiments/016"
RUN = "scope-grid-G-t1-d1-b20-v1"
FRAME = "r22_00000005"
DIR = HERE/"cases/box"
REPORT = STUDY/"scope_grid/reports"/RUN
TASKS = {"pool":f"r5-pool/{FRAME}", **{k:f"r5-{k}/relationships/147/{FRAME}" for k in ("global","local")}}
sys.path.insert(0,str(STUDY/"still_storage"))
import metric


def digest(b):
    return hashlib.sha256(b).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def lines(path):
    with gzip.open(path,"rb") as stream:
        yield from map(json.loads,stream)


def collect(save=False, archive=False):
    if save:
        DIR.mkdir(exist_ok=True,parents=True)
    def grab(path, original, expected):
        final = DIR/path
        if archive or save:
            raw = original.read_bytes()
            require(digest(raw)==expected, "archived bytes changed "+path)
            if save and not final.exists():
                with final.open("xb") as f:
                    f.write(gzip.compress(raw,mtime=0) if path.endswith(".gz") else raw)
        data = final.read_bytes()
        if path.endswith(".gz"):
            data = gzip.decompress(data)
        require(digest(data)==expected, "example bytes changed "+path)
        return data

    if archive or save:
        table = REPORT/"events.jsonl.gz"
        require(digest(table.read_bytes())==load(REPORT/"receipt.json")["hashes"][table.name],"event stream")
        events = {x["task"]:x for x in lines(table) if x["task"] in TASKS.values()}
        index = {k:{field:events[tid][field] for field in ("task","source_ref","files","outcome")}
                 for k,tid in TASKS.items()}
        if save and not (DIR/"sources.json").exists():
            with (DIR/"sources.json").open("x",encoding="utf8",newline="\n") as file:
                json.dump(index,file,ensure_ascii=False,indent=2,sort_keys=True)
                file.write("\n")
        require(load(DIR/"sources.json")==index, "different event references")
    records = load(DIR/"sources.json")
    require({k:r["task"] for k,r in records.items()}==TASKS,"wrong task list")
    ref, = [x for x in lines(HERE/"graphs/r22-reference.jsonl.gz") if x["id"]==FRAME]
    grab("room.png",STUDY/".local/render3d-v2"/(FRAME+".png"),ref["sha256"])
    bodies = {}
    for key,r in records.items():
        run = STUDY/"runs"/RUN
        directory = (run/r["source_ref"]).parent
        require(directory.resolve().is_relative_to(run.resolve()),"invalid source folder")
        def data(name):
            dest = "pool.json.gz" if key=="pool" else key+"-"+name
            return grab(dest,directory/name,r["files"][name])
        result = json.loads(data("output.json"))["result"]
        if key=="pool":
            pool = result
            continue
        spec = json.loads(data("input.json"))
        reply = data("response.bin")
        text = json.loads(reply)["choices"][0]["message"]["content"]
        require(digest(reply)==result["response_sha256"] and text==result["text"] and
                json.loads(text)==result["data"],"reply mismatch "+key)
        if key=="local":
            require(r["files"]["crop.jpg"]==spec["image_sha256"],"wrong crop")
            data("crop.jpg")
        else:
            require(ref["sha256"]==spec["image_sha256"],"wrong full image")
        bodies[key] = (spec,result)
    return ref["nodes"],pool,bodies,records


def trace(ref,pool,bodies,records):
    item = ref["focus"]
    owner = ref[item["parent"]]
    nodes = pool["nodes"]
    lookup = {n["id"]:n for n in nodes}
    require(len(lookup)==len(nodes),"candidate IDs not unique")
    matched = metric.typed_assignment(nodes,list(ref.values()))
    child,parent = [matched[x["id"]]["id"] for x in (item,owner)]
    answer = dict(frame=FRAME, candidates=len(nodes), pool_failures=len(pool["incomplete"]),
                  target=[child,item["relation"],parent], views={})
    for category,x,key in (("child",item,child),("parent",owner,parent)):
        n = lookup[key]
        answer[category] = dict(reference=x["name"], label=n["label"], origin=n["origin"],
                                iou=round(metric.iou(n["bbox"],x["bbox"]),6), score=round(n["score"],6))
    for key,(spec,reply) in bodies.items():
        prompt = spec["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1]
        raw_ids, targets = prompt.split(" Only these IDs are primary subjects: ",1)
        hints = json.loads(raw_ids)
        primary,_ = json.JSONDecoder().raw_decode(targets)
        ids = [h["id"] for h in hints]
        require(child in primary and set(primary)<=set(ids) and set(ids)<=lookup.keys(),"different objects")
        matches = [k for k in ids if metric.category(lookup[k])==owner["category"] and
                   metric.iou(lookup[k]["bbox"],owner["bbox"])>=.5]
        edges = reply["data"]["edges"]
        selected = [e for e in edges if child in (e["subject_id"],e["object_id"])]
        labels = [n["label"] for n in reply["data"]["nodes"] if n["id"]==child]
        answer["views"][key] = dict(rect=spec["rect"],ids=ids,parent_present=parent in ids,
            matching_parent_candidates=matches, returned_labels=labels, incident_edges=selected,
            outcome=records[key]["outcome"], error=reply.get("error"),
            returned_target=any([e["subject_id"],e["predicate"],e["object_id"]]==answer["target"] for e in edges))
    return answer


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive",action="store_true",help="also check all bytes against a restored run")
    cli.add_argument("--save",action="store_true",help="export missing example files from a restored run")
    args = cli.parse_args()
    result = trace(*collect(args.save,args.archive))
    target = DIR/"case.json"
    if args.save and not target.exists():
        with target.open("x",encoding="utf8",newline="\n") as f:
            json.dump(result,f,ensure_ascii=False,indent=2,sort_keys=True)
            f.write("\n")
    require(result==load(target),"changed trace")
    print(FRAME,result["candidates"],"candidates, reference link"," ".join(result["target"]))
    for key,r in sorted(result["views"].items()):
        print(key,len(r["ids"]),"hints, parent present",r["parent_present"],
              "returned",r["returned_target"],"status",r["outcome"])


if __name__=="__main__":
    main()
