"""Pilot selection from public metadata, before any model predictions. Development only."""
from __future__ import annotations

import json
from zipfile import ZipFile

from archive import DATA,HERE,Remote,entries,grouped,packed,provenance,require,save

SCENES = (49,50,59)
KINDS = {1:"can",2:"box",3:"box",4:"can",5:"bottle",6:"can",7:"box",8:"box",9:"can",
         10:"banana",11:"pitcher",12:"bottle",13:"bowl",14:"mug",15:"drill",16:"block",
         17:"scissors",18:"marker",19:"clamp",20:"clamp",21:"brick"}


def select_pairs(n,minimum_frame):
    require(n>=16 and 1<=minimum_frame<=n,"bad sequence bounds")
    pairs = []
    for i in range(4):
        a,b = i*n//4+1,(i+1)*n//4
        start = min(minimum_frame,b-1) if a<=minimum_frame<=b else (a+b)//2
        require(a<=start<start+1<=b,"pair outside interval")
        pairs.append([start,start+1])
    return pairs


def review(z):
    files = [f"test/{i:06d}/scene_{f}.json" for i in range(48,60) for f in ("camera","gt","gt_info")]
    meta = {}
    origin = {}
    for k,body,attrs in entries(z,files):
        meta[k] = json.loads(body)
        origin[k] = attrs
    survey,subset = [],{}
    for scene in range(48,60):
        start = f"test/{scene:06d}/"
        cam,gt,stats = [meta.pop(start+"scene_"+s+".json") for s in ("camera","gt","gt_info")]
        n = len(gt)
        require(cam.keys()==gt.keys()==stats.keys()=={str(i) for i in range(1,n+1)},
                "skipped or duplicate video frame")
        ids = sorted(g["obj_id"] for g in gt["1"])
        require(len(ids)==len(set(ids)) and all(
            sorted(g["obj_id"] for g in gt[i])==ids and len(stats[i])==len(ids) for i in gt),
            "ambiguous instance identity")
        lowest = min((item["visib_fract"],int(f),gt[f][ix]["obj_id"])
                     for f,items in stats.items() for ix,item in enumerate(items))
        kinds = {KINDS[obj] for obj in ids}
        survey.append(dict(scene=scene,frames=n,obj_ids=ids,eligible={"can","box"}<=kinds,
           minimum=lowest[0],minimum_image=lowest[1],minimum_object=lowest[2],
           zero_pixels=sum(obj["px_count_visib"]==0 for items in stats.values() for obj in items)))
        if scene in SCENES:
            picked = select_pairs(n,lowest[1])
            survey[-1]["pairs"] = picked
            for pair in picked:
                for f in pair:
                    subset[scene,f] = dict(camera=cam[str(f)],gt=gt[str(f)],info=stats[str(f)])
    selected = sorted((r["minimum"],r["scene"]) for r in survey if r["eligible"])[:3]
    require(tuple(sorted(s for _,s in selected))==SCENES and len(subset)==24,"selection drift")
    return survey,subset,origin


def members(subset):
    files = []
    for (scene,idx),frame in subset.items():
        prefix = f"test/{scene:06d}/"
        files.append(prefix+f"rgb/{idx:06d}.png")
        for j in range(len(frame["gt"])):
            files.extend(prefix+f"{p}/{idx:06d}_{j:06d}.png" for p in ("mask","mask_visib"))
    return files


if __name__=="__main__":
    classes = provenance()
    rem = Remote()
    with ZipFile(rem) as z:
        survey,snapshot,origin = review(z)
        for s in survey:
            print(s,flush=True)
        save(HERE/"selection.json",packed(survey))
        blocks = grouped(z,members(snapshot))
        print("Range blocks",len(blocks),"bytes",sum(b-a for a,b,_ in blocks),flush=True)
        for start,end,_ in blocks:
            rem.prefetch(start,end)
            print("Received",start,end,flush=True)
