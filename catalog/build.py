"""Build the Japanese GitHub index, standalone HTML and normalized ledgers."""
import argparse
import base64
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote

import cohorts
import basis
import target_index
import condition_index
import early_benchmark
import examples
import journal_index
import server_index
import inventory_index
import queue_index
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
        "**[実用の目標から選ぶ](targets.md)** ｜ [判定の根拠と比較単位から選ぶ](basis.md) ｜ [結果から探す](observations.md) ｜ [同じ画像の2方式比較](images.md) ｜ [物体の枠と関係の向き](graphs.md) ｜ [推論の共有と追加件数](inferences.md) ｜ [016の画像別出力](records.md) ｜ [条件・画像・対照を選ぶ](conditions.md) ｜ [問い別の抽出例](examples.md) ｜ [報告の表](reports.md) ｜ [8場面・日本語36問](cases.md) ｜ [収納一覧と不明の内訳](inventory.md) ｜ [同じ画像を使った実験](cohorts.md) ｜ [比較方法と限界](questions.md) ｜ "
        "[実験番号から探す](#series) ｜ [実行予定と確認した工程](queue.md) ｜ [実行記録の版](versions.md) ｜ [試行時間と集計後の変化](journals.md) ｜ [モデル起動とGPU使用率](servers.md) ｜ [全ファイルと再集計](METHOD.md) ｜ [最新の進捗](../experiments/PROGRESS.md)",
        "",
        "[動画で2モデルの候補を見比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/requery/view.html)　"
        "同じ13秒のコマでも枠が重ならない例を最初に表示します。[全751枚の画像を含む版の作成](../reproduce/inventory/requery/README.md#画面の検算と全コマを含む版の作成)", "",
        "## 分析を始めるとき",
        "",
        "- **実用上の判断**　[10指標と分析先の早見表](targets.md)で、暫定目標、分母、比較する表、まだ足りない評価を確認します。",
        "- **一般の静止画**　[独立60枚の比較](../experiments/015/replication/INDEPENDENT.md)で、"
        "同じ画像に対する両端の検出と向きが合った関係を見比べます。開発40枚は原因を調べるときに使います。",
        "- **同じ箱の動画にQwenやGemmaを加えた効果**　[60枚での検索と順位](../reproduce/inventory/box-history/README.md) ／ "
        "[単体と併用の出力・所要時間](../reproduce/inventory/box-history/service/README.md) ／ "
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/box-history/view.html)",
        "- **1枚、8枚、60枚を残した違い**　[同じ箱の10問](../reproduce/inventory/box-history/control/README.md)で、"
        "新たに候補が出た物品と、根拠の時刻が動いた物品を調べます。"
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/box-history/control/view.html)",
        "- **同じ画像での単体と併用**　[424枚とそのうち211枚の方式比較](../reproduce/inventory/response-time/GRAPHS.md) ／ "
        "[グラフ比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/response-time/view.html) ／ "
        "[2,705応答の時間](../reproduce/inventory/response-time/README.md) ／ [途中の反復を検知する](../reproduce/inventory/response-time/PREFIX.md)",
        "- **机と戸棚の実写で何が写ったか**　[TUMのQwenとDINOをコマ別に比較](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ "
        "[異なる画像で同じ本文を出した場合](questions.md#tum-q-body) ／ [机1の89枚を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compare.html)",
        "- **写真を変えても同じグラフが返るか**　[755枚の直接生成と応答本文](../reproduce/inventory/direct-replies/README.md) ／ "
        "[途中で止めると物体を失う例](questions.md#direct-signal) ／ "
        "[3,088件の比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/view.html)",
        "- **生成が止まった理由**　[出力枠と反復](questions.md#limit-current) ／ [文脈の残りと打ち切り](questions.md#limit-context) ／ [誤って止めるコマ](questions.md#limit-warning) ／ [後半181枚で検証](questions.md#limit-transfer) ／ [同じ物体に65個のID](questions.md#limit-objects) ／ "
        "[元の応答7件を見比べる画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/generation-stops/cases.html)",
        "- **立体の8場面で、検出が増えても探しやすくならない理由**　[14方式と240問](../reproduce/inventory/render-v1/refine/README.md) ／ "
        "[収納経路のどこで失敗したか](questions.md#view-path) ／ [倉庫と入れ子の追撮54枚](../reproduce/inventory/render-v1/refine/views/README.md) ／ "
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/render-v1/refine/view.html)",
        "- **同じ物を12コマ撮ると、何が残るか**　[8場面の単体・併用の収録状況](../reproduce/inventory/diagram-trials/README.md) ／ "
        "[質問した時刻と、枠を拾えたコマの違い](../reproduce/inventory/diagram-trials/Q/README.md#検出と質問の時刻がずれる例) ／ "
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-trials/view.html)",
        "- **連続撮影で物を拾えても名前で探せない理由**　[合成図288枚](../reproduce/inventory/diagram-series/README.md)で位置と名前、"
        "[収納先](../reproduce/inventory/diagram-series/LINKS.md)で親子、[検索](../reproduce/inventory/diagram-series/SEARCH.md)で時点と経路を調べます。"
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-series/view.html)",
        "- **撮影途中の質問**　[14本の途中3時点](../reproduce/inventory/deadlines/README.md)で、"
        "コマを選び直すと根拠の時刻が変わる例を調べます。"
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/deadlines/view.html)",
        "- **中央の1枚と撮影履歴**　[動画14本の同じ質問](../reproduce/inventory/k2-detection/SEARCH.md)で、"
        "検索候補が増えたか、根拠の時刻だけ変わったかを比べます。"
        "[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/k2-detection/view.html)",
        "- **物品の名前が合っても収納先を誤る理由**　[8場面の合成図](../reproduce/inventory/diagrams/README.md)では方向を、"
        "[実写8収録](../reproduce/inventory/ego-search/README.md)では候補の順位を、"
        "[同じ箱の8枚](../reproduce/inventory/box-anchors/README.md)では過去の観測の効果を見ます。",
        "- **静止画の同じ枠をQwenやGemmaで再判定する**　[候補が消えた理由](../reproduce/inventory/public-stills/refine/README.md) ／ "
        "[全21方式の対ごとの比較](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ "
        "[23方式の比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/public-stills/refine/view.html)",
        "- **1枚の写真から探す**　[静止画38枚の検索順位と原画](../reproduce/inventory/public-stills/README.md)で、"
        "対象を検出できないときと、正例枠が同点の下位に残ったときを区別します。",
        "- **DINOを加える費用と効果**　[同じ画像での推論と採点](inferences.md)で、どの判定を共有し、追加した処理で何枚の関係を新たに回収できたかを調べます。",
        "- **箱と中身の一覧**　[収納先10問と閉じた箱2問](inventory.md)で、未生成、枠の見落とし、逆向きの関係、別の相手への接続を分けます。",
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
             "[時点別の全記録](runs.tsv) ｜ [集計からログ末尾への変化](journals.md) ｜ [016の出力と未出力](records.md) ｜ [共通集計以外の資料](src/archive_other.tsv) ｜ [検算方法](METHOD.md)", "",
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
             "**TUMの最終記録**　`tum-k2-v1` のZIPは検出と後処理の10,665件を収録しています。"
             "[工程472の追加ファイル](../reproduce/inventory/direct-replies/tum/closed/README.md)はGitで配布しており、"
             "8,723件の追加試行と5,497件の未送信を確認できます。両方で同じ設定です。", "",
             "## 同じ設定を何度か収録したもの", "",
             "一番右は記録を収録したZIPです。復元できる範囲はその時点までで、追試に画像など別のZIPを使う場合があります。"
             "件数は各時点の共通集計に残った未終了タスクです。対象を絞った実験では使わない段階が残るため、"
             "未終了タスクと今後の実行予定は一致しません。", "",
             "|実行名|古い時点からの未終了数|最後の記録日時（UTC）|最後の記録の公開状況|最新の配布ZIP|",
             "|---|---|---|---|---|"]
    for x in sorted(repeated,key=lambda r:r["path"]):
        entries = sorted((r for r in runs if r["registration_sha256"]==x["registration_sha256"]),
                         key=lambda r:r["version"])
        name = x["path"].split("/")[-2]
        counts = " → ".join(r["open"] for r in entries)
        state = "公開済み" if x["archive"]!="-" else "手元の集計"
        if x is queue_index.final_tum(runs):
            state = "[Gitで公開済み](../reproduce/inventory/direct-replies/tum/closed/README.md)"
        lines.append(f"|`{name}`|{counts}|{x['utc'][:19].replace('T',' ')}|{state}|{pack(x['newest_archive'])}|")
    lines += ["", "## 共通集計がない場合の読み方", "",
              "タスク履歴では各IDの最終状態を使い、完了時の応答状態と選択された試行を突き合わせました。"
              "抜粋の `first-retry-source` は6件の応答を含みます。対応する44試行全体は `016-frame-first` で確認できます。"
              "後者には44件の入力・処理済み結果と35件のHTTP応答があり、残り9件はモデルに送らない演算です。"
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
                  q["point"], "", f"**抽出例の根拠**　{q['material']} ／ {q['basis']}　[ほかの根拠と比べる](basis.md)", "",
                  f"**比較の単位**　{q['comparison_unit']}。{q['measure']}", "",
                  "**最初に開く資料**　" + src_link(s) + " ／ " + link(s["tables"][0]), "",
                  q["how"], "", "**解釈の範囲**　" + q["limit"], "",
                  f"**[比較する行と列を確認](examples.md#{q['id']})**　"
                  f"`python -X utf8 catalog/query.py --example {q['id']}`", "",
                  "**関連する分析**　" + " → ".join(study_link(studies[k]) for k in q["studies"]), ""]
        related = [f"[{clean(t['name'])}](targets.md#{t['id']})" for t in d["targets"] if q["id"] in t["questions"].split()]
        if related:
            lines.extend(["**実用の目標**　" + " ／ ".join(related), ""])
        if q["id"].startswith("trial-") or q["id"] in {"series-recall","series-parent","series-query","series-label"}:
            lines += ["[12枚ずつ比較して質問時刻に戻る（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/diagram-trials/view.html)"
                      " ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)", ""]
        if q["id"].startswith("refine-") or q["id"] in {"still-robust","still-requests","rank-photo","direct-photo"}:
            lines += ["[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/public-stills/refine/view.html)"
                      " ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)", ""]
        if q["id"] in {"desk", "add", "last-seen", "requery", "format"}:
            lines += ["[箱の候補と応答の状態を2方式で比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/requery/view.html) "
                      "／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)", ""]
        if q["id"] in {"tum","alias-box","desk","room","image-search","last-seen","pool"}:
            lines += ["[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/tum-stages/view.html) "
                      "／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)", ""]
        if q["id"] in {"rank-photo","tie-order","direct-photo","fixed-words","dino-words","shelf","books","guide","tiles","detect-name","still"}:
            lines += ["[静止画38枚で枠と順位を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/public-stills/view.html) "
                      "／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)", ""]
        if q["id"] in {"shelf","crowded","boxes","nested","warehouse","contents","inventory-edge","opaque","absent","guide"}:
            lines += ["[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)", ""]
        if q["id"] in {"box-60","anchor-count","boxes","single-history","add-frames"}:
            lines += ["[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/box-history/control/view.html) "
                      "／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)", ""]
        if q["id"] in {"cut-time","cut-shared","cut-ties","encoder-load","encoder-cache","encoder-order","encoder-top3","encoder-repeat","add-frames","last-seen"}:
            lines += ["[14収録の先頭候補と時刻を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/deadlines/view.html) "
                      "／ [全体集計](../reproduce/inventory/deadlines/README.md) "
                      "／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) "
                      "／ [先行の机2本と箱1本（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/deadlines/first/view.html) "
                      "／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)", ""]
        if q["id"] in {"single-history","add-frames","dino-floor","dino-parent","detector-load","sampling","track","last-seen"}:
            lines += ["[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/k2-detection/view.html) "
                      "／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)", ""]
        if q["id"].startswith(("graph-","reply-")) or q["id"] in {"prefix-transfer","qwen","gemma","dino","add","all-models","format","still","direct-photo","repetition"}:
            lines += ["[同じ画像のグラフを左右で比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/response-time/view.html) "
                      "／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) "
                      "／ [応答と時間](../reproduce/inventory/response-time/README.md) "
                      "／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)", ""]
        if q["id"].startswith("series-") or q["id"] in {"shelf","books","crowded","room","desk","warehouse","boxes","nested","diagram-items","diagram-arrow","sampling","dino"}:
            lines += ["[合成288枚で1物品の36枚を比較する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/diagram-series/view.html) "
                      "／ [位置と名前](../reproduce/inventory/diagram-series/README.md) "
                      "／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) "
                      "／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)", ""]
        if q["id"] in {"diagram-items","diagram-arrow","shelf","books","crowded","room","desk","warehouse","boxes","nested","direction"}:
            lines += ["[原図と矢印で物品と収納先を確認する（HTMLを保存）]"
                      "(https://github.com/TakashiSasaki/SceneGraph/raw/"+d["revision"]+"/reproduce/inventory/diagrams/view.html) "
                      "／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)", ""]
        if q["id"] in {"gpu-use","server-load","handover","cost","encoder-load","detector-load"}:
            lines += ["[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)", ""]
        if q["id"] in {"cost","grid","gaps"}:
            lines += ["[集計後の変化と、時間を使った工程を確認する](journals.md)", ""]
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
             "24枚中22枚は[同じ画像での方式比較](../reproduce/inventory/response-time/GRAPHS.md)にも登場します。"
             "SHA-256で照合しました。同じ画像でも要求や実行が異なる場合があります。p04、p05は対応がありません。", "",
             "[再掲を除いた936行](unique-answers.tsv) ｜ [掲載順の全1,080行](answers.tsv) ｜ [元の写真を開くための準備](../reproduce/cases/location/README.md) ｜ "
             "[画像を指定しない場合](../" + BASE + "search/across/README.md)", ""]
    for key, name in SCENES.items():
        lines += [f"## {name}", "", f"[比較手順](questions.md#{key}) ｜ 写真の分類 `{key}` ｜ [3Dの6方式]"
                  "(../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式]"
                  f"(../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `{SCENE_3D.get(key, key)}`", "",
                  "|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|", "|---|---|---|---|---|---|"]
        for index, q in enumerate(d["cases"]):
            if q["scene"] != key:
                continue
            first = 2 + index * 30
            ref = json.loads(q["reference"])
            where = " → ".join(ref["path"]) if "path" in ref else ref.get("anchor", "—")
            medium = "実写" if q["medium"] == "real" else "合成"
            same = (f"[{q['shared_run']}](../reproduce/inventory/response-time/photos.tsv#L{q['shared_line']})"
                    if q["shared_run"]!="-" else "—")
            lines.append(f"|[{q['question']}](answers.tsv#L{first}-L{first+29})|{medium}|"
                         f"{KINDS[q['kind']]}|{q['ja']}|`{clean(where)}`|{same}|")
        lines.append("")
    return "\n".join(lines)
