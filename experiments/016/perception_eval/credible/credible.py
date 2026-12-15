"""Replay the fixed temporal and query agreement controls without feeding labels into retrieval."""
import argparse
from collections import defaultdict
import csv
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"five_score"))
from compare import r, s, e, assess, project, additional, check, sha, digest, packed, replay

POLICIES = ("latest","cut50","cut70","relative","five","grouped","either","previous","combined","guard")
MODES = ["latest"]+[p+suffix for p in POLICIES[1:] for suffix in ("","_back")]


def overlap(node,other):
    return max((s.iou(node["bbox"],x["bbox"]) for x in other),default=0.)


def rank(query,pool):
    by_frame = defaultdict(list)
    for item in query["orders"]["latest"]:
        by_frame[item["frame"]].append(item)
    prev = dict(zip(query["selected"][1:],query["selected"][:-1]))
    original = query["orders"]["latest"]
    peak = max((n["score"] for n in original),default=0.)
    flags = []
    orders = {k:[] for k in MODES}
    for i,node in enumerate(original):
        f = node["frame"]
        check(node["t_us"]<=query["at_us"] and f in query["selected"],"future")
        label = query["label"]
        five = pool["five",f]
        five_iou = overlap(node,[x for x in five if x["label"]==label])
        grouped_iou = overlap(node,[x for x in pool["grouped",f] if x["label"]==label])
        other_iou = overlap(node,[x for x in five if x["label"]!=label])
        prev_iou = overlap(node,[x for x in by_frame.get(prev.get(f),[])
                                 if 0<node["t_us"]-x["t_us"]<=1_500_000])
        primary = five_iou>=.50
        second = grouped_iou>=.50
        stable = prev_iou>=.30
        confident = node["score"]>=.50
        accept = dict(latest=True,cut50=confident,cut70=node["score"]>=.70,
                      relative=node["score"]>=.8*peak,five=primary,grouped=second,
                      either=primary or second,previous=stable,
                      combined=primary or (confident and stable),guard=primary or other_iou<.80)
        check(tuple(accept)==POLICIES,"policy list")
        for k,ok in accept.items():
            if ok:
                orders[k].append(i)
        flags.append(dict(five=five_iou,grouped=grouped_iou,other=other_iou,previous=prev_iou))
    for p in POLICIES[1:]:
        keep = set(orders[p])
        orders[p+"_back"] = orders[p]+[i for i in range(len(original)) if i not in keep]
    key = {k:v for k,v in query.items() if k!="orders"}
    return dict(**key,original=original,checks=flags,orders=orders)


def rankings(save):
    pred,questions,plan = r.run(False)
    five,proof,qs = additional()
    restored = replay.compress(project(five,qs))
    check(sha(EXP/"five_score/tables/orders.jsonl.gz")==digest(restored),"additional orders")
    pool = defaultdict(dict)
    for row in pred+five:
        group,cut = row["condition"].split("-")
        if group=="single":
            continue
        group_index = pool[row["clip"],cut]
        k = (group,row["frame"])
        check(k not in group_index and (row["status"]=="ok" or not row["nodes"]),"duplicate or failed")
        group_index[k] = row["nodes"]
    rows = [rank(q,pool[q["clip"],q["condition"].split("-")[1]])
            for q in questions if q["condition"].startswith("single-")]
    check(len(rows)==500 and len(pool)==50,"cohort")
    data = replay.compress(rows)
    record = dict(source=digest(plan),five=digest(proof),code=sha(Path(__file__)),plan=sha(HERE/"PLAN.md"),
                  reconstructed=digest(restored),orders=digest(data),count=len(rows),rules=MODES)
    replay.store({"orders.jsonl.gz":data,"ranks.json":packed(record)+b"\n"},HERE/"tables",save)
    return rows,record


def run(save):
    orders,record = rankings(save)
    refs = assess.refs()
    times = s.official_timeline(refs)
    annotations = {x["video"]:s.references(x)[0] for x in refs}
    scores = []
    for row in orders:
        q = dict(row,orders={k:[row["original"][i] for i in v] for k,v in row["orders"].items()})
        for rule in MODES:
            scores.append(e.assess_one(q,annotations[q["clip"]],times[q["clip"]],rule))
    check(len(scores)==9500,"scope")
    old_path = EXP/"last_seen/tables/queries.tsv.gz"
    with gzip.open(old_path,"rt",encoding="utf8") as f:
        baseline = [x for x in csv.DictReader(f,delimiter="\t")
                    if x["condition"].startswith("single-") and x["rule"]=="latest"]
    check(s.encode(baseline)==s.encode([x for x in scores if x["rule"]=="latest"]),"baseline mismatch")
    clips = sorted(times)
    weights = e.bootstrap(clips)
    summary = list(e.summarize(scores))
    index = defaultdict(dict)
    for a in scores:
        if a["positive"]:
            index[a["limit"],a["condition"],a["rule"]][a["clip"],a["label"]] = a
    pairs = []
    for (limit,c,rule),group in sorted(index.items()):
        base = index[limit,c,"latest"]
        for metric in ("second_1","second_3"):
            pairs.append(dict(limit=limit,condition=c,rule=rule,metric=metric,
                             **e.paired(base,group,clips,weights,metric)))
        for key,row in group.items():
            b = base[key]
            if rule.endswith("_back"):
                check(row["candidates"]==b["candidates"] and
                      bool(row["rank_second"])==bool(b["rank_second"]),"lost fallback")
            elif row["rank_second"]:
                check(b["rank_second"] is not None,"invented candidate")
    check(len(summary)==456 and len(pairs)==152,"summary count")
    files = {"queries.tsv.gz":s.encode(scores,compress=True),"summary.tsv":s.encode(summary),
             "pairs.tsv":s.encode(pairs)}
    report = dict(retrieval=digest(record),comparison=sha(old_path),annotation=sha(assess.TRUTH),
                  source={x.__name__:sha(Path(x.__file__)) for x in (r,s,e,assess,sys.modules["compare"])},
                  draws=e.DRAWS,seed=e.SEED,hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(report)+b"\n"
    replay.store(files,HERE/"tables",save)
    print(s.encode([a for a in summary if a["limit"]=="full" and a["condition"]=="single-30"
                    and a["label"]=="all"]).decode())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
