"""Freeze one read-only inventory of experiment 016, or reproduce a named saved inventory."""
import argparse
from collections import Counter
from hashlib import sha256
import json

import advance
import audit
import collect03
import describe03
import progress02
from collect import HERE,check,load,packed,tab

OPS = {
    "D01":("箱内,別配置","公開実写で未観測の入れ子・移動を優先し、場所を分離したT0〜T2と現物台帳の組を確保"),
    "A01":("費用","台帳の終端・中断と実通信を区別し、モデル切替・再利用と同じ質問までの時間を記録"),
    "A02":("原画","既存の14本のコマ表から未実施の同区間・同モデルの要求だけを展開。K4は順不同・追跡なし"),
    "A04":("箱内計画,商品再確認","R6の両側を同じ候補で比較。単一商品の21択・直接個数・親付きグラフの違いを保つ"),
    "A11":("引用","時刻順の指示でも欠ける一連の根拠を、撮影済みか・入力済みかに分けて点検し、人が移動と最後の直接確認を照合"),
    "A12":("引用","締切以前に限って問い合わせを再生。後から知った位置・容器を取り込んだ漏洩対照との差を記録"),
    "A13":("商品再確認,語句","製品名だけで足りる検索と経路・時刻の両方が必要な検索を分け、同一K2でI0〜I4を比較"),
    "A14":("日用品順位","K2で同じI2/I4候補を固定し、語句・文ベクトル・画像ベクトル・統合を同じ質問で比較"),
    "C02":("箱内,別配置,倉庫分割","上限到達を起点に再分割した場合と固定分割を比較し、公開枠の損失と過大・過少を記録"),
    "C06":("生成上限,箱内計画","登録済みの未着手を検査し、上流不成立と中断を分けて出力。属性順や生成上限による診断で元応答を置換しない"),
    "C07":("原画","原画と時刻を復元し、短時間の出現・見えない区間・撮影の空白を人の可視区間と照合"),
}


def relevant(row):
    """Direct links to the new diagnostics. A material analogy is never a real K2 execution."""
    stage,v,g,k,i = (row[key] for key in ("stage","variant","recognition","keyframes","index"))
    if row["split"]!="development":
        return []
    if stage=="frames":
        return ["原画"]
    if stage=="box" or (stage=="scope" and v in ("full","cap12")):
        return ["箱内","別配置"]
    if stage=="scope" and v=="tile":
        return ["倉庫分割"]
    if stage=="record" and k=="K2":
        if g=="R1" and "one" in v:
            return ["日用品順序"]
        if g=="R2" and v=="D-base":
            return ["箱内","別配置"]
    if stage=="search":
        if g=="R1" and v in ("Q-one","G-one") and i in ("I2","I4"):
            return ["日用品順位"]
    if stage=="time":
        return ["引用"]
    return []


