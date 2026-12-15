"""CPU-only matched comparison of the six r22 images under four schema serializations."""
from __future__ import annotations

import argparse
from collections import Counter
import json

import source as src
from source import HERE,EXP,PENDING,ARMS,require,digest,sha,read
import scoring
from scoring import LABELS,norm
from reference import packed

CONTRASTS = (("baseline","root"),("fields","root_and_fields"),
             ("baseline","fields"),("root","root_and_fields"),("baseline","root_and_fields"))
MEASURES = ("usable","matched","named","items_named","boxes_named","box_kind_code","exact_code","typed_code",
            "correct_edge","focus_named","focus_read","nested_route","full_route")
QUERY = EXP/"render3d_queries"


def routes():
    meta = read(QUERY/"script_summary.json")
    data = QUERY/"script_answers.jsonl"
    require(sha(data)==meta["hashes"][data.name],"changed script paths")
    row, = [j for line in data.read_bytes().splitlines() if (j:=json.loads(line))["query_id"]=="r22-q08"]
    return {v["phase"]:v for v in row["history"]}


def score_frame(row,unit,history):
    usable = row["status"]=="usable"
    require((usable and row["nodes"]) or (not usable and not row["nodes"] and not row["edges"]),
            "empty graph or partial credit for unusable output")
    pending = row["status"] in PENDING
    pred = None if pending else dict(condition=row["model"]+"-"+row["arm"],
        outcome="ok" if usable else row["status"],nodes=row["nodes"],edges=row["edges"])
    box = scoring.score(unit,pred)
    detail = {r["truth_id"]:r for r in box["details"]}
    objects,meta = unit["objects"],unit["meta"]
    v = [g for g in objects.values() if g["pixels"]]
    visible = {g["id"] for g in v}
    truth = Counter(visible=len(v),items=sum(g["role"]=="item" for g in v),
        boxes=sum(g["role"]=="container" for g in v),coded=sum(bool(g["code"]) for g in v),
        valid_edges=sum(g["parent"] in visible for g in v),
        focus_visible=int("focus" in visible),focus_hidden=int("focus" not in visible))
    stats = box["breakdown"]["all"]
    require(usable==box["ready"] and bool(stats["eligible"])==usable,"invalid eligibility")
    by_id = {n["id"]:n for n in row["nodes"]}
    box_code_role = sum(r["role"]=="container" and bool(r.get("code_correct"))
                        and by_id[r["prediction"]]["kind"]=="container" for r in detail.values())
    hit = Counter(usable=int(usable),predicted=len(row["nodes"]),proposed_edges=len(row["edges"]),
        storage_edges=box["counts"]["storage_edges"],matched=stats["matched"],named=stats["named"],
        items_named=box["breakdown"]["item"]["named"],boxes_named=box["breakdown"]["container"]["named"],
        kind=stats["kind"],box_kind_code=box_code_role,exact_code=stats["code_exact"],typed_code=stats["code_typed"],
        correct_parent=stats["parent_correct"],correct_edge=stats["edge_correct"],
        competing_parents=stats["conflicting"],unassigned=box["counts"]["unassigned"],
        wrong_code=stats["code_wrong"],peer_code=stats["code_of_peer"])
    h = history[meta["phase"]]
    path = h["path"]
    require(path[:2]==["room","desk"] and path[-1]=="focus" and len(path)==6 and
            all(objects[c]["parent"]==p and objects[c]["relation"]==e
                for p,c,e in zip(path[:-1],path[1:],h["edges"],strict=True)) and
            [objects[k]["code"] for k in path]==h["labels"],"reference route mismatch")
    named = [k for k in path if detail[k].get("name_correct")]
    coded = [k for k in path if detail[k].get("code_correct")]
    edges = [k for k in path if detail[k].get("edge_correct")]
    nested = path[2:]
    require(all(objects[k]["role"]=="container" for k in nested[:-1]),"not the nested case")
    truth["nested_visible"] = int(set(nested)<=visible)
    truth["full_visible"] = int(set(path)<=visible)
    strict = all(k in named and k in coded for k in nested) and all(k in edges for k in nested[1:])
    complete = strict and all(k in named for k in path[:2]) and all(k in edges for k in path[1:3])
    hit.update(focus_box=int(detail["focus"]["prediction"] is not None),focus_named=int("focus" in named),
               focus_read=int("focus" in named and "focus" in coded),nested_route=int(strict),
               full_route=int(complete))
    # The only bottle in this clip is obscured at T1. Never score a prediction at T1 as a P7 match.
    hidden_mentions = []
    if truth["focus_hidden"]:
        require(not any(g["category"]=="bottle" for g in v),"unexpected other bottle")
        hidden_mentions = [n["id"] for n in row["nodes"] if norm(n["text"])=="p7" or
                           norm(n["label"])=="p7" or LABELS.get(norm(n["label"]))=="bottle"]
    hit["spurious_bottle_frame"] = int(bool(hidden_mentions))
    return dict(**row,meta=meta,truth=dict(truth),hit=dict(hit),route=dict(
        script=path,marks=h["labels"],names_matched=named,codes_matched=coded,
        correct_edges_from=edges,hidden_bottle_predictions=hidden_mentions),
        matches=box["details"],unassigned=box["leftovers"])


