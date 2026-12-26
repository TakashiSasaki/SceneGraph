"""Build the Japanese GitHub index, standalone HTML and normalized ledgers."""
import argparse
import base64
import gzip
import hashlib
import json
import re
from collections import Counter
from urllib.parse import quote

import cohorts
import examples
import report_tables
from capture import HERE, tsv
from evidence import BASE, GITHUB, KINDS, LEDGER, SCENES, SCENE_3D, SUBSETS, check, compact, git, make

VERSIONS = HERE / "src" / "revision.txt"
LABELS = {"experiments": "全体", "reproduce": "追試・追加分析"}


def clean(text):
    return re.sub(r"\s+", " ", text).replace("|", "&#124;").replace("[", "［").replace("]", "］").strip()


def label(s):
    return LABELS.get(s, "実験" + s)


def link(path, title="", prefix="../"):
    return f"[{clean(title or path.split('/')[-1])}]({prefix}{quote(path, safe='/._-')})"


def study_link(s, short=False, prefix="series/"):
    title = label(s['series']) if short else s['name']
    return f"[{clean(title)}]({prefix}{s['series']}.md#{s['id']})"


def src_link(s, prefix="../"):
    return link(s["primary"], label(s["series"]) + "　" + s["name"], prefix)


def table(rows):
    return tsv(list(rows[0]), rows)


def zipped(content):
    return gzip.compress(content, compresslevel=7, mtime=0)


def start(d):
    rev = d["revision"]
    return f"[収録した版 {rev[:8]}]({GITHUB}/tree/{rev})"


def overview(d, studies):
    qs = d["questions"]
    sections = list(dict.fromkeys(q["area"] for q in qs))
    links = " ｜ ".join(f"[{name}](#{'section-' + str(i)})" for i, name in enumerate(sections, 1))
    lines = [
        "# シーングラフ実験の結果カタログ",
        "",
        f"実験001〜016と公開後の追試から、**{len(qs)}の問い**を起点に **{len(studies)}項目**を探せます。"
        "最初に見る結果を左に、その数値がどの条件で成り立つかを右に示します。",
        "",
        f"**[検索版を保存する]({GITHUB}/raw/refs/heads/master/catalog/index.html)**　"
        "保存した `index.html` をブラウザーで開くと、質問文・資料名・列名・ファイル名で検索できます。"
        "ダウンロード済みのカタログだけで閲覧と絞り込みができます。外部の原表を開くときはGitHubまたは手元のリポジトリを選びます。",
        "",
        "**[結果から探す](observations.md)** ｜ [問い別の抽出例](examples.md) ｜ [報告の表](reports.md) ｜ [8場面・日本語36問](cases.md) ｜ [同じ画像を使った実験](cohorts.md) ｜ [比較方法と限界](questions.md) ｜ "
        "[実験番号から探す](#series) ｜ [実行記録の版](versions.md) ｜ [全ファイルと再集計](METHOD.md) ｜ [最新の進捗](../experiments/PROGRESS.md)",
        "",
        "[動画で2モデルの候補を見比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/requery/view.html)　"
        "同じ13秒のコマでも枠が重ならない例を最初に表示します。[全751枚の画像を含む版の作成](../reproduce/inventory/requery/README.md#画面の検算と全コマを含む版の作成)", "",
        "## 分析を始めるとき",
        "",
        "- **一般の静止画**　[独立60枚の比較](../experiments/015/replication/INDEPENDENT.md)で、"
        "同じ画像に対する両端の検出と向きが合った関係を見比べます。開発40枚は原因を調べるときに使います。",
        "- **収納した物品**　[実写16枚と合成8枚](cases.md)で物品、直接の相手、指定した経路、一覧を分けます。"
        "原画での確認には[追試手順](../reproduce/cases/location/README.md)が使えます。",
        "- **過去の所在**　[別の公開動画25本](../experiments/016/perception_valid/RESULTS.md)で最後の目撃を、"
        "[収納5収録](../reproduce/inventory/storage-v1/README.md)でその後の移動を調べます。",
        "",
        "同じ画像や応答を別方式で採点した行が含まれます。**条件数・応答数・質問数・独立した場面数を分けてください。** "
        "全実験を通した一つの正解率にはできません。数値は各資料の収録範囲での観測です。",
        "", links, "",
    ]
    for i, section in enumerate(sections, 1):
        lines += [f'<a id="section-{i}"></a>', "", "## " + section, "",
                  "|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|",
                  "|---|---|---|"]
        for q in qs:
            if q["area"] != section:
                continue
            s = studies[q["studies"][0]]
            first = src_link(s) + " ／ " + link(s["tables"][0], "原表・資料")
            lines.append(f"|[{q['question']}](questions.md#{q['id']})|{first}|{q['point']}|")
        lines.append("")
    lines += ['<a id="series"></a>', "", "## 実験番号から探す", "",
              "|実験と関連資料|最初の参照先|項目|文書|Gitファイル|", "|---|---|---:|---:|---:|"]
    cnt = Counter(x["series"] for x in d["files"])
    for num in dict.fromkeys(s["series"] for s in studies.values()):
        group = [s for s in studies.values() if s["series"] == num]
        lines.append(f"|[{label(num)}](series/{num}.md)|{link(group[0]['primary'], group[0]['name'])}|"
                     f"{len(group)}|{sum(len(x['docs']) for x in group)}|{cnt[num]:,}|")
    lines += ["", "## 収録範囲", "",
              f"{start(d)} の `experiments/` と `reproduce/` の全 {len(d['files']):,} ファイル、"
              f"うち {len(d['docs'])} 文書。[分析用の表・資料](tables.tsv)は {len(d['tables'])} 件です。"
              f"公開データは [{len(d['packages'])} 個の ZIP](packages.tsv) と、"
              f"[実行集計の所在](runs.tsv)を照合しています。",
              "",
              "これは指定版の索引です。進行中の実験は実行ファイルが存在しても採点が終わっているとは限りません。"
              "条件台帳は[過去の固定版](../reproduce/inventory/README.md)を保持し、"
              "[実行記録の版](versions.md)で同じ設定の時点差、手元の集計、公開済みの別形式の履歴を区別します。"
              "解析の再現には [収録方法と検算](METHOD.md) を参照してください。"]
    return "\n".join(lines)


