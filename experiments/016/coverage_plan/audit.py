"""Reconcile 016's 501 design rows with partial run records. Never import an experiment worker."""
import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import re

from collect import HERE,EXP,PROJECT,check,collect,digest,load,packed,tab


def ledger():
    rows = tab(EXP/"conditions.tsv")
    seen = set()
    for row in rows:
        uid = row["condition_id"]
        check(uid=="/".join(row[k] for k in ("split","stage","keyframes","recognition","variant","index","ranker"))
              and uid not in seen,"bad or repeated condition id "+uid)
        seen.add(uid)
    check(Counter(r["split"] for r in rows)=={"development":270,"independent":231},
          "new condition inventory needs mapping")
    return rows


def labels(r):
    variant = r["variant"]
    model = variant[0]
    group = r["recognition"]
    if group=="-":
        return ["R0-ocr-native"]
    if group=="R0":
        return ["R0-"+model]
    if group=="R1":
        if "staged" in variant:
            views = [variant.split("-")[-1]] if r["stage"]=="record" else ["global","local"]
            return [f"R1-{model}-staged-{view}" for view in views]
        return ["R1-"+model]
    if group=="R2":
        return ["R2-geo" if "geometry" in variant else "R2-D"]
    if group in ("R3","R4"):
        m = variant[2] if group=="R3" else model
        return [group+"-"+m+("-local" if variant.endswith("-local") else "")]
    if group=="R5":
        return [f"R5-{model}-D-{model}-global"]
    if group=="R6":
        return ["R6-"+("withD" if "+D" in variant else "noD")+"-"+m for m in "QG"]
    raise ValueError(group)


def capability(row):
    """Route, limitation and next action. This never infers successful execution from a script name."""
    stage,v,k,g = (row[x] for x in ("stage","variant","keyframes","recognition"))
    if stage=="frames":
        return ("frames.py","CLI","C07")
    if stage=="record":
        driver = "staged.py" if "staged" in v or g=="R5" else "recognition.py"
        if g in ("R3","R4") and v.endswith("-local"):
            return ("-","未接続","A05")
        if k!="K2":
            return (driver,"入力限定","A02")
        if g=="R6":
            return (driver,"合意の集計なし","A04")
        return (driver,"CLI","C01" if driver=="staged.py" else "C06")
    if stage=="search":
        if row["index"]=="I5":
            return ("requery.py","R2起点のみ" if g=="R2" else "当該起点なし","C03")
        if row["ranker"]!="lexical":
            return ("rerank.py","公開静止画のみ","A14")
        return ("process_predictions.py","候補集計","A13")
    if stage=="query-time":
        return ("requery.py","TUM・Egoのみ","C03")
    if stage=="scope":
        if v in ("local","subdivide1","subdivide2"):
            return ("staged.py","一部方式","C02")
        return ("extended.py" if v=="tile" else "recognition.py","CLI","C02")
    if stage=="reading":
        if v=="rotate90":
            return ("ocr.py","OCRのみ","A06")
        return ("ocr.py" if v=="ocr" else "staged.py","CLI","C01" if v!="ocr" else "C06")
    if stage=="diagnostic":
        return ("synthetic_eval/diagnose.py","合成・累積" if v in ("entity","parent") else "単独置換なし",
                "C08" if v in ("entity","parent") else "A16")
    if stage=="track":
        if v in ("independent","forward"):
            return ("process_predictions.py","CLI","A09")
        return ("bridge.py","外観・親未接続" if v!="bidirectional" else "逆向き未接続","A09")
    return {
        "capture":("-","記録不足","D01"),
        "frame-recheck":("frames.py","トリガー手動","A03"),
        "box":("recognition.py","CLI","C02"),
        "pairs":("-","未接続","A07"),
        "singletons":("bridge.py","対照未接続","A08"),
        "time":("requery.py","期限指定のみ","A12")
    }[stage]


