"""016 A04. Read-only R6 set operations and a Japanese evidence viewer. No inference or answers."""
import argparse
from collections import Counter
from html import escape
import os
from pathlib import Path
import re
from urllib.parse import quote

from records import EXP, HERE, ROOT, Source, digest, lines, packed, read, require, sha, staged, write
from paired import changes, indicators

VARIANTS = ("noD", "withD")
JP = dict(noD="Q＋G", withD="Q＋G＋D")
POLICIES = {"Q": "Qwen", "G": "Gemma", "both": "両方一致", "union": "和集合"}


def measure(src):
    totals = {v: Counter() for v in VARIANTS}
    status = {v: Counter() for v in VARIANTS}
    delta = {p: Counter() for p in POLICIES}
    frames, graphs = [], []
    for ident, s in src.sources.items():
        raw = src.raw(ident)
        frame = dict(source=s, pairs={})
        for v in VARIANTS:
            models, pools, rows, issues = {}, {}, {}, {}
            for model in ("Q", "G"):
                c = f"R6-{v}-{model}"
                pool = src.pool(c, ident, raw)
                pools[model] = {k: pool[k] for k in ("pool_sha256", "nodes", "trace", "missing", "parents")}
                r = src.row(pool["source_task"])
                rows[model] = {k: r[k] for k in ("task_id", "source_ref", "outcome")}
                models[model] = {k: r[k] for k in ("nodes", "edges")}
                issues[model] = src.evidence(r["task_id"])[1].get("issues", []) if r["source_ref"] else []
            require(pools["Q"] == pools["G"], "R6 pools differ")
            pool = pools["Q"]
            ok = all(r["outcome"] == "ok" for r in rows.values())
            state = "paired" if ok else ("upstream_failed" if pool["missing"] else "judge_failed")
            status[v][state] += 1
            record = dict(pool=pool, judgments=rows, outputs=models, rejected_edges=issues, status=state,
                          source_refs={t: src.row(t)["source_ref"] for t in pool["parents"]})
            if ok:
                record["result"] = indicators(pool["nodes"], models["Q"], models["G"])
                totals[v].update(record["result"]["counts"])
                totals[v].update({m + "_rejected_raw_edges": len(u) for m, u in issues.items()})
                totals[v]["merged_duplicates"] += sum(not t["kept"] for t in pool["trace"])
            frame["pairs"][v] = record
            for method in ("both", "union"):
                graph = record["result"]["graphs"][method] if ok else None
                graphs.append(dict(id=ident, clip_id=s["clip_id"], frame_id=s["frame_id"], sha256=s["sha256"],
                    condition=f"R6-{v}-{method}", source_run=src.name, source_tasks=rows, outcome=state,
                    pool_sha256=pool["pool_sha256"] if not pool["missing"] else None, graph=graph))
        if all(r["status"] == "paired" for r in frame["pairs"].values()):
            frame["change"] = changes(*[frame["pairs"][v] for v in VARIANTS])
            for name, data in frame["change"]["by_policy"].items():
                delta[name].update({k: len(entries) for k, entries in data.items()})
        frames.append(frame)
    src.check_pin()
    stats = dict(program="016-A04-v1", source=src.name, config_sha256=src.fp, pin=src.pin,
                 recipe={f: sha(HERE / f) for f in ("r6.py", "records.py", "paired.py")},
                 frames=len(frames), outcomes=status, paired_totals=totals,
                 all_four_judgments=sum("change" in f for f in frames), delta=delta,
                 scope="Development only. Counts refer to frame-local proposals and directed relations. No accuracy.")
    return stats, frames, graphs


