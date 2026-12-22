"""Inspect P7 order effects four ways on each input, using the byte-verified model replies."""
import argparse
import base64
from html import escape
import re

import p7_order as trial
from p7_order import log, require, p7, DIR
from p7_review import diagnostics, FLAGS


LABELS = {"baseline": "変更なし", "fields": "主語を先に", "root": "物品を先に", "both": "物品と主語を先に"}
NAMES = {p7.TARGET: "P7", p7.PARENT: "S2", p7.OUTER: "N2"}
ROOTS = {"edges": "関係", "nodes": "物品"}
COLUMNS = ["task", "model", "group", "view", "arm", "sequence", "shown", "outcome",
           "expected_first", "first", "edges", "subjects", "objects", "root_match", "fields_match",
           *FLAGS, "reverse_on", "blank", "duplicates", "bad_kind", "seconds", "completion_tokens",
           "attempt", "input_sha256", "text_sha256"]


def yes(value):
    return "" if value is None else int(value)


def analyze(row, meta, reply):
    arm, obs = row["arm"], row["observed"]
    flags = row["result"]
    decoded = flags is not None
    require(decoded == (row["outcome"] == "ok"), "ambiguous status")
    diag = diagnostics(reply, decoded)
    reverse_on = any(e["subject_id"] == p7.PARENT and e["predicate"] == "on" for e in diag["incoming"])
    root = "nodes" if arm in ("root", "both") else "edges"
    expected = "subjects" if arm in ("fields", "both") else "objects"
    actual = obs["first"]
    fields = obs[expected] == obs["edges"] if obs["edges"] else None
    values = [row[k] for k in ("task", "model")]+[meta["group"], meta["view"], arm, row["position"],
              yes(row["shown"]), row["outcome"], root, actual or "", obs["edges"], obs["subjects"],
              obs["objects"], yes(actual == root if actual else None), yes(fields)]
    values.extend(yes(flags[k]) if decoded else "" for k in FLAGS)
    values.extend([yes(reverse_on) if decoded else "", len(diag["blank"]), len(diag["duplicates"]),
                   len(diag["bad_kind"]), row["seconds"] if row["seconds"] is not None else "",
                   (row.get("tokens") or {}).get("completion_tokens", ""), row["attempt"], meta["payload"],
                   row["text_sha256"] or ""])
    require(len(values) == len(COLUMNS) and all(re.fullmatch(r"[a-zA-Z0-9_./][a-zA-Z0-9_./+-]*|",
            str(v)) for v in values), "invalid machine table")
    links = []
    if decoded:
        for e in [*flags["edges"], *diag["incoming"]]:
            s, o = e["subject_id"], e["object_id"]
            links.append(" ".join((NAMES.get(s, s), e["predicate"], NAMES.get(o, o))))
    status = "無効" if not decoded else ("成功" if flags["unique"] else
             "種類・親を要確認" if flags["exact"] else "逆向き" if flags["reverse"] else
             "外箱を指定" if flags["outer"] else "一致せず")
    return dict(values=values, links=links, status=status, decoded=decoded, expected=root, fields=expected,
                text=reply.get("text") or "", reason=row["reason"] or "", obs=obs, arm=arm)


def card(item):
    obs, arm = item["obs"], item["arm"]
    style = "success" if item["status"] == "成功" else "error" if not item["decoded"] else ""
    order = "指定　"+ROOTS[item["expected"]]+"が先、辺は"+("主語" if item["fields"] == "subjects" else "目的語")+"から"
    actual = "実際　"+ROOTS.get(obs["first"], "不明")+"から"
    actual += ("、主語が先 "+str(obs["subjects"])+"/"+str(obs["edges"])+" 本" if obs["edges"] else
               "、辺の順序は判定不能")
    note = " ／ ".join(item["links"]) or ("P7の辺なし" if item["decoded"] else item["reason"] or "採点対象の辺なし")
    return ('<article class="'+style+'"><b>'+LABELS[arm]+'</b><strong>'+item["status"]+'</strong>'
            '<p>'+order+'<br>'+actual+'</p><code>'+escape(note)+'</code>'
            '<details><summary>生成テキスト</summary><pre>'+escape(item["text"])+'</pre></details></article>')