def report_index(d, studies):
    tabs = d["reports"]
    groups = {}
    for r in tabs:
        groups.setdefault(r["study"], []).append(r)
    intro = [
        "# 報告の中の表を探す", "",
        "[問い別](questions.md) ｜ [結果から探す](observations.md) ｜ [列名と原文の行番号](reports.tsv) ｜ "
        "[行データ](report-rows.tsv.gz) ｜ [抽出方法](METHOD.md) ｜ " + start(d), "",
        f"報告・計画・追試の文書{len(set(r['path'] for r in tabs))}件から"
        f"{len(tabs):,}表、本文{len(d['report_rows']):,}行を収録。"
        "このページで資料を選ぶと、その資料内の見出しと表のIDを確認できます。"
        "検索版の「報告の表」では列名やセル内の語でも絞り込み、表単位で保存できます。", "",
        "予定、条件の説明、過去の途中経過、表の再掲も含みます。原文で分母と時点を確認してください。", "",
        "~~~powershell", "python -X utf8 catalog/query.py reports --where study=test --columns id,heading,fields",
        "python -X utf8 catalog/query.py --report test-L13", "~~~", "",
    ]
    blocks = []
    for num in dict.fromkeys(s["series"] for s in studies.values()):
        items = [s for s in studies.values() if s["series"] == num and s["id"] in groups]
        if not items:
            continue
        blocks.extend([f'<a id="r-{num}"></a>', "", "## " + label(num), "",
                       "|分析資料|表数|行数|主な見出し|", "|---|---:|---:|---|"])
        for s in items:
            entries = groups[s["id"]]
            names = list(dict.fromkeys(x["heading"] for x in entries))
            titles = " ／ ".join(names[:2]) + (" ほか" if len(names) > 2 else "")
            blocks.append(f"|{study_link(s)}|{len(entries)}|{sum(x['rows'] for x in entries)}|{clean(titles)}|")
        blocks.append("")
    return "\n".join(intro + blocks)


def observation_link(row):
    return f"[原文 {row['first']}〜{row['last']}行]({row['url']})"


