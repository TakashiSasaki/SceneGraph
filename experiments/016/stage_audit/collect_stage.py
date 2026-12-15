"""CPU-only C01 comparison. Execute after verify has finished for both staged runs of the same dataset."""
import argparse
from collections import Counter
from replay import HERE,EXP,ROOT,require,sha,digest,lines,read,packed,s,WRAPPER
from observations import prepare,base_cases
from scales import render_score,tum_score,compressed,state_summary


def preserve(dest,files,save):
    require(dest.resolve()==dest and dest.is_relative_to(HERE),"wrong destination")
    for name,body in files.items():
        path = dest/name
        require(path.resolve()==path and path.parent==dest,"unexpected file")
        if save and not path.exists():
            dest.mkdir(exist_ok=True,parents=True)
            with path.open("xb") as fh:
                fh.write(body)
        require(path.is_file() and path.read_bytes()==body,"missing or changed "+str(path))


def recipe():
    code = [HERE/n for n in ("collect_stage.py","replay.py","observations.py","scales.py")]
    code += [EXP/n for n in ("bridge.py","history.py","frames.py","evaluate.py","measure.py","local_compare/records.py",
                            "render3d_eval/variants.py","render3d_eval/reference.py","render3d_eval/audit.py",
                            "render3d_eval/scoring.py","render_variants.py","extended.py","model_inputs.py")]
    code += [*s.SCRIPTS,WRAPPER,EXP.parent/"015/isolation/replay.py"]
    return {p.relative_to(ROOT).as_posix():sha(p) for p in code}


def markdown(dataset,report):
    summary = report["results"]
    labels = {"single_vlm":"VLM単独","vlm_dino":"VLM＋DINO","single_dino":"DINO単独","vlm_ocr":"VLM＋OCR"}
    source = "3D合成 r22" if dataset=="render" else "TUM"
    out = [f"# {source} の段階別比較","",
           "開発用6枚。正常な空配列を成功に含め、未完の段階に残った候補を除外する。"
           "共通の提案を全景と局所で再利用しているため、行を合計しない。",""]
    out += ["|実行|内部タスク|自由語|DINO要求|DINO再利用|確認呼出|再確認呼出|",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for name,run in report["proof"]["runs"].items():
        stats = run["executed"]
        n = lambda k: stats.get(k,{}).get("logical",0)
        out += [f'|{name}|{sum(run["selected"].values())}|{run["names"]}|{n("grounding")}|'
                f'{stats.get("grounding",{}).get("used_cache",0)}|{n("relationships")}|{n("review")}|']
    out += ["","自由語数は画像ごとの重複除去後の和。DINO要求には区画別・上限後の分割・再利用を含む。"
            "確認はR1とR5、再確認はR1だけで実行する。",""]
    for name,run in report["proof"]["runs"].items():
        check = run["executed"]["objects"]["legacy_diagnostic"]
        out += [f'{name} の正常な物体列挙 {check["valid_v2"]} 件のうち、'
                f'旧015の規則では {check["would_reject_015"]} 件（計 {check["items"]} 枠）が除外される。'
                '同じJSONへの規則の適用であり、旧モデル実行の成績ではない。',""]
    if dataset=="render":
        out += ["位置は可視矩形と IoU 0.50 以上で1対1。位置の分母は正常に出力された画面にある可視対象。"
                "全可視数には失敗した画面も含める。名称・コード・辺は位置を合わせた後に数える。","",
                "|方法|条件|成功 /6|成功空|除外した途中枠|採用枠|位置 / 対象|全可視|物品位置|名称|コード|辺|",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    else:
        out += ["各クリップ1コマを別々に扱う。正解がないため、I4の60問で候補を返した数と先頭に経路がある数を示す。"
                "場所の正確さや時間をまたぐ追跡は確認できない。","",
                "|方法|条件|成功 /6|成功空|除外した途中枠|採用枠|辺|I4候補 /60|経路 /60|",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c,v in report["states"].items():
        if v["level"]=="reading":
            continue
        g = summary["groups"][c]
        values = [labels[v["method"]],c,v["outcomes"]["ok"],v["empty_ok"],v["excluded_partial"],v["nodes"]]
        if dataset=="render":
            a = g["groups"]["all"]
            cap = g["capabilities"]
            values += [f'{a["matched"]}/{a["eligible"]}',a["visible"],g["groups"]["item"]["matched"],
                       a["named"],a["code_exact"] if cap["linked_code"] else "対象外",
                       a["edge_correct"] if cap["direct_relationship"] else "対象外"]
        else:
            q = g["search"]["I4"]
            values += [v["edges"],q["candidate_returned"],q["candidate_with_parent"]]
        out.append("|"+"|".join(map(str,values))+"|")
    out += ["","## 文字領域","",
            "物体検出と検索の集計に文字の矩形を入れない。3Dの場合だけ、完全な文字が一致し、"
            "文字領域の中心が対象の可視マスク上にある個体を画像ごとに数える。","",
            "|方法|条件|成功 /6|文字領域|部分読取|文字あり|一致個体 / 可視コード付き個体|",
            "|---|---|---:|---:|---:|---:|---:|"]
    for c,v in report["states"].items():
        if v["level"]!="reading":
            continue
        n = summary.get("readings",{}).get(c)
        exact = f'{n["distinct_center_hits"]}/{n["visible_coded"]}' if n is not None else "正解なし"
        out.append(f'|{labels[v["method"]]}|{c}|{v["outcomes"]["ok"]}|{v["nodes"]}|'
                   f'{v["partial_text"]}|{v["with_text"]}|{exact}|')
    out += ["","[比較と対応ID](summary.json) ｜ [段階別の候補](frames.jsonl) ｜ "
            "[実行記録](tasks.jsonl.gz) ｜ [採点規則](../../README.md)",""]
    return "\n".join(out).encode()


def run(dataset,save=False,controls=False):
    if controls:
        require(not save,"controls are read-only")
        _,rows,pins = base_cases(dataset)
        summary,_ = render_score(rows,pins) if dataset=="render" else tum_score(rows)
        print("verified baseline",dataset,len(rows),len(summary["groups"]))
        return
    dest = HERE/"reports"/dataset
    rows,details,events,proof = prepare(dataset)
    for name,data in proof["runs"].items():
        data["names"] = sum(len(f["names"]) for f in details if f["run"]==name)
    before = {"observations.jsonl.gz":compressed(rows),"frames.jsonl":lines(details),"tasks.jsonl.gz":compressed(events)}
    seal = dict(dataset=dataset,proof=proof,states=state_summary(rows),files={k:digest(v) for k,v in before.items()},
                code=recipe(),scope="Exploratory pilot. Exclude incomplete chains from accepted results.")
    before["audit.json"] = packed(seal)+b"\n"
    preserve(dest,before,save)
    results,after = render_score(rows,proof["baselines"]) if dataset=="render" else tum_score(rows)
    summary = dict(seal,results=results,audit=digest(before["audit.json"]),details={k:digest(v) for k,v in after.items()})
    after.update({"summary.json":packed(summary)+b"\n","REPORT.md":markdown(dataset,summary)})
    preserve(dest,after,save)
    require(set(p.name for p in dest.iterdir())==set(before)|set(after),"extra report files")
    print("checked",dataset,len(rows),"rows",len(events),"tasks",digest(after["summary.json"]))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=("render","tum"))
    group = p.add_mutually_exclusive_group()
    group.add_argument("--save",action="store_true")
    group.add_argument("--controls",action="store_true")
    a=p.parse_args()
    run(a.dataset,a.save,a.controls)
