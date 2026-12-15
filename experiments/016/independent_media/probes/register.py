"""Validate and freeze the screen-only probe package, without model access."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from html import escape
from io import StringIO
import json
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
import re

from audit import HERE, SOURCE, digest, read, require


def local_rows(name):
    return [json.loads(line) for line in (HERE/name).read_bytes().splitlines()]


def review(queries):
    # No candidate hints in the human review sheet.
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["query_id", "query_ja", "reviewer", "date", "judgement",
                     "frame_id", "x0", "y0", "x1", "y1", "alternative_frame_ids", "notes"])
    for q in queries:
        writer.writerow([q["query_id"], q["text"]] + [""]*10)
    return stream.getvalue().encode("utf-8-sig")


def gallery(queries, candidates):
    parts = ["""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>016　画面上の正例候補</title><style>
body{font:16px/1.55 system-ui;color:#17253c;background:#f3f5f8;max-width:1180px;margin:2rem auto;padding:0 1rem}
a{color:#0e526d}article{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);
gap:1.5rem;align-items:center;background:white;border:1px solid #d9e0ea;padding:1rem;margin:1rem 0}
.pic{display:block;position:relative}.pic img{display:block;width:100%}
.pic span{position:absolute;box-shadow:0 0 0 2px #fff,0 0 0 4px #c33713;pointer-events:none}
small{color:#4a617e;font-variant-numeric:tabular-nums}h2{font-size:1.12rem;margin:.3rem 0}
@media(max-width:720px){article{display:block}.pic{margin-bottom:.75rem}}</style>
<h1>016　画面上の正例候補</h1>
<p>AI作成・人手未確認。各画像の枠は一例。開くと枠なしの原寸PNGを参照できる。
時刻は各配布動画の先頭からの経過秒。現物の所在・同一性や正解は未確認。</p>
<p><a href="../README.md">作品名・作者・ライセンス</a> ｜ <a href="../gallery.html">元動画と抽出時点</a>
｜ <a href="queries.jsonl">質問のみ</a> ｜ <a href="README.md">検証と制限</a></p>"""]
    images = {f'{c["clip_id"]}:{i:08d}': p for c in read("sample_sources.json")["clips"]
              for i, p in enumerate(c["photos"])}
    for q in queries:
        r = candidates[q["query_id"]]
        image = images[r["frame_id"]]
        path = (SOURCE/image["path"]).resolve()
        require(digest(path) == image["sha256"], r["frame_id"])
        src = escape(os.path.relpath(path, HERE).replace("\\", "/"))
        x, y, u, v = r["bbox"]
        style = f"left:{x*100:.6f}%;top:{y*100:.6f}%;width:{(u-x)*100:.6f}%;height:{(v-y)*100:.6f}%"
        parts.append(f'<article id="{q["query_id"]}"><a href="{src}" class="pic">'
                     f'<img alt="{escape(r["frame_id"])}" loading="lazy" src="{src}">'
                     f'<span style="{style}"></span></a><div>'
                     f'<small>{q["query_id"]} ｜ {r["frame_id"]} ｜ {r["t_ms"]/1000:.3f} 秒'
                     f' ｜ 動画フレーム {r["source_frame"]}</small>'
                     f'<h2>{escape(q["text"])}</h2><p>{escape(q["paraphrase"])}</p>'
                     f'<p>{escape(r["visible"])} {escape(r["limit"])}</p>'
                     f'<small>画像座標 {r["bbox_px"]}　元画像 {r["size"][0]}×{r["size"][1]}</small>'
                     '</div></article>')
    return ("\n".join(parts)+"\n</html>\n").encode()


def freeze(check):
    def save(name, blob):
        file = HERE/name
        if check:
            require(file.read_bytes() == blob, name)
        else:
            with file.open("xb") as f:
                f.write(blob)
        return sha256(blob).hexdigest()

    audit = json.loads((HERE/"audit.json").read_bytes())
    require(audit["code_sha256"] == digest(HERE/"audit.py"), "audit version")
    for name, value in audit["inputs"].items():
        require(digest(SOURCE/name) == value, name)
    images = {x["frame_id"]: x for x in audit["frames"]}
    queries, refs = local_rows("queries.jsonl"), local_rows("candidates.jsonl")
    by_query = {r["query_id"]: r for r in refs}
    require(len(queries) == len(refs) == len(by_query) == len(images) == 36, "sample count")
    require(set(images) == {r["frame_id"] for r in refs}, "image coverage")
    require({q["query_id"] for q in queries} == set(by_query), "query IDs")
    require(len({q[k] for q in queries for k in ("text", "paraphrase")}) == 72, "duplicate text")
    for q in queries:
        qid = q["query_id"]
        require(set(q) == {"query_id", "text", "paraphrase"}
                and qid == "ip"+sha256(q["text"].encode()).hexdigest()[:10], qid)
        require(not re.search(r"\bh\d\d\b|\bg\d\d\b|\.png|\.mp4|\.avi|\.webm|\d+秒",
                              q["text"]+q["paraphrase"]), qid)
        r = by_query[qid]
        ref = images[r["frame_id"]]
        require(all(ref[k] == r[k] for k in ("clip_id","group_id","pts","time_base","source_frame",
                                               "t_ms","rgb_sha256","size")), qid)
        require(r["origin"] == "AI_proposed_screen_positive" and r["human_judgement"] is None
                and r["physical_identity"] is None and r["visible"] and r["limit"], qid)
        x, y, u, v = r["bbox_px"]
        w, h = r["size"]
        require(0 <= x < u <= w and 0 <= y < v <= h, qid)
        require(r["bbox"] == [round(a/b, 8) for a, b in zip((x, y, u, v), (w,h,w,h))], qid)

    stamp = json.loads((HERE/"registration.json").read_bytes())["registered_jst"] if check else \
        datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")
    fingerprints = {n: digest(HERE/n) for n in ("README.md", "register.py", "audit.py", "audit.json",
                                                "queries.jsonl", "candidates.jsonl")}
    fingerprints["review_template.csv"] = save("review_template.csv", review(queries))
    fingerprints["gallery.html"] = save("gallery.html", gallery(queries, by_query))
    record = dict(schema_version=1, registered_jst=stamp, files=fingerprints, source_files=audit["inputs"],
                  scope="all 36 sample images only", groups=sorted({r["group_id"] for r in refs}),
                  by_kind=Counter(r["kind"] for r in refs), primary_questions=36, paired_paraphrases=36,
                  origin="AI proposals from source samples", human_reviewed=0, physical_inventory=False,
                  independent_adjudication=False, predictions_consulted=False, exhaustively_labeled=False,
                  retrieval_k=[1,3], localization_iou=.5, localization_sensitivity=[.3,.7],
                  duplicate_frames_count_once=True, denominator="all primary questions including missing",
                  other_frames="unverified", time_match="exact sampled frame_id or source clip_id and frame index")
    result = save("registration.json", (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode())
    print(stamp, "36 screen positives proposed, 0 human labels", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    freeze(parser.parse_args().check)