def findings(d, studies):
    notes = d["observations"]
    preferred = ("検出", "候補", "品名", "関係", "方向", "収納", "個数", "時刻", "順位", "動作", "追跡",
                 "不在", "文字", "視点", "可視性", "合意", "形式", "費用", "重複", "対照", "追試")
    topics = list(dict.fromkeys(r["topic"] for r in notes))
    topics.sort(key=lambda t: preferred.index(t) if t in preferred else len(preferred))
    groups = {k: [r for r in notes if r["topic"] == k] for k in topics}
    lines = ["# 結果から探す", "",
             "[問いから選ぶ](questions.md) ｜ [画像の重複](cohorts.md) ｜ "
             "[全項目の表](observations.tsv) ｜ " + start(d), "",
             "各項目から、分析の手掛かりになる一つの結果や前提を選びました。"
             "元の表を開くには資料名を、根拠の行を読むには右端を選びます。", "",
             "数字の単位は写真、画像中の物体、質問、応答など、資料によって異なります。"
             "1枚に正例を1件だけ指定した実験では、ほかに返した辺の正しさは未確定です。"
             "未審査、撮影計画、配布範囲の説明も区別して載せています。", "",
             " ｜ ".join(f"[{t} {len(groups[t])}](#metric-{i})" for i, t in enumerate(topics, 1)), ""]
    for i, t in enumerate(topics, 1):
        lines += [f'<a id="metric-{i}"></a>', "", "## " + t, "",
                  "|資料|区分|観測内容または前提|該当箇所|", "|---|---|---|---|"]
        for r in groups[t]:
            s = studies[r["study"]]
            lines += [f"|{label(s['series'])}　{study_link(s)}|{s['kind']}|"
                      f"{clean(r['finding'])}|{observation_link(r)}|"]
        lines += [""]
    return "\n".join(lines)


def version_page(d):
    runs, extra = d["runs"], d["extra_records"]
    published = {p["package"]:p["release"] for p in d["packages"]}
    def pack(name):
        if name=="-":
            return "同じ記録の配布未確認"
        return f"[{name}]({GITHUB}/releases/tag/{published[name]})"

    latest = [x for x in runs if x["latest"]]
    repeated = [x for x in latest if x["versions"]>1]
    by_type = Counter(x["record_type"] for x in latest)
    lines = ["# 実行記録の版と公開範囲", "", "[カタログ](README.md) ｜ [設定ごとに最後の記録](latest-runs.tsv) ｜ "
             "[時点別の全記録](runs.tsv) ｜ [共通集計以外の資料](src/archive_other.tsv) ｜ [検算方法](METHOD.md)", "",
             f"実行記録{len(runs):,}件のうち、設定ファイルが同じで収録時点が複数あるものは{len(repeated)}組です。"
             f"最も新しい記録を残すと{len(latest):,}件です。設定が違えば同名でも別々にしています。"
             "条件別の計時や同じ画像の再利用もあるので、これは独立した実験数を表しません。", "",
             f"最後の記録で共通集計があるものは{by_type['summary']}件です。"
             f"共通集計がなくても、配布ZIPから{by_type['events']}件のタスク履歴と"
             f"{by_type['seal']}件の別形式の完了記録を確認できます。"
             f"設定以外を確認できなかったものは{by_type['registration']}件です。", "",
             "登録ファイルと共通集計が両方とも同じ場合、配布先が違っても1件です。"
             "[ZIP別の収録先](src/archive_runs.tsv)はすべて残し、実行一覧では小さいZIPを先に案内します。"
             "例えば家庭用品の反復24件は最初の台帳と個別の配布版で同じ試行です。", "",
             "## 同じ設定を何度か収録したもの", "",
             "一番右は記録を収録したZIPです。復元できる範囲はその時点までで、追試に画像など別のZIPを使う場合があります。"
             "件数は各時点の共通集計に残った未終了タスクです。対象を絞った実験では使わない段階が残るため、"
             "未終了タスクと今後の実行予定は一致しません。", "",
             "|実行名|古い時点からの未終了数|最後の記録日時（UTC）|最後の記録の公開状況|最も新しい公開版|",
             "|---|---|---|---|---|"]
    for x in sorted(repeated,key=lambda r:r["path"]):
        entries = sorted((r for r in runs if r["registration_sha256"]==x["registration_sha256"]),
                         key=lambda r:r["version"])
        name = x["path"].split("/")[-2]
        counts = " → ".join(r["open"] for r in entries)
        state = "公開済み" if x["archive"]!="-" else "手元の集計"
        lines.append(f"|`{name}`|{counts}|{x['utc'][:19].replace('T',' ')}|{state}|{pack(x['newest_archive'])}|")
    lines += ["", "## 共通集計がない場合の読み方", "",
              "タスク履歴では各IDの最終状態を使い、完了時の応答状態と選択された試行を突き合わせました。"
              "抜粋はタスク履歴のみの照合です。元の44件すべての生応答を配布しているわけではありません。"
              "結果の数値を読む際は、正しさを示す指標と処理状態を区別してください。", "",
              "|履歴|配布ZIP|全タスク|完了|正常出力|失敗出力|未終了|",
              "|---|---|---:|---:|---:|---:|---:|"]
    for x in extra:
        if x["kind"] not in ("events","excerpt"):
            continue
        suffix = "（抜粋）" if x["kind"]=="excerpt" else ""
        lines.append(f"|`{x['root'].split('/')[-1]}`{suffix}|{pack(x['package'])}|{x['tasks']}|"
                     f"{x['finished']}|{x['ok']}|{x['failed']}|{x['open']}|")
    lines += ["", "## 検索・画像の別形式の完了記録", "",
              "個別の実行のほか、検索の後処理や視点の追加なども含みます。"
              "表には記録自体に明記された数値を載せました。空欄は対象数を表示していない記録です。"
              "同じ画像や同じ検索要求を別の条件で数えた行を合算しないでください。", "",
              "|実行または処理|完了記録|収録数|配布ZIP|","|---|---|---|---|"]
    for x in extra:
        if x["kind"]=="seal":
            count = f"{int(x['n']):,} {x['measure']}" if x["n"]!="-" else ""
            lines.append(f"|`{x['root'].split('/')[-1]}`|`{x['path'].split('/')[-1]}`|{count}|{pack(x['package'])}|")
    return "\n".join(lines)


