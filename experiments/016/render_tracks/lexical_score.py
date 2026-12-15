"""Evaluate locked lexical search ranks and track assignments. All writes stay under render_tracks."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import json
import lexical_rank as lr
from lexical_rank import p, search, sha, digest, packed, require, read
import assess


def parent_hit(record, candidate, ref):
    """Supplement the unmodified full-path criterion with one correctly typed immediate edge."""
    if not (record["item"] and record["when"] and not record["issues"] and len(record["path"])>=2):
        return False
    obj = ref[record["frame"]]["inv"][record["oid"]]
    return bool(obj["parent"] and record["path"][-2]==obj["parent"]
                and candidate["path"][-1]["relation"]==obj["relation"])


def evaluate_search(views, ranks):
    answers = search.QUERIES/"script_answers.jsonl"
    truth = {r["query_id"]:r for r in search.stream_rows(answers)}
    require(len(truth)==240,"unexpected target roster")
    references = {clip:search.reference(clip) for clip in search.SETS["all"]}
    mappings = {}
    for c,clips in views.items():
        for clip,rows in clips.items():
            mappings[c,clip] = {s["frame_id"]:search.correspondence(s,references[clip][s["frame_id"]]) for s in rows}
    groups = defaultdict(list)
    detail = []
    for row in ranks:
        c,clip,form = row["condition"],row["clip"],row["form"]
        ref = references[clip]
        result = search.assess(row,truth[row["id"]],ref,mappings[c,clip])
        if "item_1" in result:
            group = "identity"
            cuts = [parent_hit(a,b,ref) for a,b in zip(result["candidates"],row["ranked"],strict=True)]
            result.update(parent_1=any(cuts[:1]),parent_3=any(cuts[:3]),
                          anywhere=any(x["item"] for x in result["candidates"]))
        elif "set_top1" in result:
            group = "sets"
        elif "endpoint_both" in result:
            group = "move"
        else:
            group = "uncertain"
        groups[f"{c}/{form}/I{row['level']}/{group}"].append(result)
        detail.append(result)
    baselines = read(p.EXP/"measurements/search3d-all-d-v1.json")
    summary = {}
    for k,rows in groups.items():
        counts = search.summarize(rows)
        if k.split("/")[0] in ("R2-D","R2-geo","R2-low"):
            require(counts==baselines["groups"][k],"previous search differs "+k)
        if k.endswith("/identity"):
            counts.update({field:sum(r[field] for r in rows) for field in ("parent_1","parent_3","anywhere")})
        summary[k]=counts
    expected = {(q,form,c,level) for q in truth for form in ("queries","paraphrases")
                for c in lr.NAMES for level in range(1,5)}
    require({(r["id"],r["form"],r["condition"],r["level"]) for r in detail}==expected
            and len(detail)==len(expected),"changed questions or views")
    require(baselines["truth"]==sha(answers) and
            baselines["frames"]=={k:digest(r) for k,r in references.items()},"different answer key or frames")
    return detail,groups,summary,dict(truth=sha(answers),reference=digest(references),
                      baseline=sha(p.EXP/"measurements/search3d-all-d-v1.json"))


def paired(left, right, field):
    a = {r["id"]:r[field] for r in left}
    b = {r["id"]:r[field] for r in right}
    require(len(left)==len(a)==len(right)==len(b) and a.keys()==b.keys(),"unpaired queries")
    return dict(n=len(a), common=sum(a[k] and b[k] for k in a),
                gained=sorted(k for k in a if b[k] and not a[k]), lost=sorted(k for k in a if a[k] and not b[k]))


def contrasts(groups):
    comparisons = [("R2-D","box30-phrase25"),("R2-low","box20-phrase25"),("R2-D","box30-text35"),
                   ("box30-phrase25","box20-phrase25"),("box30-text35","box30-phrase25")]
    comparisons += [(lr.GEOMETRY[a],lr.GEOMETRY[b]) for a,b in comparisons]
    comparisons += list(lr.GEOMETRY.items())
    result = {}
    for left,right in comparisons:
        for form in ("queries","paraphrases"):
            for i in range(1,5):
                suffix = f"/{form}/I{i}/identity"
                result[left+"_to_"+right+suffix] = {k:paired(groups[left+suffix],groups[right+suffix],k)
                                                for k in ("item_1","item_3","when_1","parent_1","parent_3","exact_1")}
    return result


def track_tables(tracks):
    tables, details = {},{}
    pins = None
    for code in lr.CONFIGS:
        table, rows, reference = assess.evaluate(tracks[code])
        # The existing summary materializes this empty bucket when rendering its table.
        table["independent"].setdefault("any_role", Counter())
        if pins is not None:
            require(reference == pins,"different masks")
        pins = reference
        if code in ("R2-D","R2-low"):
            version = "all-d-v1" if code=="R2-D" else "all-low-v1"
            original = read(p.folder(version)/"summary.json")
            require(json.loads(packed(table))==original["results"], "different track control")
        tables[code] = table
        details[code] = rows
    return tables,details,digest(pins)


def markdown(results):
    q = results["groups"]
    out = ["# 日本語検索と追跡　登録語の選択方法", "",
           "全24クリップ、144コマ。240問と同じ240問の言い換えに対し各4段階を実行。"
           "I4の物品同定は各120問。対象・時刻が正しく、直近の親と関係まで一致したものを親欄に示す。"
           "完全経路は部屋から物品までを要求する。", "",
           "| 方式 | 原文の上位1 / 3 | 言い換えの上位1 / 3 | 原文の親 上位3 | 原文の完全経路 上位3 |",
           "|---|---|---|---:|---:|"]
    for c in lr.NAMES:
        v = q[f"{c}/queries/I4/identity"]
        w = q[f"{c}/paraphrases/I4/identity"]
        out.append(f"| {c} | {v['item_1']} / {v['item_3']} | {w['item_1']} / {w['item_3']} | "
                   f"{v['parent_3']} | {v['exact_3']} |")
    out += ["","## 追跡と検出上限","",
            "同じ候補を使用した long_reid の保持件数。物品と容器が続けて見えた1,686対を分母にする。"
            "幾何関係を加えた検索でも追跡への入力は同じ。", "",
            "| 方式 | 全検出 | 可視2,205件中の位置対応 | 両端対応 | 保持 | 分裂個体 | 混在軌跡 | 移動119対で保持 | 閉鎖後176対で保持 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in lr.CONFIGS:
        t=results["tracks"][c]
        m=t["long_reid"]
        out.append(f"| {c} | {t['upper']['detections']['predicted']} | {t['upper']['storage']['located']} | "
                   f"{t['upper']['storage/all']['matched']} | {m['storage/all']['retained']} | "
                   f"{m['storage']['split_ids']} | {m['storage']['mixed_tracks']} | "
                   f"{m['storage/moved']['retained']} | {m['storage/closed_gap']['retained']} |")
    out += ["", "方法、対照、制約は [検証記録](../../LEXICAL.md) を参照。"]
    return ("\n".join(out)+"\n").encode()


def build(root):
    scenes,ranks,tracks=lr.sealed(root)
    detail,by_group,groups,pins=evaluate_search(scenes,ranks)
    tables,trace,masks=track_tables(tracks)
    artifacts={"search.json.gz":lr.zjson(detail),"associations.json.gz":lr.zjson(trace),
               "paired_search.json":packed(contrasts(by_group))+b"\n"}
    result=dict(**pins, groups=groups,tracks=tables,masks=masks,seal=sha(root/"frozen.json"),
                scripts={k.relative_to(p.ROOT).as_posix():sha(k) for k in
                         (Path(__file__).resolve(),Path(assess.__file__),Path(assess.scoring.__file__),
                          Path(assess.ref.__file__))})
    artifacts["REPORT.md"]=markdown(result)
    result["artifacts"]={k:digest(v) for k,v in artifacts.items()}
    artifacts["summary.json"]=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    return artifacts


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--save")
    group.add_argument("--check")
    args=cli.parse_args()
    root=p.folder(args.save or args.check)
    files=build(root)
    for k,v in files.items():
        if args.save:
            p.save(root/k,v)
        else:
            require((root/k).read_bytes()==v,"score changed "+k)
    print(digest(files["summary.json"]))


if __name__=="__main__":
    main()