def markdown(stats):
    rows = [f"# R6 候補と関係の一致検査　{stats['source']}", "",
        f"開発用の{stats['frames']}画面から、Dの有無と両モデルの4判定が揃った{stats['all_four_judgments']}画面で差分を調べた。"
        "正解注釈は使用していない。値は同じ画面内の候補IDと有向辺の延べ数で、実物の個数や精度は示さない。", "",
        "## 判定の有無", "", "|候補源|対比較可|上流欠測|判定失敗|", "|---|---:|---:|---:|"]
    for v in VARIANTS:
        n = stats["outcomes"][v]
        rows.append(f"|{JP[v]}|{n['paired']}|{n['upstream_failed']}|{n['judge_failed']}|")
    rows.extend(["", "## 比較可能画面内の一致", "",
        "|候補源|対象|両方|Qのみ|Gのみ|和集合|両方棄却|", "|---|---|---:|---:|---:|---:|---:|"])
    for v in VARIANTS:
        z = stats["paired_totals"][v]
        if not stats["outcomes"][v]["paired"]:
            continue
        for typ, desc in (("nodes", "候補ID"), ("edges", "有向辺")):
            counts = [str(z[typ + "_" + k]) for k in ("both", "Q_only", "G_only", "union")]
            rows.append(f"|{JP[v]}|{desc}|" + "|".join(counts + [str(z["nodes_neither"]) if typ == "nodes" else "—"]) + "|")
    rows.extend(["", "## Dを追加したときの変化", "",
        "追加したDの候補に接続する辺と、元の候補同士の採否変化を分けた。消失はDなしでのみ採用されたIDまたは辺を指す。", "",
        "|集約|追加D枠|元枠の新採用|消失枠|D枠を含む新規辺|元枠間の新規辺|消失辺|",
        "|---|---:|---:|---:|---:|---:|---:|"])
    if stats["all_four_judgments"]:
        for p, name in POLICIES.items():
            z = stats["delta"][p]
            rows.append(f"|{name}|" + "|".join(str(z[k]) for k in
                       ("nodes_added_D", "nodes_added_old", "nodes_lost", "edges_added_D",
                        "edges_added_old", "edges_lost")) + "|")
    rows.extend(["", "## 合意の限界", "",
        "|候補源|共通IDの名称相違|異なる親集合|共通辺で複数親の子|和集合で複数親の子|和集合で循環するID|",
        "|---|---:|---:|---:|---:|---:|"])
    for v in VARIANTS:
        if not stats["outcomes"][v]["paired"]:
            continue
        z = stats["paired_totals"][v]
        rows.append(f"|{JP[v]}|" + "|".join(str(z[k]) for k in ("label_different", "parent_sets_differ",
                        "both_multiple_parents", "union_multiple_parents", "union_cycle_members")) + "|")
    rows.extend(["", "同じIDを両モデルが残せば候補の合意とする。名前と属性の相違は別記し、どちらの読みも保持する。"
                 "辺は子・関係・親の三つが揃うときのみ共通。異なる親集合は同じ子へ両者が親を提案し、その集合が異なる場合。"
                 "収納の直接親は on / inside / part_of / located_in に限った。複数親と循環は要点検で、強制的な一本化はしない。", "",
                 "[画面別の根拠と原映像](index.html)　[集計](summary.json)　[判定と差分](detail.jsonl)　"
                 "[合意・和集合の候補グラフ](graphs.jsonl)", ""])
    return "\n".join(rows)


def h(x):
    return escape(str(x), quote=True)


def url(path, folder):
    return quote(Path(os.path.relpath(path, folder)).as_posix(), safe="/.-_")


def anchor(file, folder, label, suffix=""):
    return f'<a href="{url(file, folder)}{h(suffix)}">{h(label)}</a>'


def attrs(node):
    if not node:
        return "棄却"
    return " ／ ".join(h(node[k]) for k in ("label", "kind", "color", "text") if node.get(k))


