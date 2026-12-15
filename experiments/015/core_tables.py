"""Verify a fixed-condition report from its read-only journal and render the 36 prespecified rows."""
import argparse
import csv
import json
import re
from collections import Counter,defaultdict
from pathlib import Path

from sg_log import HERE,digest,packed,read,sha
import evaluate_core as evaluator


LABELS={"S1":"物体と関係を同時生成","S2":"物体検出後に一括判定","S3":"物体検出後に全ペア判定",
        "S4":"同時生成の候補で一括再判定","S5":"同時生成の候補で全ペア判定",
        "S6":"画像記述から関係抽出","S7":"一括判定した辺を局所で再確認"}


def check(ok,message):
    if not ok:
        raise ValueError(message)


def matrix(d):
    with (HERE/"conditions.tsv").open(encoding="utf8",newline="") as f:
        cfg=list(csv.DictReader(f,delimiter="\t"))
    first=d["first"]
    selected=d["selected"]
    n=d["planned_images"]
    check(d["complete"] and d["planned_graphs"]==36*n and not d["pending_graphs"],"not assembled")
    scope={r["condition_id"] for r in cfg}
    check(len(scope)==len(cfg)==36 and set(first["conditions"])==set(selected["conditions"])==scope,
          "conditions changed")
    solo=[r for r in cfg if r["models"] in ("Q","G")]
    check(len(solo)==14 and all({r["solo_method"] for r in solo if r["models"]==m}==set(LABELS)
          for m in ("Q","G")),"bad single model inventory")
    ids={r["id"] for r in first["detector_rows"]["D"]}
    check(len(ids)==n,"bad population")
    data=[]
    for spec in cfg:
        k=spec["condition_id"]
        a=first["conditions"][k]
        b=selected["conditions"][k]
        cost=d["cost"]["conditions"][k]
        for source in (first,selected):
            rows=source["rows"][k]
            check(len(rows)==n and {x["id"] for x in rows}==ids,"image count drift")
            check(all(x["pool"]==spec["nodes"] and (not x["hit"] or x["both"]) for x in rows),
                  "incorrect input or impossible hit")
            counts=source["conditions"][k]
            check((counts["hits"],counts["edges"],counts["both"])==
                  (sum(x["hit"] for x in rows),sum(x["e"] for x in rows),sum(x["both"] for x in rows)),
                  "row count mismatch")
        changed=d["retry_changes"][k]
        check(a["hits"]+len(changed["added"])-len(changed["lost"])==b["hits"],"retry count")
        data.append(dict(**spec,both=a["both"],hit=a["hits"],edges=a["edges"],empty=a["normal_empty"],
                         missing=a["missing_target"],states=a["states"],issues=a["issues"],
                         selected_hits=b["hits"],selected_both=b["both"],selected_edges=b["edges"],
                         hits_03=a["sensitivity_hits"]["iou_0.3"],hits_07=a["sensitivity_hits"]["iou_0.7"],
                         requests=cost["inference_requests"],retries=cost["retries"],seconds=cost["all_s"]))
    contrasts=[]
    for c in first["comparisons"]:
        if not any(k.startswith("primary_") for k in c["labels"]):
            continue
        x,y=c["base"],c["other"]
        base={v["id"]:v for v in first["rows"][x]}
        other={v["id"]:v for v in first["rows"][y]}
        def status(i):
            if base[i]["hit"] and other[i]["hit"]:
                return "both_hit"
            if base[i]["hit"]:
                return "lost_link" if other[i]["both"] else "lost_endpoints"
            if other[i]["hit"]:
                return "gain_link" if base[i]["both"] else "gain_endpoints"
            return "neither_hit"
        rows=[dict(id=i,change=status(i),group=base[i]["group"],base=base[i],other=other[i]) for i in sorted(ids)]
        counts=Counter(x["change"] for x in rows)
        check({r["id"] for r in rows if r["change"].startswith("gain_")}==set(c["gains"]) and
              {r["id"] for r in rows if r["change"].startswith("lost_")}==set(c["losses"]),"wrong paired delta")
        contrasts.append(dict(base=x,other=y,counts=counts,images=rows,delta_ci95=c["delta_ci95"]))
    check(len(contrasts)==4,"missing primary comparison")
    return dict(run=d["run_id"],phase=d["phase"],images=n,table=data,primary=contrasts,
                dependencies={f:sha(HERE/f) for f in ("conditions.tsv","core_tables.py","evaluate_core.py")},
                report=digest(d))


