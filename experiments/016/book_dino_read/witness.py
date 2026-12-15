"""Read estimated-region support and pixel cost after scoring. No effect on the search."""
from collections import defaultdict
import argparse
import csv
import io
import json

from capture import HERE, MEDIA, ANGLES, SCALE, CROPS, item, area, geometry, unzip, require, keep, read, sha, rows
from ranking import CUTS, selected_crops
from rank import overlap

FOCUS=("single/R2-low","common/R2-D")
COMPARE=("en3/item/keep","en3/item/prefer","cut/all","cut/small","cut/item","pool/en3/item")


def expense(keys,index,kind):
    angles=1 if kind in {"item_0","item_90","item_270"} else len(ANGLES)
    total=0
    equal=0
    for k in keys:
        task=index[k]
        x,y,r,b=task["rect"]
        total+=(r-x)*(b-y)
        equal+=int([x,y]==[0,0] and [r,b]==task["size"])
    return dict(equal_full_image=equal,readings=angles*len(keys),pixels=total*angles*SCALE**2)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    create=cli.parse_args().save
    source_plan=read(CROPS/"tasks.json")["tasks"]
    groups,plan=geometry()
    results=read(HERE/"summary.json")
    require(results["details"]==sha(HERE/"details.json.gz") and
            results["rank_seal"]==sha(HERE/"frozen.json"),"source mismatch")
    details=unzip(HERE/"details.json.gz")
    old=unzip(HERE/"whole.json.gz")
    cut=unzip(HERE/"words.json.gz")
    targets={q["id"]:q for q in rows(MEDIA/"truth.jsonl")}
    counts=read(HERE/"policy-counts.json")
    full=sum(r["size"][0]*r["size"][1] for r in rows(MEDIA/"inputs.jsonl"))*SCALE**2*len(ANGLES)
    by_task={t["key"]:t for t in plan["tasks"]}
    costs={}
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
    writer.writerow(("group","method","query","target","word1","image1","uid","origin","angle","raw",
                     "confidence","bbox","target_iou","crop_rect","full_image","detector_labels"))
    for group,frames in groups.items():
        costs[group]={}
        for kind in CUTS:
            keys,_=selected_crops(group,frames,plan,kind)
            part=expense(keys,by_task,kind)
            require(part["readings"]==counts[group][kind]["readings"],"cost discrepancy")
            costs[group][kind]=dict(**part,pixel_ratio=part["pixels"]/full)
        if group not in FOCUS:
            continue
        links=defaultdict(list)
        for image,block in frames.items():
            for n in block["nodes"]:
                source=plan["by_role"][f"{group}/{image}/{n['id']}/0"]
                links[source].append(n)
        for name in COMPARE:
            for q,ref in targets.items():
                detail=details[group][name][q]
                uid=detail["top"]
                common=[group,name,q,ref["text"],int(detail["word1"]),int(detail["image1"]),uid]
                if uid is None:
                    writer.writerow(common+[""]*9)
                    continue
                cropped=uid[0]=="c"
                w=(cut if cropped else old)[int(uid[1:])]
                rectangle=None
                equal=False
                labels=[]
                if cropped:
                    t=by_task[w["source"]]
                    rectangle=t["rect"]
                    equal=rectangle==[0,0,*t["size"]]
                    nodes=links[w["source"]]
                    if name.endswith("/item"):
                        nodes=[n for n in nodes if item(n)]
                    if name=="cut/small":
                        nodes=[n for n in nodes if area(n)<=.4]
                    require(nodes and t["image"]==w["image"],"no candidate supporting crop")
                    labels=[f"{n['id']} {n['label']} {n['score']:.4f}" for n in nodes]
                iou=overlap(w["bbox"],ref["bbox"]) if w["image"]==ref["image"] else 0
                require((iou>=.5-1e-12)==detail["word1"],"position mismatch")
                orient=w["angle"] if cropped else next(t["angle"] for t in source_plan if t["name"]==w["source"])
                writer.writerow(common+["cut" if cropped else "full",orient,w["raw"],w["conf"],
                                       w["bbox"],iou,rectangle,equal," / ".join(labels)])
    keep(HERE/"evidence.tsv",buf.getvalue().encode(),create)
    doc=dict(full_en3_pixels=full,groups=costs)
    keep(HERE/"costs.json",(json.dumps(doc,indent=2,sort_keys=True)+"\n").encode(),create)
    for k in FOCUS:
        print(k,[(key,round(costs[k][key]["pixel_ratio"],2),costs[k][key]["equal_full_image"])
                for key in ("all","small","item","item_d40")])


if __name__=="__main__":
    main()
