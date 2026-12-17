"""Change only node text, never which object a detection represents. Freeze all answers."""
import copy
from collections import defaultdict
from pathlib import Path
import sys
from unittest.mock import patch
from query_plan import BASE, HERE, am, pd, lr, search, register, stable, packed, digest, require, sha, OPTIONS

DEST = HERE / "ranks"


def views(scene, source, condition, cell):
    result = copy.deepcopy(scene)
    for g, f in zip(result,source,strict=True):
        require((g["frame_id"],g["t_ms"],g["sha256"]) == (f["frame_id"],f["t_ms"],f["sha256"]), "wrong input")
        require(set(g["nodes"]) == {x["key"] for x in f["nodes"]}, "different node keys")
        g["condition"] = condition
        for n in f["nodes"]:
            detection = g["nodes"][n["key"]]
            require(not detection["text"] and detection["bbox"] == n["bbox"], "different box or text")
            detection["text"] = n["text"]
    if cell == "off":
        require(scene == result, "control mismatch")
    return result


def data():
    spec, tasks = register()
    sources, _, jobs, regions, ocr = am.rm.checked()
    inputs, old, _ = lr.sealed(BASE)
    native = {src["condition"]:(name,src) for name,src in sources.items()}
    scenes, whole = defaultdict(dict), defaultdict(list)
    for job in jobs:
        if job["kind"] == "scene":
            whole[job["frame"]].append(job["id"])
    for raw,(name,src) in native.items():
        for cid,crew in src["clips"].items():
            frames = crew["frames"]
            proposals = am.prepare(name,frames,whole,regions,ocr)
            for key,(det,base,cell) in OPTIONS.items():
                if det != raw:
                    continue
                observations = am.apply(frames,proposals,cell)
                scenes[key][cid] = views(inputs[base][cid],observations,key,cell)
    ranked = []
    with patch.object(search,"graph",lambda clip,c: scenes[c][clip]):
        for clip, c, qs in search.batches(spec):
            ranked.extend(search.generate(clip,c,qs))
    require([(r["id"], r["form"], r["clip"], r["condition"], r["level"], r["at_ms"]) for r in ranked]
            == tasks, "coverage or order")
    base = {(r["id"],r["form"],r["condition"],r["level"]):r for r in old if r["condition"] in OPTIONS}
    for r in ranked:
        if OPTIONS[r["condition"]][2] == "off":
            require(base.pop((r["id"],r["form"],r["condition"],r["level"])) == r, "different answer")
    require(not base, "missing control")
    return scenes, ranked


def run(save=False):
    scenes, ranked = data()
    files = {"scenes.json.gz": lr.zjson(scenes), "ranked.json.gz": lr.zjson(ranked)}
    receipt = dict(tasks=len(ranked), controls=7680, code=sha(Path(__file__)), plan=sha(HERE/"plan.json"),
                   ocr=sha(am.rm.OUT/"receipt.json"), files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    for name, content in files.items():
        stable(DEST/name, content, save)
    print(len(ranked), digest(receipt))


if __name__=="__main__":
    run("--save" in sys.argv)
