"""Local-only reference viewer. Images are not copied to the repository."""
import argparse
import csv
from html import escape

from common import HERE, rows, save


def layer(t, color):
    l,y,r,b = t["bbox"]
    label = escape(t["id"])
    return (f'<rect x="{l*1000:.2f}" y="{y*1000:.2f}" width="{(r-l)*1000:.2f}" '
            f'height="{(b-y)*1000:.2f}" stroke="{color}" fill="none" stroke-width="3">'
            f'<title>{label}</title></rect>')


def build():
    credits = {r["id"]:r for r in rows(HERE/"credits.jsonl")}
    gt = rows(HERE/"truth.jsonl")
    with (HERE/"questions.tsv").open(encoding="utf8",newline="") as f:
        questions = {r["id"]:r["question"] for r in csv.DictReader(f,delimiter="\t")}
    scores = {r["id"]:r for r in rows(HERE/"scores.jsonl") if r["method"]=="all"}
    doc = ['''<!doctype html><html lang="ja"><meta charset="utf-8"><title>本とケースの文字位置</title>
<style>
body{background:#f4f4ee;color:#222;font-family:sans-serif;max-width:1050px;margin:auto;padding:1em}
article{margin:2em 0;border-top:1px solid #bbb} div{position:relative;max-width:920px}
img,svg{width:100%;display:block}svg{position:absolute;inset:0;height:100%}
input:not(:checked) ~ article svg{display:none}li{margin-bottom:.4em}a{color:#164778}
</style><h1>本とケースの文字位置</h1>
<p>静止画8枚。青緑枠は選択した公開注釈。記号は4条件統合での先頭の結果。
◎は語位置一致、△は写真のみ一致、×は別写真、―は候補なし。</p>
<p><a href="https://textvqa.org/textocr/dataset/">TextOCR</a> の文字範囲から外接枠を作成。
<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。
写真はCVDF版を別途取得して同じ作業コピーで開く。</p>
<input type="checkbox" checked id="boxes"><label for="boxes">正解位置を重ねる</label>''']
    for inp in rows(HERE/"inputs.jsonl"):
        key = inp["id"]
        c = credits[key]
        source = escape(c["page"])
        doc.append(f'<article><h2>{key} · {escape(c["author"])}</h2>')
        doc.append(f'<p><a href="{source}">{escape(c["title"])}</a> · '
                   f'<a href="{escape(c["license"])}">CC BY 2.0</a></p>')
        doc.append(f'<div><img src="{escape(inp["path"])}" alt="{key}">'
                   '<svg viewBox="0 0 1000 1000" preserveAspectRatio="none">')
        targets = [t for t in gt if t["image"] == key]
        doc.extend(layer(t, "#32e5cb") for t in targets)
        doc.append("</svg></div><ul>")
        for t in targets:
            k = t["id"]
            s = scores[k]
            status = "◎" if s["word1"] else "△" if s["image1"] else "×" if s["returned"] else "―"
            doc.append(f'<li>{status} {k} {escape(questions[k])}（{escape(t["ann_id"])}）</li>')
        doc.append("</ul></article>")
    return ("\n".join(doc) + "\n</html>\n").encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    save(HERE/"gallery.html", build(), cli.parse_args().save)
