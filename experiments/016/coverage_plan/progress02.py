"""Reconcile the development ledger with the December material additions. No queue reads."""
import argparse
from collections import Counter
from hashlib import sha256

import advance as prev
import audit
import evidence02
from collect import HERE, check, load, packed, tab

NEW_STEPS = {
    "D01":("追加素材,倉庫","公開写真で検討した構図を基に、別の場所でT0〜T2と現物の開閉・移動記録を確保。独立24場面の候補を照合"),
    "A06":("書籍","DINOの候補切り出しと全文・局所グラフ検索を同じ24問で比較し、別巻・大枠・同点を点検。未使用の実写に移す"),
    "A07":("隣接","同じ候補で隣接と直接の親を分けて照合。実写の親・左右・近傍3件を人手で確かめ、全組の処理時間と比較"),
    "A09":("印字追跡","同一個体の両端で同じ印字を読める事例と同名の別個体を確保。親の証拠も加え、誤接続と分裂を比較"),
    "A10":("隣接,集合","未使用の実写で段分けと保留の効果を測り、画面の左右と物理配置、直接の親と祖先経路を区別"),
    "A13":("集合","同じ実写候補でI0〜I4を比較。リストは検索1位のコマで採点し、未使用質問で個体・経路・時刻・根拠を照合"),
    "A15":("集合,倉庫","集合の順序訂正を採点器に反映。空集合、移動時間と最終確認、古い所在、誤案内の許容条件を人手で固定"),
    "C02":("倉庫","窓ごとの検出を原画の座標へ戻し、重複と境界の見落としを全景と比較。実写K2の同じ条件でも評価"),
    "C03":("I5窓","固定済みの縮小試験で照会と最終順位を照合。全K2で各起点を再構築し、同予算のI6と比較"),
    "C06":("日用品順序","実写の未終端要求を確認。通常のR1と打ち切り対照を分けて採点し、元の抽出条件ごとの出力を再照合"),
}


def active_summary(s):
    alive = s["extra"]["live"]["active"]
    return "、".join(f"{n} {' '.join(v)}" for n,v in sorted(alive.items())) or "開始後未終端の要求は取得時点でなし"


