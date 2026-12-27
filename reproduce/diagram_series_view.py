"""Render or verify the self-contained diagnostic for 8 synthetic scenes and 288 source PNGs."""
import argparse
import base64
import csv
import io
import json
from pathlib import Path

import series_diagrams as s
from tum_lookup import check, sha, write_or_verify, unique

PATH=s.DEST/"view.html"
TEMPLATE=Path(__file__).with_name("diagram-series.html")
START='<script type="application/json" id="frame-data">'


def embedded():
    text=PATH.read_text(encoding="utf8")
    check(text.count(START)==1,"missing bundled image set")
    doc=json.loads(text.split(START,1)[1].split("</script>",1)[0])
    return {frame["id"]:frame["image"] for scene in doc["scenes"] for frame in scene["frames"]}


def image(source,saved):
    if saved is None:
        file=s.ROOT/source["path"]
        root=s.EX/".local/demo-v2/media"
        check(file.parent==root and file.resolve()==file and file.suffix==".png","input outside synthetic demo")
        data=file.read_bytes()
    else:
        data=base64.b64decode(saved[source["frame_id"]],validate=True)
    check(data.startswith(b"\x89PNG\r\n\x1a\n") and sha(data)==source["sha256"] and
          tuple(int.from_bytes(data[i:i+4],"big")for i in (16,20))==(1280,840),"different PNG")
    return base64.b64encode(data).decode("ascii")


def rounded(box):
    return [round(x,7)for x in box]


def bundle(raw=False):
    files=s.score_tables()
    write_or_verify(s.DEST,files,False)
    fs,sm,pm,gold,objects,mm=s.inputs()
    photos=None if raw else embedded()
    if photos is not None:
        check(set(photos)=={r["frame_id"]for r in fs},"image coverage")
    def rows(k):
        return list(csv.DictReader(io.StringIO(files[k+".tsv"].decode("utf8")),delimiter="\t"))
    examples=unique(rows("parent-boxes"),"frame","item")
    results=rows("questions")
    scenes=[]
    for key,title in s.SCENES.items():
        clips=[r for r in fs if r["scene_id"]==key]
        labels={u["unit_id"].split(".",1)[1]:u["name"] for u in objects if u["unit_id"].startswith(key+"_")}
        labels=dict(sorted(labels.items(),key=lambda kv:int(kv[0][5:])if kv[0].startswith("piece")else 9999))
        check("piece0"in labels and "flash"in labels,"missing item")
        rendered=[]
        for frame in sorted(clips,key=lambda f:f["t_ms"]):
            fid=frame["frame_id"]
            boxes={ident.split(".",1)[1]:dict(box=rounded(v["bbox"]),name=v["features"]["name"],
                  parent=v["parent_id"].split(".",1)[1] if v["parent_id"] else "",role=v["kind"],edge=v["relation"])
                  for (k,ident),v in gold.items()if k==fid}
            data={}
            for method,k in (("R2-D","base"),("R2-low","low")):
                nodes=pm[method,fid]["nodes"]
                found={}
                for ident in boxes:
                    match=mm[method,fid,key+"."+ident]
                    if match["event_id"]:
                        found[match["event_id"].removeprefix(fid+".")]=(ident,round(match["iou"],4))
                data[k]=[dict(id=n["id"],label=n["label"],role=n["kind"],box=rounded(n["bbox"]),
                              target=found.get(n["id"],[""])[0],iou=found.get(n["id"],["",None])[1],
                              score=round(n["score"],4))for n in nodes]
            info={k.split(".",1)[1]:v for (f,k),v in examples.items()if f==fid}
            rendered.append(dict(id=fid,ms=frame["t_ms"],image=image(sm[fid,],photos),
                                 picks=frame["selected"]+(["single900"]if frame["t_ms"]%10000==900 else []),
                                 boxes=boxes,diagnostic=info,**data))
        check(len(rendered)==36 and len({r["ms"]for r in rendered})==36,"frame timestamps")
        tests=[q for q in results if q["scene"]==key and q["method"]=="R2-low/features"]
        check(len(tests)==10,"query set")
        scenes.append(dict(id=key,name=title,items=labels,frames=rendered,questions=tests))
    check(len(scenes)==8 and sum(len(x["items"])for x in scenes)==202,"synthetic objects and tags")
    return dict(scenes=scenes,sampling=rows("sampling"))


def render(data):
    src=TEMPLATE.read_text(encoding="utf8")
    check(src.count(START+"@@DATA@@</script>")==1,"no injection site")
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    return src.replace("@@DATA@@",payload).encode("utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true",help="create an absent viewer from the archived source photos")
    cli.add_argument("--raw",action="store_true",help="verify directly against all 288 restored PNGs")
    opts=cli.parse_args()
    data=bundle(opts.raw or opts.save)
    write_or_verify(s.DEST,{"view.html":render(data)},opts.save)
    print("288 original PNGs and 8 scenes verified")