def exports(snap,names,k=None):
    """Export counts are hints only. One record may have a non-success outcome."""
    matches = []
    for title,run in sorted(snap["runs"].items()):
        if not run["path"].startswith("runs/") or run["dataset"] not in ("ego","tum","synthetic","public"):
            continue
        if k:
            if run.get("selection","").startswith("complement-"):
                # A complement contains exactly the frames absent from K2.
                # Neither K2 nor a complete K3 run is represented on its own.
                continue
            if k=="K2" and run["dataset"] not in ("ego","tum"):
                continue
            if k=="K3" and run["dataset"] not in ("public","synthetic"):
                continue
            if k not in ("K2","K3"):
                continue
        values = run["outputs"]
        if not all(key in values for key in names):
            continue
        outcomes = sum((Counter(values[n]) for n in names),Counter())
        matches.append(f"{title} {outcomes['ok']}/{sum(outcomes.values())}")
    return ", ".join(matches) or "-"


def evidence(snap,r):
    stage,v,k = (r[x] for x in ("stage","variant","keyframes"))
    if r["split"]=="independent":
        return "-"
    if stage=="frames":
        return " ".join(f"{name} {snap['materials']['inventory'][name]['keys'][k]}"
                        for name in ("tum","ego","synthetic"))
    if stage=="record":
        return exports(snap,labels(r),k)
    if stage=="search":
        if r["index"]=="I5":
            return "-"
        refs = [set(snap["search"].get(f"{tag}/{r['index']}/{r['ranker']}",[])) for tag in labels(r)]
        return ", ".join(sorted(set.intersection(*refs))) or "-"
    if stage=="query-time":
        tag = "I6-"+v.replace("-only","")
        items = []
        for name,run in sorted(snap["runs"].items()):
            if name=="box-requery-v1":
                continue
            counts = Counter(run["by_condition"].get(tag,{}))
            n = sum(counts.values())
            if n and n>counts["planned"]+counts["running"]:
                items.append(f"{name} 終端{n-counts['planned']-counts['running']}/{n}")
        return ", ".join(items) or "-"
    if stage=="box":
        return exports(snap,["R2-D" if v=="0.30" else "R2-low"])
    if stage=="scope" and v in ("full","tile","cap12"):
        return exports(snap,[{"full":"R2-D","tile":"R2-full-tile","cap12":"R2-cap12"}[v]])
    if stage=="reading":
        if v=="rotate90":
            return "-"
        tests = ["R0-ocr-native"] if v=="ocr" else ["R1-Q-"+("reading" if v=="image-only" else "ocr-reading")]
        return exports(snap,tests)
    return "-"


def table(rows):
    check(bool(rows),"empty required export")
    stream = StringIO()
    writer = csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def reconcile(snap):
    actions = {r["ID"] for r in tab(HERE/"actions.tsv")}
    check(all(r["次の作業"] in actions for r in tab(HERE/"requirements.tsv")),"missing action")
    expanded = []
    for r in ledger():
        program,ability,step = capability(r)
        check(step in actions and (program=="-" or (EXP/program).is_file()),"bad route "+r["condition_id"])
        observed = evidence(snap,r)
        if r["split"]=="independent":
            state = "独立実写不足"
        elif r["stage"]=="capture":
            state = "撮影不足"
        elif observed!="-":
            state = "部分資料"
        elif ability in ("未接続","当該起点なし","単独置換なし","逆向き未接続"):
            state = "未接続"
        else:
            state = "実施未確認"
        expanded.append(dict(**r,技術経路=program,範囲=ability,判定=state,関連記録=observed,作業=step))
    return expanded


def run_rows(snap):
    data = []
    for name,r in sorted(snap["runs"].items()):
        label = "旧版停止" if name in ("public-rank-v1","box-requery-v1") else {
            "no_tasks":"登録前","open":"未終端あり","terminal_log":"記録分終端"}[r["status"]]
        data.append(dict(run=name,区分=label,dataset=r["dataset"],selection=r["selection"],登録=r["logical"],
                終端=r["terminal"],正常=r["success"],他の終端=r["terminal"]-r["success"],未終端=r["open"],
                試行開始=r["starts"],再試行=r["retries"],終了未記録=r["attempts_open"],
                予測表出力=r["exported"],予測表予定=r["expected_exports"] or "-",
                最終記録UTC=r["cutoff"] or "-",参照=r["path"]))
    return data