def total(rows,field):
    z = Counter()
    for row in rows:
        z.update(row[field])
    return dict(z)


def summary(rows):
    complete = [r for r in rows if r["status"] not in PENDING]
    valid = [r for r in rows if r["status"]=="usable"]
    return dict(planned=len(rows),completed=len(complete),usable=len(valid),
        statuses=dict(Counter(r["status"] for r in rows)),
        first=dict(Counter(r["diagnostic"]["first"] or "unknown" for r in complete)),
        tokens=sum(r["diagnostic"]["tokens"] or 0 for r in complete),
        planned_truth=total(rows,"truth"),completed_truth=total(complete,"truth"),
        usable_truth=total(valid,"truth"),hits=total(complete,"hit"),
        frames_with_edges=sum(bool(r["edges"]) for r in valid),
        frames_with_blank_labels=sum(bool(r["diagnostic"].get("blank_labels")) for r in complete),
        frames_with_duplicate_ids=sum(bool(r["diagnostic"].get("duplicate_ids")) for r in complete))


def paired(left,right):
    states,delta,both,wins,losses = (Counter() for _ in range(5))
    n = common = 0
    for a,b in zip(left,right,strict=True):
        require(a["model"]==b["model"] and a["meta"]==b["meta"] and a["truth"]==b["truth"],
                "different frame/model")
        states[a["status"]+"→"+b["status"]] += 1
        if a["status"] in PENDING or b["status"] in PENDING:
            continue
        n += 1
        mutual = a["status"]==b["status"]=="usable"
        common += int(mutual)
        for m in MEASURES:
            gap = b["hit"][m]-a["hit"][m]
            delta[m] += gap
            if mutual:
                both[m] += gap
            wins[m] += int(gap>0)
            losses[m] += int(gap<0)
    return dict(states=states,complete_pairs=n,both_usable=common,
        differences=delta,mutual_differences=both,improved_frames=wins,worsened_frames=losses)


def build():
    units,raw = src.collected()
    history = routes()
    rows = [score_frame(r,units[r["id"]],history) for r in raw]
    by_arm,comparisons = {},{}
    for m in "QG":
        subset = {a:[r for r in rows if r["arm"]==a and r["model"]==m] for a in ARMS}
        require(all(len(records)==6 for records in subset.values()),"missing planned image")
        by_arm[m] = {a:summary(records) for a,records in subset.items()}
        comparisons[m] = {a+"→"+b:paired(subset[a],subset[b]) for a,b in CONTRASTS}
    pending = sum(r["status"] in PENDING for r in rows)
    output = b"".join(packed(r)+b"\n" for r in rows)
    program = [HERE/"source.py",HERE/"evaluate.py",EXP/"render3d_eval"/"reference.py",
               EXP/"render3d_eval"/"scoring.py",EXP/"local_compare"/"records.py"]
    report = dict(scope="r22",planned=len(rows),pending=pending,complete=pending==0,
        parent=src.BASE,trial=src.RUN,config=src.PIN,details_sha256=digest(output),
        programs={p.relative_to(EXP).as_posix():sha(p) for p in program},
        input_masks={k:u["mask_sha256"] for k,u in units.items()},
        query_sha256=sha(QUERY/"script_answers.jsonl"),conditions=by_arm,paired=comparisons)
    return report,rows,output


