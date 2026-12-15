"""Rebuild scores, matching traces, paired gains and costs without a model call."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import io
import json
from pathlib import Path

from panel import HERE, index, save_or_check, stream_rows, digest, packed, require, sha
from metric import score
from base_runs import D_ONLY,VLM


def unpack(path):
    with gzip.open(path,"rb") as f:
        return [json.loads(line) for line in f]


def as_tsv(rows):
    out = io.StringIO()
    keys = list(dict.fromkeys(k for r in rows for k in r))
    w = csv.DictWriter(out,fieldnames=keys,delimiter="\t",lineterminator="\n",restval=0)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def refs():
    lock = json.loads((HERE/"evaluation/lock.json").read_bytes())
    result = {}
    for stem in ("reference","queries"):
        rows = list(stream_rows(HERE/"evaluation"/(stem+".jsonl")))
        require(digest(rows)==lock[stem],"changed reference")
        result[stem] = rows
    return {r["id"]:r for r in result["reference"]},result["queries"]


def load_base(mode):
    path = HERE/"baseline"/mode
    receipt = json.loads((path/"receipt.json").read_bytes())
    inputs = unpack(path/"graphs.jsonl.gz")
    proof = {x.pop("key"):x for x in unpack(path/"receipts.jsonl.gz")}
    require(digest(inputs)==receipt["outputs"] and digest(proof)==receipt["receipts"] and
            receipt["plan"]==sha(HERE/"baseline/plan.json"),"unverified graph table")
    costs = {}
    for g in inputs:
        # Original evidence is shared. Attribute it once per graph and retain exact attempt IDs.
        used = {a["id"]:a["seconds"] for k in g["receipts"] for a in proof[k]["attempts"]}
        require(all(isinstance(v,(int,float)) for v in used.values()),"incomplete attempt")
        costs[(g["id"],g["condition"])] = used
    return inputs,costs


def ratios(v,n):
    return round(v/n,5) if n else "-"


def summary(rows,costs):
    out = []
    for split in ("all","ok"):
        groups = defaultdict(list)
        for r in rows:
            if split=="ok" and r["status"]!="ok":
                continue
            for s in ("*",r["scene"]):
                groups[(r["medium"],s,r["condition"])].append(r)
        for (m,s,cond),items in groups.items():
            c = Counter()
            used = {}
            for r in items:
                c.update(r["counts"])
                used.update(costs[r["id"],cond])
            stats = dict(medium=m,scene=s,condition=cond,scope=split,**c,
                         calls_including_cpu=len(used),seconds=round(sum(used.values()),3),
                         count_mae_answered=ratios(c["list_ae"],c["listed"]))
            for name,tp,pred,truth in (("nodes","typed","nodes","named"),("links","hits","edges","refs_typed")):
                complete = m=="synthetic"
                stats[name+"_precision"] = ratios(c[tp],c[pred]) if complete else "partial"
                stats[name+"_recall"] = ratios(c[tp],c[truth])
                stats[name+"_f1"] = ratios(2*c[tp],c[pred]+c[truth]) if complete else "partial"
                stats[name+"_exact"] = (sum(x["status"]=="ok" and
                            x["counts"][tp]==x["counts"][pred]==x["counts"][truth] for x in items)
                           if complete else "partial")
            out.append(stats)
    return out


def pair_records(rows,comparisons):
    by = {(r["id"],r["condition"]):r for r in rows}
    out = []
    for a,b in comparisons:
        for i in sorted({k for k,_ in by}):
            ra,rb = by[i,a],by[i,b]
            delta = dict(id=i,scene=ra["scene"],medium=ra["medium"],base=a,other=b,
                         base_status=ra["status"],other_status=rb["status"])
            for name in ("nodes","typed","hits","other_parent","guide","first","full","members_ok","count_ok","claims"):
                delta[name+"_delta"] = rb["counts"][name]-ra["counts"][name]
            for name in ("matched","typed","box_edge","hit"):
                p,q = [{x["id"] for x in row["objects"] if x.get(name)} for row in (ra,rb)]
                delta[name+"_gained"] = ",".join(sorted(q-p)) or "-"
                delta[name+"_lost"] = ",".join(sorted(p-q)) or "-"
                delta[name+"_gain"] = len(q-p)
                delta[name+"_loss"] = len(p-q)
            out.append(delta)
    return out


def report(totals,paired,n,title,more):
    lines = ["# "+title,"",
             "[入力と参照の範囲](../../README.md) ・ [全体・場面別・正常応答のみ](summary.tsv) ・ "
             "[物品別の得失](paired.tsv) ・ [個別の対応と回答](details.jsonl.gz)","",
             f"{n}件の保存済み出力。1枚を単独で扱う。以下の分母には失敗や空の出力も含める。"
             "同じ画像の各対象をIoU 0.50以上で一対一に対応付けた。関係の一致には両端の種類と枠、述語、方向が必要。"]
    for medium,label in (("real","公開実写16枚"),("synthetic","合成8枚")):
        lines += ["","## "+label,""]
        if medium=="real":
            lines += ["公式の80枠は箱の中の物品と倉庫の一部。全132枠にはAIの仮注釈があり、"
                "関係のうち種類を付けた両端だけを厳密に照合する。未注釈の候補は未審査。実写の適合率は算出しない。",""]
        else:
            lines += ["1画素以上可視の物体を対象とする。物体枠は可視部分のみ。印字設定と文字の判読可否は異なる。"
                      "位置と名前が合った候補を使い、収納先の経路を最後の可視祖先まで照合する。",""]
        lines += ["|条件|正常画像|公式枠の位置|位置全体|種類も一致|直接関係等|所在の全経路等|一覧の全物品|",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for x in totals:
            if x["scope"]!="all" or x["scene"]!="*" or x["medium"]!=medium:
                continue
            def frac(a,b):
                return f"{x.get(a,0)}/{x[b]}" if x.get(b) else "—"
            lines.append("|"+"|".join([x["condition"],frac("ok","n"),frac("official_hit","official"),frac("box","ref"),
                 frac("typed","named"),frac("hits","refs_typed"),frac("full","where"),frac("members_ok","lists")])+"|")
    lines += ["","## 同じ画像・物品での変化","",
              "|比較|媒体|種類まで合う物体の増・減|関係の増・減|案内の全経路等の差|","|---|---|---:|---:|---:|"]
    for a,b,m in dict.fromkeys((d["base"],d["other"],d["medium"]) for d in paired):
        changes = [x for x in paired if (x["base"],x["other"],x["medium"])==(a,b,m)]
        def total(name):
            return sum(x[name] for x in changes)
        lines.append(f"|{a} → {b}|{'実写' if m=='real' else '合成'}|+{total('typed_gain')} / −{total('typed_loss')}|"
                     f"+{total('hit_gain')} / −{total('hit_loss')}|{total('full_delta'):+d}|")
    lines += ["","一覧は親を位置で指定し、直下とした可視物体の集合を位置で照合する。"
              "個数だけ合った場合、所在の最初の一段だけ合った場合、未回答と別の親への案内は別列。"
              "実写の所在は仮の経路区間または隣の本。照会には事前対応した種類、色・位置の手掛かりや文字を使う。"
              "自由文理解の精度ではない。","",more]
    return ("\n".join(lines)+"\n").encode()


def evaluate(inputs,costs,conditions,pairs,folder,title,more,save):
    refs_by_id,qs = refs()
    require(len(inputs)==len(refs_by_id)*len(conditions) and
            {(g["id"],g["condition"]) for g in inputs}==set(costs)=={(i,c) for i in refs_by_id for c in conditions},
            "incomplete matrix")
    images = index("still_storage/panel/inputs")
    results = []
    for g in inputs:
        i = g["id"]
        require(images[i]["sha256"]==g["image"],"graph and image differ")
        results.append(score(g,refs_by_id[i],[q for q in qs if q["image"]==i]))
    totals = summary(results,costs)
    diffs = pair_records(results,pairs)
    details = gzip.compress(b"".join(packed(r)+b"\n" for r in results),compresslevel=9,mtime=0)
    files = {"summary.tsv":as_tsv(totals),"details.jsonl.gz":details,"paired.tsv":as_tsv(diffs),
             "REPORT.md":report(totals,diffs,len(inputs),title,more)}
    audit = dict(source=digest(inputs),metric=sha(HERE/"metric.py"),comparison=sha(Path(__file__)),
                 reference=sha(HERE/"evaluation/lock.json"),count=len(results),pairs=len(diffs),
                 sha256={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(audit)+b"\n"
    for name,data in files.items():
        save_or_check(folder/name,data,save)
    print("graphs",len(results),"paired images",len(diffs),digest(audit))
    return totals


def baseline(mode,save):
    inputs,costs = load_base(mode)
    cond = D_ONLY.copy()
    pairs = [("R2-D","R2-low"),("R2-geo","R2-geo-low")]
    if mode=="all":
        cond.extend(VLM)
        for m in "QG":
            pairs.extend((a+"-"+m,b+"-"+m) for a,b in [
                 ("R1","R3"),("R1","R4"),("R1","R6-noD"),("R6-noD","R6-withD"),("R4","R6-withD")])
    return evaluate(inputs,costs,cond,pairs,HERE/"reports"/mode,"収納の静止画　"+(
        "Grounding DINO Tinyの検出と幾何規則" if mode=="detector" else "既存14条件の比較"),
        "R2-D は得点0.30超、low は0.20超。いずれも同じ50語を10語ずつ5回指定。geo は矩形の中心が入る最小の大きい容器を親とする。"
        "物体だけを返す条件は関係が常に空になる。物品ごとの推論が共有されるため条件ごとの時間を合算しない。",save)


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode",choices=["detector","all"])
    ap.add_argument("--save",action="store_true")
    a = ap.parse_args()
    baseline(a.mode,a.save)
