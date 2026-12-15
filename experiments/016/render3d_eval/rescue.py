"""Post-hoc R1 decoding diagnostics. Neither mode repairs the canonical model outputs."""
import argparse
from collections import Counter
import gzip
import re

from reference import HERE, EXP, ROOT, base, catalog, digest, lines, packed, read, require, sample, sha, write
from scoring import score, norm
from audit import SCOPES, SCRIPTS, open_runs, paired, prediction, summarize

def rectangle(model, coords):
    """Accept only the original integer range and order. No clipping, sorting or inferred labels."""
    if not isinstance(coords, list) or len(coords) != 4 or not all(type(x) is int and 0<=x<=1000 for x in coords):
        return None
    a,b,c,d = coords
    if a >= c or b >= d:
        return None
    return [v / 1000 for v in (coords if model == "Q" else (b,a,d,c))]


def decode(model, data):
    require(model in ("Q", "G") and isinstance(data,dict) and isinstance(data.get("nodes"),list)
            and isinstance(data.get("edges"),list), "malformed whole response")
    raw = data["nodes"]
    keys = Counter(n["id"] for n in raw if isinstance(n,dict) and isinstance(n.get("id"),str))
    dropped, removed, kept, geometry = [], [], [], []
    for idx, n in enumerate(raw):
        reasons = []
        if not isinstance(n, dict):
            dropped.append(dict(index=idx,reasons=["malformed"]))
            continue
        box = rectangle(model,n.get("bbox"))
        if box is None:
            reasons.append("invalid_bbox")
        else:
            # Anonymous rows use placeholders only to satisfy the geometric scoring schema.
            geometry.append(dict(id=f"box{idx}",bbox=box,label="",kind="unknown",text=""))
        key = n.get("id")
        if not isinstance(key,str) or key not in base.NAMES:
            reasons.append("invalid_id")
        elif keys[key] != 1:
            reasons.append("duplicate_id")
        if not isinstance(n.get("label"),str) or not n["label"].strip():
            reasons.append("empty_label")
        if n.get("kind") not in base.KINDS:
            reasons.append("invalid_kind")
        if not all(isinstance(n.get(tag),str) for tag in ("color","text")):
            reasons.append("invalid_attribute")
        if reasons:
            dropped.append(dict(index=idx,id=key,reasons=reasons))
        else:
            kept.append(dict(n,bbox=box))
    ids = {n["id"] for n in kept}
    edges, used = [], set()
    for idx, e in enumerate(data["edges"]):
        a,p,b = [e.get(k) if isinstance(e,dict) else None for k in ("subject_id","predicate","object_id")]
        if not all(isinstance(x,str) for x in (a,p,b)):
            reason = "malformed"
        elif a not in ids or b not in ids:
            reason = "missing_or_removed_node"
        elif a == b:
            reason = "self"
        elif p not in base.PRED:
            reason = "predicate"
        elif (a,p,b) in used:
            reason = "duplicate"
        else:
            edges.append(e)
            used.add((a,p,b))
            continue
        removed.append(dict(index=idx,reason=reason,edge=e))
    require(len(kept)+len(dropped)==len(raw) and len(edges)+len(removed)==len(data["edges"]), "unaccounted rows")
    stats = Counter(nodes=len(raw), edges=len(data["edges"]), kept=len(kept), boxes=len(geometry),
        ident_conflicts=sum(n>1 for n in keys.values()), removed_nodes=len(dropped), kept_edges=len(edges),
        removed_edges=len(removed), empty_after_discard=int(not kept),
        label_equals_text=sum(bool(norm(n["text"])) and norm(n["text"]) == norm(n["label"]) for n in kept))
    stats.update("node_" + reason for r in dropped for reason in r["reasons"])
    stats.update("edge_" + r["reason"] for r in removed)
    return dict(discard=dict(nodes=kept,edges=edges),boxes=dict(nodes=geometry,edges=[]),
                removed_nodes=dropped,removed_edges=removed,stats=stats)


def salvage(src, frame, model, raw_pred):
    if raw_pred["outcome"] not in ("invalid","ok"):
        return None
    req, obj, _, _ = src.evidence(raw_pred["task_id"])
    require(req == base.graph_request(model,src.raw(frame["meta"]["id"])) and obj.get("response_sha256"),
            "wrong raw R1 prompt or response")
    if obj.get("finish_reason") != "stop" or not isinstance(obj.get("data"),dict):
        return None
    data = obj["data"]
    if not all(isinstance(data.get(k),list) for k in ("nodes","edges")):
        return None
    result = decode(model,data)
    if raw_pred["outcome"] == "ok":
        require(result["discard"] == {k:raw_pred[k] for k in ("nodes","edges")}, "valid row changed")
    return result


