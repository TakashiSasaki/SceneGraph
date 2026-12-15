"""Replay all frozen rankings before joining the sealed screen-level example boxes."""
import argparse
from collections import Counter,defaultdict
import json

from scene_plan import (HERE, PRIOR, PLAN, GRAPHS, UNIONS, CAPTIONS, DINO, FORMS, THRESHOLDS, N,
                        run_folder, verified, questions, rows, method_grid, verify_frozen, require,
                        load, create, packed, digest)
import retrieve as search
import numpy as np


def replay(folder,output):
    inputs,qs = verified(),questions()
    verify_frozen(folder)
    end = load(output/"complete.json")
    require(set(end["files"])==search.OUTPUTS, "missing retrieval artifacts")
    for key,sha in end["files"].items():
        require(digest(output/key)==sha, "changed search artifact "+key)
    require(load(output/"manifest.json")==search.header(folder,inputs,qs)
            and load(output/"environment.json")["device"]=="cpu", "wrong search origin")
    data = search.build_index(inputs,rows(folder/"predictions.jsonl"))
    require(load(output/"index.json")==data, "index replay failed")
    vectors = {}
    for name,count in (("documents",len(data["passages"])),("e5_ja",len(qs)),("e5_en",len(qs))):
        x = np.load(output/(name+".npy"),allow_pickle=False)
        require(x.ndim==2 and len(x)==count and np.isfinite(x).all()
                and np.allclose(np.linalg.norm(x,axis=1),1,atol=1e-4), "bad vectors")
        vectors[name] = x
    records = []
    with (output/"rankings.jsonl").open("rb") as f:
        for line,expected in zip(f,search.rankings(inputs,qs,data,vectors),strict=True):
            require(json.loads(line)==expected, "ranking replay failed")
            records.append(expected)
    require(len(records)==end["rankings"]==len(qs)*len(list(search.methods())), "missing search result")
    return inputs,qs,data,records


def references(inputs,qs):
    # This is the first access to the audit and candidate answer files.
    import score
    frames,answers = score.references([s["sha256"] for s in inputs])
    require(set(answers)=={q["query_id"] for q in qs}, "different probe IDs")
    clips = defaultdict(set)
    for s in inputs:
        f = frames[s["sha256"]]
        require(f["t_ms"]==s["t_ms"],"timestamp mismatch")
        clips[s["clip_id"]].add(f["clip_id"])
    require(all(len(v)==1 for v in clips.values())
            and len({f["clip_id"] for f in frames.values()})==len(clips)==11
            and len({f["group_id"] for f in frames.values()})==9, "timeline mismatch")
    for item in rows(PRIOR.parent/"probes/candidates.jsonl"):
        x,y,r,b = item["bbox"]
        require(0<=x<r<=1 and 0<=y<b<=1 and item["physical_identity"] is None,
                "non-screen candidate")
        answers[item["query_id"]]["bbox"] = item["bbox"]
    return frames,answers


METHOD = {m:c for m,c,_,_,_ in search.methods()}


def measure(r,frames,answer,index):
    import score
    result = score.measure(r,frames,answer)
    c,key = METHOD[r["method"]],answer["key"]
    if c is None or c in CAPTIONS:
        return dict(**result,box=None)
    candidates = index[c][key]
    rank = result["units"]["frame"]["rank"]
    chosen = candidates[r["node"][rank-1]] if rank else None
    overlap = search.iou(chosen["bbox"],answer["bbox"]) if chosen else None
    best = max((search.iou(n["bbox"],answer["bbox"]) for n in candidates),default=None)
    box = dict(predicted=chosen["bbox"] if chosen else None,id=chosen["id"] if chosen else None,
               iou=overlap,pool_max=best,candidates=len(candidates))
    return dict(**result,box=box)


def box_hit(r,metric,threshold=.50):
    box = r["box"]
    value = box["pool_max"] if metric=="pool" else box["iou"]
    return value is not None and value>=threshold and (
        metric in ("pool","selected") or r["units"]["frame"][metric])


def summarize(batch):
    import score
    result = score.summarize(batch)
    result["box"] = None
    if batch[0]["box"] is not None:
        result["box"] = dict(no_candidate=sum(r["box"]["candidates"]==0 for r in batch),
                            no_selection=sum(r["box"]["iou"] is None for r in batch))
        for t in THRESHOLDS:
            result["box"][f"{t:.2f}"] = {metric:sum(box_hit(r,metric,t) for r in batch)
                                           for metric in ("pool","selected","top1","top3")}
    return result


def paired(base,other):
    import score
    result = score.paired(base,other)
    if base[0]["box"] is not None and other[0]["box"] is not None:
        b = {r["query_id"]:r for r in other}
        for metric in ("pool","selected","top1","top3"):
            cells = Counter()
            for r in base:
                x,y = box_hit(r,metric),box_hit(b[r["query_id"]],metric)
                cells["both" if x and y else "gain" if y else "loss" if x else "neither"] += 1
            result["iou50_"+metric] = dict(cells=dict(cells),delta=(cells["gain"]-cells["loss"])/len(base))
    return result