def markdown(data,d):
    n=data["images"]
    run=data["run"]
    names={"dev8":"開発8枚","dev40":"開発40枚","smoke":"動作確認1枚","test":"独立試験"}
    out=[f"# 実験015　{names[data['phase']]}の固定36条件",
        "",f"[元集計]({run}.json) ｜ [個別の増減]({run}-tables.json) ｜ [評価方法](../EVALUATION.md)","",
        f"各画像で事前に指定された正例1件が対象。分母は条件ごとに{n}枚。両端は主語・目的語の物体名と位置が一致した画像、関係はさらに述語と向きが合った画像。初回応答を集計し、再試行後の結果を別に記録した。辺の総数から正解の数や誤検出率は分からない。人手による適合率と、収納品を後から探す性能はここでは未測定。",
        "","## DINOに物体検出を任せるとどうなるか","",
        "QはQwen3-VL 4B、GはGemma 4 E4B、DはGrounding DINO Tiny。Oは物体検出だけ、Jは関係と同時に生成した物体。Pは2物体ごとの判定、Fは全体の一括判定。モデル単体の物体候補をDに置き換える条件と、元の候補にDを足す条件を比較した。D単独で関係を生成した件数ではない。","",
        "|基準 → 比較|両端|関係|増加、両端も新規|増加、元から両端あり|減少、両端欠落|減少、両端あり|両方で成功|どちらも失敗|辺総数|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    byid={r["condition_id"]:r for r in data["table"]}
    for c in data["primary"]:
        x,y=c["base"],c["other"]
        def delta(k):
            return f"{byid[x][k]}→{byid[y][k]}"
        stats="|".join(str(c["counts"].get(k,0)) for k in
              ["gain_endpoints","gain_link","lost_endpoints","lost_link","both_hit","neither_hit"])
        out.append(f"|{x} → {y}|{delta('both')}|{delta('hit')}|{stats}|{delta('edges')}|")
    out+=["","両端が残っても位置や別名、組が変わることがある。関係の得失を判定モデル単独の効果と断定しない。","",
          "## 各モデルだけを使う7方式","",
          "|方式|処理|Q 両端|Q 関係|Q 辺総数|Q 推論数|G 両端|G 関係|G 辺総数|G 推論数|",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k,title in LABELS.items():
        values=[]
        for model in "QG":
            row=next(r for r in data["table"] if r["models"]==model and r["solo_method"]==k)
            values.extend(str(row[f]) for f in ["both","hit","edges","requests"])
        out.append(f"|{k}|{title}|"+'|'.join(values)+"|")
    out+=["","## 物体候補から比較する","",
          "|候補元|物体候補|全ペア|対応した端の数|両端が揃った画像|","|---|---:|---:|---:|---:|"]
    for k,row in sorted(d["first"]["detectors"].items()):
        out.append(f"|{k}|{row['candidates']}|{row['pairs']}|{row['endpoints']} / {2*n}|{row['both']} / {n}|")
    out+=["","## 固定36条件の全件","",
          "0.3、0.5、0.7は正解枠と物体候補を照合するIoUの最低値。通常は0.5を用いる。正常空は有効な空グラフ。推論数は同じ依存処理の重複を1回とした件数、秒数は依存処理の試行時間の合計。複数の条件で共用した分があり、列を全条件で合計しない。独立計時のBUD3とは区別する。","",
          "|条件|使用|両端|関係0.3|関係0.5|関係0.7|再試行後0.5|辺総数|正常空|推論数|処理秒|",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in data["table"]:
        out.append("|"+"|".join(str(row[k]) for k in
                    ("condition_id","models","both","hits_03","hit","hits_07","selected_hits","edges","empty","requests"))
                    +f"|{row['seconds']:.1f}|")
    p=d["cost"]["physical_run"]
    out+=["","## 保存結果の照合","",
          f"登録したグラフ{n*36}件を再集計。診断も含めた実行台帳の試行は{p['attempts']:,}件、再試行は{p['retries']:,}件、時間不明は{p['missing_duration']:,}件。個別の失敗、構造不正、再試行で変わった画像は元集計と実行台帳で区別している。重みや入出力の原本を置いた端末で、同じ台帳時点から再計算する。","",
          "~~~powershell",f"& .local/sgg-env/Scripts/python.exe -B experiments/015/core_tables.py {run}","~~~",""]
    return "\n".join(out).encode("utf8")


def run(name,save):
    check(re.fullmatch("[A-Za-z0-9_-]+",name),"invalid run key")
    prefix=HERE/"measurements"
    path=prefix/(name+".json")
    d=read(path)
    check(d["run_id"]==name,"run changed")
    replay=evaluator.evaluate(HERE/"runs"/name)
    check(path.read_bytes()==packed(replay)+b"\n","underlying journal or evaluator changed")
    data=matrix(d)
    for file,content in [(name+"-tables.json",packed(data)+b"\n"),(name+"-tables.md",markdown(data,d))]:
        out=prefix/file
        if save and not out.exists():
            with out.open("xb") as f:
                f.write(content)
        check(out.read_bytes()==content,"output mismatch "+file)
    print(name,len(data["table"]),"conditions",data["images"],"images",digest(data))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run_id")
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    run(args.run_id,args.save)
