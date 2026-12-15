"""Build the progress-03 evidence and Japanese interpretation entirely from the fixed record."""
from collections import Counter
import progress02
import advance
from collect import check

def inventory(s):
    inv=s["materials"]["inventory"]
    p=s["extra"]["photos"]
    b=s["added"]["bin"]["images"]
    cards=[]
    def add(unit,name,n,source,scope,ref):
        files=s["materials"]["manifests"]|s["files"]
        check(all(k in files for k in ref.split(",")),"unrecorded source "+ref)
        cards.append(dict(単位=unit,資料=name,件数=n,出典と条件=source,用途と限界=scope,照合表=ref))
    for k,title,credit,scope,ref in (
        ("tum","TUM RGB-D","Sturmほか CC BY 4.0","机・室内。元動画の時刻とフレームを復元","tum_sources.json,tum_checks.json"),
        ("ego","EgoViz-120","Humaid CC BY 4.0","左目映像の開発用。追加の5収録とグループ分離","ego_sources.json,ego_attribution.json"),
        ("external","Internet Archive","作者・利用条件は収録別","屋内・倉庫など。独立候補、画面照合まで","independent_media/attribution.jsonl,independent_media/README.md"),
        ("storage","EgoViz-120 追加","Humaid CC BY 4.0","収納・移動。頭と手首は別視点。引用判定はAI仮注釈","storage_media/attribution.jsonl,storage_media/README.md"),
        ("ycb","YCB-Video","Xiangほか MIT","3系列の抜粋、計24枚。物体名と位置は公開注釈、収納経路なし","household_media/README.md,household_media/YCB_LICENSE.txt,household_media/summary.json")):
        add("実写収録",title,p["clips"][k],credit,scope,ref)
    for name,n,credit,scope,ref in (
        ("公開写真",p["public"],"Open Images・Wikimedia Commons、写真別","棚、文字、部屋。移動の時系列なし","public_media/assets.jsonl,public_media/ATTRIBUTION.md"),
        ("書籍",p["book"],"Open Images train CC BY 2.0","指定語と単語位置。書籍個体・段は未確認","books_media/credits.jsonl,books_media/README.md"),
        ("倉庫",p["rack"],"TUM fml LOCO CC0","位置と種類。120切り出しは派生物、積載・箱内は仮説","rack_media/credits.jsonl,rack_media/README.md"),
        ("WISDOM 初回",b["groups"][3],"UC Berkeley CC BY 4.0","公式trainの12配置を密度等で選択。公開可視マスク","bin_media/reference/wisdom.json,bin_media/README.md"),
        ("ARMBench",b["groups"][4],"Amazon CC BY 4.0","公式valの切り出し。同型品の可視位置と個数","bin_media/reference/armbench.json,bin_media/README.md"),
        ("WISDOM 別配置",b["groups"][5],"UC Berkeley CC BY 4.0","同じtrainの別20配置。順位をIDだけで決め、両視点を同時抽出","bin_counts/holdout/cohort.json,bin_counts/holdout/mapping.jsonl,bin_counts/holdout/README.md")):
        add("単独実写",name,n,credit,scope,ref)
    add("合成","2D",inv["synthetic"]["frames"],"自作","簡略図の台本。観測代入と予測は別","synthetic.py,inputs/synthetic_frames.jsonl")
    add("合成","3D",inv["render"]["frames"],"自作","物理配置と画素マスクを分ける","render3d/README.md,render3d_queries/pixel_summary.json")
    add("合成","3D後撮り",inv["render"]["later"],"自作","観測範囲の補完。元の締切後","render3d_queries/later_scope.json")
    check({u:sum(r["件数"] for r in cards if r["単位"]==u) for u in {r["単位"] for r in cards}}
          =={"実写収録":33,"単独実写":122,"合成":486},"material accounting")
    return cards


