"""Reconcile 016 development evidence without touching experiment workers, queues or old reports."""
import argparse
from collections import Counter
from fnmatch import fnmatchcase
from hashlib import sha256

import audit
import signals
from collect import HERE, check, digest, load, packed, tab

# Names reflect origin and observation unit. A successful request is not a valid scene graph by itself.
K2_DATA = {"ego","tum"}
EXCLUDED = {"box-requery-v1","public-rank-v1"}
MEASURED = "開発出力あり"
RELATED = "補助試験のみ"
GRANTED = "台本・正解対照"
NONE = "当該試験未確認"
PENDING = "登録のみ"
PARTIAL = "実行中・出力待ち"
BAD = "有効出力未確認"


def compact(counts):
    return "、".join(f"{key} {value}" for key,value in sorted(counts.items())) or "-"


def output(s, names, tags):
    """Count by exported frame and require all requested arms. Never select a different run for each arm."""
    readings = []
    for name in sorted(names):
        item = s["runs"][name]
        data = item["outputs"]
        if name in EXCLUDED or not all(tag in data for tag in tags):
            continue
        counts = Counter()
        for tag in tags:
            counts.update(data[tag])
        info = f"{name} 正常{counts['ok']}/{sum(counts.values())}"
        valid = all(data[t].get("ok",0)>0 for t in tags)
        if len(tags)==2 and tags[0].startswith("R6-"):
            n = item["paired"][tags[0][:-2]]
            valid = n>0
            info += f" 同コマ両側{n}"
        readings.append((valid,info))
    if not readings:
        return None
    return MEASURED if any(v[0] for v in readings) else BAD,"、".join(v[1] for v in readings)


def tasks(s, tag):
    group = s["runs"]["box-requery-v2"]["by_condition"].get(tag,{})
    cnt = Counter(group)
    n = sum(cnt.values())
    if not n:
        return NONE,"-"
    done = n-cnt["planned"]-cnt["running"]
    if done<n:
        flag = PENDING if n==cnt["planned"] else PARTIAL
    else:
        flag = RELATED if cnt["ok"] else BAD
    return flag,f"box-requery-v2 {tag} 終端{done}/{n} 正常{cnt['ok']}。最終順位は別途照合"


