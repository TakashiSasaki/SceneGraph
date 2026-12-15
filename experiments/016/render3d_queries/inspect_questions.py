"""Build an offline viewer showing only the allowed times for each question."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import measure_masks as mm
import label_support as ls
from questions import HERE,NAMES,layout


def short_name(o):
    if o["category"]=="room":
        return "全体"
    if o["category"]=="shelf":
        return o["name"]+"目"
    if o["category"]=="box" and o["closed"] is not None:
        return "箱 "+o["code"]
    n = NAMES.get(o["category"],o["name"])
    return n+" "+o["code"] if o["code"] else n


def describe_route(world,path):
    return " → ".join(short_name(world[k]) for k in path)


def physical(ref,worlds):
    cid,t,task = ref["segment"],ref["phase"],ref["task"]
    if task=="gap":
        return ["観測の空白","T0の0.700秒より後からT1の60.000秒より前まで、物の所在は未記録。"]
    w = worlds[cid,t]
    if task=="absence_check":
        return ["指定範囲では台本上0点", "範囲　"+describe_route(w,ref["scope_path"]),
                "同じ物の別の置き場所　"+describe_route(w,ref["elsewhere"]["path"]),
                "すべての物やラベルを確認できて初めて、不在を回答できます。"]
    if task in ("last","move"):
        lines = ["各時点の台本上の位置"]
        for p in ref["history"]:
            step = p["phase"]
            path = describe_route(worlds[cid,step],p["path"])
            lines.append(f"T{step}　{path}"+("（閉じた容器あり）" if p["closed_ancestors"] else ""))
        if task=="last":
            lines.append("最後に映った時刻はマスクで別途照合。文字の判読は未確認。")
        else:
            table = {"different_path":"収納経路が変化","container_moved":"入れ物ごと移動",
                     "same_endpoints":"両端では同じ場所","anchor_moved":"座標が変化"}
            for edge in ref["transitions"]:
                a,b = edge["source_phase"],edge["destination_phase"]
                lines.append(f"T{a} → T{b}　"+table[edge["kind"]]+"。間の動きは未撮影。")
        return lines
    counts = Counter(describe_route(w,p["path"]) for p in ref["paths"])
    if task in ("name","alias"):
        header = f"台本の候補 {len(ref['paths'])} 点のうち一つ"
    elif task in ("direct","recursive"):
        header = f"台本の合計 {ref['count']} 点"
    else:
        header = "台本の位置"
    lines = [header]+[s+(f"　× {n}" if n>1 else "") for s,n in counts.items()]
    if task=="closed":
        lines.append("閉じた容器の中にあります。この時点の画像では見えません。")
    elif len(ref.get("if_mark_unreadable",[]))>1:
        lines.append(f"印字を読めない場合は同じ種類が {len(ref['if_mark_unreadable'])} 点あります。")
    return lines


def code_locations(detail,worlds,labels):
    """Only annotate codes along the requested routes. These are script hints, never OCR."""
    out = {}
    for phase in detail.get("phases",[]):
        w = worlds[detail["segment"],phase["phase"]]
        paths = dict.fromkeys(k for item in phase["items"] for k in item["path"] if w[k]["code"])
        for item in phase["items"][:1]:
            for view in item["views"]:
                frame = view["frame_id"]
                out[frame] = []
                for key in paths:
                    info = labels[frame,key]
                    out[frame].append(dict(name=short_name(w[key]),pixels=info["owner_pixels"],
                        candidate=info["candidate"],nominal=info["best_nominal_height_px"],
                        centers=[p["center_xy"] for p in info["faces"] if p["candidate"]]))
    return out


def prepare(records,worlds,refs,labels=None):
    original,alternate = [mm.lines(HERE/n) for n in ("queries.jsonl","paraphrases.jsonl")]
    rows = []
    for q,b,ref in zip(original,alternate,refs,strict=True):
        cid = q["segment"]
        eligible = [frame for g in ref["evidence_groups"] for frame in g["views"]]
        if ref["task"]=="gap":
            eligible = ref["last_prior_frames"]
        scenes = []
        for f in eligible:
            fid = f["frame_id"]
            available = records.get(fid)
            if f["t_ms"]>q["at_ms"] or not fid.startswith(cid+":"):
                raise ValueError("out of time")
            scenes.append(dict(id=fid,t=f["t_ms"],ready=bool(available)))
        result = mm.evaluate(ref,worlds,records)
        marks = {}
        omitted = []
        for phase in result.get("phases",[]):
            w = worlds[cid,phase["phase"]]
            omitted.extend(short_name(w[key]) for key in phase.get("missing_scope_items",[]))
            for o in phase["items"]:
                for view in o["views"]:
                    marks.setdefault(view["frame_id"],[]).append(
                        [short_name(w[o["item"]]),view["pixels"],view["bbox"]])
        rows.append(dict(id=q["query_id"],clip=cid,scene=layout.SCENES[(int(cid[1:])-1)//3],
            variant="ABC"[(int(cid[1:])-1)%3],slot=ref["slot"],t=q["at_ms"],question=q["text"],
            alternate=b["text"],images=scenes,script=physical(ref,worlds),gate=result["gate"],
            last=result["last_pixel_ms"],marks=marks,missing=dict(Counter(omitted)),
            codes=code_locations(result,worlds,labels) if labels is not None else {}))
    return rows


def build(preview=False,check=False):
    states,refs = mm.source_tables()
    records = mm.data(states,not preview)
    if not preview:
        summary = mm.read(HERE/"pixel_summary.json")
        if summary["receipts_sha256"]!=mm.sha(mm.LEDGER):
            raise ValueError("stale measurement")
    labels = ls.placements(records)
    if not preview:
        summary = mm.read(HERE/"label_summary.json")
        if (summary["receipts_sha256"]!=mm.sha(mm.LEDGER)
                or mm.lines(HERE/".local"/"label_centers.jsonl")!=list(labels.values())):
            raise ValueError("stale code measurements")
    rows = prepare(records,states,refs,labels)
    source = (HERE/"inspection.template.html").read_text(encoding="utf8")
    payload = json.dumps(rows,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    page = source.replace("%%QUESTIONS%%",payload).replace("%%COUNT%%",str(len(records)))
    p = HERE/".local"/(f"preview-{len(records)}.html" if preview else "inspection.html")
    if p.exists():
        if p.read_text(encoding="utf8")!=page:
            raise ValueError("existing viewer differs")
    elif check:
        raise ValueError("missing viewer")
    else:
        p.parent.mkdir(exist_ok=True)
        with p.open("x",encoding="utf8",newline="\n") as f:
            f.write(page)
    print(p)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--preview",action="store_true",help="write a local snapshot for completed frames")
    modes.add_argument("--check",action="store_true",help="recompute HTML and compare")
    args = parser.parse_args()
    build(args.preview,args.check)
