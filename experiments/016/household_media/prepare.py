"""Materialize the small RGB subset and independently read both official masks for each instance."""
from __future__ import annotations

import argparse
from collections import Counter
import io
import json
import numpy as np
from PIL import Image
from zipfile import ZipFile

from archive import (ROOT,HERE,DATA,SOURCES,URLS,REPO,HF,AUTHOR,SIZE,VIDEO,REMOTE_HASH,Remote,
                     entries,packed,provenance,digest,save,require)
from selection import KINDS,SCENES,review,members

W,H = 640,480
FPS = 30
OTHERS = ("inputs/ego.jsonl","inputs/public.jsonl","inputs/tum.jsonl","inputs/synthetic.jsonl",
          "storage_media/inputs.jsonl","storage_media/wrist_inputs.jsonl",".local/render3d-v2/canonical/inputs.jsonl")


def rel(path):
    return path.relative_to(ROOT).as_posix()


def mask(raw):
    with Image.open(io.BytesIO(raw)) as im:
        require(im.mode=="L" and im.size==(W,H) and im.format=="PNG","mask type")
        data = np.asarray(im)
        require(np.all((data==0)|(data==255)),"non-binary mask")
        rect = im.getbbox()
    return data>0,list(rect) if rect else None


def mask_counts(visible,full,info):
    fg,rect = mask(visible)
    silhouette,whole = mask(full)
    count,total = int(fg.sum()),int(silhouette.sum())
    require(not np.any(fg & ~silhouette) and total>0,"pixels outside silhouette or absent full mask")
    source_total = info["px_count_all"]
    require(count==info["px_count_visib"] and source_total>=total and
            abs(count/source_total-info["visib_fract"])<1e-10,"visibility mismatch")
    if source_total!=total:
        require(whole[0]==0 or whole[1]==0 or whole[2]==W or whole[3]==H,"unexpected offscreen projection")
    for box,k in ((rect,"bbox_visib"),(whole,"bbox_obj")):
        if not box or (k=="bbox_obj" and total!=source_total):
            continue
        l,t,r,b = box
        require(info[k]==[l,t,r-l-1,b-t-1],"unexpected BOP rectangle convention")
    return dict(pixels=count,all_pixels=total,fraction=count/total,rect=rect,full_rect=whole,
                bbox=[a/b for a,b in zip(rect,(W,H,W,H))] if rect else None,
                in_frame_difference=total-count,outside_frame_pixels=source_total-total,
                bop_pixels_all=source_total,bop_fraction=info["visib_fract"],bop_info=info)


def prior_inputs():
    hashes = set()
    inventory = {}
    for name in OTHERS:
        path = HERE.parent/name
        if not path.exists():
            continue
        raw = path.read_bytes()
        records = [json.loads(line) for line in raw.splitlines()]
        require(all(len(r["sha256"])==64 for r in records),"missing prior hash")
        hashes.update(r["sha256"] for r in records)
        inventory[name] = dict(count=len(records),sha256=digest(raw))
    return inventory,hashes


