"""Build a portable, evidence-linked view of one box and its 60 recorded frames."""
import argparse
import base64
import json
from pathlib import Path

import box_history as box
import box_orders as orders
from tum_lookup import check,read_rows,sha,write_or_verify

ROOT=box.ego.EX.parents[1]
TEMPLATE=Path(__file__).with_name("box-screen.html")
LOCAL=ROOT/".local/reports/box-history.html"
DEMO=(449,459,569,427)


def bundle(local=False,detector=False):
    ref,frames,sources,_=box.inputs()
    cond=box.DINO if detector else box.ALL
    actual=None if detector else read_rows(box.DEST,"predictions")
    methods,answers,changes,overlap=box.collect(actual)
    reports,matrix=orders.ranks(box.BASELINE if detector else box.NOW,
                                set(box.DINO) if detector else box.ego.BASE|box.ego.JOIN)
    if not detector:
        write_or_verify(box.DEST,box.tables(),False)
        write_or_verify(box.DEST,orders.tables(),False)
    evidence=box.validate(box.detector_reference(sources) if detector else actual,sources,box.SOURCE,cond)
    earlier=box.prior.validated(ref,read_rows(box.prior.DEST,"predictions"))
    media=box.ego.get(box.ego.EX/"ego_sources.json")
    clip,=[c for c in media["clips"] if c["clip_id"]==box.CLIP]
    check(media["license"]=="CC BY 4.0" and
          media["attribution_source"]=="https://huggingface.co/datasets/humaidtech/EgoViz-120" and
          clip["camera_id"]=="head_left","changed source")
    photos={}
    target=box.DEST/"control/view.html" if detector else box.DEST/"view.html"
    saved={}
    if target.exists() and not local:
        raw=target.read_text(encoding="utf-8")
        saved=json.loads(raw.split('<script id="evidence" type="application/json">',1)[1].split('</script>',1)[0])["photos"]
    for frame,src in zip(frames,sources,strict=True):
        fid=frame["frame_id"]
        name=src["id"]+".png"
        path=ROOT/".local/data/ego016/K2"/name
        check(path==ROOT/src["path"] and name==fid.replace(":","_")+".png" and
              fid.startswith(box.CLIP+":"),"unexpected frame path")
        url=""
        if local or frame["number"] in DEMO:
            if saved:
                prefix="data:image/png;base64,"
                check(saved[fid]["src"].startswith(prefix),"missing embedded photo")
                png=base64.b64decode(saved[fid]["src"][len(prefix):],validate=True)
            else:
                check(path.resolve()==path and not path.is_symlink(),"redirected photo")
                png=path.read_bytes()
            check(sha(png)==src["sha256"] and png[:8]==b"\x89PNG\r\n\x1a\n" and
                  tuple(int.from_bytes(png[i:i+4],"big")for i in (16,20))==(1920,1200),"incorrect original photo")
            url="../data/ego016/K2/"+name if local else "data:image/png;base64,"+base64.b64encode(png).decode("ascii")
        photos[fid]=dict(name=name,ms=frame["t_ms"],sha256=src["sha256"],src=url)
    check(len(photos)==60 and sum(bool(p["src"])for p in photos.values())==(60 if local else len(DEMO)),
          "photo coverage")
    cache={}
    for r in answers:
        cites=r["cites"]
        first=cites.split("|")[0]
        if not r["returned"]:
            check(first=="-","empty answer has evidence")
            r.update(frame="-",bbox="-",event="-")
            continue
        past=r["selection"].endswith("_earlier")
        frame=first.split(".")[0]
        check(frame in photos and photos[frame]["ms"]==r["seen_ms"],"different last frame")
        pointer=past,frame,r["condition"]
        if pointer not in cache:
            f,=[x for x in frames if x["frame_id"]==frame]
            pred=(earlier if past else evidence)[frame,r["condition"]]
            items,_,_=box.prior.bridge.convert([f],{frame:pred},"features")
            check(all((i["kind"]=="text")==("bbox" not in i)==r["condition"].startswith("R0-")
                      for i in items),"unexpected missing rectangle")
            cache[pointer]={i["event_id"]:i.get("bbox")for i in items}
        check(first in cache[pointer],"citation missing from graph "+first)
        rect=cache[pointer][first]
        check(rect is None or len(rect)==4 and 0<=rect[0]<=rect[2]<=1 and 0<=rect[1]<=rect[3]<=1,
              "invalid recognition box")
        r.update(frame=frame,bbox=json.dumps(rect,separators=(",",":"))if rect is not None else "-",event=first)
    for r in reports:
        check(not r["returned"] or photos[r["frame"]]["ms"]==r["seen_ms"],"rank points at the wrong photograph")
    return dict(clip=box.CLIP,at_ms=box.prior.DUE,credit=media["credit"],origin=media["attribution_source"],
                original=clip["original"],local=local,conditions=cond,questions=ref["questions"],
                methods=methods,answers=answers,reports=reports,photos=photos,
                rankers=orders.cut.METHODS,ranked=sorted({x["condition"]for x in reports}))


def build(data):
    raw=TEMPLATE.read_text(encoding="utf8")
    check(raw.count("<!--BUNDLE-->")==1,"template")
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    safe=payload.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return raw.replace("<!--BUNDLE-->",safe).encode("utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local",action="store_true")
    p.add_argument("--save",action="store_true")
    p.add_argument("--detector",action="store_true",help="preview of the earlier D-only selection")
    args=p.parse_args()
    check(not(args.local and args.save)and not(args.detector and args.save),"one output at a time")
    dest=LOCAL if args.local else box.DEST/"view.html"
    if args.detector:
        dest=LOCAL.with_name("box-control"+("-local"if args.local else "")+".html")
    data=bundle(args.local,args.detector)
    write_or_verify(dest.parent,{dest.name:build(data)},args.local or args.detector or args.save)
    print(len(data["answers"]),"answers",len(data["reports"]),"orders",dest)
