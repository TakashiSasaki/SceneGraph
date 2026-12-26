"""Package exact TUM evidence frames and verified candidate orders for offline reading.

No model inference, network, image transformation, answer labels, or new rankings.
"""
import argparse
import base64
import json
import math
from pathlib import Path
import struct

from tum_lookup import DEST, EX, HERE, RANKERS, SUITES, check, load, read_rows, sha, unique, write_or_verify

ROOT = HERE.parent
TEMPLATE = HERE/"tum_template.html"


def image(frame, credits, *, prefix=".local/data/tum016/K2/", size=(640,480)):
    clip = frame["clip_id"]
    name = frame["id"]
    check(frame["path"] == prefix+name+".png"
          and name.startswith(clip+"_") and "/" not in name and "\\" not in name,
          "unexpected frame location")
    data = (ROOT/frame["path"]).read_bytes()
    check(sha(data) == frame["sha256"] and data.startswith(b"\x89PNG\r\n\x1a\n") and
          data[12:16] == b"IHDR", "different pixels "+name)
    width,height = struct.unpack(">II",data[16:24])
    check((width,height)==size, "resolution "+name)
    return dict(id=name,ms=frame["t_ms"],frame=frame["frame_id"],sha256=sha(data),
                w=width,h=height,src="data:image/png;base64,"+base64.b64encode(data).decode(),
                original=credits[clip,]["url"])


def rect(coords):
    check(len(coords)==4 and all(isinstance(x,(float,int)) and math.isfinite(x) and 0<=x<=1 for x in coords)
          and coords[0]<coords[2] and coords[1]<coords[3], "invalid normalized rectangle")
    return coords


def candidate(row, frame):
    route = row["route"]
    links = route["links"]
    check(row["frame_id"]==frame and row["previous"] is None and links
          and links[0]["event_id"]==row["event_id"] and links[0]["bbox"]==row["bbox"]
          and all(r["frame_id"]==frame for r in links), "unexpected history or different frame")
    # history.route stores the path outermost first, the evidence links child first.
    check(len(route["path"]) == len(links)-1 and
          all(a["parent_id"] == b["entity_id"] for a,b in zip(links,links[1:])) and
          route["path_ids"]==[r["entity_id"] for r in reversed(links[1:])], "inconsistent path")
    return dict(name=row["features"].get("name") or "-",box=rect(row["bbox"]),event=row["event_id"],
                desc=[row["I2"],row["I4"]], issues=route["issues"],entity=row["entity"],
                parents=[dict(name=name,relation=child["relation"],box=rect(parent["bbox"]))
                         for name,child,parent in zip(reversed(route["path"]),links,links[1:])])


def suite(folder, source, data):
    # The comparison table and this viewer use the same identity and receipt checks.
    rows, coords = load(folder, source)
    return add_suite(folder, source, data, rows, coords)


def add_suite(folder, source, data, rows, coords):
    idx = unique(rows, "condition","question","level","ranker")
    conditions = sorted({r["condition"] for r in rows})
    raw = unique(read_rows(folder,"observations"),"condition","frame_id")
    for name in conditions:
        check(name not in data, "repeated recognition name")
        data[name] = dict(source=source,clips={},queries={})
    for g in read_rows(folder,"groups"):
        a = g["info"]
        name, clip = a["condition"], a["clip"]
        frame = coords[0][clip,]["frame_id"]
        rec = raw[name,frame]
        check(a["retained_frames"]==[frame] and clip not in data[name]["clips"], "bad clip mapping")
        data[name]["clips"][clip] = dict(outcome=rec["outcome"], nodes=len(rec["nodes"]),edges=len(rec["edges"]),
            task=rec["task_id"],run=rec["source_run"],regions=[candidate(r,frame) for r in g["regions"]])
    for i,r in enumerate(read_rows(folder,"ranks"),1):
        name, q, level = r["condition"], r["id"], r["level"]
        frame = data[name]["clips"][r["clip"]]
        orders, ties = [], []
        for method in RANKERS:
            item = idx[name,q,level,method]
            ids = r["orders"][method]
            check(item["source_row"]==i and item["returned"]==int(bool(ids)) and
                  len(frame["regions"])==item["pool"] and
                  (not ids or frame["regions"][ids[0]]["event"]==item["event"]), "top changed")
            orders.append(ids)
            ties.append(item["first_tie"])
        data[name]["queries"].setdefault(q,{})[level] = dict(row=i, orders=orders, ties=ties,
            lexical=r["lexical_state"], native=r["native_state"])
    for name in conditions:
        s=data[name]
        check(len(s["clips"])==len(coords[0]) and len(s["queries"])==len(coords[1]) and
              all(set(t)=={"I2","I4"} for t in s["queries"].values()),"incomplete view")
    return coords


