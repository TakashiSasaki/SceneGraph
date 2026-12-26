"""Bind each interpretation to the particular example selected in the Japanese catalog."""
from collections import Counter

SECTIONS={
    "指定した関係":"一般写真で注釈された一つの正例を起点に、物体の両端、向き、指定関係を追います。未注釈の他の辺は採点していません。",
    "物品の枠と不在":"対象の枠、名称、明示的な不在ラベルを使い分けます。枠を付けていない領域の物が存在しないとは限りません。",
    "所在の設問":"写真と質問に指定した物品、相手、場所を照合します。実写では指定された範囲だけを評価し、合成と分けて読みます。",
    "時刻・個体・動作":"動画の参考時刻、個体の対応、動作を照合します。参照の作り方は個別の手順を確認し、現在地と最後の直接観測を区別します。",
    "合成の台本":"配置と関係が既知の入力を使います。検出を含む評価と、両端を与えたときの評価では比較できる段階が異なります。",
    "出力の挙動":"候補、順位、形式や検出枠の変化を比べます。この抽出だけでは実際の物品や所在の正誤は決まりません。",
    "処理時間":"同じ入力や実装条件で実際に計測した時間を比べます。別の機器や、これから実行する処理に直接換算できる値ではありません。",
    "計画と来歴":"試した条件、完了した範囲、出典や素材の重複を確認します。計画の行数と、完了した推論や採点の件数は別です。",
}


def attach(questions,examples,decisions):
    rules={r["id"]:r for r in decisions}
    if len(rules)!=len(decisions) or set(rules)!={q["id"]for q in questions}:
        raise ValueError("missing, unknown or repeated measurement guide")
    keys=("material","basis","comparison_unit","measure")
    for q,x in zip(questions,examples,strict=True):
        rule=rules[q["id"]]
        if (rule["ref"]!=x["ref"] or rule["id"]!=x["id"] or rule["basis"]not in SECTIONS
            or rule["material"]not in ("静止画","動画","横断")
            or not all(rule[k].strip() and "|" not in rule[k] for k in keys)):
            raise ValueError("review the selected evidence for "+q["id"])
        q.update({k:rule[k]for k in keys})


def rows(data):
    for q,x in zip(data["questions"],data["examples"],strict=True):
        yield {k:q[k]for k in ("id","question","material","basis","comparison_unit","measure")} | {
            "example_rows":x["n"],"example_unit":x["unit"],"ref":x["ref"],"source":x["path"],
            "sha256":x["sha256"],"command":"python -X utf8 catalog/query.py --example "+q["id"]}


def document(data,clean):
    items=list(rows(data))
    counts=Counter(t["basis"]for t in items)
    out=["# 分析に使う証拠から選ぶ","",
         "[総目次](README.md) ｜ [問い別の手順](questions.md) ｜ [比較表と列](examples.md) ｜ [抽出コマンド付きの一覧](basis.tsv)","",
         "たとえば、DINOの追加で関係を正しく拾えたかは[同じ60枚の比較](examples.md#add)、"
         "物品を正しく選べたかは[正例枠のある42問](examples.md#rank-photo)、"
         "撮影履歴から候補が増えたかは[中央の1枚と動画](examples.md#single-history)で調べます。"
         "候補が増えても、目的の物品をより多く見つけたとは限りません。","",
         "分類は各問いで**最初に抽出する例**に付けています。一つの研究に異なる種類の判定を含むときは、"
         "問いを開き関連資料まで確認してください。動画から1枚だけ使う比較は静止画に含めます。"
         "表の行数は写真、質問、独立した場面の数とは限りません。","",
         " ｜ ".join(f"[{c}（{counts[c]}）](#basis-{i})"for i,c in enumerate(SECTIONS,1)),""]
    for i,(category,intro) in enumerate(SECTIONS.items(),1):
        out.extend([f'<a id="basis-{i}"></a>',"",f"## {category}","",intro,"",
                    "|入力・問い|何をそろえるか|何を見るか|抽出例|","|---|---|---|---|"])
        for r in items:
            if r["basis"]!=category:
                continue
            k=r["id"]
            out.append(f"|{r['material']}　[{clean(r['question'])}](questions.md#{k})|{clean(r['comparison_unit'])}|"
                       f"{clean(r['measure'])}|[{r['example_rows']}行](examples.md#{k})|")
        out.append("")
    out.extend(["## コマンドで選ぶ","",
                "公開したカタログだけで、例えば動画で候補や順位の変化を調べる表を選べます。"
                "次に対応する ID で実際の集計行を取り出します。","",
                "~~~powershell",
                'python -X utf8 catalog/query.py basis --where material=動画 --where basis=出力の挙動 --columns id,question,comparison_unit,measure',
                "python -X utf8 catalog/query.py --example single-history","~~~","",
                "同じ画像での対応を保つには[画像群の重複](cohorts.md)、同一出力の再採点を区別するには[推論の共有](inferences.md)も確認します。"])
    return "\n".join(out)
