"""Produce and verify segregated still inputs, COCO source labels and per-work credits."""
import argparse
from collections import Counter
import json

from acquire import (HERE,EXP,CACHE,ROOT,REV,PROJECT,ARCHIVE,TOTAL,OFFSET,INPUTS,
                     acquire,require,save_once,digest)


def packed(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"


def lines(data):
    return b"".join(packed(r) for r in data)


def rows(file):
    return [json.loads(line) for line in file.read_bytes().splitlines() if line]


def previous(images):
    by_file = {}
    hashes,raw = set(),set()
    for name in ("inputs/tum.jsonl","inputs/ego.jsonl","inputs/public.jsonl","storage_media/sample_frames.jsonl",
                 "household_media/inputs.jsonl","independent_media/sample_sources.json","books_media/inputs.jsonl",
                 "tum_frames.jsonl","ego_frames.jsonl"):
        path = EXP/name
        group = (rows(path) if name.endswith("jsonl") else
                 [p for c in json.loads(path.read_bytes())["clips"] for p in c["photos"]])
        by_file[name] = dict(sha256=digest(path.read_bytes()),rows=len(group))
        hashes.update(r["sha256"] for r in group if "sha256" in r)
        raw.update(r["rgb_sha256"] for r in group if "rgb_sha256" in r)
    encoded = {r["sha256"] for r in images}
    pixels = {r["pixels"] for r in images}
    require(len(encoded)==len(pixels)==len(images) and not (encoded & hashes or pixels & raw),"duplicate image")
    return dict(documents=by_file,file_hashes=len(hashes),rgb_hashes=len(raw),equal_sha256=0,equal_rgb=0)


def convert(row):
    frame = row["image"]
    w,h = frame["width"],frame["height"]
    key = row["id"]
    identity = dict(id=key,frame_id=key+":00000000",clip_id=key,t_ms=0,time_s=0.0,sha256=row["sha256"])
    prediction_input = dict(identity,path=row["path"])
    entries = []
    for a in sorted(row["annotations"],key=lambda o:o["id"]):
        x,y,dx,dy = a["bbox"]
        require(a["image_id"]==frame["id"] and a["isbbox"] and not a["iscrowd"],"wrong label")
        require(0<=x<x+dx<=w and 0<=y<y+dy<=h,"invalid pixel box")
        entries.append(dict(id=str(a["id"]),category_id=a["category_id"],category=row["categories"][a["category_id"]],
                            xywh=a["bbox"],bbox=[x/w,y/h,(x+dx)/w,(y+dy)/h]))
    split_group = row["entry"].split("/")[1]
    target = dict(identity,width=w,height=h,objects=entries,source_image_id=frame["id"],split_group=split_group,
                  capture_directory=row["group"],physical_inventory=False,official_relations=False)
    credit = dict(id=key,dataset="LOCO: Logistics Objects in Context",authors=["Christopher Mayershofer",
                  "Dimitrij-Marian Holm","Benjamin Molter","Johannes Fottner"],publisher="TUM fml",
                  maintainer="Christopher Mayershofer",citation="IEEE ICMLA 2020",
                  project=PROJECT+"/tree/"+REV,archive=ARCHIVE,license="CC0-1.0",
                  license_url=PROJECT+"/blob/"+REV+"/LICENSE",image_id=frame["id"],
                  member=row["entry"],capture_directory=row["group"],split_group=split_group,split="development",
                  official_split="train",annotations=PROJECT+"/blob/"+REV+"/rgb/"+row["filename"],
                  original_sha256=row["sha256"],rgb_sha256=row["pixels"],bytes=row["bytes"],
                  selected_pairs=row["points"],range_inclusive=[row["start"],row["last"]],crc32=row["crc32"],
                  file_processing="ZIP decompression only; JPEG bytes unchanged")
    return prediction_input,target,credit


def outputs():
    groups,images = acquire(False)
    prior = previous(images)
    data,truth,credits = zip(*(convert(r) for r in images))
    labels = [o for row in truth for o in row["objects"]]
    counts = Counter(x["category"] for x in labels)
    require(len({o["id"] for o in labels})==len(labels)==299,"duplicate or missing annotations")
    require(len({r["capture_directory"] for r in credits})==len(data)==6,"duplicate folder")
    require(len({r["split_group"] for r in credits})==3,"number of subsets")
    sources = dict(archive=ARCHIVE,archive_bytes=TOTAL,tail_start=OFFSET,acquired_jst="2026-12-15",
                   downloaded_archive_bytes=TOTAL-OFFSET+sum(r["last"]+1-r["start"] for r in images),
                   metadata_sha256=INPUTS,revision=REV,annotation_groups=groups,overlap_check=prior)
    files = {"inputs.jsonl":lines(data),"truth.jsonl":lines(truth),"credits.jsonl":lines(credits),
             "provenance.json":packed(sources)}
    summary = dict(source="LOCO",split="development",images=len(data),capture_directories=len(data),subsets=3,
                   counts=counts,boxes=len(labels),recognition_results=False,official_relations=False,
                   annotated_hidden_contents=False,measured_timestamps=False,
                   hashes={k:digest(v) for k,v in files.items()})
    files["summary.json"] = packed(summary)
    return files


def verify(files,write=False):
    for name,blob in files.items():
        if write:
            save_once(HERE/name,blob)
        require((HERE/name).read_bytes()==blob,"changed "+name)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create",action="store_true")
    package = outputs()
    verify(package,parser.parse_args().create)
    print(json.loads(package["summary.json"]))