def example_page(d):
    samples = examples.for_browser(d["example_rows"])
    report_rows = {r["id"]:r for r in d["reports"]}
    lines = ["# 問いごとの最初の比較", "", "[総目次](README.md) ｜ [比較手順と制約](questions.md) ｜ "
             "[選択規則](src/examples.tsv) ｜ [列と抽出条件](examples.tsv) ｜ [検算方法](METHOD.md)", "",
             "問いごとに最初に比較する表を一つ選びました。全行を開くと出典と同じ並びの値、"
             "または指定した列の抜粋が読めます。同じ原表を別の問いに使うことがあります。"
             "表の行数は標本数と一致するとは限りません。", "",
             "リポジトリ直下で各コマンドを実行すると、その問いの表をTSVで出力します。"
             "検索版HTMLの「問い」からも保存できます。", ""]
    for q, x in zip(d["questions"],d["examples"],strict=True):
        key = q["id"]
        fields = json.loads(x["fields"])
        rows = samples[key]
        if x["type"] == "report":
            original = "[掲載箇所](" + report_rows[x["ref"]]["url"] + ")"
        else:
            original = link(x["path"])
        lines += [f'<a id="{key}"></a>', "", f"## {q['question']}", "",
                  "**" + x["unit"] + "**　" + x["read"], "",
                  f"{original} ／ {clean(x['selection'])} ／ [注意点と関連資料](questions.md#{key})", "",
                  f"`python -X utf8 catalog/query.py --example {key}`", "",
                  f"<details><summary>{len(rows)}行 × {len(fields)}列を開く</summary>", ""]
        def safe(s):
            s = clean(s).replace("&", "&amp;").replace("&amp;#124;", "&#124;")
            return s.replace("<", "&lt;").replace(">", "&gt;").replace("`", "&#96;")
        lines += ["|"+"|".join(map(safe,fields))+"|", "|"+"---|"*len(fields)]
        lines += ["|"+"|".join(map(safe,row))+"|" for row in rows]
        lines += ["", "</details>", ""]
    return "\n".join(lines)