def contrasts():
    yield "e5_ja/R0-Q","e5_ja/R0-G"
    for c in CAPTIONS + GRAPHS+UNIONS:
        view = c if c in CAPTIONS else c+"/label"
        yield "literal_en/"+view,"e5_en/"+view
        yield "hash","e5_ja/"+view
    for name,c,view,cap in method_grid():
        yield "e5_ja/"+name,"e5_en/"+name
        if c in CAPTIONS:
            continue
        if view in ("attributes","position","history"):
            lower = {"attributes":"label","position":"attributes","history":"position"}[view]
            if not cap or view=="history":
                yield "e5_ja/"+name.replace("/"+view,"/"+lower),"e5_ja/"+name
        if cap:
            yield "e5_ja/"+c+"/"+view,"e5_ja/"+name
            yield "e5_ja/"+cap,"e5_ja/"+name
    for family in ("R1","R3","U","R4","R6-noD","R6-withD"):
        for v in ("label","attributes","position","history"):
            yield f"e5_ja/{family}-Q/{v}",f"e5_ja/{family}-G/{v}"
    for c in DINO[1:]:
        for v in ("label","position","history"):
            yield "e5_ja/R2-D/"+v,"e5_ja/"+c+"/"+v
    for m in "QG":
        single,union,verify,hybrid = [p+"-"+m for p in ("R1","U","R3","R4")]
        for a,b in (("R2-D",single),("R2-D",verify),(single,union),(union,hybrid),
                    (single,hybrid),(verify,hybrid),("R6-noD-"+m,"R6-withD-"+m)):
            for v in ("label","attributes","position","history","position+cap"+m,"history+cap"+m):
                yield f"e5_ja/{a}/{v}",f"e5_ja/{b}/{v}"


def summarize_all(detail):
    batches = defaultdict(list)
    for row in detail:
        batches[row["form"]+"/"+row["method"]].append(row)
    require(len(batches)==len(FORMS)*len(METHOD), "missing result batches")
    stats = {}
    for key,batch in batches.items():
        require(len(batch)==N,"wrong query denominator")
        groups,kinds = defaultdict(list),defaultdict(list)
        for row in batch:
            groups[row["expected"]["group_id"]].append(row)
            kinds[row["kind"]].append(row)
        stats[key] = dict(**summarize(batch),by_group={k:summarize(v) for k,v in groups.items()},
                          by_kind={k:summarize(v) for k,v in kinds.items()})
    comparisons = {}
    for form in FORMS:
        for x,y in contrasts():
            comparisons[form+"/"+x+"->"+y] = paired(batches[form+"/"+x],batches[form+"/"+y])
    for name in METHOD:
        comparisons["text->paraphrase/"+name] = paired(batches["text/"+name],batches["paraphrase/"+name])
    return stats,comparisons


def save_once(path,blob):
    if path.exists():
        require(path.read_bytes()==blob, "different previous result "+path.name)
    else:
        create(path,blob)


def costs(folder):
    tasks = {r["task_id"]:r for r in rows(folder/"tasks.jsonl")}
    by_task = defaultdict(list)
    for attempt in rows(folder/"attempts.jsonl"):
        if attempt["event"]=="end":
            by_task[attempt["task_id"]].append(attempt)
    stages = defaultdict(list)
    for tid,task in tasks.items():
        stages[task["stage"]+"/"+task["condition_id"]].append(tid)
    report = {}
    for key,ids in stages.items():
        attempts = [r for tid in ids for r in by_task[tid]]
        report[key] = dict(logical=len(ids),attempts=len(attempts),
                           first=Counter(r["outcome"] for r in attempts if r["attempt_no"]==1),
                           retries=sum(r["attempt_no"]>1 for r in attempts),
                           states=Counter(tasks[t]["state"] for t in ids),
                           final=Counter(tasks[t].get("outcome",tasks[t]["state"]) for t in ids),
                           attempt_seconds=sum(r["duration_s"] or 0 for r in attempts),
                           missing_duration=sum(r["duration_s"] is None for r in attempts))
    return report


def run(run_id,search_id):
    folder = run_folder(run_id)
    output = search.search_folder(folder,search_id)
    inputs,qs,data,records = replay(folder,output)
    frames,answers = references(inputs,qs)
    detail = [measure(r,frames,answers[r["query_id"]],data["index"]) for r in records]
    stats,comparisons = summarize_all(detail)
    path = output/"matches.jsonl"
    save_once(path,b"".join(map(packed,detail)))
    result = dict(schema=1,run=run_id,search=search_id,plan_sha256=digest(PLAN),
                  recognition_sha256=digest(folder/"frozen.json"),search_sha256=digest(output/"complete.json"),
                  detail_sha256=digest(path),coverage=data["coverage"],recognition_costs=costs(folder),
                  summary=stats,paired=comparisons,
                  scope="AI-proposed single visible example, no physical location or identity ground truth")
    save_once(output/"evaluation.json",packed(result))
    for key,batch in stats.items():
        if key.startswith("text/e5_ja/"):
            boxes = batch["box"]
            print(key,batch["n"],"frame",batch["frame"]["top1"],batch["frame"]["top3"],
                  "joint@.50", (boxes["0.50"]["top1"],boxes["0.50"]["top3"]) if boxes else "NA")
    print("Evaluation SHA-256",digest(output/"evaluation.json"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("search_id")
    args = parser.parse_args()
    run(args.run_id,args.search_id)
