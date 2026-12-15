"""Independent native-pixel checks for the 016 YCB-V development subset."""
from collections import Counter
import io
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(EXP / "local_compare"))
import household_run as survey
from records import ROOT, digest, packed, read, require, sha, stream_rows

MEDIA = EXP / "household_media"
DATA = ROOT / ".local/data/household016"
CLASSES = DATA / "sources/classes.txt"
TRUTH = MEDIA / "truth.jsonl"
SELECTION = MEDIA / "selection.json"
CATEGORIES = ("can", "box", "box", "can", "bottle", "can", "box", "box", "can", "banana",
              "pitcher", "bottle", "bowl", "mug", "drill", "block", "scissors", "marker",
              "clamp", "clamp", "brick")
NAMES = ("002_master_chef_can","003_cracker_box","004_sugar_box","005_tomato_soup_can",
         "006_mustard_bottle","007_tuna_fish_can","008_pudding_box","009_gelatin_box",
         "010_potted_meat_can","011_banana","019_pitcher_base","021_bleach_cleanser",
         "024_bowl","025_mug","035_power_drill","036_wood_block","037_scissors",
         "040_large_marker","051_large_clamp","052_extra_large_clamp","061_foam_brick")


def rect(mask):
    y, x = np.nonzero(mask)
    return [int(x.min()), int(y.min()), int(x.max())+1, int(y.max())+1] if len(x) else None


def normalize(box, width, height):
    return [v / side for v,side in zip(box,(width,height)*2)] if box else None


def decode(raw, size):
    with Image.open(io.BytesIO(raw)) as img:
        require(img.format == "PNG" and img.size == size and img.mode in ("1","L"), "mask format")
        arr = np.asarray(img)
        require(np.all((arr == 0) | (arr == (True if img.mode == "1" else 255))), "non-binary mask")
        return arr != 0


def checked_masks(g, visible, full):
    require(visible.shape == full.shape and not np.any(visible & ~full), "visible outside projection")
    pixels = int(visible.sum())
    all_pixels = int(full.sum())
    require(pixels == g["pixels"] and all_pixels == g["all_pixels"], "mask pixel count")
    h,w = visible.shape
    r = rect(visible)
    require(r == g["rect"], "visible rectangle")
    box = normalize(r,w,h)
    require((g["bbox"] is None if box is None else
             len(g["bbox"]) == 4 and np.allclose(g["bbox"],box,rtol=0,atol=1e-7)), "visible bbox")
    fraction = pixels / all_pixels if all_pixels else 0.
    require(math.isclose(g["fraction"], fraction, rel_tol=0, abs_tol=1e-6), "visible fraction")
    return dict(g, bbox=box, full_bbox=normalize(rect(full),w,h), visible_mask=visible, projected_mask=full)


def load_mask(g, key, hash_key, size, used):
    path = (ROOT / g[key]).resolve()
    require(path.is_relative_to(DATA.resolve()) and path not in used and path.suffix == ".png",
            "duplicate or non-local mask")
    used.add(path)
    raw = path.read_bytes()
    require(digest(raw) == g[hash_key], "mask content changed")
    return decode(raw, size)


def catalog():
    require(tuple(CLASSES.read_text("utf-8").splitlines()) == NAMES, "class identifiers")
    require(len(survey.PRODUCTS) == len(set(survey.PRODUCTS)) == len(NAMES)
            and set(survey.KINDS) == set(CATEGORIES), "prompt catalog changed")
    return [{"obj_id": i, "name": name, "category": kind, "product": product}
            for i,(name,kind,product) in enumerate(zip(NAMES,CATEGORIES,survey.PRODUCTS,strict=True),1)]


