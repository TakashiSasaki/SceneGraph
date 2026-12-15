"""Which of the latest hits survive stricter same-position conflict handling?"""
import json
import argparse
from pathlib import Path

import assess as a
from recognition import iou

POLICIES = ("keep", "best", "abstain")
BOUND = .80


def reduce(row, policy):
    if row["edges"] or row["outcome"]!="ok" or policy not in POLICIES:
        raise ValueError("needs raw DINO nodes only")
    order = sorted(enumerate(row["nodes"]), key=lambda x:(-x[1]["score"],x[0]))
    decisions = []
    selected = set()
    for k, node in order:
        others = [(i, n, iou(node["bbox"],n["bbox"])) for i,n in order if n["label"] != node["label"]]
        rivals = [(i,n,d) for i,n,d in others if d>=BOUND]
        keep = (policy=="keep" or (not rivals if policy=="abstain" else
                                    not any(i in selected for i,_,_ in rivals)))
        if keep:
            selected.add(k)
        decisions.append(dict(frame=row["frame_id"],node=node["id"],label=node["label"],score=node["score"],
                              kept=keep,rivals=[dict(id=n["id"],label=n["label"],iou=d,score=n["score"])
                                                for i,n,d in rivals]))
    return dict(row,nodes=[v for k,v in enumerate(row["nodes"]) if k in selected]), decisions


def one(cond):
    dataset = "ego"
    rows = [r for r in a.frames.lines(a.EXP/"ego_frames.jsonl") if r["clip_id"]==a.BOX]
    qs = [q for q in a.frames.lines(a.EXP/"queries/ego.jsonl") if q["segment"]==a.BOX]
    pred = a.collect(dataset, a.BOX, list(a.s.METHODS), cond, "Q", "one-global", True)[False]
    dest = a.HERE/"reports"/a.BOX/cond/"all"
    base = a.read(dest/"hashes.json")
    if any(a.sha(dest/k)!=base[k] for k in ("metrics.tsv","last_ms.tsv","answers.json.gz","sources.json.gz")):
        raise ValueError("reference changed")
    earlier = a.gzip.decompress((dest/"answers.json.gz").read_bytes())
    old = json.loads(earlier)
    reports = {}
    details = {}
    counts, times = [], []
    for policy in POLICIES:
        current, decisions = {}, {}
        for fid, row in pred.items():
            current[fid], decisions[fid] = reduce(row,policy)
        details[policy] = decisions
        for method in a.s.METHODS:
            mode = "independent" if method=="K4" else "features"
            stats, answers = a.analyze(rows,current,method,mode,qs)
            prior = old[method+"/"+mode]
            if policy=="keep" and a.packed(answers)!=a.packed(prior):
                raise ValueError("baseline changed")
            changed = []
            for q, x, y in zip(qs, prior, answers, strict=True):
                def top(v):
                    if not v["ranked"]:
                        return "-", "-"
                    val = v["ranked"][0]
                    if val["last_seen_ms"]!=val["links"][0]["t_ms"]:
                        raise ValueError("not last")
                    return val["last_seen_ms"],val["links"][0]["event_id"]
                (old_t,old_id),(t,nid) = top(x),top(y)
                flag = ("same" if old_id==nid else "lost" if nid=="-" else
                        "earlier" if t<old_t else "other" if t==old_t else "later")
                times.append(dict(condition=cond,method=method,policy=policy,query=q["query_id"],text=q["text"],
                                  state=flag,before=old_t,after=t,before_id=old_id,after_id=nid))
                changed.append(flag)
            conflicts = sum(bool(d["rivals"]) for f in rows if method in f["selected"]
                            for d in decisions[f["frame_id"]] if d["kept"])
            counts.append(dict(condition=cond,method=method,policy=policy,nodes=stats["events"],
                               conflicting=conflicts,returned=stats["returned"],
                               lost=changed.count("lost"),earlier=changed.count("earlier"),
                               same_time_swap=changed.count("other"),later=changed.count("later")))
            reports[method+"/"+policy] = answers
    return counts, times, details, reports, base


def run(save):
    counts, times, files = [], [], {}
    refs = {}
    for cond in ("R2-D","R2-low"):
        c,t,details,reports,refs[cond] = one(cond)
        counts.extend(c)
        times.extend(t)
        files[cond+"-decisions.json.gz"] = a.compressed(details)
        files[cond+"-answers.json.gz"] = a.compressed(reports)
    files.update({"changes.tsv":a.encode(times),"counts.tsv":a.encode(counts)})
    files["versions.json"] = a.packed(dict(inputs=refs,threshold=BOUND,script=a.sha(Path(__file__)),
                                                files={k:a.digest(d) for k,d in files.items()}))+b"\n"
    for k,d in files.items():
        a.save_or_compare(a.HERE/"reports/overlap"/k,d,save)
    print(len(times),len(counts),a.digest(files["changes.tsv"]))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    run(p.parse_args().save)