def record_guide(d,studies):
    from record_index import paired, population
    images = d["record_images"]
    sets = d["output_sets"]
    image_sets = [x for x in sets if x["kind"]=="image"]
    methods = d["record_methods"]
    queries = d["record_queries"]
    versions = [r for r in d["record_versions"] if r["kind"]=="image"]
    stats = population(images)
    summary = {(r["run"],r["method"]):r for r in methods}
    physical = sum(1 for f in d["record_files"] if f["path"].endswith("/summary.json"))
    observed = len({r["image_sha256"] for r in images if r["status"]!="pending"})
    source_count = len({r["image_sha256"] for r in images})
    emitted = sum(int(x["status"]!="pending") for x in queries)
    raw_n = sum(x["attempt"]!="-" for x in images)
    full = sum(r["planned"]==r["exported"] for r in methods)
    started = sum(r["exported"]>0 for r in methods)
    displayed = [
        ("TUM動画の全選択コマでしきい値を変更する","tum-k2-v1","R2-D","R2-low","k2-detection"),
        ("EgoVizの全選択コマで親の推定を比較する","ego-k2-v1","R2-D","R2-geo","k2-detection"),
        ("合成図でDINOの追加が候補再確認の成否を変えたか","synthetic-pilot-v1","R6-noD-Q","R6-withD-Q","diagram-links"),
        ("実写8枚で直接生成と再確認の成否を比べる","ego-pilot-v1","R1-G","R4-G","ego-search"),
        ("箱の8枚でどの時刻に物品を出力できたか","box-anchor-v1","R3-Q","R3-G","anchor-time"),
        ("公開写真38枚で両モデルの直接生成に物体が入ったか","public-v1","R1-Q","R1-G","photo-direct"),
        ("同じ38枚で位置や名前の差を調べる前に分割の効果を見る","public-tile-v1","R2-tile","R2-full-tile","photo-words"),
        ("本棚で正常終了が空のグラフを含むか","book-common-v1","R1-Q","R1-G","book-graph"),
        ("収納でDINOの候補を渡すとどう変わるか","storage-v1","R1-Q","R3-Q","storage"),
        ("同じ切り替えをGemmaで試すとどうか","storage-v1","R1-G","R3-G","storage"),
        ("実写36枚で候補を返す写真は同じか","scene-v1","R1-Q","R1-G","scene"),
        ("合成の同じ画像でしきい値を下げる効果はあるか","synthetic-all-v1","R2-D","R2-low","script")]
    lines = [
        "# 実験016で画像ごとの出力を調べる","",
        "[問い別の案内](questions.md) ｜ [画像別の採点は003〜015](images.md) ｜ [36問の所在検索](cases.md) ｜ "
        "[登録条件の範囲](conditions.md) ｜ [版の違い](versions.md)","",
        "**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「016の出力」を開きます。"
        "たとえば本棚は `book-common-v1`、収納は `storage-v1` です。方法を選び、同じ画像で片方だけが物体を返す例を開けます。","",
        "## 知りたいことと分析の入口","",
        "最初の2列は比較する実行と方法です。物体を1件以上含む画像を左右で突き合わせ、両方、片方だけ、どちらにもない場合を数えます。"
        "最後の列から対象ごとの評価や失敗の中身を読めます。","",
        "|問いと実行|左 / 右|比較対象|両方|左のみ|右のみ|どちらもなし|左 / 右の関係あり|次に調べる資料|",
        "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for label,name,a,b,k in displayed:
        counts = Counter(r["result"] for r in paired(images,name,a,b))
        check(not counts["pending"], "incomplete example "+name)
        x,y = summary[name,a],summary[name,b]
        ref = studies[k]
        lines.append(f"|{label} `{name}`|`{a}` / `{b}`|{sum(counts.values())}|{counts['both']}|"
                     f"{counts['left_only']}|{counts['right_only']}|{counts['neither']}|{x['with_edges']} / "
                     f"{y['with_edges']}|[{ref['name']}](../{ref['primary']})|")
    lines += ["",
        "- **本棚**　両モデルとも8件の処理が正常終了しました。Qwenは8件すべてで記録に物体がなく、Gemmaは8件とも物体と関係を返しました。"
        "本を区別して見つけられるかは[タイトル・背表紙と検索](../experiments/016/book_graphs/README.md)で確認します。",
        "- **収納**　R1はモデルが直接作成、R3はDINOの候補をモデルが再確認。R4はR1とDINOの候補を合わせます。"
        "物体数の増加から収納先が正しいとは判断できません。[移動後の所在の採点](../reproduce/inventory/storage-v1/README.md)を確認します。",
        "- **DINO**　上の合成試験では0.30と0.20を比較します。関係を付けないR2-D、R2-lowと、位置規則を使うR2-geoを分けます。"
        "[生成・再確認手順](../experiments/016/recognition.py)と[再構成手順](../reproduce/inventory/checkpoints/README.md)があります。","",
        "## 数え方と収録範囲","",
        f"公開ZIPのうち、画像単位の出力か再検索の記録がある{physical}件の収録元を照合しました。"
        f"同じ設定と集計をまとめた[時点別の一覧](record-versions.tsv)から、登録内容ごとに最後の公開時点を選びます。"
        f"公開コピーをまとめた後の各版を足すと{sum(x['exported'] for x in versions):,}行になります。"
        f"以前の版から継続した{sum(x['exported'] for x in versions)-stats['exported']:,}行は、画像ごとの内容の一致を確認しました。"
        f"画像別は{len(image_sets)}実行、{len(methods):,}組の実行と方式です。"
        f"全対象に記録がある方式は{full:,}組、一部のみは{started-full:,}組、未出力は{len(methods)-started:,}組です。"
        "これらは登録と確認できた出力の範囲です。今後のGPU処理の件数や、実験全体の進捗率には使えません。","",
        f"各入力ファイルのSHA-256で区別すると、予定{source_count:,}種類のうち{observed:,}種類に出力があります。"
        "切り出しや違う時刻のコマを含みます。同じ場面や同じ物体を別の画像から見た場合は独立とみなさず、[入力の重複](cohorts.md)を参照してください。","",
        "|表|何を取り出せるか|","|---|---|",
        f"|[実行別](record-sets.tsv)・[方式別](record-methods.tsv)|出力の予定、書き出し、正常終了、失敗、物体・関係の有無。画像と再検索を別に読む|",
        f"|[画像別](record-images.tsv.gz)|{stats['planned']:,}枠のうち書き出し{stats['exported']:,}件、未出力{stats['pending']:,}件。"
        f"入力SHA-256と行番号、{raw_n:,}件は選択された試行と応答ファイルも記録|",
        f"|[再検索](record-queries.tsv)|設問と方式の組{len(queries)}件。書き出し{emitted}件。"
        "未出力の設問は旧設定も含む。同じ動画の[全コマの診断](../reproduce/inventory/requery/README.md)で候補を確認|",
        f"|[照合対象](record-files.tsv)・[集計時点より後の履歴](record-tails.tsv)|ZIP、ファイル、照合値。"
        "bin-wisdom-transfer-v1は集計時点より検出の履歴が3行長く、出力を追加で確認できないため分離|","",
        f"画像別の結果で正常終了は{stats['ok']:,}件です。以下の内訳は重複しません。"
        "文字だけ・個数だけを目的とする方法もあります。複数の方式で同じ候補や同じ前段を再利用するので、行数を推論回数には換算できません。","",
        "|保存された内容|件数|画像別表の form|","|---|---:|---|"]
    for title,field in (("物体と関係","with_edges"),("物体だけ","nodes_only"),("説明や文字だけ","text_only"),
                        ("個数だけ","count_only"),("いずれもなし","empty")):
        lines.append(f"|{title}|{stats[field]:,}|`{field}`|")
    lines += ["",f"ほかに前段失敗{stats['upstream_failed']:,}件、不完全{stats['incomplete']:,}件、形式不正{stats['invalid']:,}件、"
              f"打ち切り{stats['truncated']:,}件があります。前段失敗のうち{stats['exported']-raw_n:,}件は対応する試行がありません。"
              "未出力（pending）では個数を欠測のまま保ちます。出力の有無を調べるときと、正誤を採点するときの分母を分けてください。","",
              "### 同じ画像で2方式を調べる","",
              "`--presence` に nodes（物体）、edges（関係）、text（文字）、count（個数）、ok（処理正常）、empty（正常かつ空）、"
              "exported（書き出し済み）を指定できます。exported以外で未出力を含む比較は pending に分けます。","",
              "~~~powershell",
              "python -X utf8 catalog/query.py record-methods --where run=storage-v1 --columns method,planned,ok,nonempty_nodes,with_edges",
              "python -X utf8 catalog/query.py --compare-records storage-v1 R1-Q R3-Q --presence edges --where result=right_only --columns image_id,left_form,right_form --limit 4",
              "python -X utf8 catalog/query.py records --where run=book-common-v1 --where method=R1-Q --columns image_id,form,package,line,output_package",
              "python -X utf8 catalog/query.py record-queries --where run=box-requery-v2 --columns method,planned_frames,status,candidates",
              "~~~","",
              "### 一つの記録を公開ZIPから読む","",
              "必要なファイルは `package`（最終記録）または `output_package`（その前の処理結果）で選びます。次は本棚の例です。"
              "ZIPを展開せずインデックス、指定されたファイル、JSONLの該当行を照合します。保存場所を変えた場合は `--archives` を付けます。","",
              "~~~powershell",
              "python -B -X utf8 reproduce/restore.py --download-only 016-inventory",
              "python -B -X utf8 catalog/read_record.py prediction book-common-v1 R1-Q photo_b1629e82d64_00000000",
              "python -B -X utf8 catalog/read_record.py output book-common-v1 R1-Q photo_b1629e82d64_00000000",
              "~~~","",
              "本棚の1件は処理上は正常で物体数は0です。保存された応答のどこで情報が失われるかを確認する入口になります。"
              "再検索では `answer`、実行名、方式、設問IDの順に指定します。全件を照合する方法は[再構築手順](METHOD.md)にあります。","",
              "### 実行を選ぶ","",
              "|実行|分析資料|対象|方式|出力 / 登録|正常|物体あり|関係あり|","|---|---|---:|---:|---:|---:|---:|---:|"]
    for x in sets:
        ref = studies[x["study"]]
        units = "画像" if x["kind"]=="image" else "設問"
        lines.append(f"|`{x['id']}`|[{ref['name']}](../{ref['primary']})|{units} {x['units']}|"
                     f"{len(x['methods'].split())}|{x['exported']} / {x['planned']}|{x['ok']}|{x['nonempty_nodes']}|{x['with_edges']}|")
    return "\n".join(lines)


def image_guide(d, studies):
    lookup = {(r["series"],r["phase"],r["left"],r["right"]):r for r in d["pair_counts"]}
    lines = [
        "# 同じ画像で何が変わったか",
        "",
        "[問いから選ぶ](questions.md) ｜ [対象・対照・生出力](conditions.md) ｜ [元画像に関係を重ねる](graphs.md) ｜ [収納の36問](cases.md) ｜ [撮影画像の重複](cohorts.md)",
        "",
        "**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「画像別比較」を開きます。"
        "同じ実験と同じ対象区分に限定して、どの画像で両方が当たり、どの画像で片方だけが当たったかを確認できます。"
        "方式名と評価条件を変えるときは[実験別の案内](#sources)も参照してください。",
        "",
        "## 何を知りたいかで表を選ぶ", "",
        "|知りたいこと|使う表|比較の単位|", "|---|---|---|",
        "|条件ごとの対象数と関係の回収数|[方式別](score-methods.tsv)|188行。実験・区分・方式の組|",
        "|同じ総数でも成功した画像は違うか|[2方式の比較](pair-counts.tsv.gz)|2,656組。片方だけが正解した件数も掲載|",
        "|差が出た写真、判定、理由|[画像別](scores.tsv.gz)と[対象の関係](scored-images.tsv)|5,684行。開発40枚と独立60枚。動作確認や開発8枚で重複する写真もある|",
        "|最初の実験からのモデル、条件、上限、保存先|[初期14実験の実行一覧](early-batches.tsv)と[全記録](src/early_records.tsv.gz)|142区分、14,281件。再利用元や診断をたどる|",
        "|切り出しの個数を指示するとどう変わるか|[011・012の記述](descriptions.tsv)|同一342組の2条件。語への言及と関係の回収は別の評価|",
        "|抽出結果の欠測はどこで生じたか|[014の未実施38件](omitted.tsv)|記述の打ち切りなどで抽出を行わなかった親を特定|",
        "",
        "## 最初に見る比較", "",
        "|実験・対象|左の方式|右の方式|両方|左のみ|右のみ|どちらも未回収|計|",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for k in [("013","dev40","gemma","qwen"),("014","dev40","direct_gemma","direct_qwen"),
              ("014","dev40","choice_gemma","choice_qwen"),
              ("015","dev40","A-OQ-PQ","A-OQD-PQ"),("015","test","A-OQ-PQ","A-OQD-PQ")]:
        r = lookup[k]
        lines.append(f"|{k[0]}・{k[1]}|`{k[2]}`|`{k[3]}`|{r['both']}|{r['left_only']}|"
                     f"{r['right_only']}|{r['neither']}|{r['images']}|")
    lines += [
        "",
        "- **013** は選んだ関係の両端の物体を検出できたかだけを比較します。Qwenの出力は004、DINOは003からの再利用です。",
        "- **014** は004由来のQwenの候補を共通に使います。全景の直接判定ではQwenだけが回収した画像が10枚、ペア別の選択ではGemmaだけが回収した画像が4枚あります。モデル単体の検出力の比較には使えません。",
        "- **015** はQwenにDINO候補を足す比較の一例です。開発側では追加で3枚を回収し、独立側ではどちらも同じ14枚を回収しました。ほかの候補生成、判定法、収納写真も別に確認します。",
        "",
        "1画像につき固定した正例1関係を使う探索的評価です。未注釈の辺をすべて誤りとする適合率は出せません。"
        "未完・前段失敗も元集計の分母に残します。元の画像が同じでも、正解枠を渡した比較と、枠の検出から始めた比較では意味が違います。"
        "2,656組は同じ出力を何度も使います。最良の1組の差だけで一般化したり、独立した2,656実験として検定したりしないでください。",
        "",
        "## 必要な行だけ取り出す", "",
        "Python 3.11以降の標準ライブラリで、クローンのルートから実行できます。追加のモデルや画像は不要です。",
        "",
        "~~~powershell",
        "python -X utf8 catalog/query.py methods --where series=014 --columns method,images,both,hit,missing",
        "python -X utf8 catalog/query.py --compare 014 dev40 choice_gemma choice_qwen --where result=left_only --columns image_id,subject,predicate,object,left_reason,right_reason",
        "python -X utf8 catalog/query.py --compare 013 dev40 gemma qwen --where result=right_only --limit 3",
        "python -X utf8 catalog/query.py --compare 015 test A-OQ-PQ A-OQD-PQ --metric both --limit 3",
        "python -X utf8 catalog/query.py early --where series=014 --where mode=extract_pair --columns group,candidate,model,parent_record,path --limit 2",
        "python -X utf8 catalog/query.py early --where series=010 --where direction=1 --columns image_id,batch,swap,mode,answer,response --limit 4",
        "python -X utf8 catalog/query.py omitted --where mode=extract_full --columns image_id,candidate,model,parent_record",
        "~~~",
        "",
        "比較の識別子は `series phase left right` の順です。対象区分は `dev40`、015のみ `smoke`、`dev8`、`test` もあります。"
        "`--metric both` は各方式が両端の物体を捉えたか、`hit` は指定した向き・述語での回収、`reverse` は015での逆向きの出力です。"
        "比較表の `both` 列は選んだ指標を左右両方式が満たした数です。点数表の同名列とは単位が異なります。",
        "",
        "### 原記録まで戻る", "",
        "- 003〜014では `scores` の `records` が採点対象の相対パスです。複数ある場合は縦棒区切り。"
        "`early` の `path` を引き、同じ行の `request` と `response` で入出力を確認できます。"
        "JSONL・配列ファイルでは `part` と1始まりの `item` で対象を選びます。グループ番号 `group` は元の記録どおりです。",
        "- 015の `scores` は `selected.rows` の各方式の1始まりの行です。4区分ですべて初回と選択結果の採点行が一致したため、一度だけ収録。"
        "`archive_key` と `image_id` を[画像別の追試表](conditions.md)の `key` と `image_id` に合わせます。",
        "- `scores` の `outputs` は判定に対応する保存結果数。008は対象の組が作れず0件の例、014は記述が未完で後段を実施しなかった例があります。"
        "全試行数や全モデルの呼び出し回数ではありません。情報がない欄は `-`。"
        "008の両端は候補に両物体が含まれるかを指します。",
        "- 014の抽出元は `parent_record` でたどれます。本試験4,530件と動作確認16件で、GitのLFを記録時のCRLFとしてメモリー上で読み、記述のSHA-256を照合。"
        "本試験の全景2件、ペア17件の記述が未完で、2モデル分の抽出38件が未実施です。"
        "未実施の抽出は14,281件に加えていません。",
        "",
        '<a id="sources"></a>', "## 実験001〜014の出力を選ぶ", "",
        "同じモデルで同じ入力を何度も測った時間列も1件の記録として保持します。"
        "起動ログや重みの読込だけのファイルは試行数に含めません。時間を比較するときは `time_kind` の定義を揃えてください。"
        "初期画像のうちCOCOは[復元手順](../experiments/001/REPRODUCE.md)を参照。001の `synthetic_01`・`synthetic_03`・`synthetic_07` は画像が同一です。"
        "元のIDと画像のハッシュを両方保持しています。",
        "",
        "|実験|本試験の保存件数|その他の保存件数|分析の入口|注意点|", "|---|---:|---:|---|---|",
    ]
    for num, key in early_benchmark.STUDIES.items():
        rows = [r for r in d["early"] if r["series"] == num]
        n = sum(r["purpose"] == "main" for r in rows)
        lines.append(f"|{num}|{n:,}|{len(rows)-n:,}|{study_link(studies[key])}|{early_benchmark.NOTES[num]}|")
    lines += ["", "015は[独立60枚](../experiments/015/replication/INDEPENDENT.md)と[開発用](../experiments/015/replication/DEVELOPMENT.md)を参照。"
              "収納先の検索とシーングラフの正確さを併せて見る場合は、[8場面の収納試験](cases.md)も開いてください。"]
    return "\n".join(lines)


def graph_guide(d):
    values = [r for r in d["score_methods"] if r["series"]=="015" and r["phase"]=="test"]
    graph = d["graph_results"]
    rows = {r["method"]:r for r in values}
    lines = [
        "# どこで関係の向きを取り違えたか",
        "",
        "[問いから選ぶ](questions.md) ｜ [画像別の採点](images.md) ｜ [推論の重複と件数](inferences.md) ｜ [元の評価方法](../experiments/015/evaluate_core.py)",
        "",
        f"**[検索画面を保存]({GITHUB}/raw/refs/heads/master/catalog/index.html)** して「画像別比較」から実験015の独立60枚を選びます。"
        "左右の方式と判定を指定すると、両方・片方だけ・どちらにも該当しない画像に分けて確認できます。"
        "矢印の色は緑が採点対象の向き、赤紫が逆向きです。破線は注釈、実線はモデルが提案した物体の枠を示します。",
        "",
        "## 最初に見る1枚",
        "",
        "左を `A-OG-PG`、右を `A-OGD-PG` にし、「選んだ関係の回収」で「右だけ」を選びます。"
        "対象は `e1963f5e5265fab6` の「人が帽子をかぶっている」です。"
        "Gemmaのペア判定にDINOの候補を加えたときの違いが分かります。",
        "",
        "|見るところ|Gemmaの候補|GemmaとDINOの候補|",
        "|---|---|---|",
        "|候補物体と記録された関係|3物体、3関係|10物体、12関係|",
        "|帽子から人へ向いた関係|あり。処理115041|同じ処理115041を共有|",
        "|人から帽子へ向いた関係|なし|あり。処理132505。人の枠はDINO、帽子はGemma|",
        "|元の回収判定|未回収|回収。逆方向も残っている|",
        "",
        "この1枚の増加だけで方向の判定が改善したとはいえません。"
        "「正しい向きのみ」に切り替えると両方式とも同じ6枚です。"
        "Qwenの同様の比較では回収は同じ14枚、正向きのみは14枚から13枚に変わります。",
        "",
        "## 独立60枚での比較",
        "",
        "各方式の分母は60枚です。最初に両端の物体がそろったか、次に指定された関係がどちら向きに出たかを確認します。"
        "「回収」は正向きのみと両方向の和です。「該当なし」は対象の関係が両方向ともない場合で、両端不足を含みます。"
        "未生成は前段で止まりグラフがない場合です。未注釈の関係の正否や、全物体に対する適合率は判定できません。",
        "",
        "|方式|両端あり|回収|正向きのみ|両方向|逆向きのみ|該当なし|未生成|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    check(len(rows)==36, "independent methods")
    for k,r in rows.items():
        freq = Counter(x["direction"] for x in graph if x["key"]=="test/"+k)
        check(freq.total()==60 and freq["forward"]==r["forward_only"] and
              freq["both"]==r["both_directions"] and freq["reverse"]==r["reverse_only"]
              and freq["both"]+freq["forward"]==r["hit"], "orientation " + k)
        lines.append(f"|`{k}`|{r['both']}|{r['hit']}|{freq['forward']}|{freq['both']}|{freq['reverse']}|{freq['neither']}|{freq['missing']}|")
    lines += [
        "",
        "## 元画像を重ねる",
        "",
        "- 独立60枚は[公開画像ZIP]("+GITHUB+"/releases/download/evidence-20261221/test-images.zip)を保存し、"
        "展開せずに「ZIPまたはJPEGを開く」で指定します。開発40枚はGitに含まれる対象のJPEGを選びます。"
        "ファイルは端末内で照合します。途中の出力を切り替えても選択済みの原画はページを閉じるまで使えます。",
        "- 100枚をまとめて持ち歩く場合は通常のGitチェックアウトで次のコマンドを実行します。"
        "保存先の `.local/reports/catalog-photos.html` を開くと、上の比較が最初に表示されます。"
        "100枚の写真は[開発40枚](../experiments/003/ATTRIBUTION.md)と[独立60枚](../experiments/015/dataset/ATTRIBUTION.md)の原画です。写真の出典と利用条件は画面でも確認できます。",
        "",
        "```text",
        "python -S reproduce/restore.py --download-only test-images",
        "python -B -S -X utf8 catalog/local_photos.py",
        "python -B -S -X utf8 catalog/local_photos.py --check",
        "```",
        "",
        "## グラフと判定を表で見る",
        "",
        f"- [画像別グラフ](graph-results.tsv.gz) は {len(graph):,}行。開発40枚、独立60枚、開発画像の部分集合8枚と動作確認1枚にそれぞれ基本36方式を対応させています。"
        "実体のあるグラフは3,913件、前段失敗は11件です。候補の枠だけが別の方式で確認できた場合は `pool_attempt` から参照できます。",
        f"- [候補物体](graph-nodes.tsv.gz) は {len(d['graph_nodes']):,}行。候補集合を共有する方式は `pool_id` で参照します。"
        "座標は左上原点の0〜1です。[対象枠](graph-targets.tsv) と正規化した種類が一致し、枠の重なり（IoU）が0.5以上の候補を照合します。",
        f"- [関係](graph-edges.tsv.gz) は {len(d['graph_edges']):,}行。`key` と `image_id` で絞り、"
        "`subject_id` と `object_id` を候補集合内の `uid` につなぎます。"
        "`source_step` と追加確認があれば `verification_step` を[処理履歴](inferences.md)で引けます。",
        "- `forward` と `reverse` は指定された述語が一致した辺です。"
        "`other_predicate` と `other_reverse` は対象の2物体に対して別の述語を使った辺、`other_pair` はそれ以外の物体を含む辺です。"
        "これらを誤検出とは数えません。グラフ自体の `direction=both` は、指定関係が両方向で見つかったことを示します。",
        "",
        "```text",
        "python -X utf8 catalog/query.py --compare 015 test A-OG-PG A-OGD-PG --metric both_directions --where result=right_only",
        "python -X utf8 catalog/query.py graph-edges --where key=test/A-OGD-PG --where image_id=e1963f5e5265fab6",
        "python -X utf8 catalog/query.py graph-nodes --where pool_id=test/OG+D/e1963f5e5265fab6",
        "python -X utf8 catalog/trace.py test/A-OGD-PG e1963f5e5265fab6 --step 132505",
        "```",
        "",
        "抽出・再検算の手順は[作成方法](METHOD.md)にあります。モデルの再ロードは不要です。"
    ]
    return "\n".join(lines)


def inference_guide(d):
    agg = d["dependency_summary"]
    totals = agg["unique"]
    lines = [
        "# 実験015で、どの推論を共有したか調べる",
        "",
        "[問いから探す](questions.md) ｜ [同一画像での採点](images.md) ｜ [条件と対象の選び方](conditions.md) ｜ [取得方法](../reproduce/ARCHIVES.md)",
        "",
        f"**[検索画面を保存]({GITHUB}/raw/refs/heads/master/catalog/index.html)** して「条件・画像別」で条件を選びます。"
        "画像の下で比較相手を選ぶと、両方が参照した推論、各条件だけの推論、途中で正常に終わらなかった件数を確認できます。",
        "",
        "## 分析したい問いと比較する条件",
        "",
        "数値は同じ対象画像で各条件が参照した**実際のモデル呼び出し**です。"
        "関係の回収は画像ごとに照合しました。"
        "一方の条件が別の条件の入力も参照する場合があります。",
        "",
        "|調べたいこと|左 / 右|画像|推論 左 / 右|共通|右のみ Qwen / Gemma / DINO|指定関係の回収 両方 / 左だけ / 右だけ|",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    cases = defaultdict(dict)
    for x in d["scores"]:
        if x["archive_key"] not in ("","-"):
            cases[x["archive_key"]][x["image_id"]] = int(x["hit"])
    for p in agg["pairs"]:
        a, b, s = p["left"], p["right"], p["stats"]
        adds = s["right_only"]
        hits = "—"
        if a in cases and b in cases:
            check(cases[a].keys() == cases[b].keys() and len(cases[a]) == s["images"], "same images " + a)
            c = Counter((v,cases[b][k]) for k,v in cases[a].items())
            hits = f"{c[1,1]} / {c[1,0]} / {c[0,1]}"
        lines.append(f"|{p['question']}|`{a}` / `{b}`|{s['images']}|{s['left']['calls']:,} / {s['right']['calls']:,}|"
                     f"{s['both']['calls']:,}|{adds['qwen']:,} / {adds['gemma']:,} / {adds['dino']:,}|{hits}|")
    lines += [
        "",
        "- **ペア判定を増やす価値**　独立60枚で、Qwenの指定関係の回収は同じ14枚、Gemmaは6枚から7枚になりました。追加分 `e1963f5e5265fab6` の `person → wearing → hat` には逆向きも含まれます。正しい向きだけを出した画像はQwenが14枚から13枚、Gemmaは両方6枚です。"
        "「—」はこの採点表で両方式の値がそろわない比較です。[原画と関係の矢印](graphs.md)、[画像別の採点理由](images.md)で物体段階と関係段階を分けます。",
        "- **共有と独立性**　追加でモデルを呼ばずに同じグラフを別の観点で集計した例もあります。"
        "共有が0件でも、同じ画像や類似の設定は独立したデータの追加にはなりません。",
        "- **母数**　表の画像数は両条件で選択された画像です。正常終了に限定していません。"
        "対象ごとに指定された関係の回収だけを数えています。すべての関係の精度、収納先の正答率、推論時間の実測差には使えません。",
        "",
        "## 原表までたどる",
        "",
        f"1. [条件別の集計](inferences.tsv) に画像のある {len(d['inferences']):,} 条件を載せました。"
        "手動確認・審査など画像行を持たない項目を含む一覧は[条件表](conditions.tsv)です。",
        "2. [画像別の表](condition-images.tsv.gz) の `roots` は最終処理、`call_steps` は参照した推論の番号です。"
        "`shared_calls` はほかの条件でも使った推論の件数です。`packages` は選択結果、`dependencies` は前段と生応答込み、`crop_packages` は切り出し画像を含むZIPです。",
        f"3. [依存関係の表](src/dependencies.tsv.gz) の `step` で検索します。{agg['steps']:,}行あります。"
        "`parents` が入力、`alias` が同じ試行の再利用（reuse）または別実行の保存済み応答（external）です。"
        "番号はこの版の表内で有効です。別の版との照合には `run`、`task_id`、`attempt` を使います。",
        "4. `record_zip` には依頼と処理結果、`raw_zip` には応答、`crop_zip` には切り出しが入ります。"
        "番号からファイルを読む例を下に示します。ダウンロード前の推論数の比較にはカタログだけで足ります。基本36方式では `target_hit` が指定関係、`endpoints` が両端の物体の回収です。空欄はこの採点の対象外です。",
        "",
        "## 再集計の例",
        "",
        "```text",
        "python -X utf8 catalog/trace.py test/A-OQ-PQ --vs test/A-OQD-PQ",
        "python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a",
        "python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --steps --model Q",
        "python -X utf8 catalog/query.py dependencies --where step=109820",
        "```",
        "",
        "この画像での77回はQwenが67、DINOが10です。最初の物体検出の依頼と応答は次のコマンドで読めます。"
        "リポジトリ直下で必要な2つのZIPを取得します。実行済みのモデルやGPUは不要です。",
        "",
        "```text",
        "python -S reproduce/restore.py --download-only test-v1-records test-v1-raw",
        "python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --step 109820 --read input",
        "python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --step 109820 --read raw",
        "```",
        "",
        "`--read output` で処理済みの結果も読めます。DINO配列と切り出し画像の場合は、照合値とファイル情報を返します。"
        "全ファイルの復元には [restore.py](../reproduce/restore.py) を使います。",
        "",
        "## 数え方",
        "",
        f"- 対象は[実験015の照合表](../{condition_index.TASKS})で選ばれた処理から、記録された入力と参照をたどれる範囲です。"
        "未採用の試行、別の診断や本体に含まれない再実行は対象外です。空白対照の集計は10個のDINO問い合わせまでたどります。",
        f"- 各条件内で重複を除いた合計は延べ **{agg['references']:,}件**。"
        f"条件間でも重複を除いた **{totals['calls']:,}件** のうち、{agg['shared']:,}件は複数の条件で参照されています。"
        f"Qwen {totals['qwen']:,}件、Gemma {totals['gemma']:,}件、Grounding DINO {totals['dino']:,}件。"
        f"途中終了と不正形式も計{totals['non_ok']:,}件含めました。",
        f"- `reused` {totals['reused']:,}件、`external` {totals['external']:,}件は参照元の実行だけを数えます。"
        "検出後のしきい値変更、組み立て、投票は `compute` です。前段で失敗した処理は `upstream` として保持します。",
        "- `call_us` は採用したモデル試行ごとの記録時間をマイクロ秒へ丸めてから足した値です。"
        "モデルのロード、待ち時間や別処理を含む経過時間とは異なります。`generated` はQwenとGemmaで記録された生成トークン数です。",
    ]
    return "\n".join(lines)


def condition_guide(d, studies):
    lines = [
        "# 条件から画像・対照・原記録を選ぶ",
        "",
        "[何を分析するか](questions.md) ｜ [問い別の抽出例](examples.md) ｜ [実行の版](versions.md) ｜ [照合の手順](METHOD.md)",
        "",
        "**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** してブラウザーで開きます。「条件・画像別」で条件名を検索し、"
        "「画像から試行をたどる」で対象を選びます。別の条件が同じ試行を使ったときは相手の判定も表示します。"
        "「検証目的」では連続撮影を想定した32の要求から、問いと報告を引けます。",
        "",
        "|探すもの|入口|単位|", "|---|---|---|",
        "|実験015の条件、対照、対象数と異常終了|[条件表](conditions.tsv) の `experiment=015`|717件。基本36方式のほか、同一結果の別集計、対照、費用、審査の項目も含む|",
        "|同じ対象で比較できるか、どこで失敗したか|[画像別の表](condition-images.tsv.gz) の `key` と `image_id`|21,730行。元の試行と条件別の判定を分けて保存|",
        "|同じ応答の再利用と追加推論の数|[入力まで追跡](inferences.md) ｜ [条件別の集計](inferences.tsv)|前段の応答にもさかのぼって重複を除去|",
        "|実験016の登録条件と後続報告|[条件表](conditions.tsv) の `experiment=016`|開発270件と独立231件。後続資料の行番号と適用範囲は別列|",
        "|連続撮影と探索のどの課題を扱ったか|[検証目的](goals.tsv) ／ [下の表](#purposes)|32件。目的の優先度・元の範囲・当時の不足も収録|",
        "",
        "登録時点の状態は[元台帳](../" + LEDGER + ")と同じです。"
        "実験001〜014は[実験番号別](README.md#series)、収録後の追加実験は[実行記録](latest-runs.tsv)や[追試資料](series/reproduce.md)も確認してください。",
        "",
        "## 静止画で比較する前に",
        "",
        "1. **対象を揃える**　`population` は元台帳の実行区分、`cohort` は定義にある実際の対象です。"
        "56条件で表記が異なります。例として `dev40/T02-Q-QG` は開発40枚の区分ですが実際の対象は8枚です。",
        "2. **正常終了と正答を分ける**　`usable` は正常な空出力を含みます。`paired` はさらに指定された全対照でも正常だった共通画像の数です。"
        "対照がない条件では両者が一致します。例えば `test/A-OG-FG` は正常60枚、全対照と比較可能59枚です。"
        "比較対象を絞るときも、失敗込みの元の分母を併記します。",
        "3. **試行の重複を除く**　同じ処理にかかった費用を数えるときは空でない `attempt` を一意にします。"
        "条件の効果を比較するときは別々の判定を保持し、同じ `image_id` 同士で揃えます。"
        "元試行の `outcome` と条件別の `status` は別の欄です。",
        "",
        "### 同じ試行でも判定が変わる例",
        "",
        "画像 `0be6fd5c4b8b2f0c` は全景とタイルを併用した `dev8/D07-D-full-tiles` では `ok`、"
        "タイルのみの `dev8/D07-D-tiles` では `partial`。同じ検出処理の結果から別の項目を読みます。"
        "この差は[判定処理](../experiments/015/coverage_plan/audit.py)と[タイルの比較](../experiments/015/replication/TILE_REPLAY.md)で追えます。",
        "",
        "~~~powershell",
        "python -X utf8 catalog/query.py conditions --where id=test/A-OG-FG --columns id,cohort,expected,usable,paired,controls",
        "python -X utf8 catalog/query.py condition-images --where key=test/A-OG-FG --where paired=0 --columns image_id,status,attempt,output_path",
        "python -X utf8 catalog/query.py condition-images --where image_id=0be6fd5c4b8b2f0c --search D07-D --columns key,status,outcome,attempt",
        "python -X utf8 catalog/query.py condition-images --where different_views=1 --columns key,image_id,status,also_used --limit 5",
        "~~~",
        "",
        "### 分母の照合",
        "",
        "|何を数えるか|件数|注意|", "|---|---:|---|",
        "|015の要求|717|計測済み632、一部未完了35、選外20、手動確認22、審査待ち8。後二者には個別画像の行がない|",
        "|条件と画像の対応|21,730|出力あり14,755、正常な空6,222、一部142、失敗12、前段失敗39、選外560|",
        "|全対照と比較可能な行|20,960|正常の20,977行から、指定された対照が揃わない17行を除いた数|",
        "|試行IDのある行|21,119|選外560、前段失敗39、無情報画像の閾値別の集計値12は単独の試行IDなし|",
        "|異なる試行ID|16,096|複数の条件から参照された3,517試行のうち351試行で条件別の判定が異なる。出力ありと空が339、一部との差が12|",
        "",
        "### 復元先を調べる",
        "",
        "`condition-images` の `packages` は該当する終了イベントと選択された出力を取得する最小限のZIP名です。"
        "`journal` に入る `tasks.jsonl` の `event` 番号を確認します。"
        "`output_path` は選択された出力の相対パス、前段失敗時は履歴、集計値では報告です。`output_sha256` は出力本体の照合値です。",
        "",
        "16,096試行のうち、サービスの応答を直接持つものは826件、DINOの生の配列を持つものは37件です。"
        "残る15,233件はグラフ生成、後処理、合議などの結果です。"
        "`raw_path` が空でも、`input.json` の依存先や `tasks.jsonl` の親を調べると上流の試行を特定できる場合があります。"
        "表の `nodes` と `edges` は元の出力のリスト長です。同じ結果の一部を参照する条件では、条件別の採点値と一致するとは限りません。該当欄がない場合は `-` としています。",
        "",
        "~~~powershell",
        "python -X utf8 catalog/query.py condition-images --where key=dev8/D07-D-full-tiles --where image_id=0be6fd5c4b8b2f0c --columns packages,event,attempt,output_path",
        "python -S reproduce/restore.py --link dev8-v1-records",
        "~~~",
        "",
        "選択された出力をZIPから全件検算するときは[照合の手順](METHOD.md)を参照。通常のカタログ閲覧にZIPの取得は不要です。",
        "",
        "## 連続撮影と質問後の探索",
        "",
        "016の501条件について、`status` は[旧台帳の判定06](../" + condition_index.LATER + ")、"
        "`previous` は判定05。後続の[箱の再検索](../reproduce/inventory/requery/README.md)とは別欄にしています。"
        "I6は4方式ごとに同じ開発1問の全570コマ。I5は候補周辺を見直した関連試験2方式です。"
        "撮影した場所、質問、コマ、方式は異なる単位です。独立231条件には開発の成績を代入していません。",
        "",
        "~~~powershell",
        "python -X utf8 catalog/query.py goals --where id=S03 --columns purpose,guidance,questions,studies",
        "python -X utf8 catalog/query.py conditions --where experiment=016 --where index=I6 --where cohort=development --columns id,status,followup,new_method,new_frames,new_nonempty,new_source",
        "~~~",
        "",
        '<a id="purposes"></a>', "## 検証したい目的と読む順序", "",
        "下表は分析先の案内です。登録条件と直接対応しない要求もあります。例えば独立した審査の有無は、条件の数からは判断できません。",
        "",
        "|要求|何を調べるか|まず読む資料|分析時の注意|", "|---|---|---|---|",
    ]
    for r in d["goals"]:
        lead = r["questions"].split()[0]
        docs = " ／ ".join(study_link(studies[k]) for k in r["studies"].split())
        lines.append(f"|{r['id']}|[{clean(r['purpose'])}](questions.md#{lead})|{docs}|{r['guidance']}|")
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
    doc("conditions.md", condition_guide(d, studies))
    doc("graphs.md", graph_guide(d))
    doc("inferences.md", inference_guide(d))
    doc("images.md", image_guide(d, studies))
    doc("records.md", record_guide(d,studies))
    doc("questions.md", guide(d, studies))
    doc("basis.md", basis.document(d,clean))
    doc("targets.md", target_index.page(d,clean,study_link))
    files["targets.tsv"] = table(d["targets"])
    files["basis.tsv"] = table(list(basis.rows(d)))
    doc("examples.md", example_page(d))
    doc("versions.md", version_page(d))
    doc("journals.md", journal_index.page(d))
    doc("servers.md", server_index.page(d))
    for k in ("servers","server_bands","server_gaps","server_parts","server_transitions"):
        files[k.replace("_","-")+".tsv"] = table(d[k])
    doc("queue.md",queue_index.page(d,studies,clean,study_link))
    for key in ("queue","queue_groups","queue_attempts","queue_events"):
        files[key.replace("_","-")+".tsv"] = table(d[key])
    files["latest-runs.tsv"] = table([r for r in d["runs"] if r["latest"]])
    doc("observations.md", findings(d, studies))
    doc("reports.md", report_index(d, studies))
    doc("cases.md", case_page(d))
    doc("inventory.md", inventory_index.page(d))
    for k in ("inventory_answers","inventory_summary","inventory_questions","inventory_methods","opaque","opaque_summary"):
        files[k.replace("_","-")+".tsv"] = table(d[k])
    files["inventory-items.tsv.gz"]=zipped(table(d["inventory_items"]))
    doc("sampling.md", cohorts.sample_overview(d["sampling"]))
    doc("cohorts.md", cohorts.overview(d["cohorts"], d["overlap"], studies))
    for num in sorted({s["series"] for s in studies.values()}):
        doc(f"series/{num}.md", series_page(num, d, qs))
    for k in ("docs", "tables", "cases", "answers", "runs", "packages", "journals", "timings", "cohorts", "overlap", "observations", "reports", "sampling", "examples"):
        files[k + ".tsv"] = table(d[k])
    for src, name in (("series_batches","early-batches"), ("descriptions","descriptions"),
                      ("scored_images","scored-images"), ("score_methods","score-methods"),
                      ("missing_sources","omitted")):
        files[name+".tsv"] = table(d[src])
    for name in ("methods","versions","queries","files","tails"):
        files["record-"+name+".tsv"] = table(d["record_"+name])
    files["record-sets.tsv"] = table(d["output_sets"])
    files["record-images.tsv.gz"] = zipped(table(d["record_images"]))
    files["scores.tsv.gz"] = zipped(table(d["scores"]))
    files["pair-counts.tsv.gz"] = zipped(table(d["pair_counts"]))
    graph_sets = ("graph_results","graph_nodes","graph_edges","graph_targets")
    for name in graph_sets:
        content = table(d[name])
        stem = name.replace("_","-")+".tsv"
        if name == "graph_targets":
            files[stem] = content
        else:
            files[stem+".gz"] = zipped(content)
    files["inferences.tsv"] = table(d["inferences"])
    files["conditions.tsv"] = table(d["conditions"])
    files["condition-images.tsv.gz"] = zipped(table(d["trial_links"]))
    files["goals.tsv"] = table(d["goals"])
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
    view = {k: v for k, v in d.items() if k not in ("files", "panel", "members", "report_rows", "example_rows", "trial_links",
                 "early", "descriptions", "scores", "missing_sources", "pair_counts",
                 "record_images", "record_files", "server_gaps", "inventory_answers", "inventory_summary", "inventory_items",
                 "inventory_methods","inventory_questions","opaque","opaque_summary", *graph_sets)}
    view["finalTum"] = queue_index.final_tum(d["runs"])["sha256"]
    view["servers"] = server_index.browser(d["servers"])
    view.update(exampleCells=examples.for_browser(d['example_rows']),
                reportCells=report_tables.by_table(d["report_rows"]), scenes=SCENES, kinds=KINDS, subsets=SUBSETS, labels=LABELS, github=GITHUB,
                fileCount=len(d["files"]), ledger=LEDGER)
    data = compact(view).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    packed = base64.b64encode(files["files.tsv.gz"]).decode("ascii")
    panel = base64.b64encode(zipped(compact(d["panel"]).encode("utf-8"))).decode("ascii")
    fields = ("early", "descriptions", "scores", "missing_sources")
    def matrix(rows):
        cols = list(rows[0])
        check(all(list(r) == cols for r in rows), "inconsistent history fields")
        return dict(columns=cols, rows=[list(r.values()) for r in rows])
    for suffix in ("js","css"):
        marker = "/*GRAPHS."+suffix+"*/"
        check(template.count(marker)==1,"overlay code "+suffix)
        template = template.replace(marker,(HERE/"src"/("graphs."+suffix)).read_text(encoding="utf-8"))
    graph_pack = compact({k:matrix(d[k]) for k in graph_sets})
    check(template.count("<!--GRAPHS-->")==1, "graph data slot")
    template = template.replace("<!--GRAPHS-->", base64.b64encode(zipped(graph_pack.encode())).decode("ascii"))
    check(template.count("<!--RECORDS-->")==1, "output inventory slot")
    records = base64.b64encode(zipped(compact(matrix(d["record_images"])).encode())).decode("ascii")
    template = template.replace("<!--RECORDS-->",records)
    embedded = {name:matrix(d[name]) for name in fields}
    block = base64.b64encode(zipped(compact(embedded).encode("utf-8"))).decode("ascii")
    check(template.count("<!--EARLY-->") == 1, "missing early results slot")
    template = template.replace("<!--EARLY-->", block)
    trial = dict(columns=list(d["trial_links"][0]), rows=[list(r.values()) for r in d["trial_links"]])
    check(all(list(r) == trial["columns"] for r in d["trial_links"]), "unexpected trial columns")
    packed_trials = base64.b64encode(zipped(compact(trial).encode("utf-8"))).decode("ascii")
    check(template.count("<!--TRIALS-->") == 1, "image trials slot")
    template = template.replace("<!--TRIALS-->", packed_trials)
    check(template.count("<!--PANEL-->") == 1, "panel slot")
    template = template.replace("<!--PANEL-->", panel)
    doc("index.html", template.replace("<!--DATA-->", data).replace("<!--PATHS-->", packed))
    norm = lambda f: (gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else
                      f.read_bytes().replace(b"\r\n", b"\n"))
    receipt = dict(revision=d["revision"],
                   counts={k: len(v) for k, v in d.items() if isinstance(v, list)},
                   release_count=len({p["release"] for p in d["packages"]}),
                   panel=dict(graphs=624, distinct_answers=936, duplicate_graphs=96, duplicate_answers=144),
                   ledgers=dict(Counter(x["source"] if x["source"] in ("local", "no-summary") else "zip"
                                        for x in d["runs"])),
                   sources={f.name: hashlib.sha256(norm(f)).hexdigest()
                            for f in sorted((HERE / "src").iterdir()) if f.is_file()},
                   products={k: hashlib.sha256(gzip.decompress(v) if k.endswith(".gz") else v).hexdigest()
                             for k, v in sorted(files.items()) if k != "index.html"})
    # The HTML is checked byte-for-byte, apart from the lossless gzip encoding of embedded data.
    doc("receipt.json", json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    return files


def normalized(name, data):
    if name.endswith(".gz"):
        return gzip.decompress(data)
    data = data.replace(b"\r\n", b"\n")
    if name == "index.html":
        def digest(match):
            return hashlib.sha256(gzip.decompress(base64.b64decode(match[2], validate=True))).hexdigest().encode()
        return re.sub(rb'(<script id="(?:paths|panel|trialData|earlyData|recordData|graphData)" type="application/octet-stream">)([^<]+)</script>', digest, data)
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
