"""Score only a completed, reproducible prediction-only freeze. Never choose associations from truth."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

from make_fusion import check, DET, THRESHOLDS, MODES, IDS
from reference import HERE, ROOT, catalog, digest, lines, packed, read, require, sample, sha, stream_rows, write
from scoring import LABELS, norm, score, iou

TITLES = {"G":"G枠と文字","D":"D単独","agreement-G":"合意 G枠","agreement-D":"合意 D枠",
          "G-name":"GにD名称","D-read":"DにG文字","union-G":"和集合 G優先","union-D":"和集合 D優先"}


def matched(scored):
    return {z["prediction"]:z["truth_id"] for z in scored["details"] if z["prediction"] is not None}


def code_judgment(text, objects, dest):
    targets = [key for key,o in objects.items() if text and norm(o["code"]) == norm(text)]
    if not targets:
        return "not_in_inventory"
    if len(targets) > 1:
        return "ambiguous"
    key = targets[0]
    if not objects[key]["pixels"]:
        return "hidden_closed" if objects[key]["closed_ancestors"] else "hidden_other"
    if dest is None:
        return "no_assignment"
    return "exact" if key == dest else "wrong_object"


def inspect_graph(unit, graph, scored, gmap, dmap):
    objects = unit["objects"]
    result = matched(scored)
    by_id = {n["id"]:n for n in graph["nodes"]}
    obs = [n for n in objects.values() if n["pixels"]]
    z = scored["breakdown"]["all"]
    stats = Counter(predictions=len(graph["nodes"]), visible=z["eligible"], matched=z["matched"],
                    named=z["named"], typed_reassignment=z["matched_typed_assignment"], role=z["kind"],
                    ambiguous_assignments=z["matched"] - z["unique_assignment"], redundant_hits=0,
                    pair_overlaps=len(graph["overlap_pairs"]), items=scored["breakdown"]["item"]["matched"],
                    focus=scored["breakdown"]["focus"]["matched"], parent_exact=z["edge_correct"])
    details, relations = [], []
    for n in graph["nodes"]:
        k = n["id"]
        ref = result.get(k)
        g = gmap.get("G."+n["g"]) if n["g"] else None
        d = dmap.get("D."+n["d"]) if n["d"] else None
        pair = n["g"] is not None and n["d"] is not None
        overlap = [o["id"] for o in obs if iou(n["bbox"],o["bbox"]) >= .5]
        stats["redundant_hits"] += int(ref is None and bool(overlap))
        code = n["text"]
        cls = LABELS.get(norm(n["label"]))
        row = dict(id=k, g=n["g"], d=n["d"], source_g=g, source_d=d, final=ref,
                   owner=n["owner"], truth_overlaps=overlap, text=code, label=n["label"])
        if pair:
            stats["pairs"] += 1
            state = ("unassigned_endpoint" if g is None or d is None else
                     "same_object" if g == d else "different_object")
            stats["pair_" + state] += 1
            row["endpoints"] = state
            if n["owner"] == "G":
                stats["borrowed_categories"] += 1
                stats["borrowed_name_correct"] += int(ref is not None and cls == objects[ref]["category"])
                stats["borrowed_role_correct"] += int(ref is not None and n["kind"] == objects[ref]["role"])
        if code:
            original = code_judgment(code,objects,g)
            decision = code_judgment(code,objects,ref)
            moved = pair and n["owner"] == "D"
            stats["coded"] += 1
            stats["code_" + decision] += 1
            if moved:
                stats["transferred"] += 1
                stats["transfer_" + decision] += 1
                stats["transfer_existing_error"] += int(original != "exact" and decision != "exact")
                stats["transfer_became_unassigned"] += int(original == "exact" and decision == "no_assignment")
                stats["transfer_unassigned_duplicate"] += int(
                    original == "exact" and decision == "no_assignment" and g in overlap)
                stats["transfer_new_wrong_target"] += int(original == "exact" and decision == "wrong_object")
                stats["transfer_changed_object"] += int(g is not None and ref is not None and g != ref)
            closed = ref is not None and objects[ref]["closed"] is True
            stats["code_on_visible_closed_container"] += int(closed)
            closed_hits = [o for o in overlap if objects[o]["closed"] is True]
            stats["code_overlapping_closed"] += int(bool(closed_hits))
            stats["code_matching_visible_closed_surface"] += int(any(
                norm(objects[o]["code"]) == norm(code) for o in closed_hits))
            row.update(source_code_state=original, code_state=decision, transferred=moved, assigned_to_closed_box=closed)
        if cls and any(q["category"] == cls for q in objects.values()) and not any(q["category"] == cls for q in obs):
            stats["hidden_category_only"] += 1
            row["hidden_category_only"] = True
        details.append(row)
    for e in graph["edges"]:
        a,b = e["subject_id"],e["object_id"]
        child,parent = result.get(a), result.get(b)
        direct = objects[child] if child is not None else None
        exact = bool(direct and parent and direct["parent"]==parent and direct["relation"]==e["predicate"])
        closed = bool(parent and objects[parent]["closed"] and e["predicate"] == "inside")
        possible_lids = [o["id"] for o in obs if o["closed"] and iou(by_id[b]["bbox"],o["bbox"]) >= .50]
        stats["edges"] += 1
        stats["edge_no_parent_match"] += int(parent is None)
        stats["edge_no_child_match"] += int(child is None)
        stats["inside_closed"] += int(closed)
        stats["inside_closed_overlap_only"] += int(not closed and bool(possible_lids) and e["predicate"]=="inside")
        stats["inside_closed_coded"] += int(closed and bool(by_id[a]["text"]))
        relations.append(dict(edge=e, child_match=child, parent_match=parent,
                              inside_closed=closed, overlap_closed=possible_lids, exact=exact, child_text=by_id[a]["text"]))
    return stats, dict(nodes=details, edges=relations, overlapping_pairs=graph["overlap_pairs"])


def evaluate(tag):
    # Recreate the prediction-only artifact and verify every byte before opening any evaluation input.
    folder = check(tag)
    meta = read(folder/"freeze.json")
    inputs = {r["source"]["id"]:r for r in stream_rows(folder/"inputs.jsonl")}
    frozen = [json.loads(z) for z in gzip.decompress((folder/"predictions.jsonl.gz").read_bytes()).splitlines()]
    expected = [(k,d,t) for k in IDS for d in DET for t in THRESHOLDS]
    require([(r["id"],r["detector"],r["threshold"]) for r in frozen] == expected, "not complete")
    frames, plans = catalog()
    samples = {i:sample(frames[i],plans[i]) for i in IDS}
    refs = {}
    for i in IDS:
        require(samples[i]["source"] == inputs[i]["source"], "changed source "+i)
        refs[i] = samples[i]["receipt_sha256"]
    totals = defaultdict(lambda:defaultdict(Counter))
    log = []
    for record in frozen:
        ident = record["id"]
        unit = samples[ident]
        name = record["detector"] + f"/{record['threshold']:.2f}"
        ggraphs = record["graphs"]
        scored = {m:score(unit,ggraphs[m]) for m in MODES}
        gmap,dmap = matched(scored["G"]),matched(scored["D"])
        trace = {}
        proposals = record["proposals"]
        totals[name]["pairs"].update(candidates=len(proposals), matched=sum(p["accepted"] for p in proposals),
            g_competition=sum(c>1 for c in Counter(p["g"] for p in proposals).values()),
            d_competition=sum(c>1 for c in Counter(p["d"] for p in proposals).values()))
        for m in MODES:
            values, diagnostic = inspect_graph(unit,ggraphs[m],scored[m],gmap,dmap)
            new = set(matched(scored[m]).values())
            base = set(dmap.values())
            new_items = sum(unit["objects"][k]["role"]=="item" for k in new-base)
            values.update(added_vs_d=len(new-base), lost_vs_d=len(base-new), new_items_vs_d=new_items)
            totals[name][m].update(values)
            trace[m] = dict(stats=values, evidence=diagnostic, added_vs_d=sorted(new-base), lost_vs_d=sorted(base-new))
        log.append(dict(id=ident,key=name,closed=[k for k,v in unit["objects"].items() if v["closed"]],
                        hidden=[k for k,v in unit["objects"].items() if not v["pixels"]],modes=trace))
    out = dict(freeze=tag,freeze_sha256=sha(folder/"freeze.json"),receipt_sha256=refs,primary=meta["primary"],
               recipe={p.name:sha(p) for p in [Path(__file__),HERE/"scoring.py",HERE/"reference.py"]},
               note="Post-hoc r22 only, 6 images. No semantic class was derived from Gemma text.",
               totals={k:dict(v) for k,v in totals.items()})
    return out, log


def markdown(out):
    rows = ["# Gemmaの座標とGrounding DINOの組合せ", "",
        "入れ子収納r22の6枚だけの探索。元のR1-Gは全件不正終了。診断では生応答の28枠とtext欄を読み、"
        "カテゴリはDの出力だけを使った。位置IoU 0.50以上でGとDを一対一に対応させた後、別途、"
        "可視真値とIoU 0.50以上で対応を評価した。GとDの合意は位置だけを指す。", "",
        "## 主条件の候補源ごとの得失", ""]
    for det in DET:
        data = out["totals"][det + "/0.50"]
        p = data["pairs"]
        rows += ["### " + det, "",
            f"モデル間でIoU条件を満たした組は{p['candidates']}、採用は{p['matched']}組。"
            f"相手が複数あるG枠は{p['g_competition']}、D枠は{p['d_competition']}。", "",
            "|方式|候補|位置／72|物品／20|種類一致|文字一致／出力|D比追加|D比消失|重なる組|未採用重複候補|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for m in MODES:
            z = data[m]
            named = str(z["named"]) if m != "G" else "—"
            code = f"{z['code_exact']}/{z['coded']}" if z["coded"] else "—"
            rows.append(f"|{TITLES[m]}|{z['predictions']}|{z['matched']}|{z['items']}|{named}|{code}|"
                        f"{z['added_vs_d']}|{z['lost_vs_d']}|{z['pair_overlaps']}|{z['redundant_hits']}|")
        g, d = data["G-name"], data["D-read"]
        rows += ["",f"G枠に付けたDの名称は{g['borrowed_categories']}件。厳格な種類一致は{g['borrowed_name_correct']}件、"
            f"物品や収納箱などの種別一致は{g['borrowed_role_correct']}件。"
            f"D枠へ文字を移した{d['transferred']}件中、正しい個体に正しいコードが付いたのは{d['transfer_exact']}件。"
            f"元からの誤りは{d['transfer_existing_error']}件。移す前は正しかったが別個体に移ったものは"
            f"{d['transfer_new_wrong_target']}件、一対一対応から外れたものは{d['transfer_became_unassigned']}件。"
            f"このうち正解個体に重なったが重複で外れたものは{d['transfer_unassigned_duplicate']}件。", ""]
    rows += ["## しきい値と誤案内の点検", "",
        "|D条件／照合IoU|採用組|元の真値が異なる組|片側未対応等|Dへの文字移送|移送後一致|在庫外文字|0画素の物のコード|閉箱表面の文字一致|閉箱内とした辺|閉箱と重なる親候補の辺|親未照合辺|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for det in DET:
        for t in THRESHOLDS:
            name = f"{det}/{t:.2f}"
            z = out["totals"][name]["D-read"]
            geo = det=="R2-geo"
            counts = [z[k] for k in ("pairs","pair_different_object","pair_unassigned_endpoint","transferred",
                                      "transfer_exact","transfer_not_in_inventory")]
            counts.extend([z["transfer_hidden_closed"]+z["transfer_hidden_other"],z["code_matching_visible_closed_surface"],
                           z["inside_closed"] if geo else "—",z["inside_closed_overlap_only"] if geo else "—",
                           z["edge_no_parent_match"] if geo else "—"])
            rows.append(f"|{name}|" + "|".join(map(str,counts)) + "|")
    rows += ["", "重なる組は予測枠同士のIoU 0.50以上。未採用重複候補は可視真値とIoU 0.50以上でも"
        "一対一対応から余った予測枠である。入れ子の異なる物の枠も重なるため、同一物とは断定しない。", "",
        "見える閉箱の表面に付くコードと、見えない中身をその箱にあると案内することを区別する。"
        "閉箱表面の文字一致は、一対一対応がなくてもIoU 0.50以上で重なる閉箱の印字に一致した件数。"
        "閉箱内とした辺はR2-geoのinsideの親が閉じた箱に対応した件数。"
        "閉箱と重なる親候補は、閉箱に対応しなかったがIoU 0.50以上で重なる親の辺を数えた。"
        "親未対応は判定不能で、閉箱への誤案内なしとは扱わない。物の種類だけでは隠れた個体を特定しない。", "",
        "[固定済みの予測](../../fixed/" + out["freeze"] + "/predictions.jsonl.gz)　[集計](summary.json)　"
        "[枠・コード・親ごとの照合](checks.jsonl.gz)", ""]
    return "\n".join(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("freeze")
    a = p.add_mutually_exclusive_group()
    a.add_argument("--save")
    a.add_argument("--check")
    args = p.parse_args()
    summary, records = evaluate(args.freeze)
    report = markdown(summary)
    print(report)
    tag = args.save or args.check
    if tag:
        require(re.fullmatch("[A-Za-z0-9_-]{1,60}",tag),"unsafe report name")
        folder = HERE / "reports" / tag
        files = {"REPORT.md":report.encode(),"checks.jsonl.gz":gzip.compress(lines(records),compresslevel=6,mtime=0)}
        summary["sha256"] = {k:digest(v) for k,v in files.items()}
        files["summary.json"] = packed(summary)+b"\n"
        if args.save:
            folder.mkdir(parents=True,exist_ok=False)
            for k,v in files.items():
                write(folder/k,v)
        else:
            require(all(sha(folder/k)==digest(v) for k,v in files.items()), "changed analysis")
            print("Verified",len(files),"files")
