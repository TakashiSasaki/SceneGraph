"""List published ledger ends, distinguish dated summaries, and show timing evidence per stage."""
from collections import defaultdict
import re


def check(ok, message):
    if not ok:
        raise ValueError(message)


COUNTS = "tasks finished reused upstream_failed open ok invalid truncated incomplete other starts ends unclosed".split()
META = "summary_events events later_events later_tasks extra_attempts extra_ends".split()
TIME = "total_us median_us p95_us max_us".split()


def numbers(row, keys, optional=False):
    for k in keys:
        v = row[k]
        if optional and v == "-":
            continue
        check(str(v).isdecimal(), "non-numeric " + k)
        row[k] = int(v)


def totals(row):
    numbers(row, COUNTS)
    check(row["tasks"] == sum(row[k] for k in COUNTS[1:5]) == sum(row[k] for k in COUNTS[5:10]),
          "outcome or state counter")
    check(row["starts"] == row["ends"] + row["unclosed"] and row["ends"] >= row["finished"],
          "physical counters")


def collect(runs, source, packages):
    """Include every archive path, but select one newest public copy per registration."""
    register = {r["root"]:r["sha256"] for r in source("archive_registrations")}
    archived = {(r["path"],r["source"]): r for r in source("archive_runs")}
    indexes = {}
    newest = defaultdict(int)
    for r in runs:
        if r["record_type"] == "summary" and r["source"] in packages:
            sha = r["registration_sha256"]
            key = (sha, r["sha256"])
            check(key not in indexes, "duplicate merged summary")
            indexes[key] = r
            newest[sha] = max(newest[sha], r["version"])
    ends = source("journal_ends")
    details = source("journal_stages")
    stages = defaultdict(dict)
    for a in details:
        k = (a["path"], a["source"])
        name = a["stage"]
        check(k in archived and name and name not in stages[k], "orphan or duplicate stage")
        totals(a)
        numbers(a, ["measured", "attempt_ok"])
        numbers(a, TIME, optional=True)
        check(a["measured"] <= a["ends"] and a["attempt_ok"] <= a["ends"], "timing counts")
        if a["measured"]:
            check(all(a[f] != "-" for f in TIME) and
                  a["median_us"] <= a["p95_us"] <= a["max_us"] <= a["total_us"], "timing order")
        else:
            check(all(a[f] == "-" for f in TIME), "undated attempts")
        stages[k][name] = a
    seen, copies, selected = set(), {}, set()
    journals, timings = [], []
    for e in ends:
        path, pkg = e["path"], e["source"]
        k = path, pkg
        check(k in archived and k not in seen, "unknown or repeated summary")
        seen.add(k)
        s = archived[k]
        sha = register[path.rsplit("/", 1)[0]]
        index = sha, e["summary_sha256"]
        r = indexes[index]
        primary = (r["path"],r["source"]) == k
        chosen = primary and newest[sha] == r["version"]
        if chosen:
            check(sha not in selected, "repeated registration")
            selected.add(sha)
        check(e["summary_sha256"] == s["sha256"] and e["name"] == path.split("/")[-2],
              "summary identity")
        for item in ("task", "attempt"):
            token = e[item+"_sha256"]
            z = e[item+"_zip"]
            check((token == z == "-") or (re.fullmatch("[0-9a-f]{64}",token) and z in packages),
                  "journal source")
        fingerprint = e["task_sha256"], e["attempt_sha256"]
        check(copies.setdefault(index,fingerprint) == fingerprint, "divergent journals on copies")
        totals(e)
        numbers(e, META)
        check(e["summary_events"] + e["later_events"] == e["events"] and
              e["later_tasks"] <= e["later_events"] and e["starts"] == int(s["attempts"]) + e["extra_attempts"]
              and e["extra_ends"] <= e["ends"], "journal length")
        if not e["later_events"]:
            check(all(e[f] == int(s[f]) for f in COUNTS[:8]), "unexpected state change")
        check(not e["events"] or e["task_zip"] != "-", "missing tasks")
        check(not e["starts"] or e["attempt_zip"] != "-", "missing attempts")
        parts = list(stages[k].values())
        check(all(a["name"] == e["name"] for a in parts), "wrong stage scope")
        check(all(e[f] == sum(a[f] for a in parts) for f in COUNTS), "stage sum")
        base = dict(study=r["study"], selected=int(chosen), primary=int(primary), version=r["version"],
                    registration_sha256=sha)
        journals.append(dict(**base, summary_utc=s["utc"], summary_tasks=int(s["tasks"]),
                             summary_finished=int(s["finished"]), summary_open=int(s["open"]),
                             summary_attempts=int(s["attempts"]), stages=len(parts), **e))
        for a in parts:
            timings.append(dict(**base, **a))
    check(seen == set(archived) and set(newest) == selected and set(copies) == set(indexes), "journal coverage")
    return dict(journals=journals, timings=timings)