def report_md(report,rows):
    text = ["# 実験016　JSON属性順と入れ子収納の認識","",
        "同じ場面 r22 の3時点×2視点を、QwenとGemmaの各4条件で比較した。"
        "既存の12件は1回ずつ数え、派生条件36件と合わせた。TUMの画像は含めていない。","",
        "撮影時点、視点、モデルを揃えて比較した。6枚とも同じ場所を写している。","",
        "## 応答の状態","",
        "| モデル | 条件 | 内容を使える画像 | 辺が1本以上 | 応答の内訳 | 出力先頭のキー | 出力トークン合計 |",
        "|---|---|---:|---:|---|---|---:|"]
    def fmt(c):
        return "、".join(f"{k} {v}" for k,v in sorted(c.items()))
    for m,arms in report["conditions"].items():
        for a,r in arms.items():
            text.append(f'| {m} | {a} | {r["usable"]}/6 | {r["frames_with_edges"]}/6 | '
                        f'{fmt(r["statuses"])} | {fmt(r["first"])} | {r["tokens"]} |')
    text.extend(["","## 6枚合計","",
        "各セルの分母は全6画像の正解投影。打ち切り、不正、空は正答0件とした。"
        "有効出力だけに絞った場合の分母は summary.json の usable_truth に分けた。","",
        "| モデル | 条件 | 出力枠 | 位置 | 位置＋種類 | 物品 | 容器 | 容器役割＋印字 | 印字 | 種類＋印字 | 正しい辺 | P7 | 3段経路 | 完全経路 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for m,arms in report["conditions"].items():
        for a,r in arms.items():
            h,t = r["hits"],r["planned_truth"]
            pairs = (("matched","visible"),("named","visible"),("items_named","items"),
                ("boxes_named","boxes"),("box_kind_code","boxes"),("exact_code","coded"),
                ("typed_code","coded"),("correct_edge","valid_edges"),
                ("focus_read","focus_visible"),("nested_route","nested_visible"),("full_route","full_visible"))
            cells = " | ".join(f"{h[k]}/{t[d]}" for k,d in pairs)
            text.append(f'| {m} | {a} | {h["predicted"]} | {cells} |')
    text.extend(["","## 同じ6枚での条件差","",
        "右条件から左条件を引いた差。内容が使えなかった画像はその条件で正答0件とした。"
        "両方で有効な画像が0枚なら、"
        "有効出力どうしの品質差は求められない。","",
        "| モデル | 左→右 | 両方で有効な画像 | 有効画像の増減 | 種類一致の増減 | 印字一致の増減 | 正しい辺の増減 | 3段経路の増減 |",
        "|---|---|---:|---:|---:|---:|---:|---:|"])
    for m,comparisons in report["paired"].items():
        for contrast,r in comparisons.items():
            cols = " | ".join(f'{r["differences"][k]:+d}' for k in
                              ("usable","named","exact_code","correct_edge","nested_route"))
            text.append(f'| {m} | {contrast} | {r["both_usable"]}/6 | {cols} |')
    text.extend(["","## 画像ごとの照合","",
        "| モデル | 時刻（秒） | 条件 | 結果 | 枠数 | 種類一致 | 印字一致 | 正しい辺 | P7の枠と種類と印字 |",
        "|---|---:|---|---|---:|---:|---:|---:|---|"])
    for r in rows:
        h = r["hit"]
        focus = ("投影なし" if not r["truth"]["focus_visible"] else
                 "一致" if h["focus_read"] else "未一致")
        text.append(f'| {r["model"]} | {r["meta"]["t_ms"]/1000:.3f} | {r["arm"]} | {r["status"]} | '
                    f'{h["predicted"]} | {h["named"]} | {h["exact_code"]} | {h["correct_edge"]} | {focus} |')
    text.extend(["","## 有効出力で位置が合った物体","",
        "各セルに台本IDと、対応した出力の品名・役割・印字を示す。印字なしは「空」とした。"
        "親子関係の欄には、向き・述語・親のすべてが合った組だけを表示する。","",
        "| モデル | 時刻（秒） | 条件 | 台本ID → 品名・役割・印字 | 正しい親子関係 |",
        "|---|---:|---|---|---|"])
    def safe(s):
        return (" ".join(s.split()).replace("|","｜").replace("<","＜").replace(">","＞")
                .replace("[","［").replace("]","］").replace(chr(96),"｀")) or "空"
    for r in rows:
        if r["status"]!="usable":
            continue
        names,links = [],[]
        nodes = {n["id"]:n for n in r["nodes"]}
        for g in r["matches"]:
            if g["prediction"] is None:
                continue
            n = nodes[g["prediction"]]
            names.append(g["truth_id"]+" → "+"・".join(safe(n[k]) for k in ("label","kind","text")))
            if g["edge_correct"]:
                links.append(g["truth_id"]+" "+g["relation"]+" "+g["parent"])
        text.append(f'| {r["model"]} | {r["meta"]["t_ms"]/1000:.3f} | {r["arm"]} | '
                    f'{" ／ ".join(names) or "なし"} | {" ／ ".join(links) or "なし"} |')
    text.extend(["","判定条件は [手順](README.md) に記載。"
        "[各物体の対応](frames.jsonl) と [同じ画像の条件差](summary.json) を併記した。",""])
    return "\n".join(text).encode()


def publish(report,rows,output,check=False):
    require(report["complete"] and report["pending"]==0 and len(rows)==report["planned"]==48,
            "r22 still incomplete. Partial results are not published.")
    for name,content in (("frames.jsonl",output),("summary.json",packed(report)+b"\n"),
                         ("RESULTS.md",report_md(report,rows))):
        path = HERE/name
        if check or path.exists():
            require(path.read_bytes()==content,"result drift "+name)
        else:
            with path.open("xb") as f:
                f.write(content)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish",action="store_true")
    mode.add_argument("--check",action="store_true")
    args = parser.parse_args()
    report,rows,output = build()
    print("r22 planned",report["planned"],"pending",report["pending"])
    for m,arms in report["conditions"].items():
        for a,r in arms.items():
            print(m,a,r["statuses"],{k:r["hits"].get(k,0) for k in MEASURES})
    if args.publish or args.check:
        publish(report,rows,output,args.check)
