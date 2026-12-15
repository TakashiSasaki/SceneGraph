"""Create local reference-only review cards. No predictions or answers supplied by a model run."""
import argparse
from html import escape as e
from pathlib import Path
import os
from collections import Counter

from panel import HERE, ROOT, index, save_or_check, sha, stream_rows, require

HEAD = """<!doctype html><html lang="ja"><meta charset="utf-8"><title>収納静止画の参照点検</title>
<style>body{font:16px/1.55 system-ui;margin:0 auto;max-width:1240px;color:#17253b;background:#f6f7fa}header{padding:1rem}nav{display:flex;gap:.65rem;flex-wrap:wrap;position:sticky;background:white;top:0;padding:.45rem;z-index:1}a{color:#135795}article{border:1px solid #cfd7e1;border-radius:12px;background:white;margin:1.5rem 0;padding:1em;scroll-margin-top:6rem}
.grid{display:grid;gap:1em;grid-template-columns:58% 1fr}.list{max-height:37rem;overflow:auto}svg{width:100%;max-height:39rem;background:#f5f5f5}rect{fill:none;stroke:#6bd2f8;stroke-width:1.7;vector-effect:non-scaling-stroke}
.parent{stroke:#ffc200;stroke-width:3}.child{stroke:#ff3a72;stroke-width:3}
tr{cursor:pointer}tr:hover,tr:focus,tr[aria-selected="true"]{background:#ddeaef}td,th{text-align:left;border-bottom:1px solid #dadfe5;padding:.25em}table{width:100%;font-size:.9em;border-collapse:collapse}
@media(max-width:800px){.grid{display:block}}@media print{article{break-before:page}nav{display:none}.list{overflow:visible;max-height:none}}</style>
<header><h1>静止画からたどる収納先</h1>実験016・開発24枚。各行を選ぶと対象を赤、直接の親または隣の本を黄で表示。行の選択解除は同じ行を再選択。
実写の関係は全てAIによる仮注釈。データセットの位置、仮の枠、合成マスクを区別する。合成の文字は印刷設定であり、判読の保証はない。
審査は <a href="review.tsv">空の審査表</a> のコピーで行う。写真を開いて可視範囲、種類、親と向き、読める文字を個別に確認し、yes / no / uncertain と根拠を記入する。予測と独立した点検用。</header>"""
END = """<script>
for(const a of document.querySelectorAll('article'))for(const t of a.querySelectorAll('tbody tr')){
function select(){const toggle=t.getAttribute('aria-selected')==='true';
for(const r of a.querySelectorAll('tbody tr'))r.setAttribute('aria-selected','false');
t.setAttribute('aria-selected',String(!toggle));
for(const b of a.querySelectorAll('rect')){
const k=b.dataset.id, c=k===t.dataset.id?'child':k===t.dataset.to?'parent':'';
b.setAttribute('class',toggle?'':c);b.style.opacity=toggle||c?'1':'0.12'}}
t.onclick=select;t.onkeydown=x=>{if(x.key==='Enter')select()}}
</script></html>"""
LABELS = dict(shelf="棚",crowded="箱の中の多数の物",room="部屋",desk="机",books="本棚",warehouse="倉庫",boxes="複数の箱",nested="入れ子")
BASIS = dict(draft="仮",mask="合成",dataset="公式")


def main(save):
    inp = index("still_storage/panel/inputs")
    meta = index("still_storage/panel/catalog")
    refs = index("still_storage/evaluation/reference")
    questions = list(stream_rows(HERE/"evaluation/queries.jsonl"))
    review = ["image\tobject\tbox_source\tposition_ok\tcategory_ok\tparent_relation_ok\ttext_ok\tevidence\tcorrected_xyxy_01\tcorrected_label\tcorrected_parent\tcorrected_relation\treviewer\tdate"]
    output = [HEAD,"<nav>"+" ".join(f'<a href="#{i}">{i}</a>' for i in refs)+"</nav>"]
    for i,item in refs.items():
        a = meta[i]
        image = ROOT/inp[i]["path"]
        require(sha(image)==inp[i]["sha256"],i)
        path = e(Path(os.path.relpath(image,HERE)).as_posix())
        kind = "合成" if item["complete"] else "実写・部分注釈"
        w,h = a["size"]
        output.append(f'<article id="{i}"><h2>{i}　{LABELS[a["scene"]]}　{kind}</h2>')
        output.append(f'<p><a href="{path}">原寸画像</a> ・ <a href="../{e(a["credits"])}">出典</a> ・ {e(a["source"])}</p>')
        output.extend(f'<p>{e(q["ja"])}</p>' for q in questions if q["image"]==i)
        output.append(f'<div class="grid"><svg viewBox="0 0 {w} {h}"><image href="{path}" width="{w}" height="{h}"/>')
        table = ['<div class="list"><table><thead><tr><th>ID / 種類</th><th>位置</th><th>関係 → 相手</th></tr></thead><tbody>']
        for k,n in item["nodes"].items():
            x,y,r,b = n["bbox"]
            output.append(f'<rect data-id="{e(k)}" x="{x*w:.2f}" y="{y*h:.2f}" width="{(r-x)*w:.2f}" height="{(b-y)*h:.2f}"/>')
            to = e(n["parent"] or "")
            table.append(f'<tr tabindex="0" data-id="{e(k)}" data-to="{to}"><td>{e(k)} / {e(n["category"] or "未分類")}<br>{e(n["name"])}</td><td>{BASIS[n["box_basis"]]}</td><td>{e(n["relation"] or "")} {to}</td></tr>')
            if not item["complete"]:
                review.append("\t".join([i,k,n["box_basis"]]+[""]*11))
        output.extend(["</svg>",*table,"</tbody></table></div></div></article>"])
    require(len(review)==133 and all(len(s.split("\t"))==14 for s in review),"review scope")
    for name,data in [("gallery.html",output+[END]),("review.tsv",review)]:
        save_or_check(HERE/name,("\n".join(data)+"\n").encode(),save)
    print(len(inp),"photos and renders;",len(review)-1,"real-object review rows")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    main(parser.parse_args().save)
