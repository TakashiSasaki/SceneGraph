"""C02 paired diagnostics. Run only after both registered thresholds have been replayed."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import checkpoint as ck
from design import HERE, FRAME_IDS, Trial, require, s, tsv
import score
from relation_splits import repeats
import relation_splits

VISUAL = {"zones", "names", "objects", "relationships", "review"}
MEASURES = ("pool_box","pool_typed","generated_box","scored_box","scored_typed",
            "scored_box_hit","scored_typed_hit","scored_typed_unique","two_box","two_typed")


def decode(data):
    return [json.loads(x) for x in gzip.decompress(data).splitlines()]


def verified(t, cfg):
    root = ck.ROOT/t.name
    files = {k:(root/k).read_bytes() for k in ("summary.tsv","objects.jsonl.gz")}
    require((root/"proof.json").read_bytes()==s.packed(ck.evidence(t,cfg,files))+b"\n","changed replay")
    rows = decode(files["objects.jsonl.gz"])
    require([(r["mode"],r["image"]) for r in rows]==[(m,i) for m in t.modes for i in FRAME_IDS],
            "different trial")
    return rows,s.sha(root/"proof.json")


def inspect_problem(x, output):
    data = output.get("data") or {}
    ns = data.get("nodes",[]) if isinstance(data,dict) else []
    ids = Counter(z["id"] for z in ns if isinstance(z,dict) and isinstance(z.get("id"),str))
    graph = x["stage"] in {"relationships","review"}
    repeat = repeats(output) if graph and x["outcome"]=="truncated" else None
    return dict(run=x["run"],task=x["task"],attempt=x["attempt"],source=x["source_ref"],
                stage=x["stage"],outcome=x["outcome"],error=x["error"],tokens=x["tokens"],
                hit_limit=x["hit_limit"],items=x["items"],written_edges=repeat,
                duplicates=sorted(k for k,n in ids.items() if n>1),
                empty_label=any(isinstance(n,dict) and not str(n.get("label","")).strip() for n in ns),
                bad_kind=graph and any(n.get("kind") not in s.base.KINDS for n in ns if isinstance(n,dict)))


def costs(t):
    path = score.REPORTS/t.name
    receipt = s.read(path/"receipt.json")
    events = decode((path/"events.jsonl.gz").read_bytes())
    require(len(events)==receipt["tasks"]==len({x["task"] for x in events}) and
            Counter(x["stage"] for x in events)==receipt["stages"], "event inventory")
    by_stage, problems, attempts = defaultdict(Counter), [], set()
    for x in events:
        require(x["run"]==t.name and x["id"] in FRAME_IDS, "wrong event")
        stage = x["stage"]
        if stage not in VISUAL | {"grounding"}:
            continue
        stats = by_stage[stage]
        stats[x["outcome"]] += 1
        stats["calls"] += 1
        reused = x["state"]=="reused"
        stats["reuse"] += int(reused)
        if reused:
            require(x["seconds"] is None and x["reused_from"], "reuse cost")
        else:
            require(x["attempt"] not in attempts and x["seconds"] is not None, "double cost")
            attempts.add(x["attempt"])
            stats["seconds"] += x["seconds"]
            stats["tokens"] += x["tokens"] or 0
        if x["outcome"]=="ok" and not x["hit_limit"]:
            continue
        f = t.folder/x["source_ref"]
        require(f.name=="output.json" and f.parent.name==x["attempt"] and
                s.sha(f)==x["files"]["output.json"],"changed problem response")
        raw = s.read(f)
        require(raw["outcome"]==x["outcome"],"wrong status")
        issue = inspect_problem(x,raw["result"] or {})
        problems.append(issue)
        stats["limit"] += int(x["hit_limit"])
        stats["duplicate_id"] += int(bool(issue["duplicates"]))
        stats["empty_label"] += int(issue["empty_label"])
        stats["repeated_cut"] += int(bool((issue["written_edges"] or {}).get("repeated")))
    fields = "calls reuse ok invalid truncated limit duplicate_id empty_label repeated_cut tokens".split()
    table = []
    for stage,row in sorted(by_stage.items()):
        table.append(dict(run=t.name,stage=stage,**{k:row[k] for k in fields},
                          other=row["calls"]-row["ok"]-row["invalid"]-row["truncated"],
                          seconds=round(row["seconds"],3)))
    require(t.threshold!=30 or by_stage.keys()<={"relationships"}, "projected detector rerun")
    return table,problems


def marks(cell, field):
    key, attr = field.split("_",1)
    if key=="two":
        return {o["id"] for o in cell["objects"] if o.get("two_inside",{}).get(attr)}
    return {o["id"] for o in cell["objects"] if o[key].get(attr)}


def contrast(axis, a, b):
    require(a["image"]==b["image"] and [(x["id"],x["parent"],x["predicate"]) for x in a["objects"]] ==
            [(x["id"],x["parent"],x["predicate"]) for x in b["objects"]], "different reference")
    result = dict(axis=axis,image=a["image"],before=a["run"],source=a["mode"],after=b["run"],mode=b["mode"],
                  initial=a["status"],final=b["status"],pool_delta=b["counts"]["pooled"]-a["counts"]["pooled"])
    for k in MEASURES:
        left,right = marks(a,k),marks(b,k)
        for suffix,ids in (("_gain",right-left),("_loss",left-right)):
            result[k+suffix] = len(ids)
            result[k+suffix+"_ids"] = ",".join(sorted(ids)) or "-"
    return result


def summarize(pairs):
    groups = defaultdict(Counter)
    for r in pairs:
        c = groups[r["axis"],r["before"],r["source"],r["after"],r["mode"]]
        c.update(n=1, recovered=int(r["initial"]!="ok" and r["final"]=="ok"),
                 newly_incomplete=int(r["initial"]=="ok" and r["final"]!="ok"),
                 pool_delta=r["pool_delta"])
        c.update({k:v for k,v in r.items() if k.endswith(("_gain","_loss"))})
    require(all(x["n"]==len(FRAME_IDS) for x in groups.values()), "partial comparison")
    return [dict(axis=axis,before=before,source=source,after=after,mode=mode,**v)
            for (axis,before,source,after,mode),v in sorted(groups.items())]


def run(model, tiles, depth, save):
    configs = score.register()
    name = f"{model}-t{tiles}-d{depth}"
    cache, proofs = {}, {}
    def load(t):
        if t not in cache:
            rs, proofs[t.name] = verified(t,configs[t.name])
            cache[t] = {(x["mode"],x["image"]):dict(x,run=t.name) for x in rs}
        return cache[t]
    pairs, costs_all, problems, table = [], [], [], []
    for threshold in (20,30):
        t = Trial(model,bool(tiles),depth,threshold)
        current = load(t)
        stages, issues = costs(t)
        costs_all.extend(stages)
        problems.extend(issues)
        for mode in t.modes:
            counts = Counter()
            for i in FRAME_IDS:
                counts.update(current[mode,i]["counts"])
            cols = ("ok pooled pool_box pool_typed generated_box scored_box scored_typed "
                    "box_edges hits scored_typed_unique two_box two_typed pool_incomplete graph_incomplete").split()
            table.append(dict(**t.parameters(),mode=mode,**{k:counts[k] for k in cols}))
            contrasts = []
            if depth:
                contrasts.append(("depth",Trial(model,bool(tiles),depth-1,threshold),mode))
            if tiles:
                contrasts.append(("tiles",Trial(model,False,depth,threshold),mode))
            if threshold==30:
                contrasts.append(("threshold",Trial(model,bool(tiles),depth,20),mode))
            if model=="G":
                contrasts.append(("model",Trial("Q",bool(tiles),depth,threshold),mode))
            if mode.endswith("local"):
                contrasts.append(("local",t,mode.replace("local","global")))
            if threshold==20 and mode.startswith("r5-"):
                contrasts.append(("R5",t,mode.replace("r5-","r1-")))
            for axis,base,orig in contrasts:
                a = load(base)
                pairs.extend(contrast(axis,a[orig,i],current[mode,i]) for i in FRAME_IDS)
    summary = summarize(pairs)
    expected = 7 + 6*(int(depth>0)+int(tiles>0)+int(model=="G"))
    require(len(summary)==expected and len(pairs)==expected*6 and len(table)==6, "absent contrast")
    files = {"conditions.tsv":tsv(table),"pairs.tsv":tsv(summary),"photos.tsv":tsv(pairs),
             "cost.tsv":tsv(costs_all),"issues.jsonl.gz":score.compressed(problems)}
    receipt = dict(block=name, proofs=proofs, comparisons=len(pairs), issues=len(problems),
                   code=s.sha(Path(__file__)), repetitions=s.sha(Path(relation_splits.__file__)),
                   hashes={k:s.digest(v) for k,v in files.items()})
    files["proof.json"] = s.packed(receipt)+b"\n"
    for f,body in files.items():
        score.publish(HERE/"pairs"/name/f,body,save)
    print(name,len(pairs),len(problems),s.digest(receipt))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=("Q","G"))
    cli.add_argument("tiles",type=int,choices=(0,1))
    cli.add_argument("depth",type=int,choices=(0,1,2))
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.model,args.tiles,args.depth,args.save)
