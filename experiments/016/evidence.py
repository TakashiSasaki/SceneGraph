"""Reproduce ranked evidence frames, preserve boxes, and link back to source times."""
import argparse
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import quote

from frames import lines,load,replay,save


def collect(answer,limit):
    found=defaultdict(list)
    entries=[*answer["ranked"][:limit],*answer.get("members",[])]
    links=[e for r in entries for row in [r,r.get("before",{})] for e in row.get("links",[])]
    if "scope_evidence" in answer:
        links.append(answer["scope_evidence"])
    for e in links:
        for fid in e["evidence_ids"]:
            if e not in found[fid]:
                found[fid].append(e)
    return found


def export(sources,frames,answers,questions,out,limit):
    if out.exists():
        raise FileExistsError(out)
    queries={q["query_id"]:q["text"] for q in lines(questions)}
    answers=list(lines(answers))
    info={r["frame_id"]:r for r in lines(frames)}
    all_ids=set()
    for answer in answers:
        all_ids.update(collect(answer,limit))
    count=replay(sources,info.values(),all_ids,out/"proof")
    manifest=load(sources)
    files={c["clip_id"]:c for c in manifest["clips"]}
    html=['<!doctype html><html lang="ja"><meta charset="utf-8"><title>収納場所と撮影記録</title>',
          '<style>body{background:#f8f8f4;color:#153144;margin:4vw;font:17px/1.6 sans-serif}'
          'section{background:white;padding:1em;margin-bottom:2em}svg{width:min(760px,100%);height:auto}'
          'a{color:#0a6285}details{margin-top:.8em}summary{cursor:pointer}</style>',
          '<h1>収納場所と撮影記録</h1>']
    if manifest["split"]=="synthetic":
        html.append('<p>合成図の確認用。入力が台本観測の場合はモデルの認識結果を示しません。</p>')
    if manifest.get("credit"):
        html.append(f'<p>{escape(manifest["credit"])}　{escape(manifest.get("license",""))}　'
                    f'{escape(manifest.get("license_url",""))}　原映像から抽出し枠を重ねて表示。</p>')
    state={"confirmed":"確認済み","ambiguous":"複数候補","unknown":"不明",
           "absent":"確認範囲で不在","unsupported":"非対応"}
    for a in answers:
        title=escape(queries[a["query_id"]])
        html.append(f'<section><h2>{title}</h2><p>{escape(a["query_id"])}　基準 {a["at_ms"]/1000:g} 秒　'
                    f'{state[a["state"]]}</p>')
        for i,r in enumerate(a["ranked"][:limit],1):
            route=" → ".join([*r.get("path",[]),r["name"]])
            if "before" in r:
                route=" → ".join(r["before"]["path"])+" から "+route
            why="、".join(r.get("issues",[]))
            html.append(f'<p>候補 {i}　{escape(route)}　最終目視 {r["last_seen_ms"]/1000:g} 秒　'
                        f'{escape(why)}</p>')
        if "members" in a:
            members="、".join(m["name"] for m in a["members"])
            html.append(f'<p>確認分 {a["count"]}点　{escape(members)}</p>')
        for fid,links in collect(a,limit).items():
            f=info[fid]
            ipath=f'proof/{f["clip_id"]}_{f["number"]:08d}.png'
            clip=files[f["clip_id"]]
            rel=clip.get("path") if clip["kind"]=="video" else clip["photos"][f["number"]]["path"]
            uri=(sources.parent/rel).resolve().as_uri()
            if clip["kind"]=="video":
                uri+=f'#t={(f["t_ms"]-clip["offset_ms"])/1000:.3f}'
            w,h=f["size"]
            html.append(f'<details><summary>{escape(fid)}　{f["t_ms"]/1000:g} 秒</summary>'
                        f'<a href="{escape(uri)}">原本</a>　<a href="{quote(ipath)}">枠なし画像</a><br>'
                        f'<svg viewBox="0 0 {w} {h}"><image href="{ipath}" width="{w}" height="{h}"/>')
            for idx,e in enumerate(links):
                if e["frame_id"]==fid:
                    if e["t_ms"] != f["t_ms"]:
                        raise ValueError(f"Incorrect evidence time {fid}")
                    if e.get("bbox"):
                        x,y,r,b=e["bbox"]
                        if not 0<=x<r<=1 or not 0<=y<b<=1:
                            raise ValueError("Invalid evidence box")
                        color="#ea163f" if idx==0 else "#087a69"
                        html.append(f'<rect x="{x*w}" y="{y*h}" width="{(r-x)*w}" height="{(b-y)*h}" '
                                    f'fill="none" stroke="{color}" stroke-width="4"/>')
            html.append('</svg></details>')
        html.append('</section>')
    (out/"evidence.html").write_text("\n".join(html+["</html>"]),encoding="utf8")
    save(out/"verification.json",dict(questions=len(answers),verified_frames=count,
                                      frame_ids=sorted(all_ids)))
    return count


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("sources","frames","answers","questions","out"):
        cli.add_argument(key,type=Path)
    cli.add_argument("--limit",type=int,default=3)
    a=cli.parse_args()
    print("Verified evidence frames",export(a.sources,a.frames,a.answers,a.questions,a.out,a.limit))