def assess(s,r):
    stage,v,k,g,i = (r[x] for x in ("stage","variant","keyframes","recognition","index"))
    if r["split"]=="independent":
        return "独立実写不足","-","D01,D02,D03"
    if stage=="capture":
        return "撮影不足","追加視点は合成のみ。実写の3条件の組は未確認","D01"
    if stage=="frames":
        return MEASURED,audit.evidence(s,r),"C07"
    real = [n for n,run in s["runs"].items() if run["dataset"] in K2_DATA and run["export_verified"]]
    if stage=="record":
        driver = "C01" if g=="R5" or "staged" in v else "C06"
        action = "A05" if g in ("R3","R4") and v.endswith("-local") else "A04" if g=="R6" else driver
        tags = audit.labels(r)
        source = output(s,real,tags)
        if k=="K2" and source:
            return *source,action
        if k!="K2":
            if tags==["R2-D"]:
                n = s["temporal"]["counts"]["R2-D-"+k]
                return MEASURED,f"box-temporal-full-v1 R2-D-{k} {n}枚。1収録の既存検出を再生","A02"
            if k=="K3" and tags==["R2-geo"]:
                return RELATED,"EgoVizで幾何変換の2分割出力。全編の時系列再生はDとlowのみ","A02"
            if source:
                return RELATED,"K2のみ。"+source[1],"A02,"+action
            action = "A02,"+action
        return NONE,"-",action
    if stage=="search":
        if i=="I5":
            if g=="R2":
                return RELATED,"box-requery-v2 の起点はR2-low。指定の幾何付き索引からの起動なし","C03"
            return "起点未接続","-","C03"
        tags = audit.labels(r)
        sets = [set(s["search"].get(f"{tag}/{i}/{r['ranker']}",())) for tag in tags]
        matches = set.intersection(*sets)
        # The first two pilot exports overlap the full TUM report. Only credit K2 and its own graph.
        approved = {"tum-pilot-v1-full.json","box-k2-v1-D.json","ego-pilot-v1-D.json"}
        files = ", ".join(sorted(approved&matches))
        if files:
            supported = output(s,real,tags)
            check(supported is not None,"search without candidate exports "+r["condition_id"])
            if g=="R6":
                return RELATED,files+"。Q/G別の候補照会。合意後の統合索引は未確認","A04,A13"
            return supported[0],files+"。候補の有無まで","A13"
        if r["ranker"]!="lexical":
            if "public-rank-v2.json" in matches:
                return RELATED,"public-rank-v2 は公開静止画。実写K2の同一候補で未確認","A14"
            return NONE,"-","A14"
        if v=="ocr":
            return RELATED,"video_ocr_rank は別の11本。K2のI0索引は未確認","A13"
        return NONE,"-","A13"
    if stage=="query-time":
        return *tasks(s,"I6-"+v.replace("-only","")),"C03"
    if stage=="box" or (stage=="scope" and v in ("full","cap12","tile")):
        tag = {"full":"R2-D","0.30":"R2-D","0.20":"R2-low","cap12":"R2-cap12","tile":"R2-full-tile"}[v]
        return *(output(s,real, [tag]) or (NONE,"-")),"C02"
    if stage=="scope":
        return (MEASURED,"tum-local-v1 同候補の局所判定","A05") if v=="local" else (NONE,"-","C02")
    if stage=="frame-recheck":
        return MEASURED,"box-temporal-full-v1 の単発トリガーのみ。文字条件は未実施","A03"
    if stage=="reading":
        if v=="ocr":
            return *(output(s,real,["R0-ocr-native"]) or (NONE,"-")),"A06"
        return RELATED,"region-read-v1-all はAI指定9領域。未指定領域での位置復元は未確認","A06"
    if stage=="pairs":
        return RELATED,"pruning/pilot は合成の組選択まで。関係判定と費用比較が残る","A07"
    if stage=="singletons":
        return MEASURED,"box-temporal-full-v1 同一列の支持1回／2回以上。個体正解なし","A08"
    if stage=="track":
        if v=="appearance+text+parent":
            return RELATED,"track_compare/box-k2-a09-v1 は文字あり0件。組合せの効果は未測定","A09"
        return MEASURED,"box-temporal-full-v1 のK4単発、順方向、逆方向、相互一致。個体正解なし","A09"
    if stage=="time":
        return MEASURED,"storage_history の保存出力による締切検査。仮注釈による試験は別","A11,A12"
    if stage=="diagnostic":
        check({"entity":"id","parsed-question":"parsed"}.get(v,v) in s["details"]["interventions"],"missing intervention")
        return GRANTED,"synthetic_ablation/pilot の単独置換。元80問は必須時点不足","A16,C08"
    raise ValueError(r["condition_id"])