def page(d):
    """Short reading guide. Summaries and tails have different observation times."""
    selected = [r for r in d["journals"] if r["selected"]]
    parts = [r for r in d["timings"] if r["selected"]]
    changes = [r for r in d["journals"] if r["later_events"] or r["extra_attempts"] or r["extra_ends"]]
    lines = [
        "# 集計後の進み具合と、時間を使った工程", "",
        "[カタログ](README.md) ｜ [収録時点の違い](versions.md) ｜ [集計とログ末尾](journals.tsv) ｜ "
        "[実行・工程別の時間](timings.tsv) ｜ [計算量の比較](questions.md#cost) ｜ [検算](METHOD.md)", "",
        "**TUMについて**　ここでの `tum-k2-v1` は検出時点のZIPです。"
        "[Gitに収録した最終記録](../reproduce/inventory/direct-replies/tum/closed/README.md)では全24,885件の最終状態を照合しました。"
        "実行19,388件のうち10,665件はこの表と共通です。", "",
        "## 終わっていないように見える実行を確かめる", "",
        f"実験015と016で公開した共通形式の集計{len(d['journals']):,}件を、同じフォルダーにあるタスク履歴と試行履歴に照合しました。"
        f"うち{len(changes)}件に集計より後の記録があります。表の分母はその時点までに登録された処理です。"
        "未終了数から現在の稼働や後続の実験の完了は判断できません。", "",
        "|実行|集計時の終了 / 登録|履歴末尾の終了 / 登録|未終了の変化|追加の開始 / 終了|最後のタスク記録（UTC）|",
        "|---|---:|---:|---:|---:|---|"]
    for r in changes:
        lines.append(f"|{r['name']}|{r['summary_finished']} / {r['summary_tasks']}|{r['finished']} / {r['tasks']}|"
                     f"{r['summary_open']} → {r['open']}|{r['extra_attempts']} / {r['extra_ends']}|"
                     f"{r['last_task_utc'][:19].replace('T',' ')}|")
    lines += [
        "", "例えば `tum-v1` の検索では、12件が集計後に終了しています。"
        "`bin-wisdom-transfer-v1` で開始だけ残る試行には、時間も結果も補いません。"
        "再利用、前段失敗、正常な出力、形式エラーは別々の列にあります。検索で正しい棚を返した回数はこの表からは分かりません。",
        "", "## どの工程に時間を使ったか", ""]
    by_stage = defaultdict(list)
    for p in parts:
        by_stage[p["stage"]].append(p)

    def sums(items, key):
        return sum(r[key] for r in items if r[key] != "-")

    def hours(items):
        return sums(items,"total_us") / 3_600_000_000

    total = hours(parts)
    lines += [
        f"同じ設定の旧版と同一の公開コピーを除いた{len(selected):,}件で、"
        f"{len(parts):,}行の実行・工程の組を比べます。"
        f"試行開始が{sums(parts,'starts'):,}件、終了が{sums(parts,'ends'):,}件、"
        f"所要時間があるものが{sums(parts,'measured'):,}件で、記録された試行時間の合計は約{total:,.1f}時間です。"
        "失敗と再試行も含み、結果の再利用に元の時間を加算しません。", "",
        "工程名でまとめ、試行時間の合計が大きい順に上位12件を示します。"
        "方式ごとに画像数・候補数・処理内容が違います。モデルの速さを比較するには、同一入力と同一の処理範囲に絞ってください。"
        "この合計にはCPUでの処理も含まれ、同時実行や待ち、起動を補正していません。GPUの稼働時間や実験全体の経過時間の推定には使えません。",
        "", "|工程|該当する設定|計時あり / 終了|延べ時間|割合|最も長い実行|同実行の中央値 / 95%点（秒）|",
        "|---|---:|---:|---:|---:|---|---:|"]
    for name, group in sorted(by_stage.items(),key=lambda kv:-hours(kv[1]))[:12]:
        measured = [r for r in group if r["measured"]]
        if not measured:
            continue
        top = max(measured,key=lambda r:r["total_us"])
        lines.append(f"|`{name}`|{len(group)}|{sums(group,'measured'):,} / {sums(group,'ends'):,}|"
                     f"{hours(group):,.1f} h|{100*hours(group)/total:.1f}%|`{top['name']}`|"
                     f"{top['median_us']/1e6:.3f} / {top['p95_us']/1e6:.3f}|")
    lines += ["", "## 元の記録と突き合わせる", "",
        "- [journals.tsv](journals.tsv) で実行名 `name` と設定 `registration_sha256` を確認。"
        "`summary_*` は集計時点、`open` などは履歴末尾です。`source`、`task_zip`、`attempt_zip` は[取得先](packages.tsv)です。",
        "- [timings.tsv](timings.tsv) を同じ `path` と `source` で絞ります。"
        "`selected=1` が各設定の最後の公開集計を代表する行、`primary=1` が同じ設定・集計の重複を除いた各版です。"
        "集計がない処理は[別形式の履歴](src/archive_other.tsv)も見てください。",
        "- `measured` は秒数がある終了試行、`attempt_ok` は正常終了試行です。"
        "時間の単位はマイクロ秒です。個別の試行を四捨五入（ちょうど半分は偶数側）、昇順で件数の50%、95%に達する最初の値を採ります。"
        "未計測は `-` とし、0秒と区別します。", "",
        "```powershell",
        "python -X utf8 catalog/query.py journals --where name=tum-v1 --columns study,name,summary_finished,finished,summary_open,open,source",
        "python -X utf8 catalog/query.py timings --where selected=1 --where stage=relationships --columns name,measured,median_us,p95_us,total_us",
        "```", ""]
    return "\n".join(lines)