def evidence(record, src, folder, v):
    html = [f'<section><h3>{JP[v]}</h3>']
    for name, row in record["judgments"].items():
        if row["source_ref"]:
            out = src.folder / row["source_ref"]
            html.extend([anchor(out, folder, name + " " + row["outcome"]),
                         anchor(out.parent / "input.json", folder, "入力")])
        else:
            html.append(h(name + " " + row["outcome"]))
    html.append("<p>候補元　")
    for t, ref in record["source_refs"].items():
        name = t.split("/")[0]
        label = name + " " + record["pool"]["missing"].get(name, "ok")
        html.append(anchor(src.folder / ref, folder, label) if ref else h(label))
    html.append("</p>")
    if record["status"] != "paired":
        return "　".join(html) + '<p class="warn">比較対象外。未判定を一致や棄却に含めない。</p></section>'
    res = record["result"]
    z = res["counts"]
    html.append(f'<p>候補 {z["candidates"]}　両方採用 {z["nodes_both"]}　共通辺 {z["edges_both"]} ／ '
                f'和集合 {z["edges_union"]}</p>')
    for name, conflict in res["conflicts"].items():
        multi = "、".join(f"{k}（{len(p)}件）" for k, p in conflict["multiple_parents"].items())
        cycle = "、".join(conflict["cycle_members"])
        if multi or cycle:
            html.append(f'<p class="warn">{POLICIES[name]}　複数の直接親 {h(multi or "なし")}　循環 {h(cycle or "なし")}</p>')
    if res["parent_disputes"]:
        html.append('<p class="warn">両者で親集合が異なる子　' + h("、".join(res["parent_disputes"])) + "</p>")
    html.append('<table><thead><tr><th>枠</th><th>候補元</th><th>Qwen</th><th>Gemma</th><th>属性差</th></tr></thead><tbody>')
    for n in res["candidates"]:
        fields = {"label": "名称", "kind": "種別", "color": "色", "text": "文字"}
        diff = "、".join(f + ("片側空欄" if n["attributes"].get(k) == "one_blank" else "")
                         for k, f in fields.items() if n["attributes"].get(k) in ("different", "one_blank"))
        box = ",".join(str(x) for x in n["bbox"])
        html.append(f'<tr><td><button data-box="{h(box)}">{h(n["id"])}</button></td>'
                    f'<td>{h(n["origin"])}<br>{h(n["original"])}</td>'
                    f'<td>{attrs(n["readings"].get("Q"))}</td><td>{attrs(n["readings"].get("G"))}</td>'
                    f'<td>{h(diff)}</td></tr>')
    html.append('</tbody></table><h4>有向辺</h4><table><thead><tr><th>子 → 関係 → 対象</th><th>採用</th></tr></thead><tbody>')
    for e in res["edges"]:
        triple = " → ".join(h(e[k]) for k in ("subject_id", "predicate", "object_id"))
        html.append(f'<tr><td>{triple}</td><td>{h(" ＋ ".join(e["supported_by"]))}</td></tr>')
    html.append("</tbody></table></section>")
    return "\n".join(html)