def tables(s,facts):
    ledger,req,actions = progress02.tables(s,facts)
    steps = {r["ID"]:r for r in actions}
    for key,(refs,step) in OPS.items():
        steps[key]["現時点で追える証拠"] += ","+refs
        steps[key]["実行する操作"] = step
    for r in req:
        name=r["次の作業"]
        if name in OPS:
            r["開発参考"]+=","+OPS[name][0]
            r["実行する操作"]=OPS[name][1]
        if r["ID"]=="G07":
            r["開発参考"]+=",原画,箱内,別配置"
        check(set(r["開発参考"].split(","))<=facts.keys(),"unknown reference")
    prior=tab(HERE/"reports/progress-02/ledger.tsv")
    links=[]
    for r,old in zip(ledger,prior,strict=True):
        check(r["condition_id"]==old["condition_id"],"condition ID order")
        steps_here=r["次の作業"].split(",")
        r["最初の操作"]=steps[steps_here[0]]["実行する操作"]
        refs=relevant(r)
        r["前版判定"]=old["判定"]
        r["追加対応"]=",".join(refs) or "-"
        if not refs:
            continue
        check(set(refs)<=facts.keys() and r["split"]=="development","incorrect link")
        r["開発参考"]=",".join(sorted(set(r["開発参考"].split(","))|set(refs)))
        scope="補助"
        if r["stage"]=="frames":
            v=s["added"]["frames"]["keys"][r["keyframes"]]
            scope="抽出入力"
            note=f"14本の入力{v['n']}枚、保存{v['stored']}・復元{v['stream']}。推論数に加えない"
        elif "倉庫分割" in refs:
            note="LOCO6枚で全景・固定4分割・16分割を照合。実写K2と上限到達後の再分割は未確認"
        elif "箱内" in refs:
            note="単独写真30＋40枚で同じ検出を別途検証。全景閾値・上限12の対照。K2追加実行なし"
        elif "日用品順位" in refs:
            method={"text-vector":"e5","image-vector":"siglip"}.get(r["ranker"],r["ranker"])
            key=f"common/R1-{r['variant'][0]}/{r['index']}/{method}/0"
            check(s["added"]["support"]["rank_keys"].get(key,0)>0,"rank assessment missing "+key)
            note="YCB-Vの3系列で単体R1の同名索引・順位処理。元の14動画のK2での実施とは別"
        elif "日用品順序" in refs:
            note="YCB-Vの24枚でR1の属性順を照合。元のK2単体出力は維持"
        else:
            note="収納5収録の引用試験はAI参照の補助。移動の真値・引用の妥当性は未審査"
        if r["判定"]==advance.NONE:
            r["判定"]=advance.RELATED
        r["当該行の記録"]=note if r["当該行の記録"]=="-" else r["当該行の記録"]+"。"+note
        for key in refs:
            item=facts[key]
            links.append(dict(condition_id=r["condition_id"],区分=scope,追加証拠=key,前版=old["判定"],新版=r["判定"],
                              台帳=item["台帳"],照合元=item["証拠表"],適用範囲=note))
    check(all(set(a["現時点で追える証拠"].split(","))<=facts.keys() for a in actions),"unknown action reference")
    return ledger,req,actions,links


def products(s):
    facts=describe03.facts(s)
    ledger,req,actions,links=tables(s,facts)
    run_rows=audit.run_rows(s)
    for row in run_rows:
        name=row["run"]
        info=s["runs"][name]
        st=Counter(info["states"])
        if name in collect03.STOPPED:
            row["区分"]="中断・採用外"
        check(info["terminal"]+st["planned"]+st["running"]==info["logical"],"wrong log partition")
        row.pop("予測表予定")  # No source-count × label-count projection.
        row.update(未開始=st["planned"],開始後未終端=st["running"],再利用=st["reused"],
                   表の異なるコマ数=info["input_frames"],台帳内訳=advance.compact(info["outcomes"]),
                   予測表SHA256=info["export_sha256"] or "-",台帳接頭部SHA256=info["task_prefix_sha256"],
                   設定SHA256=info["manifest_sha256"])
    files=s["materials"]["manifests"]|s["files"]
    return {"snapshot.json":packed(s)+b"\n","REPORT.md":describe03.report(s,ledger,facts,links),
            "ledger.tsv":audit.table(ledger),"changes.tsv":audit.table(links),"materials.tsv":audit.table(describe03.inventory(s)),
            "requirements.tsv":audit.table(req),"actions.tsv":audit.table(actions),"runs.tsv":audit.table(run_rows),
            "arms.tsv":audit.table(advance.arms(s)),"evidence.tsv":audit.table(list(facts.values())),
            "files.tsv":audit.table([dict(path=k,sha256=h) for k,h in sorted(files.items())])}


def replay(folder):
    snap=load(folder/"snapshot.json")
    check(snap["schema"]=="016-progress-3" and snap["versions"]==collect03.versions(),"reader mismatch")
    hashes=load(folder/"checksums.json")
    output=products(snap)
    check(set(hashes)==set(output) and {p.name for p in folder.iterdir()}==set(output)|{"checksums.json"},
          "unexpected files")
    for key,data in output.items():
        check(sha256(data).hexdigest()==hashes[key] and (folder/key).read_bytes()==data,"replay failed "+key)
    return snap


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    opt=parser.add_mutually_exclusive_group(required=True)
    opt.add_argument("--write",metavar="NEW")
    opt.add_argument("--check",metavar="SAVED")
    args=parser.parse_args()
    folder=audit.destination(args.write or args.check)
    if args.write:
        check(not folder.exists(),"archive exists")
        data=collect03.record()
        outputs=products(data)
        check(products(json.loads(outputs["snapshot.json"]))==outputs,"unstable summary")
        advance.write(folder,outputs)
    s=replay(folder)
    print(folder.name,s["start_jst"],s["end_jst"],len(s["runs"]),"runs, replay verified")


if __name__=="__main__":
    main()