def facts(s):
    inv,d,b,runs = s["materials"]["inventory"],s["details"],s["temporal"],s["runs"]
    y,rd = inv["ycb"],inv["render"]
    f = {}
    def add(key,unit,msg,files="",names=""):
        paths = sorted({p for pat in files.split() for p in s["files"] if fnmatchcase(p,pat)})
        jobs = sorted({p for pat in names.split() for p in runs if fnmatchcase(p,pat) and p not in EXCLUDED})
        check(key not in f and (paths or jobs or key=="素材"),"missing evidence "+key)
        f[key] = dict(ID=key,種類=unit,確認内容=msg,台帳=",".join(jobs) or "-",証拠表=",".join(paths) or "-")
    def normal(name,tag):
        return runs.get(name,{}).get("outputs",{}).get(tag,{}).get("ok",0)
    add("素材","入力","TUM・EgoViz・追加収納・公開候補11本の出典と入力はsnapshot.json の materials。審査と現物の証明は別")
    add("台帳","登録と実行",f"{len(runs)}台帳。旧停止2件もruns.tsvに残し達成根拠から除外","", "*")
    hh = sorted(k for k,x in runs.items() if x["dataset"]=="ycb-video")
    vocabulary = {runs[k]["vocabulary"]:normal(k,"R2-D") for k in hh}
    prompts = ", ".join(f"{x} {vocabulary[x]}/24" if x in vocabulary else f"{x} 台帳なし"
                      for x in ("common","kinds","onekind","products","oneproduct"))
    add("YCB","公開実写・開発",f"YCB-V 3系列×8枚。物体観測{y['objects']}、系列内ID{y['ids']}、マスク{y['masks']}、"
        f"対象質問{y['questions']}。ycb-video台帳{len(hh)}件、予測表{sum(runs[k]['exported'] for k in hh)}行。"
        f"R2-Dの正常表は{prompts}。controlとvisible-controlは正解代入。時刻は推計、収納経路の現物正解なし",
        "household_media/summary.json household*/reports/*/summary.json measurements/household-*.json runs/household-*/sampling.json","household-*")
    add("3D","合成・画素参照",f"8種類×3変形で{rd['frames']}枚、原問{rd['questions']}問。物体IDの投影から人の識別可否は保証しない",
        "render3d_queries/*summary.json render3d_eval/reports/reference*/summary.json")
    add("3D認識","合成・モデル",f"r22の6枚と残り138枚でR2-D正常{normal('render-pilot-v1','R2-D')+normal('render-v1','R2-D')}/144。"
        "R1やR3以降は同数と仮定せずarms.tsv参照。破損出力の救済は別試験",
        "render3d_eval/reports/*/summary.json","render-pilot-v1 render-v1")
    add("追加","合成・後撮り",f"追加{rd['later']}枚（18+36）。R2-D正常{normal('extra-views-v1','R2-D')}。"
        f"問10の対象{rd['later_questions']}件で投影不足{rd['missing_scopes']}→{rd['after']}。元の締切後。不在の証明なし",
        "measurements/extra-views-all-*.json render3d_queries/later_scope.json","extra-views-v1")
    add("順序","合成と公開実写",f"order-v1 派生要求{runs['order-v1']['terminal']}/{runs['order-v1']['logical']}終端。"
        "r22のみ基準含む各6枚の有効数は"+compact(d["order"])+"。空・不正・打切りを除外",
        "measurements/order-v1.json order_eval/summary.json","order-v1")
    add("台本対照","合成・正解代入",f"oracle3d-all {d['oracle3d-all']}行、joined-v2 {d['joined-v2']}行。原問と別表現や手法の繰返しを含む",
        "measurements/joined-v2.json measurements/oracle3d-all.json")
    add("3D検索","合成・モデル",f"search3d-all-d-v1 {d['search3d-all-d-v1']}行中上流失敗あり{d['search3d-all-d-v1-failed']}。"
        f"r22試行{d['search3d-base-v1']}行中同{d['search3d-base-v1-failed']}。D重複があり合算不可。修復後は別",
        "measurements/search3d-*.json measurements/repair-search3d-*.json measurements/loss-search3d-*.json")
    add("3D追跡","合成・モデル","R2-DとR2-lowを各24系列・144枚で照合。系列間の個体同一性は仮定しない",
        "render_tracks/reports/all*/summary.json")
    add("全編","公開実写・再生",f"1動画の{b['original']}+{b['frames']-b['original']}={b['frames']}枚。"
        f"単発から追加はD {b['extra']['R2-D']['extra']}枚、low {b['extra']['R2-low']['extra']}枚。"
        "2方式×7抽出法。新番号・文字不一致は未確認","measurements/box-temporal-full-v1.json","box-k2-v1 box-gap-v1")
    qry = runs["box-requery-v2"]["by_condition"]
    add("再検索","公開実写・再検索",f"D候補{d['requery']}コマ、窓内{d['window']}。"
        +"、".join(f"{key} 正常{val.get('ok',0)}/{sum(val.values())}" for key,val in sorted(qry.items()) if key.startswith("I5") or key.startswith("I6"))
        +"。I4起点はR2-low","measurements/box-requery-v2*.json","box-requery-v2")
    review = d["bottle"]
    models = "、".join(f"{k} 終端{v['terminal']}/{v['logical']}、正常{v['success']}"
                      for k,v in sorted(runs.items()) if k.startswith("bottle-check-"))
    add("再確認","公開実写・再確認",f"ボトル候補{review['images']}枚{review['slots']}枠。テンプレート記入{review['template']['judged']}件。"
        f"{models}。同じ候補の再試行を新規物体に数えない",
        "bottle_review/verification.json measurements/bottle-*.json measurements/box-alias-v1.json","bottle-check-*")
    add("履歴","公開実写・再生",f"5収録{d['history_questions']}問。D締切{d['dino_cutoffs']}行、VLM締切{d['vlm_cutoffs']}行、"
        f"汚染対照{d['controls']}行。シナリオは要確認のAI注釈、モデルとは別",
        "storage_history/reports/*.json","storage-*")
    add("追跡","公開実写・再生",f"K2の60枚、{d['track']}観測。文字付き0件。外観と親の効果は個体正解なし",
        "track_compare/reports/*/summary.json")
    add("合意","公開実写・モデル",f"6枚中R6のD有無×Q/Gがそろう{d['r6']}枚。一致は正解の保証なし",
        "local_compare/reports/tum-r6-v1/summary.json","tum-pilot-v1")
    add("局所","公開実写・モデル",f"TUM6枚のR3/4×Q/Gで{d['local']}組。上流失敗等はarms.tsvで分離",
        "measurements/tum-local-v1.json","tum-local-v1")
    staged = "、".join(f"{k} 終端{v['terminal']}/{v['logical']}、予測表{v['exported']}行"
                      for k,v in sorted(runs.items()) if "stage" in k)
    add("段階","登録と実行",staged+"。0/0は要求登録前。入力の登録だけでは推論未確認",
        "","*stage*")
    add("読取","既知領域","AI指定9領域でOCR、Q/G、OCR付き、倍率・向きの比較"+str(d["region"])+"行。位置検出を評価しない",
        "measurements/region-*.json","region-*")
    add("閾値","公開実写・モデル","検出閾値、句、件数の比較。タイルと再分割の実施は別に照合",
        "measurements/public-text-v1*.json","public-text-v1 box-k2-v1")
    add("候補組","合成・選択",f"合成8枚の幾何候補は全組{d['pairs'][0]}→優先{d['pairs'][1]}。関係判定前",
        "pruning/reports/pilot/receipt.json")
    add("単独置換","合成・正解代入",f"単独置換の元80問で条件別の採点可能数は最大{d['max_original_ready']}問。短縮時点は別",
        "synthetic_ablation/reports/pilot/receipt.json")
    add("候補検索","公開実写・再生","K2で候補の返却、親付き、保留を集計。現物への案内は未確認",
        "measurements/tum-pilot-v1-full.json measurements/box-k2-v1-D.json measurements/ego-pilot-v1-D.json")
    add("順位","公開資料・再生",f"静止画の再順位、動画{d['video_ocr']}枚のOCRと翻訳。AI指定の候補時刻での一致は現物精度に使わない",
        "measurements/public-rank-v2.json measurements/translation-rank-long-v1.json measurements/video-search-long-v1.json video_ocr_rank/reports/v1/receipt.json")
    scene = runs["scene-v1"]
    add("外部候補","公開実写・候補",f"scene-v1 の予測表{scene['exported']}行、凍結記録{int(scene['frozen'])}件、照合表{len(scene['evaluated'])}件。独立実写認定なし",
        "","scene-v1")
    return f


