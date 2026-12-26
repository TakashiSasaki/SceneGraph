"""Recreate the registered scene search evaluation with frozen rankings, no GPU or local weights."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from restore import ROOT, require, sha

BASE = ROOT/"experiments/016/independent_media/scene_probe"
DEST = ROOT/"reproduce/inventory/scene-v1"
sys.path.insert(0,str(BASE))
import scene_plan as plan
import evaluate_scene as score
from scene_plan import packed, rows, load
from evaluate_scene import search

INPUTS = ("frozen.json","tasks.jsonl","attempts.jsonl","predictions.jsonl")
SEARCH = ("manifest.json","complete.json","rankings.jsonl","evaluation.json")


def original():
    folder = plan.run_folder("scene-v1")
    return folder, search.search_folder(folder,"search-v1")


def metadata():
    prior = plan.design()
    inputs = rows(plan.MANIFEST)
    require(len(inputs)==plan.N==36 and [x["sha256"] for x in inputs]==prior["image_sha256"] and
            plan.configuration(inputs)==load(plan.PLAN)["configuration"],"changed study plan")
    schedule = {s["photo_sha256"]:s for s in rows(plan.SCHEDULE)}
    for x in inputs:
        k = x["sha256"]
        s = schedule[k]
        clip = hashlib.sha256(("scene_probe|"+s["clip_id"]).encode()).hexdigest()[:16]
        require(x==dict(id="i"+k[:16],frame_id=k,clip_id="c"+clip,sha256=k,
                        path=(BASE/".local"/(k+".png")).relative_to(ROOT).as_posix(),t_ms=s["t_ms"],
                        time_s=s["t_ms"]/1000),"wrong clip or image id")
    qs = plan.questions()
    methods = list(search.methods())
    require(len(qs)==len({(q["query_id"],q["form"]) for q in qs})==72 and
            len(methods)==len(dict((m[0],m) for m in methods))==231,"changed query or method count")
    return inputs,qs,methods


def check_ranking(row,query,method,keys,index):
    m,c,view,cap,engine = method
    order,scores,nodes = (row[k] for k in ("order","scores","node"))
    require((row["method"],row["query_id"],row["form"])==(m,query["query_id"],query["form"])
            and len(order)==len(set(order))==len(scores)==len(nodes) and set(order)<=keys,"ranking keys")
    require(all(math.isfinite(x) for x in scores) and
            order==[k for s,k in sorted((-s,k) for s,k in zip(scores,order))],
            "rank order or tie resolution")
    eligible = keys if c is None else {k for k in keys if index[c][k]}
    require((set(order)<=eligible if engine=="literal_en" else set(order)==eligible),"missing result")
    for key,v in zip(order,nodes):
        if c is None or view=="caption":
            require(v is None,"unexpected box")
        else:
            require(type(v) is int and 0<=v<len(index[c][key]),"invalid candidate")


def verify(folder,out,collect=None):
    inputs,qs,methods = metadata()
    frozen = load(folder/"frozen.json")
    require(frozen["run"]==folder.name=="scene-v1" and frozen["plan_sha256"]==sha(plan.PLAN)
            and set(frozen["files"])==set(plan.FROZEN),"wrong prediction snapshot")
    require(all(sha(folder/k)==frozen["files"][k] for k in INPUTS[1:]),"changed recognition rows")
    complete = load(out/"complete.json")
    require(set(complete["files"])==search.OUTPUTS and complete["rankings"]==len(qs)*len(methods)
            and all(sha(out/k)==complete["files"][k] for k in ("rankings.jsonl","manifest.json"))
            and load(out/"manifest.json")==search.header(folder,inputs,qs),"wrong retrieval snapshot")
    records = rows(folder/"predictions.jsonl")
    require(len(records)==576,"incomplete predictions")
    data = search.build_index(inputs,records)
    require(hashlib.sha256(packed(data)).hexdigest()==complete["files"]["index.json"],"index drift")
    pairs = ((q,m) for q in qs for m in methods)
    frames,answers = score.references(inputs,qs)
    keys = set(frames)
    detail = []
    h = hashlib.sha256()
    with (out/"rankings.jsonl").open("rb") as f:
        for line,(query,method) in zip(f,pairs,strict=True):
            row = json.loads(line)
            check_ranking(row,query,method,keys,data["index"])
            item = score.measure(row,frames,answers[row["query_id"]],data["index"])
            h.update(packed(item))
            detail.append(item)
    stats,comparisons = score.summarize_all(detail)
    costs = score.costs(folder)
    result = dict(schema=1,run=folder.name,search=out.name,plan_sha256=sha(plan.PLAN),
                  recognition_sha256=sha(folder/"frozen.json"),search_sha256=sha(out/"complete.json"),
                  detail_sha256=h.hexdigest(),coverage=data["coverage"],recognition_costs=costs,
                  summary=stats,paired=comparisons,
                  scope="AI-proposed single visible example, no physical location or identity ground truth")
    require(packed(result)==(out/"evaluation.json").read_bytes() and len(stats)==462 and
            sum(x["logical"] for x in costs.values())==756,"evaluation mismatch")
    print("Reproduced",len(detail),"rankings scored,",len(stats),"batches,",len(comparisons),"paired summaries")
    if collect is not None:
        collect.extend(detail)
    return result


def write_once(path,blob):
    path.parent.mkdir(exist_ok=True,parents=True)
    if not path.exists():
        with path.open("xb") as f:
            f.write(blob)
    require(path.read_bytes()==blob,"different output "+path.name)


def tables(report):
    output = io.StringIO()
    headers = ["form","method","n","abstain","frame_1","frame_3","box_pool","box_selected","joint_1","joint_3"]
    w = csv.writer(output,delimiter="\t",lineterminator="\n")
    w.writerow(headers)
    for name,r in sorted(report["summary"].items()):
        form,method = name.split("/",1)
        box = r["box"]
        values = [box["0.50"][k] for k in ("pool","selected","top1","top3")] if box else ["NA"]*4
        w.writerow([form,method,r["n"],r["abstain"],r["frame"]["top1"],r["frame"]["top3"],*values])
    yield "scores.tsv",output.getvalue().encode()
    summary = io.StringIO()
    w = csv.writer(summary,delimiter="\t",lineterminator="\n")
    w.writerow(["contrast","metric","both","gain","loss","neither","change"])
    for name,comparison in sorted(report["paired"].items()):
        for metric,record in sorted(comparison.items()):
            counts = Counter(record["cells"])
            require(sum(counts.values())==plan.N,"paired total")
            w.writerow([name,metric,*(counts[k] for k in ("both","gain","loss","neither")),
                        counts["gain"]-counts["loss"]])
    yield "paired.tsv.gz",summary.getvalue().encode()


def question_tables(detail):
    """Post-run breakdown. Keep every ranked question, including those with no region to score."""
    from collections import defaultdict
    keys = ("query","kind","form","method","expected","rank","returned","first_three",
            "candidates","best_iou","chosen_iou","chosen_id","hit_1","hit_3","box_1","box_3")
    output = io.StringIO()
    w = csv.writer(output,delimiter="\t",lineterminator="\n")
    w.writerow(keys)
    groups = defaultdict(list)
    for r in detail:
        f = r["units"]["frame"]
        b = r["box"]
        fields = [b["candidates"],b["pool_max"],b["iou"],b["id"]] if b is not None else ["NA"]*4
        correct = [int(score.box_hit(r,k)) for k in ("top1","top3")] if b is not None else ["NA"]*2
        w.writerow([r["query_id"],r["kind"],r["form"],r["method"],r["expected"]["frame_id"],
                    f["rank"],f["returned"]," ".join(f["first_three"]),*fields,
                    int(f["top1"]),int(f["top3"]),*correct])
        groups[r["form"],r["method"],r["kind"]].append(r)
    yield "questions.tsv.gz",output.getvalue().encode()
    counts = io.StringIO()
    w = csv.writer(counts,delimiter="\t",lineterminator="\n")
    w.writerow(["form","method","kind","n","frame_1","frame_3","box_pool","box_selected","joint_1","joint_3"])
    registered = Counter(t["kind"] for t in rows(BASE.parent/"probes/candidates.jsonl"))
    require(len(detail)==16632 and len(groups)==462*len(registered),"question count")
    for (form,method,kind),g in sorted(groups.items()):
        require(len(g)==registered[kind]==len({r["query_id"] for r in g}),"wrong category size")
        boxes = g[0]["box"] is not None
        require(all((x["box"] is not None)==boxes for x in g),"different candidate definitions")
        values = [sum(score.box_hit(r,key) for r in g) for key in ("pool","selected","top1","top3")] if boxes else ["NA"]*4
        w.writerow([form,method,kind,len(g),sum(x["units"]["frame"]["top1"] for x in g),
                    sum(x["units"]["frame"]["top3"] for x in g),*values])
    yield "by_kind.tsv",counts.getvalue().encode()


def main(save):
    if save:
        folder,out = original()
        plan.verify_frozen(folder)
        inputs,qs,data,ranks = score.replay(folder,out)
        require(len(ranks)==16632 and sha(out/"matches.jsonl")==load(out/"evaluation.json")["detail_sha256"],
                "original rank replay")
        result = verify(folder,out)
        for root,names in ((folder,INPUTS),(out,SEARCH)):
            for name in names:
                write_once(DEST/(name+".gz"),gzip.compress((root/name).read_bytes(),mtime=0))
        for name,raw in tables(result):
            write_once(DEST/name,gzip.compress(raw,mtime=0) if name.endswith(".gz") else raw)
    with TemporaryDirectory() as p:
        folder = Path(p)/"scene-v1"
        out = folder/"search/search-v1"
        for root,names in ((folder,INPUTS),(out,SEARCH)):
            for name in names:
                write_once(root/name,gzip.decompress((DEST/(name+".gz")).read_bytes()))
        detail = []
        report = verify(folder,out,detail)
        for name,raw in question_tables(detail):
            if save and not (DEST/name).exists():
                write_once(DEST/name,gzip.compress(raw,mtime=0) if name.endswith(".gz") else raw)
            buf = (DEST/name).read_bytes()
            require((gzip.decompress(buf) if name.endswith(".gz") else buf)==raw,"different question results")
        for name,raw in tables(report):
            existing = (DEST/name).read_bytes()
            require((gzip.decompress(existing) if name.endswith(".gz") else existing)==raw,"table differs")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--plan",action="store_true",help="check only sealed metadata")
    g.add_argument("--save",action="store_true",help="maintainer only, after vector and raw runs have finished")
    opt = cli.parse_args()
    if opt.plan:
        print("Verified plan",list(map(len,metadata())))
    else:
        main(opt.save)