def page(src, folder, stats, frames):
    video_manifest = EXP / (src.cfg["dataset"] + "_sources.json")
    clips = {}
    if video_manifest.is_file():
        clips = {c["clip_id"]: c for c in read(video_manifest).get("clips", []) if c.get("kind") == "video"}
    checked = set()
    body = ['''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>R6 候補と関係の一致検査</title>
<style>body{font:15px/1.6 system-ui,sans-serif;margin:2rem;color:#173347;background:#f6f8fa}
a{color:#125a96} h1,h2,h3{line-height:1.35}article{padding:1rem;background:white;margin-top:2rem}
button{cursor:pointer;color:#063b67} button.active{background:#102f4a;color:white}
.grid{display:grid;grid-template-columns:30% 34% 34%;gap:1%;align-items:start}.source{position:sticky;top:8px}
img{display:block;width:100%}.picture{position:relative}.mark{box-sizing:border-box;position:absolute;display:none;
border:3px solid #ff3727;box-shadow:0 0 0 1px white;pointer-events:none}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;border-bottom:1px solid #ddd;
padding:.35rem;overflow-wrap:anywhere}th{background:#eaf4ff}.warn{color:#902411;background:#fff4e6;padding:.4rem}
@media(max-width:1080px){.grid{display:block}.source{background:white;z-index:1;max-width:45vw}}
</style><h1>R6 候補と関係の一致検査</h1>''',
        f'<p>{h(src.name)}　4判定が揃った画面 {stats["all_four_judgments"]} / {stats["frames"]}。'
        '正解なし。モデルの一致と、収納先として使えるかの確認は別に行う。</p>',
        '<p>枠IDを押すと同じ画面内の元候補を赤枠で表示。原映像の時刻は各クリップ先頭からの秒数。'
        '再生環境が時刻指定やAVIに対応しないときは、表示秒数を使って手動で確認する。</p>',
        '<a href="REPORT.md">比較表</a>　<a href="detail.jsonl">全判定と差分</a>　'
        '<a href="graphs.jsonl">合意・和集合グラフ</a><nav>']
    for idx, f in enumerate(frames):
        body.append(f'<a href="#f{idx}">{h(f["source"]["frame_id"])}</a>　')
    body.append("</nav>")
    for idx, f in enumerate(frames):
        s = f["source"]
        name = s["clip_id"]
        file = ROOT / s["path"]
        body.append(f'<article id="f{idx}"><h2>{h(s["frame_id"])}　{h(s["time_s"])} 秒</h2><div class="grid">'
                    f'<div class="source"><div class="picture"><img loading="lazy" alt="{h(name)}" '
                    f'src="{url(file, folder)}"><div class="mark"></div></div><span class="choice"></span><br>')
        body.append(anchor(file, folder, "元画像"))
        if name in clips:
            clip = clips[name]
            video = (EXP / clip["path"]).resolve()
            require(video.is_relative_to(ROOT), "unsafe video")
            if video.is_file():
                if name not in checked:
                    require(sha(video) == clip["sha256"], "video changed " + name)
                    checked.add(name)
                body.append(anchor(video, folder, "原映像", f'#t={s["time_s"] + clip.get("offset_ms",0)/1000:g}'))
        if "change" in f:
            z = f["change"]["by_policy"]["both"]
            body.append(f'<p>D追加後の両方一致枠は新規D枠 {len(z["nodes_added_D"])} 件。'
                        f'共通辺は新規 {len(z["edges_added_D"]) + len(z["edges_added_old"])} 件、'
                        f'消失 {len(z["edges_lost"])} 件。</p>')
        body.append("</div>")
        for v in VARIANTS:
            body.append(evidence(f["pairs"][v], src, folder, v))
        body.append("</div></article>")
    body.append('''<script>
document.querySelectorAll("button[data-box]").forEach(button=>button.onclick=()=>{
 const row=button.closest("article"),[x,y,r,b]=button.dataset.box.split(",").map(Number);
 const border=row.querySelector(".mark");
 Object.assign(border.style,{display:"block",left:x*100+"%",top:y*100+"%",width:(r-x)*100+"%",height:(b-y)*100+"%"});
 row.querySelector(".choice").textContent="表示中 "+button.textContent;
 row.querySelectorAll("button").forEach(b=>b.classList.toggle("active",b.textContent===button.textContent));
});
</script></html>''')
    return "\n".join(body)


def generate(src, folder):
    stats, frames, graphs = measure(src)
    return stats, {"summary.json": packed(stats) + b"\n", "detail.jsonl": lines(frames),
                   "graphs.jsonl": lines(graphs), "REPORT.md": markdown(stats).encode(),
                   "index.html": page(src, folder, stats, frames).encode()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parent")
    dest = p.add_mutually_exclusive_group()
    dest.add_argument("--save")
    dest.add_argument("--check")
    args = p.parse_args()
    src = Source(args.parent)
    tag = args.save or args.check
    if tag is None:
        print(markdown(measure(src)[0]))
        return
    require(re.fullmatch(staged.ID_PATTERN, tag), "bad report name")
    folder = HERE / "reports" / tag
    stats, files = generate(src, folder)
    if args.save:
        folder.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            write(folder / name, data)
    else:
        for name, data in files.items():
            require(sha(folder / name) == digest(data), "different report " + name)
        print("Verified", len(files), "files")
    print(markdown(stats))


if __name__ == "__main__":
    main()
