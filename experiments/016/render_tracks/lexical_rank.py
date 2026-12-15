"""CPU-only replay of saved DINO scores. Freeze tracks and Japanese ranks before physical evaluation."""
from collections import defaultdict
from pathlib import Path
import argparse
import gzip
import json
import sys
from unittest.mock import patch

import predict as p
from predict import ROOT, EXP, require, sha, packed, digest, read
sys.path.insert(0, str(EXP / "render3d_eval"))
import dino_stages as stages
from dino_audit import rows_from_archive
import find_history
import render_search as search

OPTIONS = {c["name"]:c for c in stages.conditions()}
CONFIGS = ("R2-D", "R2-low", "box30-phrase25", "box20-phrase25", "box30-text35")
GEOMETRY = {k:("R2-geo" if k=="R2-D" else k+"-geo") for k in CONFIGS}
NAMES = [v for c in CONFIGS for v in (c, GEOMETRY[c])]
SCRIPTS = [*p.SCRIPTS, Path(__file__).resolve(), Path(stages.__file__),
           EXP/"render3d_eval/dino_audit.py", EXP/"replay_dino.py", EXP.parent/"015/detector_extras.py"]
TIMES = [0,700,60000,60700,120000,120700]


def zjson(data):
    return gzip.compress(packed(data) + b"\n", mtime=0)


def replay(groups, config):
    """Check each label, original row ID and rectangle with two reduction paths."""
    output = stages.post(groups,config)
    remapped = []
    for group in groups:
        rows = []
        for k,r in group["parsed"].items():
            if config["label_policy"] == "best_complete":
                label = stages.complete_word(group,k,config["text"])
            else:
                label = r["decoded"][str(config["text"])]
            rows.append(dict(r,decoded={"0.25":label}))
        remapped.append(dict(group["output"],rows=rows))
    nodes, _ = p.base.detector_nodes(remapped, threshold=config["box"])
    require([{k:n[k] for k in ("id","raw_index","label","bbox","score")} for n in nodes] == output["nodes"],
            "different candidate order or detector reduction")
    return nodes


def input_plan():
    plan = search.spec(NAMES,"all")
    return dict(**plan, policies=[OPTIONS[c] for c in CONFIGS],
                scripts={k.relative_to(ROOT).as_posix():sha(k) for k in SCRIPTS})


def collect():
    # No generator plan, inventory, masks or script answers. Every condition uses the same raw files.
    tracks = {k:dict(scope="all", condition=k, evidence={}, clips={}) for k in CONFIGS}
    views = {k:defaultdict(list) for k in NAMES}
    pins = {}
    for name in p.SCOPES["all"]:
        arc = p.Source(name)
        require(arc.cfg["dataset"]=="render3d", "not a render source")
        for src in arc.sources.values():
            i,cid = src["id"],src["clip_id"]
            require(i not in pins,"duplicate input")
            image = arc.raw(i)
            primary = arc.verify_parent("R2-D/"+i,image)
            low = arc.row("R2-low/"+i)
            geom = arc.row("R2-geo/"+i)
            require(all(v["outcome"]=="ok" for v in (primary,low,geom)), "incomplete detector " + i)
            groups,evidence = rows_from_archive(arc,i,src)
            pins[i] = dict(sha256=src["sha256"],run=name,recipe=arc.fp,source=primary["source_ref"],
                           raw=[e["raw_sha256"] for e in evidence])
            for code in CONFIGS:
                nodes = replay(groups,OPTIONS[code])
                if code in ("R2-D","R2-low"):
                    row = primary if code=="R2-D" else low
                    require(nodes==row["nodes"] and not row["edges"], "changed archived detections")
                else:
                    row = dict(primary, condition=code, task_id=code+"/"+i, nodes=nodes, edges=[])
                geo = GEOMETRY[code]
                edges = p.base.geometry(nodes)
                if code=="R2-D":
                    require(nodes==geom["nodes"] and geom["edges"]==edges, "changed geometry comparator")
                    other = geom
                else:
                    other = dict(row,condition=geo,task_id=geo+"/"+i,edges=edges)
                for k,r in ((code,row),(geo,other)):
                    scene = find_history.make_scene(r)
                    require(not scene["problems"], "invalid graph " + i)
                    views[k][cid].append(scene)
                # Association sees raw images and the selected detector-only outputs, no questions.
                slim = {k:src[k] for k in ("id","frame_id","clip_id","t_ms","sha256")}
                slim["nodes"] = p.inputs.frame(slim,row,image)["nodes"]
                item = tracks[code]
                item["clips"].setdefault(cid,dict(frames=[]))["frames"].append(slim)
                item["evidence"][i] = dict(run=name,outcome=row["outcome"])
    require(len(pins)==144, "require all 144 images")
    for code in NAMES:
        require(sorted(views[code])==search.SETS["all"],"wrong cohort")
        for cid,rows in views[code].items():
            rows.sort(key=lambda r:r["t_ms"])
            require([v["t_ms"] for v in rows]==TIMES,"wrong clock")
            if code in CONFIGS:
                clip = tracks[code]["clips"][cid]
                clip["frames"].sort(key=lambda f:f["t_ms"])
                clip["solutions"] = p.predict(clip["frames"])
    for code,version in (("R2-D","all-d-v1"),("R2-low","all-low-v1")):
        prior = read(p.folder(version)/"blind.json")
        require(prior["clips"]==tracks[code]["clips"], "different tracking control " + code)
    return views, tracks, pins


def rank(plan, views):
    result = []
    # Use render_search.generate and its future-frame check unchanged. Only the graph loader differs.
    with patch.object(search,"graph",lambda clip,c:views[c][clip]):
        for clip,c,qs in search.batches(plan):
            result.extend(search.generate(clip,c,qs))
    require(len(result)==len(NAMES)*24*20*4,"incomplete query inventory")
    return result


def build():
    scenes,tracks,pins = collect()
    plan = input_plan()
    ranks = rank(plan,scenes)
    files = {"roster.json":packed(pins)+b"\n","plan.json":packed(plan)+b"\n",
             "scenes.json.gz":zjson(scenes),"tracks.json.gz":zjson(tracks),"ranks.json.gz":zjson(ranks)}
    files["frozen.json"] = packed(dict(images=len(pins),requests=len(ranks),
                                files={k:digest(v) for k,v in files.items()}))+b"\n"
    return files


def sealed(root):
    seal = read(root/"frozen.json")
    require(set(seal["files"])=={"roster.json","plan.json","scenes.json.gz","tracks.json.gz","ranks.json.gz"},
            "incomplete seal")
    require(all(sha(root/k)==v for k,v in seal["files"].items()),"changed ranking artifact")
    require(read(root/"plan.json")==input_plan(), "different question text, method or code")
    def load(name):
        return json.loads(gzip.decompress((root/(name+".json.gz")).read_bytes()))
    scenes,ranks = load("scenes"),load("ranks")
    require(ranks == rank(input_plan(),scenes), "order, prefix or evidence changed")
    return scenes,ranks,load("tracks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save")
    mode.add_argument("--check")
    args=parser.parse_args()
    folder = p.folder(args.save or args.check)
    files = build()
    if args.save:
        folder.mkdir(parents=True,exist_ok=False)
        for k,v in files.items():
            p.save(folder/k,v)
    else:
        for k,v in files.items():
            require((folder/k).read_bytes()==v,"changed reproduction "+k)
    print(sha(folder/"frozen.json"),json.loads(files["frozen.json"])["requests"])


if __name__=="__main__":
    main()
