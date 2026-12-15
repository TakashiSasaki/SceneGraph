"""Static viewer. A CSS switch changes only the overlay, never the image bytes."""
from html import escape as h
import argparse

from prepare import HERE,rows,verify


STYLE = """
:root{font:16px/1.65 system-ui,'Yu Gothic UI',sans-serif;color:#152d40;background:#eef2f2}
body{max-width:1240px;padding:20px 4vw 80px;margin:auto}nav{display:flex;flex-wrap:wrap;gap:12px}
a{color:#005879;text-underline-offset:.18em}nav a{padding:5px 14px;border-radius:5px;background:#e0f1f0}
h1{font-size:clamp(1.5rem,4vw,2.15rem);line-height:1.35}h2{font-size:1.45rem;margin:0}
aside{font-size:.88rem;letter-spacing:.05em;color:#486072}h3{font-size:1.05rem;margin:12px 0 6px}
section{background:white;padding:clamp(12px,3vw,32px);margin:26px 0;border-radius:15px;scroll-margin:16px}
.wrapper{position:relative;margin:10px 0}img,svg{display:block;width:100%;height:auto}svg{position:absolute;inset:0;pointer-events:none}
rect{stroke-width:2px;fill-opacity:.045;vector-effect:non-scaling-stroke}
.r rect{stroke:#fecc53;fill:#fecc53}.c rect{stroke:#50eacd;fill:#50eacd}.s rect{stroke:#ff64e3;fill:#ff64e3}
.main rect{stroke-width:3px;fill-opacity:.1}.look rect{stroke-dasharray:8 5;stroke:#fff;fill:white;stroke-width:3px}
text{font:600 19px monospace;paint-order:stroke;stroke-width:4;stroke:#111;fill:white}
label{cursor:pointer;display:inline-block;margin:8px 16px 0 0;padding:5px 9px;border-radius:5px;border:1px solid #b3c8cc}
input{accent-color:#00695c}input:checked+label{background:#d1f3e7;border-color:#008472}
input.raw:checked~.wrapper svg,input.anchors:checked~.wrapper .all,input.every:checked~.wrapper .main{display:none}
.study{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:15px}
.study article{background:#f2f6f7;border-radius:8px;padding:5px 16px 12px}
details{border-top:1px solid #ccdbe0;padding:10px 0}summary{cursor:pointer;font-weight:600}
ol{padding-left:1.2rem}small{display:block;margin-top:14px;color:#435667;overflow-wrap:anywhere}
em{font-weight:bold;font-style:normal;color:#864011}
"""


def box(item,extra=""):
    x,y,w,t = item["xywh"]
    colour = {"pallet":"r","small_load_carrier":"c","stillage":"s"}[item["category"]]
    title = h(item["category"])+" "+item["id"]
    text = f'<text x="{x+5}" y="{y+22}">{item["id"]}</text>' if extra else ""
    return (f'<g class="{colour} {extra}"><title>{title}</title>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{t}"/>{text}</g>')


def panel(doc,source,entry,queries,answers):
    k = doc["id"]
    parent = answers[2]["proposed_pallet"]
    children = answers[2]["proposed_loads"]
    other = answers[3]["inspect_ids"]
    palette = "".join(box(x) for x in doc["objects"])
    data = {o["id"]:o for o in doc["objects"]}
    hot = "".join(box(data[i],"main") for i in [parent,*children])
    hot += "".join(box(data[i],"look") for i in other)
    opts = "".join(f'<input id="{k}-{cls}" type="radio" name="{k}" class="{cls}" {default}>'
                   f'<label for="{k}-{cls}">{text}</label>' for cls,text,default in
                   [("raw","原画",""),("anchors","確認候補","checked"),("every","全公開枠","")])
    src = "../../../"+source["path"]
    title = h(entry["capture_directory"]+" · "+entry["split_group"])
    return f"""<section id="{k}"><aside>{title}　COCO画像 {entry['image_id']}</aside>
    <h2>{k}　公開枠 {len(doc['objects'])}件</h2>{opts}
    <div class="wrapper"><img loading="lazy" alt="{k} 物流現場の写真" width="{doc['width']}" height="{doc['height']}" src="{h(src)}">
    <svg viewBox="0 0 {doc['width']} {doc['height']}" aria-label="照合用の枠">
    <g class="all">{palette}</g><g class="main">{hot}</g></svg></div>
    <div class="study"><article><h3>パレットと箱の対応候補</h3>
    {h(queries[2]['text'])}<p><em>AI仮判断</em>　{h(answers[2]['note'])}</p>
    パレット {parent}　小型コンテナ {', '.join(children)}</article>
    <article><h3>見えている範囲</h3>{h(queries[3]['text'])}
    <p><em>AI仮判断</em>　{h(answers[3]['note'])}</p>白破線 {', '.join(other)}</article></div>
    <details><summary>公開枠から導いた2問の答えを確認</summary>
    <ol><li>{h(queries[0]['text'])}　{answers[0]['count']}個</li>
    <li>{h(queries[1]['text'])}　注釈ID {answers[1]['ids'][0]}</li></ol></details>
    <small>{h(entry['member'])}<br>{h(', '.join(entry['authors']))} · TUM fml · LOCO (ICMLA 2020) ·
    <a href="{entry['license_url']}">CC0 1.0</a>　<a href="{entry['annotations']}">元注釈</a>　
    <a href="{src}">元画像を開く</a>　<a href="#top">一覧へ</a></small></section>"""


def document():
    docs = rows(HERE/"truth.jsonl")
    inputs = {r["id"]:r for r in rows(HERE/"inputs.jsonl")}
    credits = {r["id"]:r for r in rows(HERE/"credits.jsonl")}
    questions = rows(HERE/"questions.jsonl")
    answers = {r["query_id"]:r for name in ("derived.jsonl","review.jsonl") for r in rows(HERE/name)}
    nav = "".join(f'<a href="#{k}">{k}</a>' for k in inputs)
    parts = [f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>LOCO 倉庫のラックと運搬容器</title>
    <style>{STYLE}</style></head><body id="top"><aside>実験016　開発資料 / LOCO</aside>
    <h1>倉庫の写真でパレットと箱の対応を確かめる</h1>
    <p>6枚の別写真。黄色はパレット、緑は小型コンテナ、桃色は金網容器の公開枠。枠内の数字は公開注釈のID。
    確認候補の枠選びと積載関係はAIによる仮判断で、白い破線は追加で見る箇所。元の画像に直接描き込んでいない。</p>
    <nav>{nav}</nav>"""]
    for doc in docs:
        k = doc["id"]
        qs = [q for q in questions if q["frame_id"]==doc["frame_id"]]
        parts.append(panel(doc,inputs[k],credits[k],qs,[answers[q["query_id"]] for q in qs]))
    return ("\n".join(parts)+"</body></html>\n").encode()


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true")
    verify({"gallery.html":document()},p.parse_args().create)
    print("Gallery checked")