def evidence(s):
    facts = prev.facts(s)
    ext = s["extra"]
    runs = s["runs"]
    def add(name,unit,msg,files,jobs=()):
        check(name not in facts and all(k in s["files"] for k in files) and set(jobs)<=set(runs),
              "missing references "+name)
        facts[name]=dict(ID=name,種類=unit,確認内容=msg,台帳=",".join(jobs) or "-",証拠表=",".join(files))
    p = ext["photos"]
    add("追加素材","公開実写・開発",
        f"単独写真は既存{p['public']}、書籍{p['book']}、倉庫{p['rack']}の計{p['total']}枚。ファイルSHA-256の重複なし。"
        "撮影場所・近似画像・学習データとの独立性は未認定。実物台帳との照合なし",
        ["../GOAL.md","books_media/credits.jsonl","books_media/README.md","rack_media/credits.jsonl","rack_media/README.md"])
    text = ext["text"]
    t = text["pairs"]["stride2/text"]
    add("印字追跡","公開実写・物体ID",
        f"YCB-V {text['images']}枚でOCR {text['jobs']}要求、失敗{text['failures']}。追跡{text['rows']:,}行を照合。"
        f"common/R2-D、順方向・ラベル制限なし・2コマおきは{t['opportunities']}機会、両端対応{t['both']}、正しい接続{t['same_identity']}。"
        f"長い間隔2種で文字を加えた接続の追加{text['changes']['added']}、喪失{text['changes']['removed']}。"
        "親の効果と別個体の同名品は未検証",
        ["household_text/reports/dev-v1/"+p for p in ("evaluation/totals.csv","summary/paired.json",
                                                       "word_locations/manifest.json","ocr_replay/manifest.json")])
    b = ext["book"]
    w = b["word1"]
    add("書籍","公開単語枠・開発",
        f"DINO枠のOCR {b['passes']:,}回、{b['words']:,}語候補。{b['rankings']:,}順位を明細と照合。"
        f"common/R2-Dの英語3倍で先頭の指定語位置一致は全画面{w['en3/all/keep']}/24、書籍枠を優先{w['en3/item/prefer']}/24、"
        f"全枠で再読{w['cut/all']}/24、書籍枠で再読{w['cut/item']}/24。警告{b['warning_passes']}件を除いた場合の先頭位置件数の差は{b['differences']}条件。"
        f"別のグラフ検索は{b['tasks']}出力を要する{b['rank_plan']}行の計画。参照は単語で書籍の個体IDや棚段は不明",
        ["book_dino_read/summary.json","book_dino_read/clean-details.json.gz","book_dino_read/warning-effects.json",
         "books_media/truth.jsonl","book_graphs/plan.json","measurements/devices-book-v1.json"],
        sorted(n for n in runs if n.startswith(("book-","cpu2-book-"))))
    r = ext["rack"]
    a,c = [r["results"][v]["single/R2-low"] for v in ("gpu","cpu2")]
    add("倉庫","公開物体枠・開発",
        f"LOCO {p['rack']}枚、{p['rack_boxes']}枠。1語ずつ低閾値でGPU候補{a['candidates']}、CPU再試行{c['candidates']}。"
        f"GPUの位置一致{a['geometry']}、品名も一致は標準{a['standard']}、語彙拡張{a['expanded']}。"
        f"派生{p['derived']}問の一致は標準{a['standard_answers']}、拡張{a['expanded_answers']}。"
        f"別の{p['provisional']}問の積載・内容はAI仮説。切り出し{r['tiles']}枚・計{sum(r['planned'].values()):,}要求は計画。"
        "同じ写真の別処理を新規画像に数えない",
        ["rack_media/truth.jsonl","rack_media/review.jsonl","measurements/devices-rack-v1.json","measurements/rack-windows-plan-v1.json",
         "rack_eval/reports/gpu/summary.json","rack_eval/reports/cpu2/summary.json"],
        sorted(n for n in runs if n.startswith(("rack-","cpu2-rack-"))))
    rd = ext["render"]
    normal,low = (rd["matches"][k] for k in ("R2-D","R2-low"))
    add("隣接","3D合成・再照合",
        f"棚と本棚36枚の隣接{normal['eligible']}組。重複除去・段分け後に残した枠だけで対応し直すと、"
        f"通常{normal['proposed']}提案で{normal['before_ok']}→{normal['ok']}、低閾値{low['proposed']}提案で{low['before_ok']}→{low['ok']}。"
        f"両端の品名まで合う組は通常{normal['both_labels']}、低閾値{low['both_labels']}。対応付け変更と検出改善は別",
        ["measurements/"+n+".json" for n in ("neighbors-v1","neighbor-replay-v1","neighbor-policy-v1")])
    sets = rd["sets"]
    changes = "、".join(f"{c} {v[0]}→{v[1]}" for c,v in sorted(sets.items()))
    add("集合","3D合成・採点訂正",
        f"時刻順の先頭を検索1位に訂正。{rd['rows']:,}行中{rd['changes']}行で正誤が変化。原文・I4の各48問で{changes}。"
        "controlは種類・印字・親を与えた診断。modelは元の検出の検索。以前のset_top1は採用しない",
        ["measurements/set-order-v1.json",".local/set-order-v1/cases.jsonl"])
    bridge = ext["bridge"]
    i5 = runs["i5-tum-q03-v1"]["by_condition"]
    notes = "、".join(f"{k} 正常{v.get('ok',0)}/{sum(v.values())}" for k,v in sorted(i5.items()) if k.startswith("I5-"))
    add("I5窓","公開実写・縮小試験",
        f"TUMの12起点×60問のうち窓を固定した{bridge['windows']}通り、質問{bridge['questions']}件。"
        f"要求案{bridge['requests']:,}件、重複を除くと{bridge['distinct']:,}件。Q-oneの1問だけ別台帳に登録し{notes}。"
        "probe・I4の成功をI5の回答に含めない。1収録1コマが起点で全K2の確認は未実施",
        ["i5_bridge/reports/pilot-v1/arms.tsv","i5_bridge/reports/pilot-v1/requests.jsonl.gz"],["i5-tum-q03-v1"])
    order = runs["household-schema-v1"]
    add("日用品順序","公開実写・追加対照",
        f"3枚でR1-Q/Gの属性順・名称の変更{order['terminal']}/{order['logical']}件終端。"
        f"簡潔化と反復ペナルティは別の{ext['live']['repeat']}要求の計画。元の打ち切りを成功に戻さない",
        ["schema_order/requests.jsonl","measurements/household-repeat-v1-plan.json"],["household-common-v1","household-schema-v1"])
    return facts