def reconcile(s,source):
    steps = {r["ID"]:r for r in tab(HERE/"next.tsv")}
    check(len(steps)==27 and set(steps)=={r["ID"] for r in tab(HERE/"actions.tsv")},"action mapping")
    for r in steps.values():
        check(set(r["現時点で追える証拠"].split(","))<=set(source),"missing evidence ID "+r["ID"])
    requirements = []
    additions = {"G01":"候補検索,3D検索,履歴","G02":"3D","G03":"外部候補","G04":"履歴",
                 "G06":"3D認識,3D検索","K01":"追加","K04":"3D","R01":"局所,3D認識,YCB,順序",
                 "S06":"再確認","E01":"3D認識,YCB","E02":"3D検索,履歴","E05":"合意"}
    for r in tab(HERE/"requirements.tsv"):
        step = steps[r["次の作業"]]
        refs = additions.get(r["ID"],step["現時点で追える証拠"])
        check(set(refs.split(","))<=set(source),"unknown supporting record")
        requirements.append(dict(ID=r["ID"],優先=r["優先"],要求=r["判定したいこと"],開発参考=refs,
                                 次の作業=step["ID"],実行する操作=step["実行する操作"]))
    data = []
    for r in audit.ledger():
        state,note,actions = assess(s,r)
        todo = actions.split(",")
        entries = sorted({x for a in todo for x in steps[a]["現時点で追える証拠"].split(",")})
        independent = r["split"]=="independent"
        data.append(dict(**r,判定=state,当該行の記録=note,開発参考="-" if independent else ",".join(entries),
                         次の作業=actions,最初の操作=steps[todo[0]]["実行する操作"]))
    return data,requirements


