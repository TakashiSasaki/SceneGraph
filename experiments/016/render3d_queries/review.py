"""Read-only cross-check of frozen evidence tables, with one review row per question."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import io

from questions import HERE,layout,save,sha
import measure_masks as mm
from inspect_questions import physical


REVIEW = {
    "one_or_more_candidates_needs_review":"候補から一つを識別し、場所を照合",
    "identity_needs_review":"印字、同型品との区別、経路を照合",
    "zero_target_pixels":"対象が両視点で0画素、保留",
    "path_incomplete_pixels":"経路に0画素の物があり、完全経路は保留",
    "list_needs_review":"種別・点数・死角を点検",
    "list_incomplete_pixels":"対象に0画素の物があり、完全列挙は保留",
    "last_projection_only":"最終投影コマの識別可否を点検",
    "missing_target_in_phases":"対象が0画素の時点を保留、外箱と中身を区別",
    "transition_review":"各撮影時の同一性と経路を照合、移動時刻は未記録",
    "closed_zero_pixels":"不明、閉じた箱の画像で確認不能",
    "unobserved_interval":"不明、撮影の空白",
    "scope_has_zero_pixel_objects":"不在設問は再設計対象、全点の確認不能",
    "absence_needs_review":"不在採点を保留、全点と死角を点検",
}


def review_row(q,ref,pixels,labels,worlds):
    clip,task = ref["segment"],ref["task"]
    mm.required(all(q[k]==ref[k]==pixels[k] for k in ("query_id","segment","at_ms")),"misaligned table")
    mm.required(not pixels["recognition_score"] and not pixels["coverage_attested"]
                and pixels["last_identified_ms"] is None,"unexpected recognition assessment")
    phases,marks,missing,hidden = [],[],[],[]
    for p in pixels.get("phases",[]):
        t = p["phase"]
        n = len(p["items"])
        a,b = len(p["items_with_pixels"]),len(p["paths_with_pixels"])
        phases.append(f"T{t}　{a}/{n}点、{b}/{n}経路")
        if "missing_scope_items" in p:
            missing.append(f'T{t}　{len(p["missing_scope_items"])}点')
            hidden.extend(p["missing_scope_items"])
    if labels:
        mm.required(labels["query_id"]==q["query_id"] and labels["task"]==task
                    and not labels["reading_confirmed"] and not labels["physical_absence_confirmed"],
                    "misaligned label evidence or unexpected reading assessment")
        for p in labels["phase_evidence"]:
            t = p["phase"]
            current = p["mark_candidates"]
            failed = [worlds[clip,t][k]["code"] for k,ids in current.items() if not ids]
            if current:
                marks.append(f"T{t}　"+("・".join(failed) if failed else "なし"))
    return {
        "設問":q["query_id"],"場面":layout.SCENES[(int(clip[1:])-1)//3],"質問":q["text"],
        "基準時刻ms":ref["at_ms"],"使用コマ":" ".join(pixels["consulted_frames"]),
        "台本の位置・数・変化":" ｜ ".join(physical(ref,worlds)),
        "印字が読めない場合の同種数":len(ref.get("if_mark_unreadable",[])) or "",
        "物品と経路の投影（問10は区画）":" ｜ ".join(phases),
        "範囲全体で0画素のID数":" ｜ ".join(missing),
        "範囲全体で0画素のID":" ".join(hidden),
        "印字位置候補がない記号（問10は範囲外も含む）":" ｜ ".join(marks),
        "最終投影ms":pixels["last_pixel_ms"] if task=="last" else "",
        "判定保留・要確認":REVIEW[pixels["gate"]],
        "照合用ページ":".local/inspection.html#"+q["query_id"],
    }


def time_brackets(ref,ev,states):
    """Periods whose target vanished must never tighten the object's observation bounds."""
    cid,key = ref["segment"],ref["object"]
    result = dict(query_id=ref["query_id"],source="synthetic_script_and_index_masks",
                  recognition_score=False,exact_move_ms=None,hidden=[],intervals=[])
    previous = None
    for detail in ev["phases"]:
        t = detail["phase"]
        current = states[cid,t]
        item, = detail["items"]
        hits = [v for v in item["views"] if v["pixels"]>0]
        mm.required(item["item"]==key and all(v["t_ms"]<=ref["at_ms"] for v in hits),"unexpected evidence")
        if not hits:
            ancestor = next((k for k in reversed(item["path"][:-1])
                             if k not in item["missing_path_objects"]),None)
            result["hidden"].append(dict(phase=t,path=item["path"],closest_projected_ancestor=ancestor,
                ancestor_code=current[ancestor]["code"] if ancestor else None,
                ancestor_closed=current[ancestor]["closed"] if ancestor else None))
            continue
        if previous:
            i,p,before = previous
            prior = states[cid,i]
            after = hits[0]
            a,b = before["t_ms"],after["t_ms"]
            mm.required(0<=a<b<=ref["at_ms"],"invalid time bracket")
            result["intervals"].append(dict(from_frame=before["frame_id"],to_frame=after["frame_id"],
                last_pixel_before_ms=a,first_pixel_after_ms=b,elapsed_ms=b-a,
                skipped_phases=list(range(i+1,t)),script_source_path=p,
                script_destination_path=item["path"],script_paths_differ=p!=item["path"],
                script_anchors_differ=prior[key]["anchor_xyz"]!=current[key]["anchor_xyz"]))
        previous = t,item["path"],hits[-1]
    return result


