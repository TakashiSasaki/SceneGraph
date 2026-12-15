"""Read the local 3D inventory and independently recover visible masks and exclusive boxes."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
DATA = EXP / ".local/render3d-v2"
sys.path.insert(0, str(EXP / "local_compare"))
from records import Archive, ROOT, base, digest, lines, packed, read, require, sha, stream_rows, write

RUNS = ("render-pilot-v1", "render-v1")
ROLES = ("item", "container", "furniture", "area")
PREDICATES = {"on", "inside", "part_of", "located_in"}


def role(node):
    if node["category"] == "room":
        return "area"
    if node["category"] in {"desk", "sofa", "rack", "shelf", "bookshelf"}:
        return "furniture"
    if node["category"] == "box" and node["closed"] is not None:
        return "container"
    return "item"


def inventory(spec):
    inv = {x["id"]: x for x in spec["inventory"]}
    ids = {x["index"] for x in inv.values()}
    require(len(inv) == len(spec["inventory"]) and ids == set(range(1, len(inv)+1)), "inventory index mismatch")
    require("focus" in inv and "room" in inv, "missing room or focus")
    for obj in inv.values():
        require((obj["parent"] is None and obj["id"] == "room" and obj["relation"] is None)
                or (obj["parent"] in inv and obj["relation"] in PREDICATES), "bad parent or predicate")
        curr, visited = obj, set()
        while curr["parent"] is not None:
            require(curr["id"] not in visited and curr["parent"] in inv, "cycle or missing parent")
            visited.add(curr["id"])
            curr = inv[curr["parent"]]
    parts = {int(p[1]) for p in spec["parts"] if p[1]}
    require(ids == parts, "physical inventory disagrees with geometry")
    for obj in inv.values():
        drawn = [p[6] for p in spec["parts"] if p[1] == obj["index"] and p[0] == "text"]
        require(not obj["code"] or obj["code"] in drawn, "inventory code not drawn")
    return inv


def catalog():
    plan = read(DATA / "plan.json")
    frames = {m["id"]: m for m in plan["frames"]}
    require(len(frames) == len(plan["frames"]) == 144 and frames.keys() == plan["inputs"].keys(), "bad plan")
    bins = Counter()
    state, original = {}, {}
    for ident, m in frames.items():
        idx = m["phase"] * 2 + m["view"]
        cid = f"r{3 * m['scene'] + m['variant'] + 1:02d}"
        require(m["phase"] in range(3) and m["view"] in (0,1) and m["scene"] in range(8)
                and m["variant"] in range(3) and m["clip_id"] == cid and ident == f"{cid}_{idx:08d}"
                and m["frame_id"] == f"{cid}:{idx:08d}"
                and m["t_ms"] == m["phase"] * 60000 + m["view"] * 700, "frame index/time mismatch " + ident)
        spec = read(DATA / (ident + ".json"))
        require(digest(spec) == plan["inputs"][ident] and
                all(m[k] == spec[k] for k in ("scene", "variant", "phase", "view")), "wrong spec " + ident)
        inv = inventory(spec)
        objects = {k: [n["name"], n["code"], n["category"], role(n)] for k, n in inv.items()}
        require(original.setdefault(cid, objects) == objects, "physical identity changed")
        require(state.setdefault((cid, m["phase"]), inv) == inv, "camera changed physical state")
        bins[cid] += 1
    require(len(bins) == 24 and set(bins.values()) == {6}, "wrong clip count")
    return frames, plan["inputs"]


def part(frames, name):
    require(name in RUNS, "unknown render run")
    return {k for k, v in frames.items() if (v["clip_id"] == "r22") == (name == RUNS[0])}


def partition(frames, batches):
    """Require exact 6+138 scopes before joining; a single run is allowed without the other one."""
    seen = set()
    for name, keys in batches:
        require(not (set(keys) & seen) and len(keys) == len(set(keys)), "duplicate image ID")
        require(set(keys) == part(frames, name), "unexpected image subset " + name)
        seen.update(keys)
    return seen


def pixel_stats(mask, inv):
    """Nonzero IDs are the frontmost visible surface. Zero is a background pixel."""
    require(mask.ndim == 2 and mask.dtype.kind in "ui" and 0 <= mask.min() and mask.max() <= len(inv),
            "bad mask index or pixel type")
    h, w = mask.shape
    counts = np.bincount(mask.ravel().astype(np.int32), minlength=len(inv)+1)
    result = {}
    for key, n in inv.items():
        idx = n["index"]
        total = int(counts[idx])
        rect, bbox = None, None
        if total:
            valid = mask == idx
            x, y = np.flatnonzero(valid.any(axis=0)), np.flatnonzero(valid.any(axis=1))
            rect = [int(x[0]), int(y[0]), int(x[-1])+1, int(y[-1])+1]
            bbox = [v/k for v, k in zip(rect, (w,h,w,h))]
        parent, closed = n["parent"], []
        while parent:
            if inv[parent]["closed"]:
                closed.append(parent)
            parent = inv[parent]["parent"]
        require(not (total and closed), "object visible through closed ancestor")
        result[key] = dict(n, role=role(n), pixels=total, rect=rect, bbox=bbox, closed_ancestors=closed)
    require(sum(e["pixels"] for e in result.values()) == int((mask > 0).sum()), "mask pixel accounting")
    return result


def sample(meta, expected_spec, verify_exr=False):
    ident = meta["id"]
    paths = {suffix: DATA / (ident + suffix) for suffix in
             (".json", ".receipt.json", ".png", ".mask.png", ".exr")}
    rec = read(paths[".receipt.json"])
    spec = read(paths[".json"])
    require(all(meta[k] == rec[k] for k in meta) and digest(spec) == expected_spec, "wrong frame " + ident)
    require((ROOT / rec["path"]).resolve() == paths[".png"].resolve(), "wrong image " + ident)
    for key, suffix in (("mask", ".mask.png"), ("sha256", ".png"), ("spec", ".json"), ("exr", ".exr")):
        if key != "exr" or verify_exr:
            require(rec[key] == sha(paths[suffix]), "changed " + key + " " + ident)
    with Image.open(paths[".png"]) as im:
        require(im.mode == "RGB" and list(im.size) == spec["size"] and digest(im.tobytes()) == rec["rgb"],
                "bad RGB " + ident)
    with Image.open(paths[".mask.png"]) as im:
        require(list(im.size) == spec["size"], "bad mask dimensions")
        mask = np.asarray(im)
    stats = pixel_stats(mask, inventory(spec))
    require(rec["visible"] == [dict(id=k, pixels=n["pixels"], bbox=n["rect"]) for k,n in stats.items()],
            "receipt disagrees with ID mask " + ident)
    source = dict(id=ident, frame_id=meta["frame_id"], clip_id=meta["clip_id"], t_ms=meta["t_ms"],
                  time_s=meta["t_ms"]/1000, sha256=rec["sha256"], path=rec["path"])
    return dict(meta=meta, source=source, objects=stats, mask=mask,
                receipt_sha256=sha(paths[".receipt.json"]), mask_sha256=rec["mask"])