def arms(s):
    result = []
    for name,r in sorted(s["runs"].items()):
        for tag in sorted(set(r["by_condition"])|set(r["outputs"])):
            ct = Counter(r["by_condition"].get(tag,{}))
            ex = Counter(r["outputs"].get(tag,{}))
            count = sum(ct.values())
            done = count-ct["planned"]-ct["running"]
            result.append(dict(run=name,条件=tag,登録=count,未開始=ct["planned"],開始後未終端=ct["running"],
                               終端=done,台帳正常=ct["ok"],台帳内訳=compact(ct),予測表=sum(ex.values()),
                               表内正常=ex["ok"],表内訳=compact(ex)))
    return result


def report(s,data,refs):
    dev = [r for r in data if r["split"]=="development"]
    kinds = Counter(r["判定"] for r in dev)
    assets = s["materials"]
    inv = assets["inventory"]
    n = inv["tum"]["clips"]+inv["ego"]["clips"]+inv["storage"]["recordings"]+inv["external"]["clips"]
    checks = "SHA-256照合" if assets["hash_files"] else "存在の確認"
    text = ["# 実験016の開発試験と未実施項目","",
        f"取得は {s['start_jst']} から {s['end_jst']}。実験の出力・台帳・採点資料を順に照合した。実行キューとプロセスは調べていない。","",
        "**独立実写の適格な証拠は監査対象内で0/24場面、0/240問。** 独立231行は実写不足として保留した。"
        "場所の分離、3時点の現物台帳、事前固定した質問と人による独立審査をそろえる。開発結果からの外挿は行わない。","",
        f"公開動画{n}収録とYCB-Vの3系列の抜粋、公開写真{inv['public']['input']}枚、2D合成{inv['synthetic']['frames']}枚、"
        f"3D合成144枚と後撮り54枚を別に管理した。原本・入力・マスク等の{assets['checked_files']:,}ファイルで{checks}を行った。","",
        "## 開発270行の確認結果","",
        "行別の根拠と次の操作は[条件別](ledger.tsv)、元の32要求との対応は[要求別](requirements.tsv)、"
        "全27作業の更新内容は[作業表](actions.tsv)を参照。1行の複数の作業IDは左から順にたどる。","",
        "| 区分 | 行 | 判定基準 |","|---|---:|---|"]
    meaning = {MEASURED:"指定の工程で出力を確認。開発の一部、再生、候補返却も含む。全件成功や精度確定は意味しない",
               RELATED:"別の抽出法・素材・既知領域・一部工程のみ。指定条件での比較は残る",
               GRANTED:"合成での正解情報の置換。採点可能な元質問数は別確認",
               PENDING:"対象要求の登録のみ確認。上流が終端でも対象は未開始",
               PARTIAL:"登録済みで未終端あり。プロセスの生存は不明",
               BAD:"終端・出力はあるが有効な応答を確認できない",
               NONE:"対象工程の結果を確認できない。実装や他の方式の存在で格上げしない",
               "起点未接続":"指定のI4起点からI5を呼び出す接続が未確認","撮影不足":"指定の撮影条件がそろう実写の組がない"}
    check(set(kinds)<=set(meaning),"unknown stage")
    text.extend(f"| {key} | {kinds[key]} | {msg} |" for key,msg in meaning.items())
    text.extend(["","## 実行の記録と限界","",
        "[実行別](runs.tsv)の終端には失敗を含む。[条件別の試行](arms.tsv)で開始待ち、打切り、上流失敗と表出力を区別した。"
        "1枚に複数の依頼があり、台帳の正常数を画像数に換算しない。予測表がない形式は採点ファイルを照合する。"
        "旧版のbox-requery-v1、public-rank-v1、joined-v1は判定根拠から除外した。","",
        "[根拠別の出典](evidence.tsv)ではIDごとに実行台帳と照合表を列記した。[ファイル一覧](files.tsv)は出典のSHA-256。"
        "更新中の台帳と凍結した過去の判定表は異なる時点の記録を含む。","",
        "| 参照ID | 記録の範囲 |","|---|---|"])
    text.extend(f"| {r['ID']} | {r['確認内容']} |" for r in refs.values())
    text.extend(["","## 次の作業","",
        "1. 実写の現物照合と人手による審査をD01〜D03で準備する。開発資料やAI候補の採点表を独立試験へ移さない。",
        "2. 判定が登録のみ、未終端、有効出力未確認の行は該当台帳で先に失敗・欠測・未開始を確認する。再検索はI4の起点と質問ごとの予算を固定する。",
        "3. 比較未確認の行は当該抽出条件の入力IDを決め、対象方式だけで再計算し、予測・質問・順位・根拠を保存して再監査する。","",
        "[収集と再検証の手順](../../ADVANCE.md)",""])
    return "\n".join(text).encode()