def tables(s, facts):
    ledger, req = prev.reconcile(s,facts)
    actions = {r["ID"]:r for r in tab(HERE/"next.tsv")}
    for key,(sources,step) in NEW_STEPS.items():
        actions[key]["現時点で追える証拠"] += ","+sources
        actions[key]["実行する操作"] = step
    for r in ledger:
        todo = r["次の作業"].split(",")
        if r["split"]=="independent":
            continue
        r["開発参考"] = ",".join(sorted({f for k in todo for f in actions[k]["現時点で追える証拠"].split(",")}))
        r["最初の操作"] = actions[todo[0]]["実行する操作"]
        if r["index"]=="I5" and r["recognition"]!="R2":
            arm = s["extra"]["bridge"]["arms"][r["variant"]]
            if arm["pilot_window"]:
                r["判定"] = prev.RELATED
                r["当該行の記録"] = f"縮小60問中{arm['pilot_window']}件の近傍を固定。要求案{arm['requests']}。全K2からの回答なし"
            else:
                check(arm["source_absent"]==60,"unexpected I5 state")
                r["当該行の記録"] = "TUMの起点60件で対象の上流出力なし"
        if r["stage"]=="track" and r["variant"]=="appearance+text+parent":
            r["当該行の記録"] = "YCB-Vで外観と文字を比較。K2の箱では文字付き0件。親を含む三者の効果は未確認"
        if r["stage"]=="reading" and r["variant"]!="ocr":
            r["当該行の記録"] += "。書籍のDINO候補からの再読はOCRのみで、K2のVLM読取と別"
        if r["stage"]=="pairs":
            r["当該行の記録"] += "。3Dの隣接は段分けと重複除去の再照合まで"
    for r in req:
        key = r["次の作業"]
        if key in NEW_STEPS:
            r["開発参考"] += ","+NEW_STEPS[key][0]
            r["実行する操作"] = actions[key]["実行する操作"]
    req.append(dict(ID="G07",優先="P0",要求="不足素材を合成と無償の公開実写で補い、出典・加工・重複と評価範囲を記録",
                    開発参考="追加素材,3D,書籍,倉庫,YCB",次の作業="D01",実行する操作=actions["D01"]["実行する操作"]))
    check(len(req)==len({r["ID"] for r in req})==33 and len(ledger)==501 and len(actions)==27,"ledger scope")
    check(all(set(r["開発参考"].split(","))<=set(facts) for r in req),"stale evidence")
    return ledger,req,list(actions.values())


def report(s, ledger, facts):
    state = Counter(r["判定"] for r in ledger if r["split"]=="development")
    inv = s["materials"]["inventory"]
    runs = s["runs"]
    active = active_summary(s)
    clips = s["extra"]["photos"]["clips"]
    new_ids = ("追加素材","隣接","集合","印字追跡","書籍","倉庫","I5窓","日用品順序")
    out = ["# 実験016の開発試験と証拠の更新","",
           f"**取得範囲は {s['start_jst']} から {s['end_jst']}（JST）。**"
           f"主台帳の収集は {s['interval_end']} まで。台帳ごとに読み取った時点が異なる。"
           "取得後に進んだ処理は含めず、実行キューとプロセスの状態は調べていない。","",
           "## どの資料を使えるか","",
           f"- 単独写真52枚と公開実写{sum(clips.values())}収録を確認。収録はTUM {clips['tum']}、EgoViz {clips['ego']}、"
           f"追加収納{clips['storage']}、公開候補{clips['external']}、YCB-V {clips['ycb']}。"
           "最後の3系列は各8枚の抜粋。動画から抽出したコマや別視点を写真や収録に重ねて加えていない。",
           f"- 2D合成{inv['synthetic']['frames']}枚、3D合成{inv['render']['frames']}枚と後撮り{inv['render']['later']}枚。"
           f"既存素材と付属マスク等{s['materials']['checked_files']:,}ファイルに加え、追加写真14枚と倉庫の切り出し120枚をSHA-256で照合した。",
           "- **独立実写の審査に必要な記録が揃うのは0/24場面、0/240問。** 独立231行は実写不足で保留。"
           "公開注釈と合成台本だけでは、実際の在庫、配置変更、場所を分けた第三者の案内結果は確定できない。","",
           "[GOAL.md](../../../../GOAL.md) の素材追加に対応し、[前版](../progress-01/REPORT.md)の32要求に監査用ID G07を加えた。"
           "元の501条件と27作業は維持した。[要求](requirements.tsv)・[作業](actions.tsv)・[条件](ledger.tsv)を参照。","",
           "## 処理の到達点","",
           f"取得時に台帳で開始後の終端が未記録だった要求は **{active}**。起動待ちと区別し、現在も動作中かは判定しない。"
           "以下の終端は失敗を含む。正常は処理の正常終了であり、空の出力や不正解も含み得る。登録には検出の内部要求も含む。","",
           "|実験|登録|未開始|開始後未終端|終端|正常|予測表行|正常以外の終端|",
           "|---|---:|---:|---:|---:|---:|---:|---|"]
    focus = ["household-common-v1","household-recheck-v1","household-schema-v1","household-repeat-v1",
             "book-common-v1","rack-common-v1","i5-tum-q03-v1","box-requery-v2","cpu-rack-common-v1"]
    for name in focus:
        if name not in runs:
            continue
        r = runs[name]
        bad = {k:v for k,v in r["outcomes"].items() if k not in ("ok","planned","running")}
        st = Counter(r["states"])
        out.append(f"|{name}|{r['logical']}|{st['planned']}|{st['running']}|{r['terminal']}|{r['success']}|"
                   f"{r['exported']}|{prev.compact(bad)}|")
    out.extend(["","[全実験](runs.tsv)と[条件別の内訳](arms.tsv)で、未開始、打ち切り、上流失敗、再利用と予測表の出力を区別する。"
                "CPU初回の中断記録とCPU再試行のcpu2は別台帳。レコード数を合算して性能を示さない。","",
                "|日用品 common|登録|終端|正常|打ち切り|正常で本文か物体あり|予測表行|","|---|---:|---:|---:|---:|---:|---:|"])
    for row in prev.arms(s):
        if row["run"]=="household-common-v1" and row["条件"] in ("R0-Q","R1-Q","R0-G","R1-G"):
            truncated = runs[row["run"]]["by_condition"][row["条件"]].get("truncated",0)
            raw=s["extra"]["live"]["generated"][row["条件"]]
            check(raw.get("checked",0)==row["終端"],"unverified household task")
            out.append(f"|{row['条件']}|{row['登録']}|{row['終端']}|{row['台帳正常']}|{truncated}|"
                       f"{raw.get('nonempty',0)}|{row['予測表']}|")
    out.extend(["","## 新たに照合した試験",""])
    out.extend(f"- **{k}**　{facts[k]['確認内容']}" for k in new_ids)
    out.extend(["","## 開発270行の判定","",
                "|判定|行|","|---|---:|",*(f"|{k}|{v}|" for k,v in sorted(state.items())),"",
                "「開発出力あり」は一部の対象や再生結果を含む。「補助試験のみ」は別素材、別起点や部分工程だけを確認した行。"
                "I5の起点12行は8行で縮小試験の窓を固定し、残る4行は起点を未確認。I4からI5の最終位置まで通して検証した行はない。"
                "新たに正解照合した書籍・倉庫の静止画やYCB-Vは、既存K2動画で同条件を実行した証拠には使っていない。","",
                "[全根拠と出典](evidence.tsv)・[ファイルの照合値](files.tsv)・[固定した記録](snapshot.json)・[再検証手順](../../PROGRESS02.md)","",
                "## 次に照合するもの","",
                "1. 日用品の残る生成・検証を台帳で確認。打ち切りの短文化、反復ペナルティ、属性順の対照を同じコマで分けて採点する。",
                "2. 書籍グラフと倉庫の切り出しは、未終端・未登録を区別し、出力が揃ってから既存の単語位置と公開枠で比較する。",
                "3. I5の縮小試験で質問ごとの根拠と最終順位を照合する。別の場所の実写、実際の移動記録と独立した審査を並行して確保する。",""])
    return "\n".join(out).encode()