def load():
    cat = catalog()
    summary = read(MEDIA / "summary.json")
    require(all(sha(MEDIA / f) == summary["hashes"][f] for f in
                ("inputs.jsonl","truth.jsonl","selection.json","provenance.json")), "source inventory changed")
    origin = read(MEDIA / "provenance.json")["archive_entries"]
    inputs = survey.sources()
    rows = list(stream_rows(TRUTH))
    refs = {r["id"]:r for r in rows}
    selection = {(s["scene"],k):sorted(s["obj_ids"]) for s in read(SELECTION)
                 for pair in s.get("pairs",[]) for k in pair}
    require(len(inputs) == len(rows) == len(refs) == len(selection) == 24 and
            set(refs) == {s["id"] for s in inputs}, "reference IDs")
    used, seen, samples = set(), set(), []
    stats = Counter()
    for src in inputs:
        r = refs[src["id"]]
        require(all(r[k] == src[k] for k in ("id","frame_id","clip_id","t_ms","sha256")), "wrong RGB")
        key = r["scene_id"], r["image_id"]
        require(key in selection and key not in seen, "wrong selected frame")
        seen.add(key)
        require(r["clip_id"] == f"y{key[0]:03d}" and int(r["frame_id"].split(":")[-1]) == key[1],
                "inconsistent sequence")
        size = r["width"],r["height"]
        base = f"test/{key[0]:06d}/"
        require(size == (640,480) and r["entry"] == base + f"rgb/{key[1]:06d}.png" and
                r["sha256"] == origin[r["entry"]]["sha256"], "RGB source")
        with Image.open(ROOT / src["path"]) as image:
            require(image.size == size and image.format=="PNG" and image.mode=="RGB" and
                    digest(image.tobytes()) == r["rgb_sha256"], "RGB pixels")
        objects = r["objects"]
        require(sorted(g["obj_id"] for g in objects) == selection[key] and
                sorted(g["gt_id"] for g in objects) == list(range(len(objects))), "inventory mismatch")
        checked = []
        occupied = np.zeros(size[::-1],dtype=np.uint8)
        for g in sorted(objects, key=lambda x:x["obj_id"]):
            c = cat[g["obj_id"]-1]
            require(all(g[k] == c[k] for k in ("obj_id","name","category")) and
                    g["id"] == f"{r['clip_id']}-o{g['obj_id']:02d}", "identity or type")
            suffix = f"/{key[1]:06d}_{g['gt_id']:06d}.png"
            require(g["pose"]["obj_id"] == g["obj_id"] and
                    g["mask_entry"] == base+"mask_visib"+suffix and g["full_entry"] == base+"mask"+suffix and
                    g["mask_sha256"] == origin[g["mask_entry"]]["sha256"] and
                    g["full_sha256"] == origin[g["full_entry"]]["sha256"], "official mask or instance")
            vis = load_mask(g,"mask","mask_sha256",size,used)
            full = load_mask(g,"full_mask","full_sha256",size,used)
            occupied += vis
            source = g["bop_info"]
            require(rect(full) == g["full_rect"] and g["all_pixels"]>0 and
                    source["px_count_visib"] == g["pixels"] and
                    source["px_count_all"] == g["bop_pixels_all"] ==
                    g["all_pixels"] + g["outside_frame_pixels"] and g["outside_frame_pixels"] >= 0 and
                    math.isclose(g["bop_fraction"],g["pixels"]/g["bop_pixels_all"],abs_tol=1e-10) and
                    source["visib_fract"] == g["bop_fraction"], "projection accounting")
            checked.append(checked_masks(dict(g,product=c["product"]),vis,full))
            stats.update(objects=1,visible=int(bool(g["pixels"])),zero=int(not g["pixels"]),
                         visible_pixels=g["pixels"],projected_pixels=g["all_pixels"],
                         cropped_instances=int(g["outside_frame_pixels"]>0),outside=g["outside_frame_pixels"])
        overlap = int((occupied>1).sum())
        require(overlap == r["overlapping_visible_pixels"], "shared visible pixels")
        stats.update(overlap=overlap,frames_with_overlap=int(overlap>0))
        samples.append(dict(r,objects=checked))
    stats.update(images=len(samples),masks=len(used),scenes=len({s["scene_id"] for s in samples}),
                 sequence_objects=len({g["id"] for s in samples for g in s["objects"]}))
    counts = summary["counts"]
    require(stats["objects"] == counts["instances"] == 120 and stats["masks"] == summary["mask_images"] == 240 and
            stats["overlap"] == counts["overlapping_visible_pixels"] and stats["outside"] == counts["outside"]
            and stats["visible_pixels"] == counts["visible"] and stats["projected_pixels"] == counts["in_frame"],
            "incomplete mask collection")
    return samples, dict(stats)