def products(s):
    refs = facts(s)
    data,requirements = reconcile(s,refs)
    runs = audit.run_rows(s)
    for row in runs:
        job = s["runs"][row["run"]]
        row.update(再利用=job["states"].get("reused",0),表の異なるコマ数=job["input_frames"],
                   台帳内訳=compact(job["outcomes"]),予測表SHA256=job["export_sha256"] or "-",
                   台帳接頭部SHA256=job["task_prefix_sha256"],設定SHA256=job["manifest_sha256"])
    files = s["materials"]["manifests"] | s["files"]
    return {"ledger.tsv":audit.table(data),"evidence.tsv":audit.table(list(refs.values())),
            "requirements.tsv":audit.table(requirements),"actions.tsv":audit.table(tab(HERE/"next.tsv")),
            "runs.tsv":audit.table(runs),"arms.tsv":audit.table(arms(s)),"REPORT.md":report(s,data,refs),
            "files.tsv":audit.table([dict(path=key,sha256=value) for key,value in sorted(files.items())]),
            "snapshot.json":packed(s)+b"\n"}


def write(folder,outputs):
    folder.mkdir(parents=True,exist_ok=False)
    hashes = {k:sha256(v).hexdigest() for k,v in outputs.items()}
    for name,raw in (outputs|{"checksums.json":packed(hashes)+b"\n"}).items():
        with (folder/name).open("xb") as f:
            f.write(raw)


def replay(folder):
    s = load(folder/"snapshot.json")
    check(s.get("schema")=="016-progress-1" and signals.versions()==s["versions"],"incompatible replay sources")
    outputs = products(s)
    hashes = load(folder/"checksums.json")
    check(set(outputs)==set(hashes),"unexpected files")
    for name,raw in outputs.items():
        check(digest(folder/name)==hashes[name] and raw==(folder/name).read_bytes(),"reproduction failed "+name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write",metavar="NEW_NAME")
    mode.add_argument("--check",metavar="NAME")
    parser.add_argument("--hash-media",action="store_true")
    args = parser.parse_args()
    if args.check:
        check(not args.hash_media,"saved replay does not access live media")
        replay(audit.destination(args.check))
        print("Verified snapshot",args.check,"501 rows")
        return
    if args.write:
        check(not audit.destination(args.write).exists(),"archive exists")
    outputs = products(signals.collect(args.hash_media))
    if args.write:
        folder = audit.destination(args.write)
        write(folder,outputs)
        replay(folder)
        print("Saved and replayed",folder)
    else:
        print(outputs["REPORT.md"].decode())


if __name__=="__main__":
    main()