def diagnose(scope, models, snapshot=None):
    require(len(set(models)) == len(models), "duplicate model")
    frames, specs = catalog()
    arcs, config = open_runs(frames, scope)
    results, logs, receipts, fingerprints = {}, [], {}, {}
    for m in models:
        comparisons = {key:[] for key in ("strict","discard","boxes","D")}
        source, code_errors, extra_roles = Counter(), Counter(), Counter()
        recovery = Counter()
        for k in sorted(arcs):
            unit = sample(frames[k],specs[k])
            receipts[k] = unit["receipt_sha256"]
            orig, fp = prediction(arcs[k],unit,"R1-"+m,snapshot)
            det, dp = prediction(arcs[k],unit,"R2-D",snapshot)
            require(orig is not None and det is not None, "wait for R1 and D rows")
            fingerprints.update({orig["task_id"]:fp,det["task_id"]:dp})
            source[orig["outcome"]] += 1
            recovered = salvage(arcs[k],unit,m,orig)
            detail = dict(meta=frames[k], model=m, run=arcs[k].name, source_outcome=orig["outcome"],
                          source_ref=orig["source_ref"], task=orig["task_id"], derived=recovered, scores={})
            if recovered:
                recovery.update(recovered["stats"])
                recovery["parsed"] += 1
                recovery["from_invalid"] += int(orig["outcome"] == "invalid")
            for key, batch in comparisons.items():
                if key == "strict":
                    p = orig
                elif key == "D":
                    p = det
                elif recovered is not None:
                    p = dict(condition="diagnostic-"+m+"-"+key,outcome="ok",**recovered[key])
                else:
                    p = dict(condition="diagnostic-"+m+"-"+key,outcome="unsupported",nodes=[],edges=[])
                val = score(unit,p)
                val.update(meta=frames[k],condition=p["condition"])
                detail["scores"][key] = val
                batch.append(val)
            scores = detail["scores"]
            for x,y,z in zip(*(scores[k]["details"] for k in ("discard","boxes","D")),strict=True):
                if x["prediction"] and x["code"] and not x.get("code_correct"):
                    code_errors[x["code"] + " → " + x["text"]] += 1
                if y["eligible"] and z["eligible"] and y["prediction"] and not z["prediction"]:
                    extra_roles[y["role"]] += 1
            logs.append(detail)
        metrics = {k:summarize(v) for k,v in comparisons.items()}
        metrics["boxes"]["capabilities"].update(linked_code=False,direct_relationship=False,category=False)
        results[m] = dict(original=source, diagnostic=recovery, metrics=metrics, paired=paired(comparisons),
                          code_errors=code_errors, extra_position_types=extra_roles)
    if snapshot is not None:
        require(snapshot == fingerprints, "different selected evidence")
    summary = dict(scope=scope,models=models,recipe={p.relative_to(ROOT).as_posix():sha(p) for p in
            [*SCRIPTS,HERE/"rescue.py"]},design="post-hoc, never used in strict scoring",config=config,
            selected=fingerprints,receipts=receipts,results=results)
    return summary, logs


