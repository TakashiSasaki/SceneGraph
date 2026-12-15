"""Cross-check visible items against the released model names and quantify hard ceilings."""
from collections import Counter
import argparse
import io
import json
import zipfile
import acquire as a

MODELS="bin_picking_models.zip"
MODEL_SHA="bab16b831cb199ac98f6033f4cfe8e4f90bd31cb0d49c1a1b8d5b44bc07f6700"


def summarize(rows):
    visible=[o for r in rows for o in r["objects"]]
    return dict(images=len(rows),visible=len(visible),hidden=sum(len(r["hidden"]) for r in rows),
        categories=Counter(o["label"] for o in visible),under_100px=sum(o["pixels"]<100 for o in visible),
        min_pixels=min(o["pixels"] for o in visible),under_quarter=sum(o["visible_fraction"]<.25 for o in visible),
        under_half=sum(o["visible_fraction"]<.5 for o in visible),
        max_possible={str(k):sum(min(k,len(r["objects"])) for r in rows) for k in (12,24)},
        bbox_differences=[dict(scene=r["scene"],index=o["index"],label=o["label"]) for r in rows
                          for o in r["objects"] if o["bop_xywh"]!=o["coco_xywh"]])


def main(save=False,download=False):
    media=a.HERE
    proof=json.loads((media/"provenance.json").read_bytes())
    for filename,col in [("reference.jsonl","reference"),("inputs.jsonl","inputs")]:
        a.need(a.sha((media/filename).read_bytes())==proof[col],"digest "+col)
    files=list(map(json.loads,(media/"inputs.jsonl").read_bytes().splitlines()))
    refs=list(map(json.loads,(media/"reference.jsonl").read_bytes().splitlines()))
    a.need([r["id"] for r in files]==[r["id"] for r in refs] and len(refs)==32,"mapping")
    meta=json.loads(a.source("metadata.json",download,expected=a.FILES["metadata.json"]))
    with zipfile.ZipFile(io.BytesIO(a.source(MODELS,download,expected=MODEL_SHA))) as z:
        index=json.loads(z.read("models/models_index.json"))["models"]
    objects={r["obj_id"]:r["filename"].removesuffix(".glb") for r in index}
    groups=dict(bottles="bottle",boxes="box",pouches="pouch",cans="can")
    mapping={name:groups[key] for key,names in meta["objects"]["categories"].items() for name in names}
    a.need(len(index)==len(objects)==len(mapping)==24 and set(objects.values())==set(mapping),"model names")
    for im,r in zip(files,refs,strict=True):
        a.need(set(im)=={"id","path","width","height","sha256"} and
               a.sha((a.ROOT/im["path"]).read_bytes())==im["sha256"],"inference input")
        a.need(all(o["pixels"]>0 and 0<o["visible_fraction"]<=1 for o in r["objects"])
               and all(o["pixels"]==0 and "bbox" not in o for o in r["hidden"]),"visibility")
        for o in r["objects"]+r["hidden"]:
            a.need(o["label"]==mapping[objects[o["model"]]],"model class")
    report=dict(model_file=MODELS,model_sha256=MODEL_SHA,name_by_id=objects,
                evidence=a.sha((media/"provenance.json").read_bytes()),
                all=summarize(refs),dense=summarize([r for r in refs if len(r["objects"])>=20]),
                bands={k:summarize([r for r in refs if r["band"]==k]) for k in sorted({r["band"] for r in refs})})
    print(a.write(media/"quality.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),save))
    print(report["all"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--save",action="store_true")
    main(**vars(parser.parse_args()))
