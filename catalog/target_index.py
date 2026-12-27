"""Crosswalk between the proposed end-to-end metrics and the available component studies."""

PLAN = "experiments/ROADMAP.md"
SEARCH = "experiments/016/SEARCH.md"
# Only thresholds explicitly present in the roadmap. Keep the denominator, not just a numeral.
SPECS = {
    "recall": (57, "個体×所在区間", "95%以上", 61, "枠IoU 0.5以上"),
    "top1": (58, "Top 1", "90%以上", 63, "Top 1"),
    "hit3": (59, "上位3候補以内", "95%以上", 63, "Hit@3"),
    "direct": (60, "直接と再帰", "各90%以上", 64, "直下と再帰"),
    "recursive": (60, "直接と再帰", "各90%以上", 64, "直下と再帰"),
    "error": (61, "所在を断定した回答", "2%以下", 66, "全断定中の誤案内率"),
    "coverage": (63, "回答率", "", 66, "回答率"),
    "unsupported": (63, "証拠不足問への断定率", "", 66, "証拠不足問のうち断定"),
    "mae": (63, "個数誤差", "", 64, "平均絶対誤差"),
    "last": (None, "", "", 65, "最終直接観測区間"),
}


def check_source(blobs):
    plan, search = (blobs[k].decode("utf-8-sig").splitlines() for k in (PLAN, SEARCH))
    if "目標値" not in plan[52] or "場所" not in search[70]:
        raise ValueError("Review the proposed thresholds and the comparison unit")
    for key, (n, token, limit, line, marker) in SPECS.items():
        if n and (token not in plan[n-1] or (limit and plan[n-1].split("|")[-2].strip() != limit)):
            raise ValueError("Reconcile target " + key + " with " + PLAN)
        if marker not in search[line-1]:
            raise ValueError("Reconcile metric " + key + " with " + SEARCH)


def collect(d, blobs, routes, github):
    check_source(blobs)
    index = {col: {row["id"]: row for row in d[col]} for col in ("questions", "studies", "goals", "examples")}
    if [x["id"] for x in routes] != list(SPECS):
        raise ValueError("Incomplete, duplicate or unordered target set")
    root = f"{github}/blob/{d['revision']}/"
    result = []
    for item in routes:
        key = item["id"]
        if any(not str(v).strip() or v == "-" for v in item.values()):
            raise ValueError("Missing target description " + key)
        for col in ("questions", "studies", "goals"):
            keys = item[col].split(" ")
            if set(keys) - set(index[col]) or len(keys) != len(set(keys)):
                raise ValueError(f"Invalid {col} for {key}")
        questions = item["questions"].split()
        reachable = {s for q in questions for s in index["questions"][q]["studies"]}
        if set(item["studies"].split()) - reachable or item["studies"].split()[0] not in index["questions"][questions[0]]["studies"]:
            raise ValueError("Unrelated study for target " + key)
        example = index["examples"][questions[0]]
        n, _, limit, line, _ = SPECS[key]
        result.append(dict(item, threshold=limit.removeprefix("各") or "設定なし",
                           target_type="暫定目標" if limit else "併記する指標",
                           sample=questions[0], unit=example["unit"], sample_rows=example["n"],
                           sample_source=example["path"], sample_fields=example["fields"],
                           plan_url=f"{root}{PLAN}#L{n}" if n else "-",
                           definition_url=f"{root}{SEARCH}#L{line}",
                           command="python -X utf8 catalog/query.py --example " + questions[0]))
    return result


def page(d, clean, study_link):
    by = {name: {r["id"]: r for r in d[name]} for name in ("questions","studies","goals")}
    lines = [
        "# 実用の目標ごとに分析先を選ぶ", "",
        "[結果カタログ](README.md) ｜ [目標と原表の一覧](targets.tsv) ｜ [指標の定義](../experiments/016/SEARCH.md#L57) ｜ [目標値を置いた計画](../experiments/ROADMAP.md#L51) ｜ [評価に足りないもの](questions.md#gaps)", "",
        "**今の結果で調べられるのは、発見・記録・検索の各段階です。** 目安は独立評価の前に置いた暫定値です。表の数値を実測値や合格判定として使わないでください。"
        " 先に指標を選び、「最初の表」で比較単位と列を確認します。具体的な検証手順と不足する記録は各指標の下にあります。", "",
        "|知りたいこと|暫定の目安|最初の表の対象|最初の分析資料|",
        "|---|---|---|---|"]
    for r in d["targets"]:
        first = by["studies"][r["studies"].split()[0]]
        lines.append(f"|[{clean(r['name'])}](#{r['id']})|{r['threshold']}|"
                     f"[{clean(r['unit'])}](examples.md#{r['sample']})|{study_link(first)}|")
    lines.extend(["", "## 全指標で確認すること", "",
                  "- [独立した実写と未使用問](questions.md#generalize)を区別します。8場面の独立24か所での3時点の撮影、未使用240問、独立した人の確認は揃っていません。投じた推論数や同じ写真を使った方式数で場所数を増やさないでください。",
                  "- [同じ画像を使った結果](cohorts.md)を先に調べ、同じ場所・同じ質問で差を取ります。実写と合成、開発用と独立評価用を分け、[場所別と全問の値](../experiments/016/SEARCH.md#L71)、分母、欠測、失敗を示します。",
                  "- [誤案内率](#error)には[回答率](#coverage)と[根拠不足での断定率](#unsupported)を、[一覧](#direct)には[個数の誤差](#mae)を並べます。分母が0なら算出不能です。",
                  "- 最初の表は論点の切り分けに使う抜粋です。原表や検索画面で方式と設問を指定し、対象が同じか、注釈が何を保証するかを確認してください。"])
    for r in d["targets"]:
        qs = r["questions"].split()
        links = [f"[{clean(by['questions'][qid]['question'])}](questions.md#{qid})" for qid in qs]
        refs = [study_link(by["studies"][s]) for s in r["studies"].split()]
        goals = [g + " " + by["goals"][g]["purpose"] for g in r["goals"].split()]
        definition = f"[定義]({r['definition_url']})"
        if r["plan_url"] != "-":
            definition += f" ／ [計画]({r['plan_url']})"
        lines.extend(["", f"<a id=\"{r['id']}\"></a>", "", f"## {r['name']}", "",
                      f"**{r['target_type']}　{r['threshold']}**　{r['calculation']}　{definition}", "",
                      f"**最初に開く表**　[{clean(r['unit'])}](examples.md#{r['sample']})　{r['start']}", "",
                      "分析に使う資料　" + " → ".join(refs), "", "関連する問い　" + " ／ ".join(links), "",
                      f"**読み方**　{r['caution']}", "", f"**実用判定に必要なもの**　{r['missing']}", "",
                      "[検証目的](conditions.md#purposes)　" + " ／ ".join(goals), "",
                      "~~~powershell", r["command"], "~~~"])
    return "\n".join(lines)
