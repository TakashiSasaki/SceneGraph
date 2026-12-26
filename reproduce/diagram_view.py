"""Write a self-contained comparison of the eight scripted diagrams, or verify the stored version."""
import argparse
from base64 import b64encode
import csv
from io import StringIO
import json
from pathlib import Path
import zipfile

import pilot_diagrams as d
from still38 import packed


def pngs(archive=None):
    result={}
    f=zipfile.ZipFile(archive,"r") if archive else None
    try:
        if f:
            index={key:(h,n)for key,h,n in json.loads(f.read("index.json"))}
        for frame in d.clips().values():
            s=frame["scene_id"]
            path=d.STORY/"media"/(s+"_t0_06.png")
            key=path.relative_to(d.ROOT).as_posix()
            if f:
                h,n=index[key]
                d.check(n<1000000 and h==frame["photo_sha256"]and f.getinfo("sha256/"+h).file_size==n,key)
                img=f.read("sha256/"+h)
            else:
                img=path.read_bytes()
            d.check(d.sha(img)==frame["photo_sha256"] and img.startswith(b"\x89PNG"),key)
            result[s]="data:image/png;base64,"+b64encode(img).decode("ascii")
    finally:
        if f:
            f.close()
    return result


def table(stored,k):
    return list(csv.DictReader(StringIO(stored[k].decode("utf-8")),delimiter="\t"))


def generate(archive=None):
    raw=list(d.rows(d.DATA))
    gold=d.read(d.LABELS)
    outputs=d.compute(raw,gold)
    d.write_or_verify(d.DIR,outputs,False)
    images=pngs(archive)
    scenes=table(outputs,"scenes.tsv")
    items=table(outputs,"items.tsv.gz")
    result={}
    for r in raw:
        name=r["condition"]+"."+r["frame_id"][:3]
        result[name]={k:r[k]for k in ("task_id","sha256","outcome","text","nodes","edges")}
    d.check(len(result)==len(scenes)==128,"viewer pairs")
    features={e["entity_id"]:dict(label=e["features"]["name"],box=e["bbox"],kind=e["kind"],
              rel=e.get("relation"),parent=e.get("parent_id")) for e in gold["events"]}
    keys=("condition","entity","unit","name","parent","steps","stage","outcome","event","name_event",
          "returned_label","search_name","text","iou","position","named","position_name_or_text","raw_pair",
          "raw_forward","raw_reverse","reverse_predicate","available_pair","parent_box","typed_link",
          "named_link","route","predicted_parent","predicted_predicate","parent_overlap",
          "possible_children","possible_parents","usable_parents")
    details=[[json.loads(r[k]) if k in ("text","possible_children","possible_parents","usable_parents")
              else r[k] for k in keys] for r in items]
    payload=dict(images=images,methods=list(d.METHODS),refs=features,cases=scenes,records=result,
                 cols=keys,details=details,summary=table(outputs,"methods.tsv"))
    body=packed(payload).decode("utf-8").replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    src=Path(__file__).with_name("diagram_view.html").read_text(encoding="utf-8")
    d.check(src.count("@@DIAGRAMS@@")==1,"bad template")
    return src.replace("@@DIAGRAMS@@",body).encode("utf-8")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,help="read PNGs directly from 016-demo-inputs.zip")
    p.add_argument("--save",action="store_true")
    o=p.parse_args()
    d.write_or_verify(d.DIR,{"view.html":generate(o.archive)},o.save)


if __name__=="__main__":
    main()
