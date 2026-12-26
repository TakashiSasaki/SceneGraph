"""Make the static 016 comparison. The optional photos are exact bytes from the pinned archive."""
import argparse
import base64
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile, ZIP_STORED

from still38 import DATA, EX, ROOT, GOLD, CONDITIONS, DIRECT, read, rows, check, unique, sha, packed, write_or_verify
from restore import BASE, catalog

VIEW = DATA/"view.html"
MAP = DATA/"photos.json"
TEMPLATE = Path(__file__).with_name("still_view.html")
GROUP="016-images"


def source_map(archive):
    m=catalog()["files"][GROUP]
    check(archive.stat().st_size==m["bytes"] and sha(archive.read_bytes())==m["sha256"],"unexpected archive")
    outputs={}
    with ZipFile(archive) as z,archive.open("rb") as f:
        idx=json.loads(z.read("index.json"))
        for r in rows(EX/"inputs/public.jsonl"):
            key=r["sha256"]
            info=z.getinfo("sha256/"+key)
            check(info.compress_type==ZIP_STORED and info.file_size==info.compress_size and
                  [r["path"],key,info.file_size] in idx, "invalid ZIP input")
            f.seek(info.header_offset)
            header=f.read(30)
            check(header.startswith(b"PK\x03\x04"),"expected local header")
            f.seek(sum(struct.unpack_from("<HH",header,26)),1)
            offset=f.tell()
            data=f.read(info.file_size)
            check(data==z.read(info) and data.startswith(b"\xff\xd8") and sha(data)==key,"different image")
            outputs[key]=offset
    check(len(outputs)==38,"missing images")
    return dict(url=f"{BASE}/{m['release']}/{GROUP}.zip",bytes=m["bytes"],sha256=m["sha256"],offsets=outputs)


def media(include):
    pins=read(MAP)
    m=catalog()["files"][GROUP]
    check(pins["sha256"]==m["sha256"] and pins["bytes"]==m["bytes"] and
          pins["url"]==f"{BASE}/{m['release']}/{GROUP}.zip","archive reference")
    out={}
    assets=unique((r for r in rows(EX/"public_media/assets.jsonl") if r["kind"]=="still"),"id")
    for v in rows(EX/"inputs/public.jsonl"):
        c=v["clip_id"].removeprefix("still_")
        a=assets[c,]
        check(re.fullmatch("[a-z0-9]+",c) and re.fullmatch(r"[-A-Za-z0-9_]+\.jpg",a["file"]) and
              a["sha256"]==v["sha256"] and v["path"]==".local/data/scene016/"+a["file"] and
              a["exif_orientation"]==1 and a["page"].startswith("https://") and
              (not a["license_url"] or a["license_url"].startswith("https://")),"unknown media")
        meta={k:a[k]for k in ("file","title","author","collection","page","license","license_url","note",
                              "sha256","width","height","bytes","variant")}
        meta.update(path=v["path"],boxes=[])
        if include:
            data=(ROOT/v["path"]).read_bytes()
            check(sha(data)==a["sha256"] and len(data)==a["bytes"],"changed JPEG")
            meta.update(data="data:image/jpeg;base64,"+base64.b64encode(data).decode())
        out[c]=meta
    check(len(out)==len(assets)==38 and set(pins["offsets"])=={v["sha256"]for v in out.values()},"coverage")
    gold=read(GOLD)
    for row in gold["boxes"]:
        (frame,box),=row["boxes"].items()
        photo=frame.removeprefix("still_").split(":")[0]
        out[photo]["boxes"].append([row["unit_id"],row["name"],*box])
    return dict(pictures=out,zip=pins,queries={},summary={},cases={},absent=gold["absent"])