def guide(d, studies):
    lines = ["# 問いごとの分析手順", "", "[総目次](README.md) ｜ [収納の質問一覧](cases.md) ｜ " + start(d),
             "", "順序は分析するときの推奨順です。先頭が主な比較、その後は説明・失敗の内訳・追試を調べる資料です。"
             "リンク先で実際の結果、指標、追加のデータを確認できます。", ""]
    last = None
    for q in d["questions"]:
        if q["area"] != last:
            last = q["area"]
            lines += ["## " + last, ""]
        s = studies[q["studies"][0]]
        lines += ['<a id="' + q["id"] + '"></a>', "", "### " + q["question"], "",
                  q["point"], "", "**最初に開く資料**　" + src_link(s) + " ／ " + link(s["tables"][0]), "",
                  q["how"], "", "**解釈の範囲**　" + q["limit"], "",
                  f"**[比較する行と列を確認](examples.md#{q['id']})**　"
                  f"`python -X utf8 catalog/query.py --example {q['id']}`", "",
                  "**関連する分析**　" + " → ".join(study_link(studies[k]) for k in q["studies"]), ""]
        if q["id"] in {"desk", "add", "last-seen", "requery", "format"}:
            lines += ["[箱の候補と応答の状態を2方式で比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/requery/view.html) "
                      "／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)", ""]
        if q["id"] == "sampling":
            lines += ["[6選択法と収録別のコマの重複](sampling.md)", ""]
        if q["id"] == "reuse":
            lines += ["[画像群の交差表と元画像の明細](cohorts.md)", ""]
    return "\n".join(lines)


def series_page(num, d, qmap):
    lines = ["# " + label(num) + " の分析資料", "", "[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ " + start(d), ""]
    selected = [s for s in d["studies"] if s["series"] == num]
    lines += [" ｜ ".join(study_link(s, prefix="") for s in selected), ""]
    titles = {x["path"]: x["title"] for x in d["docs"]}
    columns = {x["path"]: x for x in d["tables"]}
    notes = {r["study"]: r for r in d["observations"]}
    for s in selected:
        obs = notes[s["id"]]
        lines += [f'<a id="{s["id"]}"></a>', "", f'## {s["name"]}', "",
                  f'**{s["kind"]}**　' + link(s["primary"], titles[s["primary"]], "../../"), "",
                  f'**{obs["topic"]}**　{obs["finding"]}　{observation_link(obs)}', "",
                  s["reading"], "",
                  "|分析用の資料|データ行|先頭の列・フィールド|", "|---|---:|---|"]
        for p in s["tables"]:
            data = columns[p]
            headers = data["fields"].split()
            fields = " ".join(headers[:16]) + (" …" if len(headers) > 16 else "")
            path = p.removeprefix("experiments/" + num + "/").removeprefix(num + "/")
            lines.append(f'|{link(p, path, "../../")}|{data["rows"]}|`{clean(fields)}`|')
        related = [r for r in d["reports"] if r["study"] == s["id"]]
        if related:
            lines += ["", f'<details><summary>報告の表を開く　{len(related)}表</summary>', "",
                      "|表のID|見出し|行数|掲載文書|", "|---|---|---:|---|"]
            for r in related:
                lines.append(f'|[`{r["id"]}`]({r["url"]})|{clean(r["heading"])}|{r["rows"]}|'
                             f'{link(r["path"], r["role"] + " " + r["path"].split("/")[-1], "../../")}|')
            lines += ["", "</details>"]
        if s["docs"][1:]:
            lines += ["", "**関連文書**", ""] + [
                "- " + link(p, titles[p], "../../") + "　`" + p.split("/")[-1] + "`" for p in s["docs"][1:]]
        lines += ["", "**分析の問い**　" + " ｜ ".join(f"[{qmap[k]['question']}](../questions.md#{k})" for k in s["questions"]), ""]
    return "\n".join(lines)