def main(check=False):
    def put(path,raw):
        if check:
            require(path.read_bytes()==raw,"changed file "+str(path))
        else:
            save(path,raw)

    classes = provenance(check)
    licenses = ((SOURCES/"LICENSE").read_bytes().rstrip()+b"\n\n"+
                (SOURCES/"dataset_info.md").read_bytes().split(b"## License",1)[1].strip()+b"\n")
    put(DATA/"LICENSE.txt",licenses)
    put(HERE/"YCB_LICENSE.txt",licenses)
    previous,known = prior_inputs()
    remote = Remote(offline=check)
    content = {}
    with ZipFile(remote) as z:
        overview,subset,source = review(z)
        put(HERE/"selection.json",packed(overview))
        for key,blob,attrs in entries(z,members(subset)):
            content[key] = blob
            source[key] = attrs
    inputs,truth = [],[]
    pixel_hashes = set()
    totals = Counter()
    for (scene,i),snapshot in sorted(subset.items()):
        clip = f"y{scene:03d}"
        frame = f"{clip}:{i:08d}"
        ident = frame.replace(":","_")
        folder = f"test/{scene:06d}/"
        rgb_id = folder+f"rgb/{i:06d}.png"
        rgb = content.pop(rgb_id)
        rgb_path = DATA/"rgb"/(ident+".png")
        put(rgb_path,rgb)
        raw_hash = digest(rgb)
        with Image.open(io.BytesIO(rgb)) as im:
            require(im.mode=="RGB" and im.size==(W,H) and im.format=="PNG","RGB file type")
            pixel_hash = digest(im.tobytes())
        require(raw_hash not in known and pixel_hash not in pixel_hashes,"duplicate frame")
        pixel_hashes.add(pixel_hash)
        time_s = (i-1)/FPS
        t_ms = round(time_s*1000)
        inputs.append(dict(id=ident,frame_id=frame,clip_id=clip,t_ms=t_ms,time_s=round(time_s,6),
                           path=rel(rgb_path),sha256=raw_hash))
        instances = []
        overlaps = np.zeros((H,W),dtype=np.uint8)
        for j,(gt,info) in enumerate(zip(snapshot["gt"],snapshot["info"],strict=True)):
            obj = gt["obj_id"]
            instance = f"{clip}-o{obj:02d}"
            suffix = f"/{i:06d}_{j:06d}.png"
            vis_member,full_member = [folder+p+suffix for p in ("mask_visib","mask")]
            vis,full = content.pop(vis_member),content.pop(full_member)
            vis_file,full_file = [DATA/"labels"/p/f"{ident}_{j:06d}.png" for p in ("mask_visib","mask")]
            put(vis_file,vis)
            put(full_file,full)
            measured = mask_counts(vis,full,info)
            overlaps += mask(vis)[0]
            instances.append(dict(id=instance,obj_id=obj,gt_id=j,name=classes[obj],category=KINDS[obj],
                    mask=rel(vis_file),mask_sha256=digest(vis),full_mask=rel(full_file),full_sha256=digest(full),
                    mask_entry=vis_member,full_entry=full_member,pose=gt,**measured))
            totals.update(instances=1,cropped=int(measured["outside_frame_pixels"]>0),
                    zero_pixels=int(measured["pixels"]==0),visible=measured["pixels"],in_frame=measured["all_pixels"],
                    below_half=int(measured["fraction"]<.5),below_tenth=int(measured["fraction"]<.1),
                    outside=measured["outside_frame_pixels"])
        shared = int(np.count_nonzero(overlaps>1))
        totals.update(overlapping_visible_pixels=shared,frames_with_overlap=int(shared>0))
        truth.append(dict(id=ident,frame_id=frame,clip_id=clip,t_ms=t_ms,scene_id=scene,image_id=i,width=W,height=H,
                          sha256=raw_hash,rgb_sha256=pixel_hash,entry=rgb_id,camera=snapshot["camera"],
                          overlapping_visible_pixels=shared,objects=instances))
    require(not content and len(inputs)==len(truth)==24 and len(pixel_hashes)==24 and totals["instances"]==120
            and len({r["sha256"] for r in inputs})==24 and len(remote.cache)==50,"incorrect selection size")
    hashes = {}
    for name,rows in (("inputs.jsonl",inputs),("truth.jsonl",truth)):
        body = b"".join(packed(r) for r in rows)
        hashes[name] = digest(body)
        put(HERE/name,body)
    headers = {name:dict(url=url,sha256=digest((SOURCES/name).read_bytes())) for name,url in URLS.items()}
    provenance_file = dict(repo_revision=HF,original_toolbox=AUTHOR,notices=headers,
        zip_file=REPO+VIDEO,zip_bytes=SIZE,zip_sha256_from_catalog=REMOTE_HASH,whole_video_zip_downloaded=False,
        archive_entries=source,ranges=remote.cache)
    put(HERE/"provenance.json",packed(provenance_file))
    for name in ("selection.json","YCB_LICENSE.txt","provenance.json"):
        hashes[name] = digest((HERE/name).read_bytes())
    report = dict(source="YCB-Video BOP public test split",use="development only",fps=FPS,
        measured_timestamps=False,scenes=SCENES,images=len(inputs),mask_images=2*totals["instances"],
        categories=Counter(o["category"] for r in truth for o in r["objects"]),
        clip_object_ids=len({o["id"] for r in truth for o in r["objects"]}),
        object_models=len({o["obj_id"] for r in truth for o in r["objects"]}),
        retained_range_bytes=sum(r["size"] for r in remote.cache.values()),counts=totals,
        minimum_in_frame_fraction=min(o["fraction"] for r in truth for o in r["objects"]),
        prior=previous,duplicate_input_hashes=0,recognition_score=False,hashes=hashes)
    put(HERE/"summary.json",packed(report))
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="offline recomputation, no writes")
    main(parser.parse_args().check)
