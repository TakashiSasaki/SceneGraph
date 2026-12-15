"""Local visual audit. No source photograph is copied or embedded."""
from collections import Counter
from html import escape
import os
from pathlib import Path


def overlay(box,kind,title):
    x,y,r,b = box
    return (f'<rect class="{kind}" x="{x*1000:.3f}" y="{y*1000:.3f}" width="{(r-x)*1000:.3f}" '
            f'height="{(b-y)*1000:.3f}"><title>{escape(title)}</title></rect>')


def panel(path,doc,before,after,heading):
    keep = set(after["selected_ids"])
    reasons = {r["id"]:r["reason"] for r in after["removed"]}
    jp = dict(duplicate="重複",large="画面の大部分",group="集合",border="画面端")
    selected = {r["candidate"] for r in after["scores"]["0.5"]["pairs"]}
    truth = {r["object_id"] for r in after["scores"]["0.5"]["pairs"]}
    boxes = []
    for n in before["nodes"]:
        ident = n["id"]
        status = ("一致" if ident in selected else "未対応") if ident in keep else jp[reasons[ident]]
        kind = ("match" if ident in selected else "extra") if ident in keep else "drop"
        boxes.append(overlay(n["bbox"],kind,f'{ident} {n["label"]}  {n["score"]:.2f}  {status}'))
    for obj in doc["objects"]:
        found = obj["id"] in truth
        boxes.append(overlay(obj["bbox"],"truth" if found else "miss",
                             obj["id"]+(" 対応あり" if found else " 見逃し")))
    counts = Counter(reasons.values())
    removed = "、".join(jp[k]+str(counts[k]) for k in jp if counts[k]) or "なし"
    return f"""<figure><figcaption><b>{heading}　{before['count']} → {after['count']} 枠</b>
    <span>位置一致 {len(selected)} / {doc['quantity']}</span></figcaption>
    <div class="photo"><img alt="{doc['id']}" loading="lazy" src="{escape(path)}">
    <svg viewBox="0 0 1000 1000" preserveAspectRatio="none">{''.join(boxes)}</svg></div>
    <p>除外した枠　{removed}</p></figure>"""


def render(root,folder,docs,original,rows):
    observed = {(r["id"],r["condition"]):r for r in rows if r["policy"]=="full"}
    items = sorted(docs.values(), key=lambda d:("mask" in d, d["scene"],d["view"]))
    nav,articles = [],[]
    for doc in items:
        ident = doc["id"]
        source = root/doc["path"]
        path = Path(os.path.relpath(source,folder)).as_posix()
        name = ("WISDOM" if "mask" in doc else "ARMBench")+" "+str(doc["scene"])
        name += {"low-res":" 低","high-res":" 高","single":""}[doc["view"]]
        nav.append(f'<a href="#{ident}">{name}</a>')
        sides = "".join(panel(path,doc,original[ident,c],observed[ident,c],heading)
                        for c,heading in (("R2-D","通常 0.30"),("R2-low","低閾値 0.20")))
        articles.append(f'<section id="{ident}"><h2>{name}　公開枠 {doc["quantity"]}件</h2>'
                        f'<div class="pair">{sides}</div><a href="#top">一覧に戻る</a></section>')
    return ("""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>箱内の個数と位置を照合する</title>
<style>
body{background:#13202c;color:#eceff1;margin:1rem auto;padding:0 2vw;max-width:1440px;
font:16px/1.6 system-ui,sans-serif}a{color:#b7e0ff}h1{font-size:1.6rem}h2{font-size:1.15rem}
nav{display:flex;flex-wrap:wrap;gap:.25rem .85rem}nav a{font-size:.9rem}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:1.3rem}figure{margin:0}
section{border-top:1px solid #658197;padding-top:.35rem;margin-top:1.2rem;scroll-margin-top:6rem}
figcaption{display:flex;justify-content:space-between;flex-wrap:wrap;padding-bottom:.45rem}
.photo{position:relative}img{display:block;width:100%}svg{position:absolute;inset:0;width:100%;height:100%}
rect{fill:none;vector-effect:non-scaling-stroke;stroke-width:2.5}
.truth,.miss{stroke-dasharray:6 4}.drop{stroke-dasharray:3 3;stroke-width:1.8}
.match{stroke:#4bff88;color:#4bff88}.extra{stroke:#ff8ddd;color:#ff8ddd}
.truth{stroke:#81d9ff;color:#81d9ff}.miss{stroke:#ff5353;color:#ff8585}
.drop{stroke:#ffd352;color:#ffd352}
aside{position:sticky;top:0;background:#193247;z-index:2;padding:.7rem;margin:1rem 0}
label{white-space:nowrap;padding-right:.8rem;cursor:pointer}
body:has(#show1:not(:checked)) svg .match, body:has(#show2:not(:checked)) svg .extra,
body:has(#show3:not(:checked)) svg .truth, body:has(#show4:not(:checked)) svg .miss,
body:has(#show5:not(:checked)) svg .drop{display:none}
@media(max-width:760px){.pair{grid-template-columns:1fr}section{scroll-margin-top:10rem}}
</style><body id="top"><h1>箱内の個数と位置を照合する</h1>
<p>実写30枚の事後探索。左が通常、右が低閾値。各写真で元の候補数 → 4つの規則を適用した数を示す。
位置は種類を問わず IoU 0.50 以上で1対1対応。枠にカーソルを合わせると詳細が出る。</p>
<p>© Amazon.com, Inc. <a href="https://huggingface.co/datasets/amazon/armbench-segmentation">ARMBench</a> ·
UC Berkeley <a href="https://sites.google.com/view/wisdom-dataset/dataset_links">WISDOM-Real</a> ·
<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。
原画像は無加工。公開矩形・可視マスク外接矩形と予測枠を重ねた。<a href="../../bin_media/README.md">出典と条件</a></p>
<nav>"""+"".join(nav)+"""</nav>
<aside><label class="match"><input type="checkbox" id="show1" checked>一致した予測</label>
<label class="extra"><input type="checkbox" id="show2" checked>余った予測</label>
<label class="truth"><input type="checkbox" id="show3">対応した公開枠</label>
<label class="miss"><input type="checkbox" id="show4" checked>見逃した公開枠</label>
<label class="drop"><input type="checkbox" id="show5">除外した予測</label></aside>"""
            +"".join(articles)+"</body></html>\n").encode()
