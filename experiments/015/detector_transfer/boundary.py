"""Post-hoc boundary and cap experiments from immutable detector traces."""
import argparse
import csv
import io
import math
from pathlib import Path
import sys

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))
from detector import _normalized, _result
from detector_extras import _ranked, merge_tiles, tile_rectangles
from evaluate_core import HERE, Snapshot, detect, targets
from sg_log import read, stream_rows, packed, sha, digest

VARIANTS = ["D00","D02-no-article","D07-tiles","D07-full-tiles"]
RULES = ("original","omit","clip1px")
CAPS = (12,24,None)
CLASSES = HERE/"negative_audit/reports/dev-v1/classes.tsv"
SAVED = HERE/"measurements/dev40-v1-detector.json"


def corrected(xy,w,h,rule):
    if rule not in RULES or w<=0 or h<=0 or not all(map(math.isfinite,xy)):
        raise ValueError("bad policy or coordinates")
    norm = _normalized(xy,w,h)
    limit = (w,h,w,h)
    err = max(max(-val,val-size,0.) for size,val in zip(limit,xy,strict=True))
    if norm is not None:
        return norm, err
    if rule=="clip1px" and err<=1.:
        fixed = [min(size,max(0.,v)) for size,v in zip(limit,xy,strict=True)]
        return _normalized(fixed,w,h), err
    return None, err


def clean(src,region,size,rule,ident,changes):
    rows = []
    for r in _ranked(src["trace"]):
        before = _normalized(r["xyxy"],*size)
        if before!=r["bbox"]:
            raise ValueError("changed normalization")
        mapped, err = corrected(r["xyxy"], *size, rule)
        if before is None:
            changes.append(dict(image=ident, region=region, rule=rule, label=r["label"],
                                original_rank=r["rank"], score=r["score"], source=r["source"],
                                pixel=r["xyxy"], size=list(size), max_error_px=err, remapped=mapped,
                                action="clip" if mapped else "reject" if rule!="original" else "retain_invalid"))
        if mapped is None and rule!="original":
            continue
        rows.append(dict(source=r["source"], bbox=mapped, score=r["score"], label=r["label"]))
    uncapped = _result(rows,None)
    return dict(uncapped,trace=rows)


def rescore(sequence,cap):
    return _result([{k:r[k] for k in ("source","label","score","bbox")}
                    for r in _ranked(sequence["trace"])],cap)


def regional(full, bare, tiles, rule, size, ident, changes):
    common = clean(full,"full",size,rule,ident,changes)
    cut = []
    for i,(entry,rect) in enumerate(zip(tiles["D07-sources"],tile_rectangles(size),strict=True)):
        if list(rect)!=entry["rect"]:
            raise ValueError("tile mismatch")
        region = "tile"+str(i)
        wh = (rect[2]-rect[0], rect[3]-rect[1])
        local = clean(entry["selection"],region,wh,rule,ident,changes)
        cut.append((region,rect,local))
    inputs = [("full",(0,0,*size),common)]
    return {"D00":common,"D02-no-article":clean(bare,"bare",size,rule,ident,changes),
            "D07-tiles":merge_tiles(cut,size),"D07-full-tiles":merge_tiles(inputs+cut,size)}


def check_original(new, old):
    for k in ("status","nodes","before_cap","invalid"):
        if new[k]!=old[k]:
            raise ValueError(f"baseline drift: {k}")


def score(gt, candidate, absences):
    nodes = [dict(n,uid=n["id"]) for n in candidate["nodes"]]
    row = detect(gt, nodes)
    valid = candidate["status"]=="ok"
    if not valid and nodes:
        raise ValueError("failed row credited")
    names = [n["label"] for n in nodes]
    return dict(image=gt["id"], group=gt["group"], ok=int(valid), boxes=len(nodes), pairs=row["p"],
                targets=row["endpoints"], both=int(row["both"]), eligible=len(absences) if valid else 0,
                emitted=len(set(names)&absences), absent_boxes=sum(n in absences for n in names))