def markdown(summary):
    text = ["# R1　不正な応答の事後診断", "",
        "元の認識結果と終了状態は変更しない。正常に生成終了し、JSON全体を読めた場合だけ、"
        "不備のあるノードを除く処理と、座標だけを保全する処理を別々に試した。"
        "文字列から種類は補わない。打切り応答の一部だけを抽出する処理は含まない。", ""]
    for m, r in summary["results"].items():
        o = r["original"]
        d = r["diagnostic"]
        text += [f"## {'Gemma' if m=='G' else 'Qwen'}", "",
            f"元の状態は成功{o['ok']}、不正{o['invalid']}、打切り{o['truncated']}。"
            f"診断対象は{d['parsed']}画像で、うち{d['from_invalid']}画像が不正終了。", "",
            f"生の{d['nodes']}候補中、空の名称は{d['node_empty_label']}件。ID重複は{d['ident_conflicts']}組。"
            f"残した{d['kept']}候補中{d['label_equals_text']}件で label と text が同じ非空文字列だった。"
            f"全ノードを除いた画像は{d['empty_after_discard']}枚。", "",
            f"生の{d['edges']}辺中、端点がない辺を{d['edge_missing_or_removed_node']}件、"
            f"自己参照を{d['edge_self']}件除き、合計{d['kept_edges']}辺を残した。", "",
            "|処理|診断可能画像|可視枠|候補枠|位置対応|物品位置|注目物位置|種類一致|種別一致|コード一致|直接辺一致|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for mode, label in (("strict","元の判定"),("discard","不備のあるノードを除外"),("boxes","座標のみ"),("D","R2-D参考")):
            z = r["metrics"][mode]
            a = z["groups"]["all"]
            count = z["outcomes"]["ok"]
            fields = [a["eligible"],z["counts"]["predictions"],a["matched"],
                      z["groups"]["item"]["matched"],z["groups"]["focus"]["matched"],
                      a["named"],a["kind"],a["code_exact"],a["edge_correct"]]
            values = [str(v) if count and (mode!="boxes" or i<5) and (mode!="D" or i<7) else "—"
                      for i,v in enumerate(fields)]
            text.append(f"|{label}|{count}|" + "|".join(values) + "|")
        text += ["", "|同じ画像・同じ真値での比較|共通画像|両方対応|左だけ|右だけ|両方未対応|",
                 "|---|---:|---:|---:|---:|---:|"]
        for key,label in (("discard/boxes","除外／座標のみ"),("discard/D","除外／D"),("boxes/D","座標のみ／D")):
            diff = r["paired"][key]
            frames = diff["outcomes"]["ok/ok"]
            values = [str(diff["position"][k]) if frames else "—" for k in ("both","left","right","neither")]
            text.append(f"|{label}|{frames}|"+"|".join(values)+"|")
        text.append("")
        q = r["metrics"]["discard"]["groups"]["all"]
        if d["kept"]:
            text.extend([f"除外後に位置が合ったコード付き候補は{q['coded_matched']}件、うちコード一致は"
                f"{q['code_exact']}件。正解の直接親と子の両方に位置が合った組は{q['endpoints_matched']}件。"
                f"複数の親を同時に挙げた子は{q['conflicting']}件。", ""])
        if r["extra_position_types"]:
            text.extend(["Dが外し、座標のみで対応した真値の内訳は" + "、".join(
                f"{kind} {count}件" for kind,count in r["extra_position_types"].items())+"。", ""])
    text += ["位置は可視領域の外接矩形とIoU 0.50以上で1対1対応。"
             "除外後の空配列は診断対象に残す。座標のみでは、元の整数座標の範囲と大小関係を検査し、"
             "Gemmaは縦横順から横縦順に変換する。全ての属性と辺を捨てるため名称・コード・親の列は対象外。"
             "R2-Dは別の検出結果で、比較欄では診断対象と同じ画像だけを使った。", "",
             "[集計](summary.json)　[採否理由・原応答参照・個別照合](diagnostics.jsonl.gz)", ""]
    return "\n".join(text)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope",choices=SCOPES)
    p.add_argument("--models",nargs="+",choices=("Q","G"))
    action = p.add_mutually_exclusive_group()
    action.add_argument("--save")
    action.add_argument("--check")
    a = p.parse_args()
    tag = a.save or a.check
    if tag:
        require(re.fullmatch("[A-Za-z0-9_-]{1,60}",tag), "unsafe name")
        folder = HERE / "reports" / tag
    if a.check:
        require(not a.scope and not a.models,"replay uses stored sources")
        prior = read(folder / "summary.json")
        out, records = diagnose(prior["scope"],prior["models"],prior["selected"])
    else:
        out, records = diagnose(a.scope or "pilot",a.models or ["G","Q"])
    report = markdown(out)
    print(report)
    if not tag:
        return
    files = {"REPORT.md":report.encode(),"diagnostics.jsonl.gz":gzip.compress(lines(records),compresslevel=6,mtime=0)}
    out["sha256"] = {k:digest(v) for k,v in files.items()}
    files["summary.json"] = packed(out)+b"\n"
    if a.check:
        require(all(sha(folder/k)==digest(v) for k,v in files.items()),"reproduction mismatch")
        print("Verified",len(files),"files")
    else:
        folder.mkdir(parents=True,exist_ok=False)
        for k,data in files.items():
            write(folder/k,data)


if __name__ == "__main__":
    main()
