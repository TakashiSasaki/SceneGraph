"""Generate a local contact sheet with links from each query to its candidate frames."""
from html import escape as e
from acquire import HERE,rows,put
import argparse


def gallery():
    frames=rows(HERE/"sample_frames.jsonl")
    qs=rows(HERE/"queries.jsonl")
    html=['''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>016　箱と包みの手順をたどる</title><style>
body{font:16px/1.65 system-ui;color:#183038;background:#faf9f5;margin:0 auto;padding:20px;max-width:1200px}
a{color:#075964} section{border-top:2px solid #075964;margin-top:2rem} li{margin-bottom:1em}
figure{margin:0;padding:5px;background:white}figure:target{outline:4px solid #ca5d10}
img{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#162c36}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));gap:12px}
small{display:block;color:#415963} h1,h2{line-height:1.3} </style>
<h1>016　箱と包みの手順をたどる</h1>
<p>開発用の実写3本・30枚。質問から参考コマへ移動できます。画像を押すと原寸のPNGを表示します。
時刻は映像ごとの経過秒。AI が選んだ参考例で、正解や個体の同一性は未確認です。
原本は無変更、静止画は元の解像度で音声を含まずに抜き出しました。</p>
<nav><a href="#n01">端末と説明書</a> ／ <a href="#n02">携帯ゲーム機と付属品</a> ／
<a href="#n03">ケーブルと小袋</a></nav>''']
    for source in rows(HERE/"attribution.jsonl"):
        c=source["clip_id"]
        lic="CC0 1.0" if "zero" in source["licenseurl"] else "CC BY 3.0"
        html.append(f'''<section id="{c}"><h2>{c}　{e(source["title"])}</h2>
<p>{e(source["creator"])}　<a href="{e(source["page"])}">配布ページ</a> ·
<a href="{e(source["licenseurl"].replace("http:","https:"))}">{lic}</a> ·
<a href=".local/{e(source["file"])}">ローカルの配布原本</a></p><ol>''')
        for q in [x for x in qs if x["clip_id"]==c]:
            meaning={"visible":"対象の目撃候補","parent_only":"包み・容器の候補","unknown":"不明とした背景"}[q["status"]]
            links="　".join(f'<a href="#{fid}">{fid}</a>' for fid in
                            q["visible_frames"]+q["parent_frames"]+q["context_frames"])
            html.append(f'<li><b>{e(q["text"])}</b>　{meaning}　{links}<small>上限 {q["cutoff_ms"]/1000:.3f}秒　{e(q["note"])}</small></li>')
        html.append('</ol><div class="strip">')
        for x in [f for f in frames if f["clip_id"]==c]:
            fid=x["frame_id"]
            path=".local/frames/"+x["id"]+".png"
            html.append(f'''<figure id="{fid}"><a href="{path}"><img loading="lazy" src="{path}" alt="{fid}"></a>
<figcaption>{x["t_ms"]/1000:.3f}秒　{fid}</figcaption></figure>''')
        html.append('</div><a href="#'+c+'">質問に戻る</a></section>')
    return ("\n".join(html)+"\n</html>\n").encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    put(HERE/"gallery.html",gallery(),parser.parse_args().check)