def facts(s):
    data=progress02.evidence(s)
    runs=s["runs"]
    add=s["added"]
    b=add["bin"]
    f=add["frames"]
    h=add["support"]
    def setref(k,kind,text,paths,names=()):
        check(set(paths)<=s["files"].keys() and set(names)<=runs.keys(),"missing proof "+k)
        data[k]=dict(ID=k,種類=kind,確認内容=text,台帳=",".join(sorted(names)) or "-",証拠表=",".join(paths))
    data["台帳"]["確認内容"]=f"{len(runs)}台帳。旧box-requery-v1、public-rank-v1と箱内transfer-v1は中断・採用外"
    data["追加素材"]["確認内容"]=f"前回52枚、初回の箱内30枚、別配置40枚。計{b['images']['total']}枚のSHA-256重複なし。近似画像・同じ在庫・学習時の既知性は未確認"
    data["追加素材"]["証拠表"]+=",MATERIALS.md,bin_media/README.md,bin_counts/holdout/README.md"
    setref("原画","開発実写・選択",
           f"14本の全{f['keys']['K3']['n']:,}枚、K2の{f['keys']['K2']['n']:,}枚はK4と同じID。順不同で{f['moved']:,}件が別位置。"
           f"保存版の復元試験は{f['restored']}件。今回の検査は入力と記録の照合。モデルの出力数に加算しない",
           ["frame_inputs/reports/"+k for k in ("lock.json","inputs.jsonl.gz","totals.tsv","replay.json")])
    def compare(name):
        a,z=[b["stats"][name+"/R2-D/"+key] for key in ("original","full")]
        return (f"{name} {a['images']}枚。位置{a['matched50']}→{z['matched50']}/{z['objects']}、"
                f"個数{a['count_exact']}→{z['count_exact']}、全件{a['supported_exact']}→{z['supported_exact']}、"
                f"平均絶対誤差{a['mae']:.2f}→{z['mae']:.2f}")
    setref("箱内","公開枠・事後探索",compare("wisdom")+"。"+compare("armbench")+"。ラベル名の正解なし",
           ["bin_counts/decisions-v1/manifest.json","bin_counts/reports-v1/summary.tsv","bin_counts/reports-v1/receipt.json"],
           ["bin-wisdom-v1","bin-armbench-v1"])
    loss=b["stats"]["transfer/R2-low/full"]
    setref("別配置","同一公式train・規則固定",compare("transfer")+f"。両視点全件一致は{b['both']}/20配置。"
           f"低閾値と同処理で位置{loss['matched50']}/{loss['objects']}、全件{loss['supported_exact']}/{loss['images']}。"
           "初回選定でtrain全体のマスクを調査済み。別環境の独立測定ではない",
           ["bin_counts/holdout/"+n for n in ("cohort.json","plan-v2.json","decisions-v1/manifest.json","reports-v1/receipt.json","reports-v1/summary.tsv")],
           ["bin-wisdom-transfer-v2"])
    failures=b["archive"]["bin-wisdom-transfer-v1"]
    setref("箱内中断","採用外",f"CPU用採点器の読込でGPU無効化。開始{runs['bin-wisdom-transfer-v1']['starts']}、"
           f"Invalid device idで失敗{failures['errors']}、終了未記録1。V2は別台帳。V1予測・件数を加算しない",
           ["bin_counts/holdout/plan.json","bin_counts/holdout/README.md",runs["bin-wisdom-transfer-v1"]["path"]+"/attempts.jsonl"],
           ["bin-wisdom-transfer-v1"])
    graph=b["graph"]
    ready=runs.get(b["name"])
    state=f"登録{ready['logical']}、終端{ready['terminal']}、採点は未照合" if ready else "専用の実行台帳は取得範囲で未確認"
    setref("箱内計画","補助・要求の展開",f"初回30枚の直接個数とR1・R3・R4・R6を比較。事前展開{sum(graph.values())}行、"
           f"既存検出参照{graph['import']}行、その他{sum(graph.values())-graph['import']}行。{state}",
           ["bin_media/graph_compare/plan.json","bin_media/graph_compare/tasks.jsonl"],[b["name"]] if ready else [])
    r=h["warehouse"]
    data["倉庫"]["確認内容"]=data["倉庫"]["確認内容"].split("切り出し")[0]+"分割後は倉庫分割を参照"
    setref("倉庫分割","公開枠・固定分割",f"LOCO6枚から120窓。{h['windows']}画像条件、短辺32画素未満{h['small']}枠。"
           f"1語ずつ低閾値で種類拡張・位置一致は全景{r['full-name']}、全景＋4＋16分割{r['all-name']}、"
           f"同義語で統合し境界を除くと{r['all-alias_inner']}/299。個数と物理的な積載は別",
           ["measurements/rack-windows-v1.json",".local/rack-join-v1/scores.jsonl.gz","rack_small/reports/native-v1/manifest.json",
            "rack_small/reports/prompt-v1/manifest.json"],[n for n in runs if n.startswith("rack-tiles-")])
    stats=h["schema"]
    order="、".join(m+" "+"→".join(str(stats[m+"/"+k]["ok"]) for k in ("baseline","root","root_and_fields")) for m in "QG")
    setref("日用品順序","公開実写・診断",f"3枚と残り21枚でR1の正常終了（元→ルート変更→内部も変更）は各24枚で{order}。"
           "3枚の別名変更と短文化・反復設定は別対照。元の失敗は維持",
           ["schema_order/reports/summary.json","schema_order/remaining/summary.json","measurements/household-repeat-v1.json",
            "measurements/household-search-schema-v1.json"],["household-schema-v1","household-schema-rest-v1","household-repeat-v1"])
    limits=h["limit"]
    line="、".join(f"{k} {limits[k]['ok']}/{limits[k]['correct']}/{limits[k]['unmatched_returned']}" for k in ("original","repeat","extend","zero"))
    setref("生成上限","公開実写・選択診断",f"Gemmaの24件を終了状態等で選択。正常／品名一致／公開枠に未対応の回答は{line}。"
           "失敗率の一般化や元応答の差し替え不可",["measurements/household-limit-v1.json"],["household-limit-v1"])
    q=h["search"]
    m=[q["recheck/oneproduct/"+n+"/product"] for n in ("D-representative","agree-crop")]
    setref("商品再確認","公開注釈・開発",f"YCB-Vで位置対応{h['counts']['matched']}、品名一致D代表{h['classes']['D-representative']}→Q切り出し{h['classes']['Q-crop']}。"
           f"3系列全体の検索で品名・位置の先頭一致は検出代表{m[0]['top1']}→切り出し合意"
           f"{m[1]['top1']}/{m[1]['positive']}品。未注釈は不在と断定できない。親・経路・時刻全ての一致は未評価",
           ["measurements/household-search-recheck-v1.json",".local/household-search-recheck-v1/assessment.jsonl",
            "measurements/household-search-vote-v1-fixed.json",".local/household-search-vote-v1/pairs.jsonl"],
           ["household-recheck-v1"])
    setref("日用品順位","実写系列内・開発",f"順位明細{h['rankings']:,}行。I2の再確認表{h['audit']:,}行。"
           "E5・画像・融合・語句。質問や候補の繰返しを含む。I4で全経路がそろう根拠にはならない",
           ["runs/household-rank-solo-v1/assessments.jsonl.gz","household_rank_review/review.json","measurements/household-rank-solo-v1.json"],
           ["household-rank-solo-v1"])
    q=h["ordered"]
    setref("引用","公開実写・AI仮注釈",f"5収録の時刻順の引用指示40件で直近の引用{q['last_cited']}、"
           f"2時点の引用{q['pair_cited']}、全履歴の引用{q['chain_covered']}。人の根拠審査は未確認",
           ["storage_replay/reports/summary.json","storage_replay/prompt_trial/reports/ordered.jsonl",
            "storage_replay/prompt_trial/reports/summary.json"],["ordered-v1"])
    setref("語句","3D合成・再生",f"語句照合の再生{h['phrase']:,}行。条件や質問の繰返し。実写の事例数に含めない",
           ["render_phrase/reports/dev-v1/manifest.json","render_phrase/reports/dev-v1/questions.jsonl.gz"])
    setref("費用","実写開発・処理記録",f"日用品R0〜R2の費用表で試行{h['cost_attempts']:,}件。初期化等と実推論を区別。"
           "実地点の案内時間と全工程費用は未確認",["cost_audit/reports/base-v1/summary.json"])
    return data


