"""Register and compute diagnostic R5 layouts, with no access to reference classes per frame."""
import argparse
from pathlib import Path
import sys
import reduce

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from design import TRIALS, FRAME_IDS, BY_ID, s, require, tsv
from grid_pairs import score, decode, verified
import opportunity
import suppression

ROOT = HERE / "reports"
PLAN = HERE / "design.tsv"


def register(save=False):
    rows = [dict(**t.parameters(), image=key, policy=p)
            for t in TRIALS for key in FRAME_IDS for p in reduce.POLICIES]
    require(len(rows)==len({(r["run_id"],r["image"],r["policy"]) for r in rows})==576,"incomplete plan")
    score.publish(PLAN, tsv(rows), save)
    return rows


def load_inputs(t, configs):
    records, stamp = verified(t,configs[t.name])
    block = f"{t.model}-t{int(t.tiles)}-d{t.max_depth}"
    proof = HERE.parent/"pairs"/block/"proof.json"
    require(s.read(proof)["proofs"][t.name] == stamp and configs[t.name]["batch"] == 12, "different trial")
    primary = {r["image"]:r for r in records if r["mode"]=="r5-global"}
    local = {r["image"]:r for r in records if r["mode"]=="r5-local"}
    require(list(primary)==list(local)==FRAME_IDS and all(
        primary[k]["pool_file"] == local[k]["pool_file"] and primary[k]["pool_task"] == local[k]["pool_task"]
        for k in FRAME_IDS), "unpaired R5")
    events = {e["task"]:e for e in decode((score.REPORTS/t.name/"events.jsonl.gz").read_bytes())}
    pools = {}
    for key,r in primary.items():
        e = events[r["pool_task"]]
        require(e["source_ref"]==r["pool_file"] and e["id"]==key and e["run"]==t.name, "source mismatch")
        pool = opportunity.response(t,e)
        require(all(n["kind"]=="unknown" for n in pool["nodes"]), "unexpected initial role")
        calls = {}
        for mode in ("r5-global","r5-local"):
            indices = {x["task"].split("/")[2] for x in events.values() if x["id"]==key
                       and x["task"].startswith(mode+"/relationships/")}
            calls[mode] = {v for v in indices if "." not in v}
        expected = {str(i) for i in range((len(pool["nodes"])+11)//12)}
        require(calls["r5-global"]==calls["r5-local"]==expected,"wrong first pass")
        pools[key] = (pool, e["files"]["output.json"])
    return primary, pools, dict(trial=stamp, pair=s.sha(proof))


def compact(t, key, pool, sha, path):
    nodes = pool["nodes"]
    members = reduce.clusters(nodes)
    by_policy = reduce.select(nodes, members, score.metric.category)
    variants = {}
    for policy, kept in by_policy.items():
        groups = [[n["id"] for n in group] for group in s.choose_groups(kept,12)]
        edges = reduce.links(kept, suppression.holder)
        require(len(groups)==(len(kept)+11)//12 and len(set(k for g in groups for k in g))==len(kept),
                "invalid grouping")
        variants[policy] = dict(groups=groups, inside=edges)
    return dict(run=t.name, image=key, path=path, sha256=sha, incomplete=pool["incomplete"],
                clusters=members, variants=variants)


def manifest(proofs):
    files = [Path(__file__),HERE/"PLAN.md",PLAN,Path(reduce.__file__),Path(s.__file__),
             Path(suppression.__file__),Path(opportunity.__file__),Path(score.metric.__file__),
             Path(verified.__code__.co_filename)]
    return dict(sources=proofs,code={f.name:s.sha(f) for f in files})


def make(count,save=False):
    plan = register()
    configs = score.register()
    rows, proofs, actual = [],{},[]
    for t in TRIALS[:count*2]:
        sources, pools, proofs[t.name] = load_inputs(t,configs)
        for key in FRAME_IDS:
            output = compact(t,key,*pools[key],sources[key]["pool_file"])
            rows.append(output)
            for p in output["variants"]:
                actual.append(dict(**t.parameters(),image=key,policy=p))
        print(t.name,len(actual),flush=True)
    require(len(actual)==count*48 and actual==plan[:len(actual)],"design mismatch")
    raw = score.compressed(rows)
    meta = dict(**manifest(proofs),graphs=s.digest(raw),count=len(actual))
    folder = ROOT/f"{count:02d}"
    score.publish(folder/"graphs.jsonl.gz",raw,save)
    score.publish(folder/"generation.json",s.packed(meta)+b"\n",save)
    print("verified",len(actual),s.digest(meta))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage",choices=("plan","10","11","12"))
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    if args.stage=="plan":
        print(len(register(args.save)),s.sha(PLAN))
    else:
        make(int(args.stage),args.save)