def markdown(snap,expanded):
    assets = snap["materials"]
    m = assets["inventory"]
    tum,ego,still,fixture,supp,ind = (m[n] for n in ("tum","ego","public","synthetic","storage","external"))
    n = tum["clips"]+ego["clips"]+supp["recordings"]+ind["clips"]
    views = supp["input_by_camera"]
    qs = snap["scoring"]
    status = Counter(r["判定"] for r in expanded)
    jobs = Counter(r["last"] for r in snap["queue"])
    output = [
        "# 実験016の範囲監査",
        "",
        f"取得期間は {snap['start_jst']} から {snap['end_jst']}。各台帳を順に読み取った途中経過。",
        "",
        "**全体は未完了。** 現物台帳、3回の撮影、開発側と分離した場所、事前の質問と人による判定がすべて紐づいた独立実写は、監査対象内で0/24場面、0/240問。補助比較の得点と分けて扱う。",
        "",
        "## 素材と採点対象",
        "",
        f"公開動画は{n}収録。複数の視点・抽出画像・質問を別の場所に数えない。"
        f"原本と入力の計{assets['checked_files']:,}ファイルで"+("SHA-256を照合した。" if assets["hash_files"] else "存在を確認した。"),
        "",
        "| 資料 | 点数・入力 | 判定できる範囲 |",
        "|---|---|---|",
        f"| TUM | {tum['clips']}本・{tum['frames']:,}コマ、K2 {tum['input']:,}枚、{tum['questions']}問 | クリップ別の室内・机・戸棚。動画間の時計は接続しない |",
        f"| EgoViz既存 | {ego['clips']}本・{ego['frames']:,}コマ、K2 {ego['input']}枚、{ego['questions']}問 | 物の出入れの候補と再検索。一部の1動画だけ全編のDINOも実施 |",
        f"| EgoViz追加 | {supp['recordings']}収録・{supp['views']}視点、点検{supp['sample']}枚、認識入力{supp['input']}枚（頭{views['head']}、左右手首計{views['left']+views['right']}）、{supp['questions']}問 | 観測・推定・不明を分けたAI作成の仮判定。現物正解は{supp['physical_gt']}問 |",
        f"| 公開静止画 | {still['input']}枚、{still['questions']}問 | 既存の{qs['public_boxes']}正例枠。検索の位置照合は{qs['positive_questions']}問、明示的な不在クラスは{qs['explicit_negative_questions']}問。他の{still['questions']-qs['positive_questions']-qs['explicit_negative_questions']}問は未確認 |",
        f"| 開発外の候補 | {ind['clips']}本・作者{ind['authors']}組、{ind['decoded']:,}コマ中{ind['sample']}枚、{ind['questions']}問＋言い換え{ind['paraphrases']}文 | 初回の画面照合は{qs['screen_methods']}方式、{qs['screen_matches']}順位。審査テンプレートの記入{ind['template_entries']}件。現物の所在は未確認 |",
        f"| 合成 | {len(fixture['groups'])}場面・{fixture['clips']}時点列・{fixture['frames']}枚、台本{fixture['events']:,}観測・{fixture['questions']}問 | 固定した試行版の時点では厳密採点可能{snap['synthetic_pilot']['ready']}問。全台本の対照と実モデルを分ける |",
        "",
        "## 実行記録と予定",
        "",
        f"[条件別台帳](ledger.tsv)は{len(expanded)}行。開発270行と独立231行を分離した。"
        +"、".join(f"{k}{v}行" for k,v in sorted(status.items()))+"。関連する一部の記録があっても条件の完遂とはみなさない。",
        "",
        f"[GPUキュー](queue.tsv)は016の{len(snap['queue'])}起動行。"+"、".join(f"{k} {v}行" for k,v in sorted(jobs.items()))+
        "。done は子プロセスが正常終了した記録。start は最後の開始記録であり、プロセスの生存確認は行っていない。",
        "",
        "[実行別の詳細](runs.tsv)では上流失敗や打切りも終端に分類する。主な処理の出力状況は下表のとおり。",
        "",
        "| 実行 | 終端 / 登録 | 正常 | 未終端 | 予測表 / 当該実行内の予定 |",
        "|---|---:|---:|---:|---:|"]
    for r in run_rows(snap):
        exp = r["予測表予定"]
        field = f"{r['予測表出力']} / {exp}" if exp!="-" else "別形式"
        output.append(f"| {r['run']} | {r['終端']} / {r['登録']} | {r['正常']} | {r['未終端']} | {field} |")
    output.extend(["","## 追加比較の進み具合",""])
    for name,entry in sorted(snap["auxiliary"].items()):
        msg = "完了記録あり" if entry["seal"] else "完了記録未確認"
        if "sealed_clips" in entry:
            msg += f"。完了記録のある動画{entry['sealed_clips']}/{ind['clips']}本、計{entry['recorded_frames']}コマ。順位照合は別工程"
        if "linked" in entry:
            msg += f"。照合表{entry['evaluation_rows']}行、完了記録とのハッシュ"+("一致" if entry["linked"] else "不一致")
        output.append(f"- {name} は{msg}。")
    for name,entry in sorted(snap["runs"].items()):
        if entry["path"].startswith("independent_media/scene_probe/"):
            output.append(f"- {name} の認識出力の固定記録は"+("あり" if entry["frozen"] else "未確認")+
                          f"。その後の採点表は{len(entry['evaluated'])}件。")
    output.extend(["","[要求別の不足](../../requirements.tsv)・[8場面別の対応](../../scenes.tsv)・[追加作業](../../actions.tsv)・[再集計方法](../../README.md)を併せて参照。",""])
    return "\n".join(output).encode()