def case_page(d):
    lines = ["# 収納の静止画で実際に尋ねた36問", "", "[総目次](README.md) ｜ [設問の定義](../" + BASE +
             "evaluation/queries.jsonl) ｜ [画像の出典](../" + BASE + "panel/catalog.jsonl) ｜ "
             "[採点規則](../" + BASE + "metric.py)", "",
             "実写16枚と合成8枚。所在24問、指定した収納先の一覧10問、中身の特定を控える2問があります。"
             "設問ごとに基本14方式、検出4方式、転用12方式の記録を並べました。"
             "検出4方式は基本14方式と予測・判定が同一です。**実質26条件×36問＝936件**。"
             "同じ画像・同じ設問の反復を独立標本数に使わないでください。", "",
             "一覧の「指定した収納先」は参照欄の `anchor` です。所在は `found` が対象を先頭に選べたか、"
             "`first` が最初の関係の一致、`full` が指定経路の一致を表します。"
             "実写には部分的な仮参照が含まれます。グラフ側の失敗と検索時の失敗は別の列です。", "",
             "[再掲を除いた936行](unique-answers.tsv) ｜ [掲載順の全1,080行](answers.tsv) ｜ [元の写真を開くための準備](../reproduce/cases/location/README.md) ｜ "
             "[画像を指定しない場合](../" + BASE + "search/across/README.md)", ""]
    for key, name in SCENES.items():
        lines += [f"## {name}", "", f"[比較手順](questions.md#{key}) ｜ 写真の分類 `{key}` ｜ [3Dの表]"
                  f"(../reproduce/inventory/render-v1/questions.tsv.gz) では `{SCENE_3D.get(key, key)}`", "",
                  "|質問ID・判定明細|資料|種類|質問|参照情報|", "|---|---|---|---|---|"]
        for index, q in enumerate(d["cases"]):
            if q["scene"] != key:
                continue
            first = 2 + index * 30
            ref = json.loads(q["reference"])
            where = " → ".join(ref["path"]) if "path" in ref else ref.get("anchor", "—")
            medium = "実写" if q["medium"] == "real" else "合成"
            lines.append(f"|[{q['question']}](answers.tsv#L{first}-L{first+29})|{medium}|"
                         f"{KINDS[q['kind']]}|{q['ja']}|`{clean(where)}`|")
        lines.append("")
    return "\n".join(lines)
