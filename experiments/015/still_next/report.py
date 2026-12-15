"""Generate a short, evidence-linked handoff at the fixed-36 boundary. No model calls."""
from collections import Counter
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
from sg_log import read,sha,digest,packed,ROOT
from core_tables import matrix,check

FOLDER = EXP/"core_checkpoint/reports"
MARKER = ROOT/".local/scenegraph-jobs/development-01/pause"
RUN = "dev40-v1"


def summary(report,tables):
    n = report["planned_images"]
    checks = tables["table"]
    check(report["complete"] and not report["pending_graphs"] and report["planned_graphs"]==36*n
          and len(checks)==len({x["condition_id"] for x in checks})==36 and tables==matrix(report),
          "unverified core graph set")
    families = {}
    rows = report["first"]["rows"]
    for r in checks:
        k = r["condition_id"]
        group = (r["models"]+"-solo" if r["solo_method"].startswith("S")
                 else "D+" if "D" in r["nodes"] else "QG")
        xs = rows[k]
        check(len(xs)==n and len({x["id"] for x in xs})==n and r["hit"]<=r["both"]<=n,"counts")
        by = Counter(x["group"] for x in xs if x["hit"])
        families.setdefault(group,[]).append(dict(id=k,hit=r["hit"],endpoints=r["both"],by_group=dict(by),
            failed=sum(x["state"]!="ok" for x in xs),empty=r["empty"],reverse=sum(bool(x["reverse"]) for x in xs),
            retry=r["selected_hits"],edges=r["edges"],calls=r["requests"],seconds=r["seconds"]))
    check(len(families["Q-solo"])==len(families["G-solo"])==7,"solo grouping")
    front = {}
    for name,group in sorted(families.items()):
        high = max(k["hit"] for k in group)
        front[name] = sorted(x["id"] for x in group if x["hit"]==high)
    pairs = []
    for pair in tables["primary"]:
        counts = Counter(pair["counts"])
        check(sum(counts.values())==n,"contrast size")
        pairs.append(dict(base=pair["base"],other=pair["other"],gain=counts["gain_link"]+counts["gain_endpoints"],
                          loss=counts["lost_link"]+counts["lost_endpoints"],
                          gained_endpoints=counts["gain_endpoints"],lost_endpoints=counts["lost_endpoints"]))
    check(len(pairs)==4,"main contrasts")
    return dict(run=report["run_id"],images=n,report=digest(report),tables=digest(tables),
                groups=families,leaders=front,paired=pairs)


def render(info):
    n = info["images"]
    lines = ["# 静止画の固定36条件を終えた時点での次の実験","",
        "[残りの実験と優先順位](../../REMAINING.md) ／ [全条件](../core_checkpoint/reports/dev40-v1-tables.md) ／ "
        "[画像ごとの得失](../core_checkpoint/reports/dev40-v1-tables.json) ／ [計数](summary.json)","",
        f"開発{n}枚、各1正例。{36*n}件のグラフ処理が終端に達した。以下は初回応答の比較。"
        "全体の適合率、人の確認結果、独立画像での成績は含まない。"
        "同点はすべて残し、上位の方式だけを独立試験に回す選抜はしない。","",
        "|比較する構成|最多一致の全方式|最多一致|",
        "|---|---|---:|"]
    labels = {"Q-solo":"Qwen単体","G-solo":"Gemma単体","D+":"DINO併用","QG":"QwenとGemma"}
    for name in ("Q-solo","G-solo","QG","D+"):
        lines.append(f"|{labels[name]}|{', '.join(info['leaders'][name])}|{max(a['hit'] for a in info['groups'][name])}/{n}|")
    lines += ["","## DINOで物体候補を置き換える場合と追加する場合","",
              "|単体 → 試験|関係の獲得|喪失|獲得のうち両端が新たにそろった数|喪失のうち両端が欠けた数|",
              "|---|---:|---:|---:|---:|"]
    for p in info["paired"]:
        lines.append("|{base} → {other}|{gain}|{loss}|{gained_endpoints}|{lost_endpoints}|".format(**p))
    lines += ["","## 先に確認する失敗","",
              "まず基準にする各モデルのS3について、主語と目的語がそろわなかった画像と、両端がそろっても関係を外した画像を分ける。"
              "未完や壊れた応答は別列で照合する。件数は失敗の入口を示し、原因の確定には正解候補の対照を使う。",""]
    for k in ("A-OQ-PQ","A-OG-PG"):
        row = next(a for g in info["groups"].values() for a in g if a["id"]==k)
        miss,edge = n-row["endpoints"],row["endpoints"]-row["hit"]
        first = ("検出の補完と重複除去" if miss>edge else "正解枠での関係と逆方向" if edge>miss
                 else "候補と関係の両方")
        lines.append(f"- {k} は両端不足{miss}枚、両端ありで関係不一致{edge}枚。"
                     f"正常以外の状態{row['failed']}枚、逆向き出力あり{row['reverse']}枚。{first}を先に点検する。")
    lines += ["","得失があった画像で同じ品目を拾い、収納写真で箱の取り違えや含まれる物の誤案内も減るかを別に調べる。"
              "既存の独立60枚と、静止画の収納タスク用標本は別に報告する。"]
    return ("\n".join(lines)+"\n").encode()


def publish(path,blob,save):
    if save and not path.exists():
        with path.open("xb") as f:
            f.write(blob)
    check(path.read_bytes()==blob,"changed handoff "+path.name)


def boundary(info,hold=False,release=False):
    marker = packed(dict(stage="still-first",run=RUN,report=info["report"]))+b"\n"
    if hold:
        check(MARKER.parent.is_dir(),"not the development queue")
        publish(MARKER,marker,True)
    if release:
        check(MARKER.is_file() and MARKER.read_bytes()==marker,"foreign pause marker")
        MARKER.unlink()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--save",action="store_true",help="Publish and continue without a queue pause")
    options.add_argument("--handoff",action="store_true")
    options.add_argument("--release",action="store_true")
    args = cli.parse_args()
    report,tables = [read(FOLDER/(RUN+suffix)) for suffix in (".json","-tables.json")]
    check(report["run_id"]==RUN and report["planned_images"]==40,"wrong run")
    info = summary(report,tables)
    save = args.handoff or args.save
    publish(HERE/"summary.json",packed(info)+b"\n",save)
    publish(HERE/"NEXT.md",render(info),save)
    boundary(info,args.handoff,args.release)
    print("verified",info["run"],info["images"],sha(HERE/"NEXT.md"))


if __name__=="__main__":
    main()