HEADER = """<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>P7の親箱と出力順 ｜ 96件の比較</title>
<style>
*{box-sizing:border-box}html{scroll-padding-top:1rem}
body{margin:1rem auto 3rem;max-width:1420px;padding:0 2vw;font:16px/1.65 system-ui,sans-serif;background:#f5f7f8;color:#193348}
h1{font-size:clamp(1.45rem,3vw,2.25rem)}h2{font-size:1.13rem;margin:1.5rem 0 .35rem}
p{margin:.4rem 0}a{color:#005a9c}details{margin:.5rem 0}summary{cursor:pointer;color:#064d82}
header{border-bottom:1px solid #b5c7cf;padding-bottom:1rem}nav{display:flex;gap:.4rem;flex-wrap:wrap}
nav a{border:1px solid #a8c1cf;border-radius:7px;background:white;padding:.25rem .6rem;text-decoration:none}
.cards,.photos{display:grid;gap:.6rem;grid-template-columns:repeat(4,minmax(0,1fr))}
.photos{grid-template-columns:repeat(3,minmax(0,1fr))}figure{margin:0}img{width:100%;height:235px;object-fit:contain;background:#e4eaed}figcaption{font-size:.9rem}
article{background:white;border:1px solid #cedae0;border-top:4px solid #657f94;border-radius:7px;padding:.65rem;overflow-wrap:anywhere}
article.success{border-top-color:#087a58}article.error{border-top-color:#b04934}article p,footer{font-size:.9rem;color:#425f72}
strong{display:block;font-size:1.1rem;color:#495468}.success strong{color:#006a4d}.error strong{color:#943a23}
code,pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 ui-monospace,monospace}
code{display:block;padding:.3rem .5rem;background:#eff4f5}pre{max-height:25rem;overflow:auto;background:#122a3b;color:white;padding:.5rem}
section:target{background:#e5eef3;outline:4px solid #e5eef3}footer{margin-top:2rem}
@media(max-width:1060px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.cards,.photos{grid-template-columns:1fr}body{padding:0 .8rem}img{height:auto}}
</style>
<header id="start"><h1>ボトルと親箱を、どの順で答えたか</h1>
<p>実験016　同じ1枚の画像で、2モデル × 6通りの候補 × 2通りの範囲 × 4通りの出力順を比較します。</p>
<p>正しい直接の関係は <b>P7 inside S2</b>。ボトルP7は n193、親箱S2は n2268、外箱N2は n2748 です。対象と親の種類が合い、他の親がない場合を成功とします。S2を渡さずにN2だけを渡した対照では、P7から外箱を直接指してしまうかを確かめます。</p>
<p>各欄の「指定」はJSONスキーマでの順序、「実際」は生成テキストの先頭の配列と、主語を最初に書いた辺の数です。無効な応答でも読める範囲で順序を数えます。辺の抜粋は有効な出力のうち、P7が主語または目的語にあるものです。</p>
<nav><a href="#G">Gemma</a><a href="#Q">Qwen</a><a href="#images">入力3種類</a></nav></header>
"""


def reports(folder, calls, report):
    body, table, photos, cases = [HEADER], [COLUMNS], {}, {}
    for row in report["rows"]:
        meta, spec, raw, _ = calls[row["task"]]
        require(meta["image"] == log.digest(raw) and meta["source"] == row["source"], "different source")
        path = p7.selected(folder, {"selected_attempt_id": row["attempt"]})
        item = analyze(row, meta, log.read(path/"output.json")["result"] or {})
        photos.setdefault(meta["image"], (raw, meta["rect"]))
        group = cases.setdefault(row["source"], {})
        require(row["arm"] not in group, "duplicate condition")
        group[row["arm"]] = item
        table.append(item["values"])
    filenames = {}
    body.append('<h2 id="images">モデルに与えた範囲</h2><div class="photos">')
    for no, (key, (raw, rect)) in enumerate(photos.items(), 1):
        kind = "png" if raw.startswith(b"\x89PNG") else "jpeg"
        name = "画像"+str(no)+"　"+("全景" if rect == [0, 0, 960, 640] else "局所")+"　"+str(rect)
        filenames[key] = name
        uri = "data:image/"+kind+";base64,"+base64.b64encode(raw).decode()
        body.append('<figure><img alt="'+name+'" src="'+uri+'"><figcaption>'+name+'</figcaption></figure>')
    body.append('</div>')
    for model, title in (("G", "Gemma 4 E4B"), ("Q", "Qwen3-VL 4B")):
        sections = []
        buttons = []
        for source, group in cases.items():
            if not source.startswith(model+"/"):
                continue
            require(set(group) == set(trial.ARMS), "missing arm")
            meta, spec, _, _ = calls[source+"/baseline"]
            aux = "、".join(NAMES[k] for k in meta["extra"])
            title2 = str(len(meta["primary"]))+"対象 ＋ "+aux+"　"+("全景" if meta["view"] == "global" else "局所")
            anchor = source.replace("/", "-")
            buttons.append('<a href="#'+anchor+'">'+title2+'</a>')
            sections.append('<section id="'+anchor+'"><h2>'+title+"　"+title2+'</h2><p>'+
                            escape(source)+"　"+filenames[meta["image"]]+'　<a href="#'+model+'">一覧へ</a></p>')
            sections.append('<div class="cards">'+"".join(card(group[k]) for k in trial.ARMS)+'</div>')
            sections.append('<details><summary>共通の指示と候補</summary><pre>'+
                            escape(spec["prompt"])+'</pre></details></section>')
        if buttons:
            body.append('<h2 id="'+model+'">'+title+'</h2><nav>'+"".join(buttons)+'</nav>')
            body.extend(sections)
    body.append('<footer>同じ合成画像・既知の収納例での追加診断。独立した96枚の成績ではありません。　'
                '<a href="#start">先頭へ</a></footer></html>')
    return {"review.html": ("\n".join(body)+"\n").encode("utf8"),
            "trials.tsv": "".join("\t".join(map(str, r))+"\n" for r in table).encode("ascii")}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--check", action="store_true", help="compare first with the published HTML and TSV")
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,24}", args.label) and (not args.check or args.label == "first"),
            "bad label")
    folder = trial.OUTPUT/("cpu-order-"+args.label)
    dest = DIR if args.check else trial.ROOT/".local/order-review"/folder.name
    require(folder.resolve() == folder and dest.resolve() == dest, "redirected trial")
    jobs, refs, _ = trial.design()
    require(log.read(trial.PLAN) == [m for m, *_ in jobs.values()], "changed design")
    cfg = trial.config(jobs, log.read(folder/"manifest.json")["config"]["threads"])
    report = trial.evaluate(folder, jobs, refs, cfg)
    require(report == log.read(folder/"comparison.json") and len(report["rows"]) == 96, "report mismatch")
    if not args.check:
        dest.mkdir(parents=True, exist_ok=True)
    for name, data in reports(folder, jobs, report).items():
        path = dest/name
        if not args.check and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        require(path.read_bytes() == data, "changed file "+name)
        print(path.relative_to(trial.ROOT), log.digest(data))


if __name__ == "__main__":
    main()