def generate(d):
    files = {}
    studies = {s["id"]: s for s in d["studies"]}
    qs = {q["id"]: q for q in d["questions"]}
    case_order = {c["question"]: i for i, c in enumerate(d["cases"])}
    d["answers"].sort(key=lambda a: (case_order[a["question"]], list(SUBSETS).index(a["family"]), a["condition"]))

    def doc(path, text):
        files[path] = (text.rstrip() + "\n").encode("utf-8")

    doc("README.md", overview(d, studies))
    doc("questions.md", guide(d, studies))
    doc("examples.md", example_page(d))
    doc("versions.md", version_page(d))
    files["latest-runs.tsv"] = table([r for r in d["runs"] if r["latest"]])
    doc("observations.md", findings(d, studies))
    doc("reports.md", report_index(d, studies))
    doc("cases.md", case_page(d))
    doc("sampling.md", cohorts.sample_overview(d["sampling"]))
    doc("cohorts.md", cohorts.overview(d["cohorts"], d["overlap"], studies))
    for num in sorted({s["series"] for s in studies.values()}):
        doc(f"series/{num}.md", series_page(num, d, qs))
    for k in ("docs", "tables", "cases", "answers", "runs", "packages", "cohorts", "overlap", "observations", "reports", "sampling", "examples"):
        files[k + ".tsv"] = table(d[k])
    files["report-rows.tsv.gz"] = zipped(table(d["report_rows"]))
    files["example-rows.tsv.gz"] = zipped(table(d["example_rows"]))
    files["unique-answers.tsv"] = table([a for a in d["answers"] if a["duplicate_of"] == "-"])
    for k in ("files", "members"):
        files[k + ".tsv.gz"] = zipped(table(d[k]))
    files["routes.tsv"] = table([
        dict(question=q["id"], rank=i, study=k, series=studies[k]["series"],
             primary=studies[k]["primary"], data=" ".join(studies[k]["tables"]))
        for q in d["questions"] for i, k in enumerate(q["studies"], 1)
    ])
    template = (HERE / "src" / "template.html").read_text(encoding="utf-8")
    check(template.count("<!--DATA-->") == 1 and template.count("<!--PATHS-->") == 1, "HTML template")
    view = {k: v for k, v in d.items() if k not in ("files", "panel", "members", "report_rows", "example_rows")}
    view.update(exampleCells=examples.for_browser(d['example_rows']),
                reportCells=report_tables.by_table(d["report_rows"]), scenes=SCENES, kinds=KINDS, subsets=SUBSETS, labels=LABELS, github=GITHUB,
                fileCount=len(d["files"]), ledger=LEDGER)
    data = compact(view).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    packed = base64.b64encode(files["files.tsv.gz"]).decode("ascii")
    panel = base64.b64encode(zipped(compact(d["panel"]).encode("utf-8"))).decode("ascii")
    check(template.count("<!--PANEL-->") == 1, "panel slot")
    template = template.replace("<!--PANEL-->", panel)
    doc("index.html", template.replace("<!--DATA-->", data).replace("<!--PATHS-->", packed))
    norm = lambda b: b.replace(b"\r\n", b"\n")
    receipt = dict(revision=d["revision"],
                   counts={k: len(v) for k, v in d.items() if isinstance(v, list)},
                   release_count=len({p["release"] for p in d["packages"]}),
                   panel=dict(graphs=624, distinct_answers=936, duplicate_graphs=96, duplicate_answers=144),
                   ledgers=dict(Counter(x["source"] if x["source"] in ("local", "no-summary") else "zip"
                                        for x in d["runs"])),
                   sources={f.name: hashlib.sha256(norm(f.read_bytes())).hexdigest()
                            for f in sorted((HERE / "src").iterdir()) if f.is_file()},
                   products={k: hashlib.sha256(gzip.decompress(v) if k.endswith(".gz") else v).hexdigest()
                             for k, v in sorted(files.items()) if k != "index.html"})
    # The HTML is checked byte-for-byte, apart from the lossless gzip encoding of the path list.
    doc("receipt.json", json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    return files


def normalized(name, data):
    if name.endswith(".gz"):
        return gzip.decompress(data)
    data = data.replace(b"\r\n", b"\n")
    if name == "index.html":
        def digest(match):
            return hashlib.sha256(gzip.decompress(base64.b64decode(match[2], validate=True))).hexdigest().encode()
        return re.sub(rb'(<script id="(?:paths|panel)" type="application/octet-stream">)([^<]+)</script>', digest, data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Verify the archived snapshot")
    mode.add_argument("--write", action="store_true", help="Regenerate the archived snapshot")
    mode.add_argument("--refresh", metavar="REV", help="Use another commit after updating the curated routes")
    parser.add_argument("--current", action="store_true", help="Also require the evidence tree to match HEAD")
    parser.add_argument("--fetch-sources", action="store_true", help="Batch download missing inputs on a filtered clone")
    args = parser.parse_args()
    rev = git("rev-parse", "--verify", args.refresh + "^{commit}").decode().strip() if args.refresh else (
        VERSIONS.read_text(encoding="ascii").strip())
    check(re.fullmatch("[0-9a-f]{40}", rev), "expected full git snapshot id")
    if args.current:
        changed = git("diff", "--name-only", "--no-renames", rev, "HEAD", "--", "experiments", "reproduce").decode().splitlines()
        check(not changed, f"Review {len(changed)} paths before refreshing: {changed[:5]}")
    if args.refresh:
        # Write the pin only once the new sources have passed validation.
        d = make(rev)
        VERSIONS.write_bytes((rev + "\n").encode("ascii"))
    else:
        d = make(rev, fetch=args.fetch_sources)
    out = generate(d)
    errors = []
    for name, data in out.items():
        p = HERE / name
        if args.check:
            if not p.is_file() or normalized(name, p.read_bytes()) != normalized(name, data):
                errors.append(name)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    check(not errors, f"catalog differs: {errors}")
    print("OK", rev[:12], *(f"{k}={len(v)}" for k, v in d.items() if isinstance(v, list)))


if __name__ == "__main__":
    main()
