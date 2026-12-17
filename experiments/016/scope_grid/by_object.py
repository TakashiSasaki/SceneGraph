"""Separate visible contents from boxes and background, using two frozen mappings."""
import argparse
from collections import Counter, defaultdict
import gzip
from pathlib import Path
from grid_pairs import HERE, Trial, decode, require, s, score, tsv, verified

GROUPS = dict(bottle="item", battery="item", can="item", box="box", desk="other", room="other")
SIZES = Counter(bottle=4, battery=5, can=11, box=40, desk=6, room=6)
LAYERS = ("pool", "generated", "scored")


def nodes_of(t, event, path):
    loc = t.folder/path
    require(event["source_ref"]==path and loc.name=="output.json" and
            loc.parent.name==event["attempt"] and event["files"]["output.json"]==s.sha(loc), "unsealed file")
    output = s.read(loc)
    require(event["outcome"]==output["outcome"],"attempt outcome")
    nodes = output["result"]["nodes"]
    lookup = {n["id"]:n for n in nodes}
    require(len(lookup)==len(nodes), "duplicate")
    return lookup


def observation(nodes, ref, layer):
    row = ref[layer]
    xy, same = row["box"], row["typed"]
    def candidate(key):
        if not key:
            return None
        n = nodes[key]
        return dict(id=key, label=n["label"], normalized=score.metric.category(n),
                    box=n["bbox"], score=n.get("score"))
    a, b = candidate(xy), candidate(same)
    require(not b or b["normalized"]==ref["category"], "class mismatch")
    counts = dict(visible=1, position=int(bool(xy)), fixed=int(bool(a) and a["normalized"]==ref["category"]),
                  typed=int(bool(same)), reassigned=int(bool(same) and same!=xy),
                  parents=int(bool(ref["parent"])), paired=int(row.get("typed_both",False)),
                  hit=int(row.get("typed_hit",False)), unique=int(row.get("typed_unique",False)))
    return dict(position=a,typed=b,counts=counts)


def audit(t, configs, proof):
    verified_rows, seal = verified(t,configs[t.name])
    require(proof["proofs"][t.name]==seal, "pair changed")
    base = score.REPORTS/t.name
    receipt = s.read(base/"receipt.json")
    file = base/"events.jsonl.gz"
    require(s.sha(file)==receipt["hashes"][file.name],"events changed")
    events = {x["task"]:x for x in decode(file.read_bytes())}
    require(len(events)==receipt["tasks"],"duplicate event")
    details, counts, pools = [], defaultdict(Counter), {}
    for x in verified_rows:
        mode, im = x["mode"], x["image"]
        require(pools.setdefault((mode[:2],im),x["pool_file"])==x["pool_file"],"changed pool")
        pool = nodes_of(t,events[x["pool_task"]],x["pool_file"])
        final = nodes_of(t,events[x["decision_task"]],x["final_file"])
        selected = dict(pool=pool, generated=final, scored=final if x["status"]=="ok" else {})
        for ref in x["objects"]:
            cat = ref["category"]
            evidence = dict(run=t.name, mode=mode, image=im, status=x["status"], id=ref["id"], category=cat,
                            group=GROUPS[cat], parent=ref["parent"], predicate=ref["predicate"],
                            pool_file=x["pool_file"], final_file=x["final_file"])
            for layer,nodes in selected.items():
                v = observation(nodes,ref,layer)
                evidence[layer]=v
                for k in ("all",cat) + ((GROUPS[cat],) if cat!=GROUPS[cat] else ()):
                    counts[mode,layer,k].update(v["counts"])
            details.append(evidence)
    table=[]
    for mode in t.modes:
        require(Counter(e["category"] for e in details if e["mode"]==mode)==SIZES,"reference classes")
        orig = sum((Counter(r["counts"]) for r in verified_rows if r["mode"]==mode),Counter())
        for layer in LAYERS:
            all_counts=counts[mode,layer,"all"]
            require(all_counts["visible"]==72 and all_counts["parents"]==66, "denominator")
            require((all_counts["position"],all_counts["typed"],all_counts["paired"],all_counts["unique"])==
                    tuple(orig[layer+"_"+k] for k in ("box","typed","typed_both","typed_unique")),"stored totals")
            require(all_counts==sum((counts[mode,layer,k] for k in ("item","box","other")),Counter()), "groups")
            if layer=="scored":
                require(all_counts["hit"]==orig["hits"],"official edges")
            for k in ("all","item","box","other","bottle","can","battery","desk","room"):
                table.append(dict(**t.parameters(),mode=mode,layer=layer,group=k,**counts[mode,layer,k]))
    return table,details


def run(model,tiles,depth,save=False):
    configs=score.register()
    block=f"{model}-t{tiles}-d{depth}"
    seal=HERE/"pairs"/block/"proof.json"
    proof=s.read(seal)
    require(proof["block"]==block,"block")
    tables, cases=[],[]
    for cutoff in (20,30):
        rows, info=audit(Trial(model,bool(tiles),depth,cutoff),configs,proof)
        tables.extend(rows)
        cases.extend(info)
    require(len(tables)==162 and len({(x["run"],x["mode"],x["image"],x["id"]) for x in cases})
            ==len(cases)==432, "incomplete rows")
    files={"summary.tsv":tsv(tables),
           "cases.jsonl.gz":gzip.compress(b"".join(s.packed(x)+b"\n" for x in cases),mtime=0)}
    meta=dict(block=block,source=s.sha(seal),cases=len(cases),code=s.sha(Path(__file__)),
              protocol=s.sha(HERE/"OBJECTS.md"),hashes={k:s.digest(b) for k,b in files.items()})
    files["proof.json"]=s.packed(meta)+b"\n"
    for file,data in files.items():
        score.publish(HERE/"objects"/block/file,data,save)
    print(block,len(cases),s.digest(meta))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("model",choices=("Q","G"))
    cli.add_argument("tiles",type=int,choices=(0,1))
    cli.add_argument("depth",type=int,choices=(0,1,2))
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    run(args.model,args.tiles,args.depth,args.save)