def products(snap):
    entries = reconcile(snap)
    jobs = [{k:r[k] or "-" for k in ("command","key","script","last","utc")} for r in snap["queue"]]
    return {"ledger.tsv":table(entries),"runs.tsv":table(run_rows(snap)),"queue.tsv":table(jobs),
            "REPORT.md":markdown(snap,entries),"snapshot.json":packed(snap)+b"\n"}


def destination(tag):
    check(re.fullmatch("[a-zA-Z0-9_-]{1,48}",tag),"invalid snapshot name")
    output = HERE/"reports"/tag
    check(output.resolve()==output,"unexpected archive link")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write",metavar="NAME",help="write new receipts only in coverage_plan/reports/NAME")
    mode.add_argument("--check",metavar="NAME",help="replay the saved snapshot without polling running jobs")
    parser.add_argument("--hash-media",action="store_true",help="check SHA-256 of media too")
    args = parser.parse_args()
    if args.check:
        folder = destination(args.check)
        data = load(folder/"snapshot.json")
        for file in ("collect.py","audit.py","scenes.tsv","requirements.tsv","actions.tsv","../conditions.tsv"):
            path = (HERE/file).resolve()
            check(digest(path)==data["versions"][path.relative_to(PROJECT).as_posix()],"changed replay dependency")
        expected = products(data)
        hashes = load(folder/"checksums.json")
        check(set(hashes)==set(expected),"different archive content")
        for name,raw in expected.items():
            check(digest(folder/name)==hashes[name] and (folder/name).read_bytes()==raw,"replay failed "+name)
        print("Snapshot replay OK",args.check,len(ledger()),"rows")
        return
    data = collect(args.hash_media)
    outputs = products(data)
    if args.write:
        folder = destination(args.write)
        folder.mkdir(parents=True,exist_ok=False)
        for name,raw in outputs.items():
            with (folder/name).open("xb") as f:
                f.write(raw)
        with (folder/"checksums.json").open("xb") as f:
            f.write(packed({name:digest(folder/name) for name in outputs})+b"\n")
        print(folder)
    else:
        print(outputs["REPORT.md"].decode())


if __name__=="__main__":
    main()