def overlap_data():
    """Use pre-search graphs here, to keep all regions including those with conflicting parents."""
    from tum_density import geometry, P
    audit=json.loads((P/"audit.json").read_bytes())
    name="observations.jsonl.gz"
    check(sha((P/name).read_bytes())==audit["files"][name],"different frames")
    out=[]
    for row in read_rows(P,"observations"):
        if row["level"]=="reading":
            continue
        m,values=geometry(row)
        # Keep one direction when two boxes select each other as nearest.
        pairs={}
        for n in values:
            if not n["any85"] or n["same_label"]:
                continue
            key=tuple(sorted((n["node"],n["neighbor"])))
            if key not in pairs:
                pairs[key]=[n["node"],n["name"],json.loads(n["box"]),
                            n["neighbor"],n["other"],json.loads(n["other_box"]),n["iou"]]
        out.append(dict(method=row["condition"],clip=row["clip_id"],frame=row["id"],n=len(row["nodes"]),
                        status=row["outcome"],close=m["overlap85"],other=m["different85"],
                        conflicts=m["multiple_parents"],pairs=list(pairs.values())))
    check(len(out)==120 and len(unique(out,"method","clip"))==120,"overlap grid")
    return out


def compose(prior=False):
    data={}
    coords=suite(SUITES["prior"],"prior",data)
    if not prior:
        for name in ("Q","G"):
            check(suite(SUITES[name],name,data)==coords,"different photos or questions")
    frames, questions = coords
    info=json.loads((EX/"tum_sources.json").read_bytes())
    credits=unique(info["clips"],"clip_id")
    check(info["license"]=="CC BY 4.0" and set(credits)==set(frames)
          and all(c["url"].startswith("https://webshare.cvg.cit.tum.de/") for c in credits.values()),
          "credits")
    photos={k[0]:image(frame,credits) for k,frame in frames.items()}
    qs=[dict(id=q["query_id"], clip=q["segment"], text=q["text"], ms=q["at_ms"])
        for q in sorted(questions.values(),key=lambda t:t["query_id"])]
    targets=[q["text"] for q in qs[:10]]
    check(len(set(targets))==10 and all([q["text"] for q in qs if q["clip"]==c]==targets for c in photos),
          "question grid differs by clip")
    check(all(q["text"].endswith("を最後に見た場所") for q in qs),"query intent")
    check(len(data)==(24 if prior else 32), "recognition count")
    return dict(credit=info["credit"],photos=photos,questions=qs,methods=data,rankers=RANKERS,overlap=[] if prior else overlap_data())


def html(model,page=None):
    if page is None:
        page=TEMPLATE.read_text(encoding="utf-8")
    tag="<!--EVIDENCE-->"
    check(page.count(tag)==1, "HTML slot")
    payload=json.dumps(model,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    payload=payload.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return page.replace(tag,payload).encode("utf8")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--prior-preview", type=Path,help="Write just the original 24 methods to a new local page")
    args=ap.parse_args()
    if args.prior_preview:
        check(not args.save and args.prior_preview.suffix==".html","use one output")
        data=html(compose(True))
        with args.prior_preview.open("xb")as f:
            f.write(data)
    else:
        data=html(compose())
        write_or_verify(DEST,{"view.html":data},args.save)
    print("TUM viewer",len(data),"bytes",sha(data))


if __name__=="__main__":
    main()