def report(s,ledger,facts,links):
    runs=s["runs"]
    dev=[r for r in ledger if r["split"]=="development"]
    counts=Counter(r["判定"] for r in dev)
    prior=Counter(r["前版判定"] for r in dev)
    inv=s["added"]["bin"]["images"]
    frames=s["added"]["frames"]["keys"]
    changes=[r for r in dev if r["前版判定"]!=r["判定"]]
    focus=["bin-wisdom-v1","bin-armbench-v1","bin-wisdom-transfer-v1","bin-wisdom-transfer-v2","bin-graphs-v1",
           "household-common-v1","household-recheck-v1","household-schema-v1","household-schema-rest-v1",
           "household-repeat-v1","household-limit-v1","household-rank-solo-v1","ordered-v1",
           "book-common-v1","rack-common-v1","rack-tiles-common-v1","rack-tiles-logistics-v1","rack-tiles-single-v1",
           "i5-tum-q03-v1","box-requery-v2"]
    out=["# 016　追加の箱内実写と開発条件の照合","",
         f"取得は **{s['start_jst']} から {s['end_jst']}（JST）**。通常の台帳は {s['interval_end']} まで、"
         "追加の照合はその後に読み取った。実行台帳の最終記録は各行にUTCで示す。実行キューとプロセスを調べていない。","",
         "**開発用の材料は公開実写33収録・単独写真122枚と合成486枚。** "
         "この範囲で、別の場所・現物照合・3時点の記録・未使用質問・独立した人の審査までをそろえた証拠は0/24場面、0/240問。"
         "独立231行の判定は全て保留。これは取得できた証拠の件数であり、正解率ではない。","",
         "## 素材をどう数えたか","",
         "- 収録はTUM 6、EgoViz 8、Internet Archive 11、収納5、YCB-V 3。視点や抜粋を別収録として加算しない。",
         f"- 写真は旧38＋書籍8＋倉庫6＋WISDOM初回24＋ARMBench 6＋別配置40。{inv['total']}画像のファイル重複なし。"
         "別の圧縮、同じ場所や物品、学習時の既知性は確認できない。切り出した窓や動画のコマも加算しない。",
         "- 合成は2D 288枚、3D 144枚と元の締切後の追加54枚。台本、可視画素、推論結果をそれぞれ区別した。",
         "- [用途・作者・利用条件と元台帳](materials.tsv)から[ファイル別の検査値](files.tsv)を追える。"
         "取得時の出典台帳を照合した。公開サイトの利用条件をこの監査で再取得していない。","",
         "## 箱の個数を後から確かめられるか","",
         "初回は既存結果を見た後に規則を作り、別配置は同じ規則を固定した。標準閾値で元の候補→重複、大枠、集合、端の候補を除いた結果を示す。"
         "位置は種類を問わずIoU 0.50以上の1対1対応。全件一致では個数と全個体の位置の両方が必要。",""]
    for key in ("箱内","別配置","箱内中断","箱内計画"):
        out.extend([f"- **{key}**　{facts[key]['確認内容']}"])
    out.extend(["","[初回30枚](../../../bin_counts/RESULTS.md)・[別配置40枚](../../../bin_counts/holdout/RESULTS.md)。"
                "可視個体の照合結果から、遮蔽下の中身や閉めた後の所在は判断できない。","",
                "## 501行への対応","",
                f"[判定表](ledger.tsv)に同じ501 IDを残し、[前版](../progress-02/REPORT.md)との判定差分は開発{len(changes)}行。"
                f"[直接関係する追加証拠](changes.tsv)は開発{len({v['condition_id'] for v in links})}行に対して{len(links)}組。"
                "工程ごとの参考は[33要求](requirements.tsv)と[27作業](actions.tsv)に分けた。"
                "箱内の規則や商品の21択など、元の計画に対応する条件がない追加処理は別枠のままとした。","",
                "|開発270行の判定|前版|今回|","|---|---:|---:|"])
    out.extend(f"|{k}|{prior[k]}|{counts[k]}|" for k in sorted(prior.keys()|counts.keys()))
    out.extend(["","開発出力ありには一部収録での処理、既存出力の再生や候補返却までの試験も含む。"
                "補助試験のみは別素材・別起点・一部工程に限る。台本・正解対照は正解情報を与えた診断。"
                "全条件の実行率、残り時間、必要な推論件数には換算していない。","",
                "### 14本の原画と抽出","",
                "|方法|対象|保存済み|元映像から復元|","|---|---:|---:|---:|"])
    out.extend(f"|{k}|{v['n']:,}|{v['stored']:,}|{v['stream']:,}|" for k,v in sorted(frames.items()))
    out.extend(["",facts["原画"]["確認内容"]+"。K4は追跡を使わない対照。区分は同じコマを含むため行を合計しない。","",
                "### 実行台帳","",
                f"[{len(runs)}台帳](runs.tsv)と[条件別の試行](arms.tsv)。初回の中断を除き、開始の後に終端を確認できなかった要求は"
                f" **{progress02.active_summary(s)}**。その後の動作や終了は不明。正常終了には空出力と不正解もあり、"
                "終端には上流失敗・打切りを含む。予測表を出力しない形式は別の照合表を参照。","",
                "|実行名|登録|未開始|開始後未終端|終端|正常|予測表行|正常以外の終端|",
                "|---|---:|---:|---:|---:|---:|---:|---|"])
    for name in focus:
        if name in runs:
            d=runs[name]
            st=Counter(d["states"])
            bad={k:v for k,v in d["outcomes"].items() if k not in ("planned","running","ok")}
            out.append(f"|{name}|{d['logical']}|{st['planned']}|{st['running']}|{d['terminal']}|{d['success']}|"
                       f"{d['exported']}|{advance.compact(bad)}|")
    out.extend(["","### 採点・診断の範囲",""])
    for key in ("日用品順序","生成上限","商品再確認","日用品順位","倉庫分割","引用","語句","費用","I5窓"):
        out.append(f"- **{key}**　{facts[key]['確認内容']}")
    out.extend(["","[補助試験と出典](evidence.tsv)。同じ応答を再利用した検査を追加の推論に数えない。"
                "複数時点の引用40件は同じ10問を対象にしており、40件の別質問でも独立審査でもない。","",
                "## 次に進められる実験","",
                "1. **既存画像で照合できるものを優先**。初回の箱内30枚で直接の個数とR1、R3、R4、R6の回答を比較する。"
                "参照だけのDINOと実際の生成を分ける。書籍は単語位置付き24問の上流を点検し、成功・空・打ち切りと同点を分けて集計する。",
                "2. **残る上流と検索を接続**。I5はTUMの既存起点から質問・根拠・最終順位を通す。"
                "同じK2候補でI2/I4の語句・文字ベクトル・画像ベクトル・融合を比較し、別の動画にも抽出方式を拡張する。"
                "採点前に台帳を読み直し、未登録・未終端・失敗を分けて重複を避ける。",
                "3. **現物確認は並行して準備**。多段の入れ子、出し入れ、閉じた親の移動と再訪を別の場所で記録し、"
                "観測不能、推定、不明の許容条件を事前固定。未使用の質問に対する経路と根拠を人が独立に照合する。","",
                "[再検証手順](../../PROGRESS03.md)・[取得時点の記録](snapshot.json)",""])
    return "\n".join(out).encode()
