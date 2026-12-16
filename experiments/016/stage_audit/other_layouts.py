"""Test the layouts fixed on r22 on the other 23 development arrangements. CPU only."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import gzip
import json

import layouts
from replay import EXP, HERE, digest, lines, packed, read, render, require, sha

SOURCE = EXP/"render3d_eval/reports/detectors-144-v1"
OUTPUT = HERE/"reports/layout-other"
METHODS = {"standard":("top","registered"), "left_enclose":("left","enclose"),
           "top_enclose":("top","enclose"), "left_only":("left","none"),
           "split_enclose":("split","enclose"), "top_only":("top","none")}
CONDITIONS = ("R2-D","R2-low",render.CONTROL)
KINDS = ("inside","on","part_of","located_in")


def available(groups, hint):
    by_child = {}
    for g in groups:
        eligible = set(g["primary"]+g["extra"][hint])
        for i in g["primary"]:
            require(i not in by_child,"repeated subject")
            by_child[i] = eligible-{i}
    return by_child


def trace(nodes, details):
    by_id = {d["truth_id"]:d for d in details if d["pixels"]}
    require(len(by_id)==sum(bool(d["pixels"]) for d in details),"ambiguous truth ID")
    groups = {k:layouts.group_ids(nodes,k) for k in sorted({order for order,hint in METHODS.values()})}
    offered = {tag:available(groups[order],hint) for tag,(order,hint) in METHODS.items()}
    pairs = []
    for k, d in by_id.items():
        if d["parent"] not in by_id:
            continue
        p = by_id[d["parent"]]
        require(d["relation"] in KINDS, "unlisted relation")
        i,j = d["prediction"],p["prediction"]
        both = i is not None and j is not None
        if both:
            require(i!=j and i in offered["standard"] and j in offered["standard"], "unmatched pair")
        typed = both and bool(d["name_correct"] and p["name_correct"])
        seen = [tag for tag,scope in offered.items() if both and j in scope[i]]
        require(not (len(nodes)<=layouts.BATCH and both) or len(seen)==len(METHODS),"missing one-batch pair")
        pairs.append(dict(child=k,parent=d["parent"],relation=d["relation"],subject=i,target=j,
                          both=both,typed=typed,shown=seen))
    return groups,pairs


def records():
    summary = read(SOURCE/"summary.json")
    require(sha(SOURCE/"matches.jsonl.gz")==summary["sha256"]["matches.jsonl.gz"],"match file changed")
    require(all(sha(render.ROOT/p)==h for p,h in summary["program"].items()),"audit program changed")
    require(summary["plan"]==sha(render.DATA/"plan.json"),"different reference plan")
    matches = {}
    for line in gzip.decompress((SOURCE/"matches.jsonl.gz").read_bytes()).splitlines():
        r = json.loads(line)
        if r["condition"] in CONDITIONS and r["meta"]["clip_id"]!="r22":
            key = (r["meta"]["id"],r["condition"])
            require(key not in matches,"repeated stored result")
            matches[key] = r
    frames,specs = render.catalog()
    arcs,cfg = render.open_runs(frames,"rest")
    require(len(arcs)==138 and len(matches)==len(arcs)*len(CONDITIONS) and
            all(summary["archives"][k]==v for k,v in cfg.items()),"different render archive")
    for frame_id in sorted(arcs):
        unit = render.sample(frames[frame_id],specs[frame_id])
        require(summary["inputs"][frame_id]==dict(receipt=unit["receipt_sha256"],mask=unit["mask_sha256"],
                image=unit["source"]["sha256"]), "changed reference "+frame_id)
        for cond in CONDITIONS:
            if cond==render.CONTROL:
                pred = render.oracle(unit)
                fp = None
            else:
                pred,fp = render.prediction(arcs[frame_id],unit,cond,summary["selected"])
                require(pred and pred["outcome"]=="ok" and fp,"missing detector")
            record = matches[frame_id,cond]
            fresh = render.score(unit,pred)
            require(all(packed(fresh[k])==packed(record[k]) for k in ("details","counts","breakdown","outcome")) and
                    record["meta"]==unit["meta"] and pred.get("source_ref")==record["source_ref"],
                    "changed object matches "+frame_id)
            groups,pairs = trace(pred["nodes"],fresh["details"])
            count = fresh["breakdown"]["all"]
            require(count.get("parent_visible",0)==len(pairs) and
                    count.get("endpoints_matched",0)==sum(x["both"] for x in pairs),"parent count changed")
            yield dict(meta=unit["meta"],condition=cond,source=record["source_ref"],fingerprint=fp,
                       nodes=len(pred["nodes"]),groups=groups,pairs=pairs)


def summarize(rows):
    totals = defaultdict(Counter)
    for row in rows:
        n = row["nodes"]
        scene = row["meta"]["scene"]
        clip = row["meta"]["clip_id"]
        for part in ("all", "multi" if n>layouts.BATCH else "single", "scene-"+str(scene), clip):
            for method,(order,hint) in METHODS.items():
                c = totals[(row["condition"],part,method)]
                groups = row["groups"][order]
                c.update(frames=1,nodes=n,calls=len(groups),extra=sum(len(g["extra"][hint]) for g in groups))
                for x in row["pairs"]:
                    shown = method in x["shown"]
                    baseline = "standard" in x["shown"]
                    for prefix in ("",x["relation"]+"_"):
                        for k,v in (("pairs",1),("both",x["both"]),("shown",shown),("typed",x["typed"]),
                                    ("typed_shown",shown and x["typed"]),("gained",shown and not baseline),
                                    ("lost",baseline and not shown)):
                            c[prefix+k] += int(v)
    result = []
    for (condition,part,method), c in sorted(totals.items()):
        ref = totals[condition,part,"standard"]
        require(c["calls"]==ref["calls"] and c["frames"]==ref["frames"], "call count changed")
        for prefix in ("",*(k+"_" for k in KINDS)):
            require(c[prefix+"shown"]==ref[prefix+"shown"]+c[prefix+"gained"]-c[prefix+"lost"] and
                    c[prefix+"typed_shown"]<=c[prefix+"shown"]<=c[prefix+"both"]<=c[prefix+"pairs"],
                    "paired counts")
        result.append(dict(condition=condition,part=part,method=method,**c))
    return result


def run(save):
    rows = list(records())
    require({r["meta"]["scene"] for r in rows}==set(range(8)) and
            len({r["meta"]["clip_id"] for r in rows})==23,"wrong scenes")
    stats = summarize(rows)
    base = [r for r in stats if r["method"]=="standard" and r["part"]=="all"]
    require(len(base)==3 and all(r["pairs"]==2339 and r["frames"]==138 for r in base),"different denominator")
    data = {"trace.jsonl.gz":gzip.compress(lines(rows),mtime=0), "summary.json":packed(stats)+b"\n"}
    files = (SOURCE/"summary.json",Path(__file__),Path(layouts.__file__),Path(layouts.pc.__file__),
             Path(layouts.pc.rp.__file__),EXP/"staged.py")
    data["receipt.json"] = packed(dict(inputs={f.relative_to(EXP).as_posix():sha(f) for f in files},
              methods=METHODS,outputs={k:digest(v) for k,v in data.items()}))+b"\n"
    if save:
        OUTPUT.mkdir(parents=True,exist_ok=True)
    for name,b in data.items():
        p = OUTPUT/name
        if save and not p.exists():
            with p.open("xb") as h:
                h.write(b)
        require(p.read_bytes()==b, "existing output mismatch "+name)
    print(sha(OUTPUT/"receipt.json"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    run(cli.parse_args().save)
