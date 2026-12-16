"""Export an offline query inspector for measured retrievals. Do not perform inference."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from search_saved import S, MODES, METHODS, POLICIES, TOTAL, c, digest, packed, require, result, select, sha

ROOT = S.parents[2]
SCENES = dict(shelf="棚", crowded="多数の物が入った箱", room="部屋", desk="机", books="本棚",
              warehouse="倉庫", boxes="複数の箱", nested="多段収納")


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    b = path.read_bytes()
    if path.suffix == ".gz":
        b = gzip.decompress(b)
    if ".tsv" in path.name:
        return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig")), delimiter="\t"))
    return [json.loads(l) for l in b.splitlines()]


def resource(path):
    file = path.resolve()
    require(file.is_file() and file.is_relative_to(ROOT), "outside project or absent "+str(file))
    return Path(os.path.relpath(file, HERE)).as_posix()


def photos():
    refs, questions = c.refs()
    inputs = {r["id"]:r for r in rows(S/"panel/inputs.jsonl")}
    catalog = {r["id"]:r for r in rows(S/"panel/catalog.jsonl")}
    cases = {}
    for q in questions:
        if q["kind"] != "where":
            continue
        i = q["image"]
        meta, a, ref = catalog[i], inputs[i], refs[i]
        path = ROOT/a["path"]
        require(i not in cases and meta["medium"] == ref["medium"] and meta["scene"] == ref["scene"]
                and sha(path) == a["sha256"] and ref["complete"] == (meta["medium"] == "synthetic"), "source "+i)
        cases[i] = dict(id=i, medium=meta["medium"], scene=SCENES[meta["scene"]], file=resource(path),
                        credits=resource(S.parent/meta["credits"]), size=meta["size"], sha256=a["sha256"],
                        query=q, reference=[{k:ref["nodes"][t][k] for k in ("name","bbox","category","code")}
                                            for t in q["path"]])
    require(len(cases) == 24 and Counter(x["scene"] for x in cases.values()) ==
            Counter({name:3 for name in SCENES.values()}), "scene coverage")
    return cases


def recompute(x, photo, lookup):
    q = photo["query"]
    require(x["sha256"] == photo["sha256"] and x["question"] == q["id"] and x["medium"] == photo["medium"]
            and x["predicates"] == q["predicates"] and SCENES[x["scene"]] == photo["scene"]
            and all(q[k] == v for k,v in x["query"].items()), "source mismatch")
    nodes = {n["id"]:n for n in x["nodes"]}
    require(len(nodes) == len(x["nodes"]) and [v["path"][0] for v in x["cards"]] == x["order"][:3],
            "missing or duplicate candidate")
    for rank, card in enumerate(x["cards"], 1):
        require(card["rank"] == rank and card["boxes"] == [nodes[k]["bbox"] for k in card["path"]]
                and len(card["path"]) == len(card["links"])+1, "wrong rank or rectangle")
    by_policy = {}
    for pol in POLICIES:
        stats, pred = result(x["cards"],select(x["cards"],pol),x["expected"],q["predicates"],
                             x["medium"] == "synthetic",x["outcome"] == "ok")
        r = lookup[x["family"],x["condition"],x["image"],pol]
        require(x["predictions"][pol] == pred and all(stats[k] == int(r[k]) for k in TOTAL)
                and all(r[k] == x[k] for k in ("question","scene","sha256","outcome","medium")), "score mismatch")
        by_policy[pol] = [y["rank"] for y in pred]
    cards = []
    for card, score in zip(x["cards"], x["predictions"]["top3"], strict=True):
        nodes_on_path = [{k:nodes[i].get(k,"") for k in ("id","bbox","label","color","text")} for i in card["path"]]
        cards.append(dict(nodes=nodes_on_path, links=card["links"], status=card["status"], rank=score["rank"],
                          score={k:v for k,v in score.items() if k!="rank"}))
    return dict(outcome=x["outcome"], graph=x["graph"], cards=cards, ranks=by_policy)


def group_metrics(cases, families):
    # Per-question union is a diagnostic ceiling. Never sum repeated questions as independent photos.
    out = []
    for group in (*families, "any"):
        for scene, ja in SCENES.items():
            for medium, n in (("real",2),("synthetic",1)):
                for policy in POLICIES:
                    block = [r for r in cases if r["scene"] == scene and r["medium"] == medium
                             and r["policy"] == policy and (group == "any" or r["family"] == group)]
                    images = sorted({r["image"] for r in block})
                    expected = sum(METHODS[f] for f in families if group in (f,"any"))
                    require(len(images) == n and len(block) == expected*n, "scene denominator")
                    result = dict(family=group,scene=scene,ja=ja,medium=medium,policy=policy,methods=expected,images=n)
                    for metric in ("available","shown","target","guided","first","full","review","bad_path"):
                        ids = sorted({r["image"] for r in block if int(r[metric]) == 1})
                        result[metric] = len(ids)
                        result[metric+"_ids"] = "|".join(ids) or "-"
                    out.append(result)
    return out


def assemble(mode):
    source = HERE.parent/"reports"/mode
    seal = read(source/"receipt.json")
    require(mode == seal["mode"] and all(sha(S/k) == v for k,v in seal["sources"].items()) and
            all(sha(source/k) == v for k,v in seal["files"].items()), "run the original analysis first")
    panel = photos()
    cases = rows(source/"cases.tsv.gz")
    index = {(r["family"], r["condition"], r["image"], r["policy"]): r for r in cases}
    records = rows(source/"evidence.jsonl.gz")
    methods = {}
    for r in records:
        key = r["family"] + "/" + r["condition"]
        data = methods.setdefault(key, {})
        require(r["family"] in MODES[mode] and r["image"] not in data, "wrong or duplicate output")
        data[r["image"]] = recompute(r,panel[r["image"]],index)
    require(all(d.keys() == panel.keys() for d in methods.values()) and len(methods) == seal["methods"]
            and len(index) == len(cases) == seal["cases"] == len(records)*4 == seal["graphs"]*4,
            "incomplete outputs")
    scene = group_metrics(cases, MODES[mode])
    data = dict(panel=panel,methods=methods,receipt=sha(source/"receipt.json"))
    files = {mode+".js":b"register("+packed(data)+b")\n", mode+".tsv":c.as_tsv(scene)}
    pins = {p.name:sha(p) for p in (Path(__file__),S/"panel/catalog.jsonl",source/"receipt.json")}
    files[mode+"-proof.json"] = packed(dict(inputs=pins,outputs={k:digest(v) for k,v in files.items()},
                                            graphs=len(records),cases=len(index),rows=len(scene)))+b"\n"
    return files


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=["current","subject"])
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    files = assemble(args.mode)
    for key,value in files.items():
        dest = HERE/key
        if args.save and not dest.exists():
            with dest.open("xb") as f:
                f.write(value)
        require(dest.read_bytes() == value, "recompute mismatch "+key)
    print(args.mode, digest(files[args.mode+"-proof.json"]))
