"""Standalone six-case reader for the follow-up diagnosis. Use only published, verified replies."""
import argparse
from html import escape

from direct_stops import DEST, audit, check, di, td, unique, write_or_verify


# Examples were selected after inspecting the outputs, not at random.
CASES = [
    ("counter", "物品名の連番", "797159e2c2714b6eb4b3b6946ebcf5ba",
     "物品名の中に1から938までの連番が入った",
     "棚の写真です。10件の関係を書いた後、最初の物体名の途中で数字だけが増え続けました。"
     "文字列が毎回変わるので、まったく同じ文字列の反復を探す規則では見つかりません。", dict(counter=938,field="label",complete_nodes=0)),
    ("boxes", "座標の増加", "6a04adfb462e4d36b92af92635685f43",
     "座標が200ずつ増え、指定範囲を越えた",
     "指定範囲は0〜1,000です。完成した55件のうち50件の座標が範囲外です。"
     "n2からn55の枠は同じ幅で移動し、n55の下端は10,900になります。n56は書きかけです。"
     "このまま末尾だけを補っても、すでに書いた物体が検査に通りません。", dict(translation=54,max_coord=10900,outside=50)),
    ("formula", "説明の数式", "0d0142a0ba194521b6463fe8e563bdd5",
     "日用品の説明が途中で数式に変わった",
     "缶や箱の外見を説明した後、2から550までの549項が続きました。"
     "足し算と引き算は交互に現れます。数字が異なるため、同じ4語の多発を調べる検査では見逃しました。", dict(counter=549,first_number=2,last_number=550)),
    ("blank", "すでに空欄", "800b6f5e92024546be64fd25e1417ba6",
     "物体の位置を書いても、名前がすべて空欄",
     "物体24件は最後まで書けていましたが、24件とも label が空です。"
     "同じ内容を保持したまま続きを足しても、現在の実験の判定処理はこのグラフを不合格にします。", dict(complete_nodes=24,blank=24,prefix_blocked=1)),
    ("open", "延長を試す候補", "bad9fa34e6634310a84a473006d4ef84",
     "76件の異なる関係と29件の物体を書いて停止",
     "完成した物体だけを検査すると合格します。関係が参照する77個のIDのうち48個はまだ物体として登場していません。"
     "延長で完結するか、正しい情報が増えるかは未検証です。", dict(endpoints=77,complete_nodes=29,complete_edges=76,prefix_blocked=0,repeated_edges=0)),
    ("kept", "通常終了した反復", "767d6aabf7834e8199322db7023c624c",
     "同じ物体記述が10件続いても通常終了した",
     "ID以外が一致する物体記述があり、反復の検査に反応しました。25件の物体と24件の関係を返し、形式検査には合格しました。"
     "同じものを重複して数えていないかは、別途、写真と照らす必要があります。", dict(complete_nodes=25,complete_edges=24,marked=1,outcome="ok")),
]


def render():
    calls = unique(td.rows(DEST/"calls.tsv.gz"),"attempt")
    checks = unique(td.rows(DEST/"pattern-calls.tsv.gz"),"attempt")
    nav, sections = [], []
    for anchor, label, uid, title, note, expected in CASES:
        row, p = calls[uid,], checks[uid,]
        check(all(p[k]==str(v) for k,v in expected.items()) and row["first"]=="1", "example changed")
        if anchor == "kept":
            check(row["node_run"]=="10" and row["boundary"]=="stop", "completion changed")
        else:
            check(row["boundary"]=="output" and row["marked"]=="0", "stop or signal changed")
        text = di.get_body(di.HERE,uid)
        check(audit.digest(text.encode()) == row["body"], "different response")
        model = "Qwen" if row["model"] == "Q" else "Gemma"
        output = "グラフ" if row["output"]=="graph" else "説明"
        status = "通常終了" if row["boundary"]=="stop" else "出力上限に到達"
        nav.append(f'<a href="#{anchor}">{label}</a>')
        sections.append(f"""<section id="{anchor}">
<div class="tag">{model}　{output}　·　{status}</div>
<h2>{title}</h2><p>{note}</p>
<div class="tokens">入力 {int(row['prompt']):,} ＋ 出力 {int(row['generated']):,} ＝ 合計 {int(row['total']):,}　｜　文脈の残り {int(row['spare']):,}</div>
<h3>保存した末尾の350文字</h3>
<pre>{escape(text[-350:])}</pre>
<details><summary>回答の先頭から全文を読む</summary><pre tabindex="0">{escape(text)}</pre></details>
<small>{escape(row['task'])}　／　試行 {uid}</small><a href="#top">6例の一覧に戻る ↑</a>
</section>""")
    return ("""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>同じ文字列を探しても見つからなかった生成例</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;max-width:58rem;padding:clamp(1rem,4vw,3rem);font:1rem/1.75 system-ui,sans-serif;background:#f4f6f8;color:#152636}
h1,h2{line-height:1.42;text-wrap:pretty}h1{font-size:clamp(1.55rem,4vw,2.1rem)}h2{margin:.4rem 0;font-size:1.25rem}h3{font-size:1rem;margin:.9rem 0 .3rem}
nav{display:flex;gap:.48rem;flex-wrap:wrap;margin:1.2rem 0}nav a{padding:.3rem .7rem;background:#e2edef;border-radius:5px}
section{background:white;border:1px solid #d6dfe5;padding:clamp(1rem,3.5vw,2rem);margin:1rem 0;border-radius:10px;scroll-margin:1rem;overflow-wrap:anywhere}
section:target{outline:2px solid #17756b}a,summary{color:#005769;text-underline-offset:3px;cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font: .9rem/1.55 ui-monospace,monospace;background:#172838;color:#f0f6f7;padding:.9rem;border-radius:5px;margin:.5rem 0}
details pre{max-height:58vh;overflow:auto}.tag{color:#81501c;font-weight:700}.tokens{color:#1c514b;background:#ecf6f2;padding:.45rem .75rem;font-variant-numeric:tabular-nums}
small{display:block;margin:.75rem 0;color:#536675}summary{padding:.3rem 0}p{margin:.6rem 0 1rem}
</style></head><body><main id="top"><div class="tag">実験 016　／　写真と合成画像 755枚</div>
<h1>数字だけが変わり続けた出力を読む</h1>
<p>同じ文字列や関係の反復を調べても見つからなかった打ち切り5例と、反復があっても通常終了した1例です。
出力上限は4,096トークン、入力と出力の合計の上限は8,192トークン。保存済みの実際の回答から、違いを確かめやすい例を選びました。</p>
<nav aria-label="例を選択">"""+"".join(nav)+"</nav>"+"".join(sections)+"</main></body></html>\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write",action="store_true")
    write_or_verify(DEST, {"cases.html":render()}, parser.parse_args().write)