def table(folder,name):
    p=folder/name
    op=gzip.open if p.suffix==".gz" else open
    with op(p,"rt",encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def load_group(payload,folder,conditions):
    info=payload["summary"]
    photos=payload["pictures"]
    frames=payload["cases"]
    queries=payload["queries"]
    index=unique(table(folder,"methods.tsv"),"condition")
    ids=set(conditions)
    check(set(index)=={(c,)for c in ids} and ids.isdisjoint(info),"different method inventory")
    for c in conditions:
        info[c]=index[c,]
        frames[c]={}
    src=unique(rows(folder/"predictions.jsonl.gz"),"condition","clip_id")
    check(len(src)==38*len(ids),"observation count")
    for v in table(folder,"photos.tsv"):
        k,p=v["condition"],v["photo"]
        r=src[k,"still_"+p]
        check(r["sha256"]==photos[p]["sha256"] and r["outcome"]==v["status"] and
              p not in frames[k] and len(r["nodes"])==int(v["nodes"]), "frame disagrees")
        nodes={str(x["id"]):[x["label"],x.get("score"),*x["bbox"]] for x in r["nodes"]}
        check(len(nodes)==len(r["nodes"]),"duplicate node")
        edges=[[str(x["subject_id"]),x["predicate"],str(x["object_id"])]for x in r["edges"]]
        frames[k][p]=dict(nodes=nodes,edges=edges,caption=r["text"],state=v["status"],raw=r["source_ref"],
                          position=v["position"],named=v["named"],questions={},matches={})
    for v in table(folder,"boxes.tsv.gz"):
        rec=frames[v["condition"]][v["photo"]]
        link=[v[k].split(":00000000.")[-1] for k in ("position_event","named_event")]
        check(all(e=="-" or e in rec["nodes"] for e in link),"missing assignment")
        if link!=["-","-"]:
            rec["matches"][v["unit"]]=link
    ranks=unique(table(folder,"ranks.tsv"),"condition","question")
    alt=unique(table(folder,"orders.tsv.gz"),"condition","question") if "R2-D" in ids else {}
    for v in table(folder,"queries.tsv.gz"):
        k,p,q=v["condition"],v["photo"],v["question"]
        basic={x:v[x] for x in ("photo","query","label","case")}
        check(queries.setdefault(q,basic)==basic and ((q in payload["absent"])==(v["case"]=="absent")),
              "query coverage")
        rec=frames[k][p]
        check(q not in rec["questions"],"question repeated")
        caption=k.startswith("R0-")
        data={"state":v["state"],"n":int(v["count"]),"parent":v["has_parent"]}
        if not caption:
            order=[e.split(":00000000.")[-1] for e in json.loads(v["order"])]
            check(len(order)==data["n"] and all(e in rec["nodes"] for e in order),"missing candidate")
            data["original"]=order
            if v["case"]=="positive":
                a=ranks[k,q]
                scores=json.loads(v["ious"])
                check(len(scores)==len(order),"unpaired overlaps")
                data.update(ious={key:value for key,value in zip(order,scores,strict=True)},tie=int(a["first_tie"]),
                            lo=a["earliest"],hi=a["latest"])
                if alt:
                    h=alt[k,q]
                    for key in ("original","numeric","confidence"):
                        x=h[key+"_order"]
                        sorted_ids=x.split(",") if x!="-" else []
                        check(sorted(sorted_ids)==sorted(order) and (key!="original" or order==sorted_ids),
                              "wrong alternative order")
                        data[key]=sorted_ids
        rec["questions"][q]=data
    for k in ids:
        check(set(frames[k])==set(photos) and all(len(v["questions"])==10 for v in frames[k].values())
              and len(queries)==380,"missing comparisons")
        check(Counter(q["case"] for q in queries.values())=={"positive":42,"absent":12,"unchecked":326},
              "unexpected supervision")


def render(include=False,direct=False):
    payload=media(include)
    load_group(payload,DATA/"detectors",[k for ks in CONDITIONS.values() for k in ks])
    if direct:
        load_group(payload,DATA/"direct",DIRECT)
    text=packed(payload).decode().replace("<","\\u003c")
    doc=TEMPLATE.read_text(encoding="utf8")
    check(doc.count("@@DATA@@")==1,"missing data marker")
    return doc.replace("@@DATA@@",text).encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,help="local 016-images.zip to verify offsets")
    parser.add_argument("--embed",type=Path,help="write a local copy with original images")
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--direct",action="store_true")
    a=parser.parse_args()
    if a.archive:
        write_or_verify(DATA,{MAP.name:packed(source_map(a.archive),True)},a.save)
    write_or_verify(DATA,{VIEW.name:render(False,a.direct)},a.save)
    if a.embed:
        path=a.embed.resolve()
        check(path.suffix==".html" and path.is_relative_to(ROOT/".local") and
              path!=VIEW and not a.embed.is_symlink(),"use a .local HTML path")
        write_or_verify(path.parent,{path.name:render(True,a.direct)},True)


if __name__=="__main__":
    main()