def products(s):
    facts = evidence(s)
    ledger,requirements,actions = tables(s,facts)
    runs = audit.run_rows(s)
    for row in runs:
        info = s["runs"][row["run"]]
        st = Counter(info["states"])
        row.update(未開始=st["planned"],開始後未終端=st["running"],再利用=st["reused"],
                   表の異なるコマ数=info["input_frames"],台帳内訳=prev.compact(info["outcomes"]),
                   予測表SHA256=info["export_sha256"] or "-",台帳接頭部SHA256=info["task_prefix_sha256"],
                   設定SHA256=info["manifest_sha256"])
    files = s["materials"]["manifests"]|s["files"]
    return {"snapshot.json":packed(s)+b"\n","REPORT.md":report(s,ledger,facts),"ledger.tsv":audit.table(ledger),
            "requirements.tsv":audit.table(requirements),"actions.tsv":audit.table(actions),
            "runs.tsv":audit.table(runs),"arms.tsv":audit.table(prev.arms(s)),
            "evidence.tsv":audit.table(list(facts.values())),
            "files.tsv":audit.table([dict(path=k,sha256=h) for k,h in sorted(files.items())])}


def replay(folder):
    snap = load(folder/"snapshot.json")
    check(snap["schema"]=="016-progress-2" and snap["versions"]==evidence02.versions(),"reader mismatch")
    hashes = load(folder/"checksums.json")
    outputs = products(snap)
    check(set(hashes)==set(outputs),"wrong products")
    for name,blob in outputs.items():
        check(sha256(blob).hexdigest()==hashes[name] and (folder/name).read_bytes()==blob,"replay failed "+name)
    return snap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",metavar="NEW")
    mode.add_argument("--check",metavar="SAVED")
    args = parser.parse_args()
    folder = audit.destination(args.write or args.check)
    if args.write:
        check(not folder.exists(),"archive exists")
        captured = evidence02.collect()
        output = products(captured)
        import json
        check(products(json.loads(output["snapshot.json"]))==output,"unstable summary")
        prev.write(folder,output)
    result=replay(folder)
    print(folder.name,result["start_jst"],result["end_jst"],len(result["runs"]),"runs: replayed")


if __name__=="__main__":
    main()
