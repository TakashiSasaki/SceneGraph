"""Present full and warning-exclusion results. No ranking changes."""
import argparse
import csv
from collections import Counter
import io
import json

from capture import HERE, MEDIA, read, rows, sha, unzip, keep, require

FOCUS=("common/R2-D","single/R2-low","shelf/R2-cap12")
KEYS=("returned","image1","word1","word3","any_word","volume","volume_any","transcribed","located")
QUESTIONS=("en3/item/prefer","en3/item/require","cut/all","cut/small","cut/item","cut/item10",
           "pool/en3/item","pool/en3/all","pool/union/item")


def line(values):
    return "| "+" | ".join(map(str,values))+" |"


def load(stem):
    report=read(HERE/(stem+"summary.json"))
    details=HERE/(stem+"details.json.gz")
    require(report["details"]==sha(details) and report["rank_seal"]==sha(HERE/(stem+"frozen.json")),
            "changed evaluation")
    return report["groups"],unzip(details)


def note(d):
    if d["word1"]:
        return "◎"
    if d["word3"]:
        return "③"
    if d["any_word"]:
        return "後"
    if d["image1"]:
        return "写"
    if d["returned"]:
        return "別"
    return "無"


def show(create):
    primary,detail=load("")
    clean,secondary=load("clean-")
    counts=read(HERE/"policy-counts.json")
    alerts=read(HERE/"warnings.json")
    warnings=Counter(msg for f in alerts["flagged"] for msg in f["messages"])
    discrepancies={}
    for k,r in primary.items():
        for name,v in r["totals"].items():
            metrics=clean[k]["totals"][name]
            changes={col:[v[col],metrics[col]] for col in KEYS if metrics[col]!=v[col]}
            flip={q:dict(original=d,filtered=secondary[k][name][q]) for q,d in detail[k][name].items()
                  if any(d[col]!=secondary[k][name][q][col] for col in ["image1","word1","word3","any_word","returned"])}
            if flip or changes:
                discrepancies[k+"/"+name]=dict(changes=changes,questions=flip)
    out=dict(messages=warnings,flagged=len(alerts["flagged"]),comparisons=len(primary)*36,
             word1_changes=sum("word1" in r["changes"] for r in discrepancies.values()),differences=discrepancies)
    keep(HERE/"warning-effects.json",(json.dumps(out,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode(),create)
    lines=["# DINO候補を読み直した本とケースの検索","",
           "[条件と解釈](README.md) · [正解24語と写真](../books_media/gallery.html) · [全条件](summary.json)","",
           "## 同じ英語3倍OCRで比べた先頭の位置一致","",
           "各列の分母は24問。書籍候補は本、背表紙、雑誌、DVD・CDケースのうち画面面積の40％以下。全枠の切り出しには大きい枠も含む。","",
           "| DINO条件 | 全画面 | 書籍枠を優先 | 書籍枠が必須 | 全枠で再読 | 書籍枠で再読 | 余白10％で再読 | 全画面＋書籍枠 | 全画面＋全枠 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for g,data in primary.items():
        methods=("en3/item/keep","en3/item/prefer","en3/item/require","cut/all","cut/item","cut/item10",
                 "pool/en3/item","pool/en3/all")
        lines.append(line([g]+[data["totals"][m]["word1"] for m in methods]))
    lines.extend(["","## 切り出した範囲だけで位置が合う可能性","",
                  "正解語の半分以上を含む切り出しが少なくとも一つある件数。文字が判読できることを保証しない。","",
                  "| DINO条件 | 全提案 | 書籍提案 | 書籍の切り出し数 | 全枠 / 24 | 書籍 / 24 | 余白10％ / 24 | 書籍の巻号 / 5 | 書籍 / 567 |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for g,data in primary.items():
        a=counts[g]
        c=data["coverage"]
        lines.append(line([g,a["all"]["proposals"],a["item"]["proposals"],a["item"]["crops"],
                           c["all"]["queries_possible"],c["item"]["queries_possible"],
                           c["item10"]["queries_possible"],c["item"]["volume_possible"],c["item"]["words_possible"]]))
    for g in FOCUS:
        lines.extend(["",f"## {g}","",
                     "567語の列は公開語のうち位置だけの一致数と、位置・表記がともに一致した数。巻号の分母は5件。ほかは24問。","",
                     "| 方法 | 延べ候補 | 位置 / 567 | 位置と表記 / 567 | 回答 | 先頭写真 | 先頭位置 | 上位3 | 順位不問 | 先頭巻号 | 巻号順位不問 |",
                     "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for k,m in primary[g]["totals"].items():
            if k.endswith("item/keep"):
                continue
            lines.append(line([k]+[m[j] for j in ("predictions","located","transcribed","returned","image1",
                                                 "word1","word3","any_word","volume","volume_any")]))
    lines.extend(["","## 再実行時の標準エラー出力","",
                  f"2,799回中{len(alerts['flagged'])}回で標準エラー出力を記録した。"
                  f"これらの読み取り全体を除くと、324条件中{out['word1_changes']}条件で先頭の語位置の一致数が変化した。",
                  "[発生箇所](warnings.json) · [変更の内訳](warning-effects.json) · [除外時の全条件](clean-summary.json)","",
                  "[各問の対照](questions.tsv) は◎が先頭一致、③が2・3位、後は4位以下、写は先頭写真のみ一致、別は先頭が別の写真、無は候補なし。"])
    keep(HERE/"REPORT.md",("\n".join(lines)+"\n").encode(),create)
    target=rows(MEDIA/"truth.jsonl")
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
    writer.writerow(("group","id","target","kind","possible_all","possible_item","possible_margin",*QUESTIONS))
    for g,data in primary.items():
        for t in target:
            q=t["id"]
            vals=[int(q not in data["coverage"][mode]["unreachable"]) for mode in ("all","item","item10")]
            writer.writerow((g,q,t["text"],t["kind"],*vals,*(note(detail[g][m][q]) for m in QUESTIONS)))
    keep(HERE/"questions.tsv",buf.getvalue().encode(),create)
    print(len(alerts["flagged"]),"flagged,",out["word1_changes"],"changes to rank-1 accuracy")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    show(cli.parse_args().save)
