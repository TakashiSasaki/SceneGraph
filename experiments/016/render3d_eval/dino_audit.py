"""Read-only CPU replay, with separate candidate losses, object-level attribution and interventions."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
from pathlib import Path
import re
from importlib.metadata import version

from audit import SCOPES, SCRIPTS, open_runs, prediction
from reference import HERE, EXP, ROOT, base, catalog, digest, lines, packed, read, require, sample, sha, write
from dino_stages import (TAGS, ANCHORS, conditions, read_group, raw_evidence, reach, post, why)

FILES = [*SCRIPTS,Path(__file__),HERE/"dino_stages.py",EXP/"replay_dino.py",EXP.parent/"015/detector_extras.py"]
TITLES = {"class_not_in_query":"対象語なし","no_raw_overlap":"全生枠で重なり不足",
          "no_overlap_in_class_group":"対象語群に位置候補なし","score_at_most_020":"得点0.20以下",
          "score_020_to_030":"得点0.20超〜0.30以下","blank":"復号がすべて空",
          "not_single_vocabulary_entry":"単一の登録語に絞れず","only_other_labels":"他の種類だけが残る",
          "nms":"同名枠抑制","cap":"12件上限","one_to_one_competition":"1対1の競合","assigned":"対応"}
PLAN = dict(group_names=TAGS,queries=base.VOCAB,variants=conditions(),threshold=.50,source_conditions=ANCHORS,
            scope="Exploratory CPU replay of stored outputs. No prompt rewrites or new model calls.",
            attribution="first empty witness set, then one-to-one assignment, visible objects only")


def rows_from_archive(arc, ident, source):
    tid = "R2-D/"+ident
    upstream = arc.tasks[tid]["parent_task_ids"]
    require(upstream==[f"D/{ident}/{q}" for q in range(len(TAGS))], "wrong prompt order")
    outputs, evidence = [], []
    for qi, parent in enumerate(upstream):
        req, out, ref, _ = arc.evidence(parent)
        require(req["image_sha256"]==source["sha256"]==out["image_sha256"] and
                out["query"]==req["query"]==base.VOCAB[qi],"query/image mismatch")
        file=(arc.folder/ref).parent/"raw.npz"
        group=read_group(file,out,qi)
        outputs.append(group)
        evidence.append(dict(task=parent,ref=ref,raw_sha256=out["raw_sha256"],raw_rows=len(group["points"]),
             exported=len(group["parsed"]),max_score_error=group["max_score_error"],
             max_pixel_error=group["max_pixel_error"],spans=[{k:v[k] for k in ("word","category","tokens","start","stop")}
                                                          for v in group["spans"]]))
    return outputs, evidence


def controls(arc, ident, groups, official):
    states, traces = {}, {}
    for cfg in PLAN["variants"]:
        name=cfg["name"]
        trial=post(groups,cfg)
        states[name]=trial
        if name in official:
            expected = official[name]
            require([{k:n[k] for k in ("raw_index","bbox","score","label","id")} for n in expected["nodes"]]
                    ==trial["nodes"],"raw replay drift "+name+" "+ident)
            tid = name+"/"+ident
            _,obj,_,_ = arc.evidence(tid)
            registered = obj["trace"]
            require(len(registered)==len(trial["pre"]), "wrong trace length")
            events = []
            for node,t in zip(trial["pre"],registered,strict=True):
                e=trial["trace"][tuple(node["raw_index"])]
                require(e["target"]==t["match"] and e["overlap"]==t["iou"]
                        and e.get("id")==t.get("new_id") and (e["state"]=="kept")==t["kept"],
                        "different NMS target/order")
                events.append(dict(node,**e))
            traces[name]=events
    return states,traces


def buckets(obj, visible):
    yield "all"
    yield obj["role"]
    yield "category/"+obj["category"]
    if obj["id"]=="focus":
        yield "focus"
    if sum(o["category"]==obj["category"] for o in visible)>1:
        yield "same_category"
    yield "pixels/"+("1-63" if obj["pixels"]<64 else "64-1023" if obj["pixels"]<1024 else "1024+")


def peaks(raw):
    spans = [s for group in raw["groups"] for s in group["terms"]]
    hits = [s for s in spans if "peak_any" in s]
    if not spans:
        return dict(status="absent")
    if not hits:
        return dict(status="no_overlap")
    high=max(hits,key=lambda x:x["peak_any"])
    return dict(status="observed", any=high["peak_any"], complete=max(s["peak_all"] for s in hits),
                term=high["word"], row=high["row"], original_score=high["box_score"])


def evaluate(scope):
    frames,specs=catalog()
    arcs, configs=open_runs(frames,scope)
    selected, receipts, raw_stats, frame_records, targets = {}, {}, [], [], []
    totals=defaultdict(Counter)
    losses=defaultdict(lambda:defaultdict(Counter))
    item_losses, lexical = Counter(), Counter()
    seen=Counter()
    conditions_by_name={c["name"]:c for c in PLAN["variants"]}
    for ident,arc in sorted(arcs.items()):
        unit=sample(frames[ident],specs[ident])
        source=unit["source"]
        receipts[ident]=unit["receipt_sha256"]
        official={}
        for c in ANCHORS:
            row, sig=prediction(arc,unit,c)
            require(row is not None and row["outcome"]=="ok","need successful detector row "+c+"/"+ident)
            selected[row["task_id"]]=sig
            official[c]=row
        groups,evidence=rows_from_archive(arc,ident,source)
        raw_stats.extend(evidence)
        trials,traces=controls(arc,ident,groups,official)
        visible=[g for g in unit["objects"].values() if g["pixels"]]
        seen.update(inventory=len(unit["objects"]),visible=len(visible),
                    zero=len(unit["objects"])-len(visible))
        matched={name:reach(r["nodes"],visible) for name,r in trials.items()}
        # IDs in all conditions are assigned without truth. Only the following comparisons use the inventory.
        summaries={}
        for name,trial in trials.items():
            positions=matched[name]["assigned"]
            typed=matched[name]["typed"]
            ground=matched["R2-D"]["assigned"]
            count=Counter(trial["stats"])
            count.update(assigned=len(positions),typed=len(typed),added=len(positions-ground),
                         lost=len(ground-positions),frames=1)
            for group in ("item","container","focus","furniture","area"):
                ids = {g["id"] for g in visible if (g["id"]=="focus" if group=="focus" else g["role"]==group)}
                count.update({group+"_visible":len(ids),group+"_assigned":len(ids&positions),
                       group+"_typed":len(ids&typed),group+"_added":len(ids&(positions-ground)),
                       group+"_lost":len(ids&(ground-positions))})
            totals[name].update(count)
            summaries[name]=dict(stats=count,assigned=sorted(positions),typed=sorted(typed),
                selected=matched[name]["raw_matches"],selected_typed=matched[name]["typed_matches"])
        frame_records.append(dict(meta=unit["meta"],source_run=arc.name,queries=evidence,stages=traces,
                                  counts=summaries,hidden=[k for k,g in unit["objects"].items() if not g["pixels"]]))
        for obj in visible:
            raw=raw_evidence(groups,obj)
            peak=peaks(raw)
            losses_by_condition={}
            groups_for_count=list(buckets(obj,visible))
            for name in ANCHORS:
                modes={}
                for label,semantic in (("position",False),("category",True)):
                    reason=why(obj,raw,trials[name],matched[name],conditions_by_name[name],semantic)
                    lookup=matched[name]["typed" if semantic else "assigned"]
                    require((reason=="assigned")== (obj["id"] in lookup),"unaccounted candidate "+ident)
                    modes[label]=reason
                    for group in groups_for_count:
                        losses[name+"/"+label][group][reason]+=1
                losses_by_condition[name]=modes
            for bucket in groups_for_count:
                tokens=losses["tokens"][bucket]
                tokens[peak["status"]]+=1
                if peak["status"]=="observed":
                    for cutoff in (.15,.20,.25,.30,.35):
                        for kind in ("any","complete"):
                            tokens[kind+f"_above_{cutoff:.2f}"]+=int(peak[kind]>cutoff)
            candidates=[]
            for v in raw["candidates"]:
                key=(v["q"],v["index"])
                if v["exported"]:
                    candidates.append(dict(v,progress={name:trials[name]["trace"].get(key,
                        dict(state=trials[name]["reasons"].get(key,"below_score"))) for name in ANCHORS}))
            if obj["role"]=="item":
                reason=losses_by_condition["R2-D"]["position"]
                if reason!="assigned":
                    item_losses[obj["category"]+"/"+reason]+=1
                if reason in ("blank","not_single_vocabulary_entry"):
                    names=sorted({x["decoded"]["0.25"] or "(blank)" for x in candidates if x["score"]>.30})
                    lexical[obj["category"]+" / "+" + ".join(names)]+=1
            targets.append(dict(meta=unit["meta"], id=obj["id"],category=obj["category"],name=obj["name"],
                role=obj["role"],pixels=obj["pixels"],bbox=obj["bbox"],stages=losses_by_condition,
                evidence=raw["groups"],peak=peak,eligible_exported=candidates,
                assigned_labels={m:z["raw_matches"][obj["id"]]["label"] for m,z in matched.items()
                                 if obj["id"] in z["raw_matches"]},
                reached=[m for m,z in matched.items() if obj["id"] in z["assigned"]],
                reached_typed=[m for m,z in matched.items() if obj["id"] in z["typed"]]))
        # Suppressed/retained raw arrays are inspected on a per-image basis and never retained in aggregate.
        for p in arc.tasks["R2-D/"+ident]["parent_task_ids"]:
            arc.verified.pop(p,None)
    require(len(targets)==seen["visible"] and len(raw_stats)==5*len(arcs), "scope incomplete")
    for name in ANCHORS:
        for method,field in (("position","assigned"),("category","typed")):
            z=losses[name+"/"+method]["all"]
            require(sum(z.values())==len(targets) and z["assigned"]==totals[name][field],"accounting")
    raw_summary = dict(count=len(raw_stats),rows=sum(e["raw_rows"] for e in raw_stats),
                       exported=sum(e["exported"] for e in raw_stats),
                       max_score_error=max(e["max_score_error"] for e in raw_stats),
                       max_pixel_error=max(e["max_pixel_error"] for e in raw_stats))
    return dict(scope=scope, frames=len(arcs), manifest=PLAN, inventory=seen, source=configs, selected=selected,
        references=receipts, scripts={p.relative_to(ROOT).as_posix():sha(p) for p in FILES},
        packages={p:version(p) for p in ("numpy","scipy")}, raw=raw_summary, totals=dict(totals),
        item_loss_classes=item_losses,item_excluded_phrases=lexical,
        breakdown={k:dict(v) for k,v in losses.items()}), frame_records, targets


def tsv(targets):
    stream=io.StringIO()
    output=csv.writer(stream,delimiter="\t",lineterminator="\n")
    output.writerow(["frame","phase","view","physical_id","category","item","pixels",
        "R2-D_position","R2-D_category","R2-low_position","R2-low_category","R2-cap12_position","R2-cap12_category",
        "best_group_score","strongest_target_term","strongest_target_token","all_pieces_minimum_best",
        "decoded_gt030_text025","R2-D_label","box30_text35_label","box30_phrase25_label",
        "matched_position","matched_type"])
    for t in targets:
        if t["role"]!="item":
            continue
        m=t["meta"]
        peak=t["peak"]
        output.writerow([m["id"],m["phase"],m["view"],m["clip_id"]+"/"+t["id"],t["category"],t["name"],t["pixels"],
            *[TITLES[t["stages"][condition][mode]] for condition in ANCHORS for mode in ("position","category")],
            max((x["best_score"] for x in t["evidence"] if x["best_score"] is not None),default=None),
            peak.get("term"),peak.get("any"),peak.get("complete"),
            " | ".join(x["decoded"]["0.25"] or "(blank)" for x in t["eligible_exported"] if x["score"]>.30),
            *[t["assigned_labels"].get(k) for k in ("R2-D","box30-text35","box30-phrase25")],
            ",".join(t["reached"]),",".join(t["reached_typed"])])
    return stream.getvalue().encode()


def markdown(out):
    raw,counts=out["raw"],out["inventory"]
    text=["# DINOの候補が残る段階", "",
        f"開発用3D {out['frames']}枚。{raw['count']}個のraw.npzの全{raw['rows']:,}枠を確認した。"
        f"得点0.20超で復号済みの行は{raw['exported']:,}件。可視の延べ{counts['visible']:,}物体コマを対象にし、"
        f"0画素の{counts['zero']:,}件は見逃しの分母に含めなかった。", "",
        "通常・低閾値・上限12の3条件で、元の採択順、枠、得点、復号名、抑制先を全件照合した。"
        f"生配列からの最大差は得点{raw['max_score_error']:.3g}、座標{raw['max_pixel_error']:.3g}画素。", "",
        "## 物品に位置候補・種類候補が残らなくなった段階", "",
        "可視の物品を位置だけの条件と、正しい種類も要求する条件で別々に数えた。"
        "各列で最初に候補がなくなった段階だけに計上する。", "",
        "|段階|通常位置|低閾値位置|12件位置|通常種類|低閾値種類|12件種類|",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for key, title in TITLES.items():
        text.append("|"+title+"|"+"|".join(str(out["breakdown"][n+"/"+method]["item"][key])
                                    for method in ("position","category") for n in ANCHORS)+"|")
    text+=["","## 通常位置の脱落内訳","","|物品|段階|物体コマ数|","|---|---|---:|"]
    for key,count in sorted(out["item_loss_classes"].items()):
        label,reason=key.split("/",1)
        text.append(f"|{label}|{TITLES[reason]}|{count}|")
    if out["item_excluded_phrases"]:
        text+=["", "単一の登録語が残らなかった物品で、得点0.30超の候補が出した文字列を物体コマ単位でまとめた。"
              "上位10組を示す。", ""]
        for key,n in out["item_excluded_phrases"].most_common(10):
            text.append(f"- {key}　{n}件")
    text+=["", "## 種類別", "", "|対象|可視|通常位置|通常種類|低閾値位置|低閾値種類|12件位置|対象語群で位置到達|対象の全トークンが0.25超|",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label in sorted(out["breakdown"]["R2-D/position"]):
        if label not in ("item","focus","container","furniture","area") and not label.startswith("category/"):
            continue
        values=[out["breakdown"][n+"/"+m][label] for n,m in
            (("R2-D","position"),("R2-D","category"),("R2-low","position"),("R2-low","category"),("R2-cap12","position"))]
        token=out["breakdown"]["tokens"][label]
        text.append("|"+label+"|"+"|".join(map(str,[sum(values[0].values()),*[x["assigned"] for x in values],
                               token["observed"],token["complete_above_0.25"]]))+"|")
    text+=["", "## 候補行の処理と条件差", "",
           "|処理|得点通過|空|語彙外・連結|同名抑制|上限|採用|位置|種類|物品位置|物品種類|通常比で物品追加|通常比で物品消失|",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name,stats in out["totals"].items():
        text.append("|"+name+"|"+"|".join(str(stats[k]) for k in
            ("score_pass","empty","out_of_list","nms","cap","kept","assigned","typed","item_assigned",
             "item_typed","item_added","item_lost"))+"|")
    text+=["", "物品の内訳には家具・収納箱・部屋を含めない。種類別の表はそれらも併記する。"
        "注目物は物品の一部。対象語群の位置到達は得点閾値前で、正しい名前での認識を意味しない。"
        "種類対応は種類一致を要件に独立して一対一対応させた値である。", "",
        "語彙群の単独・除外は、既存の5回の出力を組み直した診断。プロンプトを変更したときの効果は分からない。"
        "0.20以下は位置とトークン得点だけを調べ、復号語は補わない。phrase25は最初の6枚で複数語の連結を観測後に加えた探索で、"
        "各登録語の最も低いトークン得点を比較し、最も高い語が0.25超ならその語を1件採用する。", "",
        "[物品ごとの脱落理由](items.tsv)　[全件集計](summary.json)　[処理前後の候補と抑制先](frames.jsonl.gz)　"
        "[物体別の生得点・根拠](targets.jsonl.gz)", ""]
    return "\n".join(text)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope",choices=SCOPES)
    dest=p.add_mutually_exclusive_group()
    dest.add_argument("--save")
    dest.add_argument("--check")
    args=p.parse_args()
    tag=args.save or args.check
    if tag:
        require(re.fullmatch("[A-Za-z0-9_-]{1,60}",tag),"unsafe tag")
        folder=HERE/"reports"/tag
    if args.check:
        require(not args.scope,"replay saved scope")
        scope=read(folder/"summary.json")["scope"]
    else:
        scope=args.scope or "pilot"
    out,frames,targets=evaluate(scope)
    report=markdown(out)
    print(report)
    if not tag:
        return
    files={"REPORT.md":report.encode(),"items.tsv":tsv(targets)}
    for key,records in (("frames",frames),("targets",targets)):
        files[key+".jsonl.gz"]=gzip.compress(lines(records),compresslevel=6,mtime=0)
    out["sha256"]={k:digest(v) for k,v in files.items()}
    files["summary.json"]=packed(out)+b"\n"
    if args.check:
        require(all(sha(folder/k)==digest(v) for k,v in files.items()), "verification mismatch")
        print("Verified",len(files),"files")
    else:
        folder.mkdir(parents=True,exist_ok=False)
        for key,data in files.items():
            write(folder/key,data)


if __name__ == "__main__":
    main()