def summarize(rows, base, part):
    if len(rows)!=len(base) or any(a["image"]!=b["image"] for a,b in zip(rows,base,strict=True)):
        raise ValueError("unpaired")
    metrics = {k:sum(x[k] for x in rows) for k in ("ok","boxes","pairs","targets","both","eligible",
                                                  "emitted","absent_boxes")}
    return dict(part=part, variant=rows[0]["variant"], rule=rows[0]["rule"], cap=rows[0]["cap"],
                **metrics, gained=sum(a["both"]>b["both"] for a,b in zip(rows,base,strict=True)),
                lost=sum(a["both"]<b["both"] for a,b in zip(rows,base,strict=True)))


def tsv(rows):
    out = io.StringIO()
    w = csv.DictWriter(out,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def calculate():
    saved = read(SAVED)
    s = Snapshot(HERE/"runs/dev40-v1")
    gts, annotations = targets(s)
    if s.fp!=saved["config_sha256"] or annotations!=saved["annotations_sha256"]:
        raise ValueError("different cohort")
    images = {r["id"]:r for r in stream_rows(HERE/"dataset/dev40.jsonl")}
    pilot = {r["id"] for r in stream_rows(HERE/"dataset/dev8.jsonl")}
    with CLASSES.open(encoding="utf8") as f:
        absence = {(r["image"],r["label"]) for r in csv.DictReader(f, delimiter="\t") if r["state"]=="absent"}
    if len(absence)!=7 or len(pilot)!=8 or len(gts)!=len(images) or len(images)!=40:
        raise ValueError("invalid reference tables")
    cells, log = {}, []
    for g in gts:
        i = g["id"]
        meta = images[i]
        if sha(HERE/"dataset"/meta["path"])!=meta["sha256"]:
            raise ValueError("image changed")
        size = (meta["width"],meta["height"])
        full, vocab, tiles = [s.result(k+"/"+i,True) for k in ("D00","D02","D07")]
        bare = vocab["D02-no-article"]
        baseline = {"D00":full,"D02-no-article":bare,**tiles}
        for rule in RULES:
            selections = regional(full,bare,tiles,rule,size,i,log)
            for v in VARIANTS:
                for n in CAPS:
                    cand = rescore(selections[v],n)
                    if rule=="original" and n==12:
                        check_original(cand,baseline[v])
                    scored = score(g,cand,{c for k,c in absence if k==i})
                    cells.setdefault((v,rule,n),[]).append(dict(variant=v,rule=rule,cap=n or "all",
                                    subset="pilot8" if i in pilot else "other32", **scored))
    grouped = []
    for key, rows in cells.items():
        v,rule,n = key
        base = cells[v,"original",12]
        for part in ("all40","other32"):
            select = lambda items:[r for r in items if part=="all40" or r["subset"]==part]
            table = summarize(select(rows), select(base), part)
            if part=="all40" and n==12 and rule=="original":
                before = saved["variants"][v]
                if (table["targets"],table["both"],table["pairs"])!=(before["endpoints"],before["both"],before["pairs"]):
                    raise ValueError("baseline count mismatch")
            grouped.append(table)
    return grouped,[r for rows in cells.values() for r in rows],log


def run(save):
    total,cells,changes = calculate()
    data = {"counts.tsv":tsv(total),"images.tsv":tsv(cells),"boundary.tsv":tsv(changes)}
    paths = [Path(__file__),CLASSES,SAVED,HERE/"detector.py",HERE/"detector_extras.py",HERE/"evaluate_core.py",
             HERE/"dataset/dev40.jsonl",HERE/"dataset/dev8.jsonl"]
    data["checks.json"] = packed(dict(source={p.name:sha(p) for p in paths},
                                      result={k:digest(v) for k,v in data.items()}))+b"\n"
    path = FOLDER/"reports/boundary"
    if save:
        path.mkdir(exist_ok=True,parents=True)
    for name,contents in data.items():
        dst = path/name
        if save and not dst.is_file():
            with dst.open("xb") as stream:
                stream.write(contents)
        if dst.read_bytes()!=contents:
            raise ValueError("different file "+name)
        print(name,len(contents),sha(dst))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    run(cli.parse_args().save)
