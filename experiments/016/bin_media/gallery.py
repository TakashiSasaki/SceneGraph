"""Build a local review index with optional SVG outlines. No copying or embedding of image data."""
import argparse
from html import escape
from pathlib import Path
import os
from source import HERE,ROOT,BASE,store,need
from bin_eval import planning,after

DEST = HERE/"reference/gallery.html"
HEAD = """<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
<title>箱の中の物と対応枠｜実験016・開発用</title>
<style>
*{box-sizing:border-box}body{max-width:1450px;margin:auto;padding:1rem 3vw 4rem;background:#f7f5ec;color:#192831;font:16px/1.6 system-ui}
h1{font-size:clamp(1.6rem,4vw,2.5rem)}h2{margin:2rem 0 .25rem;border-top:2px solid #123;padding-top:1rem}
a{color:#00585c;text-decoration-thickness:1px;text-underline-offset:3px}figure{margin:0}figcaption{padding:.7rem 0}
label{position:sticky;top:0;display:block;background:#193c42;color:white;padding:.6rem 1rem;border-radius:.25rem;z-index:2;cursor:pointer}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:1rem 1.4rem}
.photo{position:relative;display:block;background:#eee}img{display:block;width:100%;height:auto}
svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
rect{stroke:#59ffcd;stroke-width:2px;fill:none;vector-effect:non-scaling-stroke}
text{font-family:monospace;font-weight:bold;fill:white;stroke:#17313a;stroke-width:4px;paint-order:stroke}
label:has(input:not(:checked))~main svg{display:none}code{font-size:0.84rem;color:#445}
</style><body>
<h1>箱の中の物と公開注釈</h1>
<p>実験016の開発用。画像を押すと原寸で開く。枠は画像ごとの位置、番号は画像内の注釈ID。
カメラ間の同一個体や、完全に隠れた物を含む数量は判定できない。画像はローカルの取得先を直接参照する。</p>
<label><input type="checkbox" checked> 公開枠とIDを重ねる</label>
<main><h2>WISDOM-Real　日用品の重なり</h2>
<p>© UC Berkeley · <a href="https://sites.google.com/view/wisdom-dataset/dataset_links">WISDOM-Real</a> ·
<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。
公式学習用100配置から12配置を選択。可視マスクを囲む矩形を算出した。</p>"""
SECOND = """<h2>ARMBench　同型品の並び</h2><p>© Amazon.com, Inc. ·
<a href="https://huggingface.co/datasets/amazon/armbench-segmentation">ARMBench Same-Object-Transfer-Set</a> ·
<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。
公式検証用の6枚を選択。COCO形式の矩形を表示。両データとも原画像は無加工。</p>"""
GROUPS = {"most_instances":"個体数の多い配置","overlap":"枠の重なりが多い配置","fewest":"少数の対照"}
VIEWS = {"high-res":"高解像度","low-res":"低解像度","single":"同型品の資料"}


def figure(row):
    path = ROOT/row["path"]
    need(path.resolve()==path and path.parent==BASE/"rgb","not a local photo")
    rel = escape(Path(os.path.relpath(path,DEST.parent)).as_posix(),quote=True)
    w,h,n = row["width"],row["height"],row["quantity"]
    desc = f'配置 {row["scene"]}　{VIEWS[row["view"]]}　{n}件'
    marks = []
    for o in row["objects"]:
        x,y,r,b = o["rect"]
        marks.append(f'<rect x="{x}" y="{y}" width="{r-x}" height="{b-y}"/>'
                     f'<text x="{x+2}" y="{y+round(w*.026)}" font-size="{round(w*.023)}">{escape(o["id"])}</text>')
    return (f'<figure id="{row["id"]}"><a class="photo" href="{rel}">'
            f'<img width="{w}" height="{h}" src="{rel}" loading="lazy" alt="{desc}">'
            f'<svg viewBox="0 0 {w} {h}" aria-hidden="true">{"".join(marks)}</svg></a>'
            f'<figcaption><b>{desc}</b>　<code>{row["id"]}</code></figcaption></figure>')


def build(save):
    a = list(after("wisdom",planning("wisdom")).values())
    b = list(after("armbench",planning("armbench")).values())
    blocks = [HEAD]
    for group,title in GROUPS.items():
        blocks.extend([f"<h3>{title}</h3>",'<div class="grid">'])
        blocks.extend(figure(r) for r in sorted(a,key=lambda x:(x["scene"],x["view"])) if r["selection"]==group)
        blocks.append("</div>")
    blocks.extend([SECOND,'<div class="grid">'])
    blocks.extend(figure(r) for r in sorted(b,key=lambda x:x["scene"]))
    blocks.append("</div></main></body></html>")
    data = ("\n".join(blocks)+"\n").encode()
    need(data.count(b"<img ")==30 and data.count(b"<rect ")==205 and b"data:image" not in data,
         "missing photos or labels")
    store(DEST,data,save)
    print("verified",DEST,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    build(parser.parse_args().save)