def summarize(refs,evidence,labels):
    totals = {}
    for slot in range(1,11):
        rows = [r for r in refs if r["slot"]==slot]
        mm.required(len(rows)==24,"unexpected number of queries")
        group = [evidence[r["query_id"]] for r in rows]
        stat = dict(questions=len(group),gates=Counter(r["gate"] for r in group))
        # This is a necessary condition on each shown owner, not proof that a relationship is seen.
        if slot in (3,4,7,8):
            stat.update(
                target_pixels_all_periods=sum(all(p["items_with_pixels"] for p in g["phases"]) for g in group),
                path_pixels_all_periods=sum(all(p["paths_with_pixels"] for p in g["phases"]) for g in group),
                path_common_view_each_period=sum(all(p["items"][0]["common_views"] for p in g["phases"]) for g in group),
                path_pixels_and_mark_locations_all_periods=sum(
                    bool(all(p["paths_with_pixels"] for p in g["phases"])
                         and all(p["all_path_marks_have_candidate"] is True
                                 for p in labels[g["query_id"]]["phase_evidence"])) for g in group))
        if slot==7:
            for g in group:
                if g["last_pixel_ms"] is None:
                    continue
                end = g["last_pixel_frame"]
                obj = g["phases"][0]["items"][0]["item"]
                options = labels[g["query_id"]]["phase_evidence"]
                candidates = [fid for p in options for fid in p["mark_candidates"].get(obj,[])]
                bucket = ("unmarked" if not options[0]["target_has_printed_code"]
                          else "same_frame" if end in candidates else "earlier_only" if candidates
                          else "no_candidate")
                stat.setdefault("mark_at_last_pixel",Counter())[bucket] += 1
        if slot==8:
            edges = {}
            for ref,g in zip(rows,group,strict=True):
                for shift in ref["transitions"]:
                    edge = edges.setdefault(shift["kind"],Counter())
                    endpoint = [g["phases"][shift[k]] for k in ("source_phase","destination_phase")]
                    edge["intervals"] += 1
                    edge["target_pixels_both"] += int(all(p["items_with_pixels"] for p in endpoint))
                    edge["path_pixels_both"] += int(all(p["paths_with_pixels"] for p in endpoint))
            stat["transitions"] = edges
        if slot in (5,6,10):
            stat["whole_scope_ids_with_pixels"] = sum(g["phases"][0]["all_scope_ids_projected"] for g in group)
            stat["whole_scope_single_view"] = sum(g["phases"][0]["all_scope_ids_in_single_view"] for g in group)
            stat["visually_verified_scopes"] = 0
        totals[f"q{slot:02d}"] = stat
    return totals


def build(check=False):
    states,refs = mm.source_tables()
    photos = mm.read(HERE/"pixel_summary.json")
    codes = mm.read(HERE/"label_summary.json")
    mm.required(photos["complete"] and codes["complete"] and photos["frames"]==codes["frames"]==144,
                "incomplete measurements")
    mm.required(photos["receipts_sha256"]==codes["receipts_sha256"],"inconsistent render receipts")
    mm.required(photos["evidence_sha256"]==sha(HERE/"pixel_evidence.jsonl")
                and codes["hashes"]["label_evidence.jsonl"]==sha(HERE/"label_evidence.jsonl"),
                "evidence changed")
    evidence,labels = [{row["query_id"]:row for row in mm.lines(HERE/name)}
                       for name in ("pixel_evidence.jsonl","label_evidence.jsonl")]
    mm.required(len(evidence)==240 and len(labels)==135,"incorrect measurements per question")
    rows = [review_row(q,r,evidence[r["query_id"]],labels.get(r["query_id"]),states)
            for q,r in zip(mm.lines(HERE/"queries.jsonl"),refs,strict=True)]
    brackets = [time_brackets(r,evidence[r["query_id"]],states) for r in refs if r["slot"]==8]
    save(HERE/"intervals.jsonl",brackets,check)
    links = [i for r in brackets for i in r["intervals"]]
    hidden = [h for r in brackets for h in r["hidden"]]
    diag = dict(elapsed_ms=Counter(str(i["elapsed_ms"]) for i in links),
                paths_differ_same_anchor=sum(i["script_paths_differ"] and not i["script_anchors_differ"]
                                             for i in links),
                hidden_phases=len(hidden),closed_ancestor_projected=sum(h["ancestor_closed"] is True for h in hidden))
    body = io.StringIO(newline="")
    writer = csv.DictWriter(body,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    dest = HERE/"review.tsv"
    content = body.getvalue().encode("utf-8-sig")
    if check or dest.exists():
        mm.required(dest.read_bytes()==content,"review table differs")
    else:
        with dest.open("xb") as f:
            f.write(content)
    save(HERE/"review_summary.json",dict(slots=summarize(refs,evidence,labels),recognition_score=False,
              reading_confirmed=False,source="synthetic_script_and_index_masks",table_sha256=sha(dest),
              intervals=diag,intervals_sha256=sha(HERE/"intervals.jsonl")),check)
    print(dest)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
