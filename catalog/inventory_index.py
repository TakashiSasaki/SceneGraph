"""Reconstruct direct contents and uncertainty from annotated boxes and the original 016 graphs."""
from collections import Counter,defaultdict
import json

PARENTS={"inside","on","part_of","located_in"}
FIELDS=("no_graph","both_missing","anchor_missing","member_missing","linked","reverse_only","other_parent","unlinked")
REASONS=("グラフを利用できず","両方の枠なし","収納先の枠なし","物品の枠なし",
         "収納先へ接続","逆方向のみ","別の相手へのみ接続","親への接続なし")


def check(value,message):
    if not value:
        raise ValueError(message)


def iou(a,b):
    area=lambda x:(x[2]-x[0])*(x[3]-x[1])
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/(area(a)+area(b)-inter)


def correspondence(obj,graph,reference):
    nodes=graph["nodes"]
    by={r["id"]:r for r in obj["objects"]}
    check(obj["threshold"]==.5 and len(obj["objects"])==len(by) and set(by)==set(reference["nodes"]),
          "reference or IoU threshold changed")
    check(obj["status"]=="ok" or not (nodes or graph["edges"]),"failed graph contains predictions")
    mapped={}
    for k,a in by.items():
        check(a["bbox"]==reference["nodes"][k]["bbox"],"different reference coordinates")
        if a["matched"] is not None:
            key=a["matched"]
            check(key in nodes and key not in mapped,"ambiguous position assignment")
            overlap=iou(nodes[key][1],a["bbox"])
            check(overlap>=.5 and abs(overlap-a["iou"])<1e-8,"wrong position assignment")
            mapped[key]=k
    return by


def cause(ok,anchor,member,forward,reverse,other):
    if not ok:
        return "no_graph"
    if not anchor or not member:
        return "both_missing" if not (anchor or member) else "anchor_missing" if not anchor else "member_missing"
    return "linked" if forward else "reverse_only" if reverse else "other_parent" if other else "unlinked"


def ratio(a,b):
    return f"{a/b:.6f}" if b else "-"


def contents(case,row,ref,report,graph):
    """Mirror the original position-only assignment, retaining every skipped request."""
    query=json.loads(case["reference"])
    answer=json.loads(row["answer"])
    by=correspondence(report,graph,ref)
    ok=report["status"]=="ok"
    pre=dict(question=row["question"],image=case["image"],scene=case["scene"],medium=case["medium"],
             family=row["family"],condition=row["condition"],graph_status=row["graph_status"])
    evidence={k:row[k]for k in ("path","line","graph_path","graph_line")}
    check(report["id"]==case["image"]==ref["id"] and report["condition"]==row["condition"]
          and answer in report["answers"] and row["answer_status"]==answer["status"] and
          answer["id"]==case["question"]==row["question"] and row["graph_status"]==report["status"],"pairing")
    anchor=query["anchor"]
    dest=by[anchor]["matched"]
    edges={(p,k,q)for p,k,q in graph["edges"]if k in PARENTS}
    ids=sorted({a for a,k,b in edges if b==dest})
    missing=dict(id=case["question"],status="anchor_missing")
    common=dict(**pre,anchor=anchor,pred_anchor=dest or "-",status=answer["status"])
    if case["kind"]=="unknown":
        targets=sorted(x for x,k,y in edges if k=="inside" and y==dest)
        response=dict(id=case["question"],status="claim" if targets else "no_claim",children=targets)
        check(query["answer"]=="不明" and answer==(response if dest else missing),"unverified opaque box answer")
        reason="no_graph" if not ok else answer["status"]
        return dict(**common,reason=reason,inside=len(targets)if dest else "-",other_parent_edges=len(set(ids)-set(targets))if dest else "-",**evidence),[]
    members=query["members"]
    n=len(members)
    check(case["kind"]=="list" and query["scope"]=="visible_direct_children"
          and len(set(members))==n==query["count"] and n>0 and anchor not in members,"membership")
    detail=[]
    targets=set()
    for k in members:
        source=ref["nodes"][k]
        item=by[k]["matched"]
        rel=source["relation"]
        check(source["parent"]==anchor and rel in ("inside","on"),"not a direct target")
        if item:
            targets.add(item)
        forward=sorted(p for x,p,b in edges if x==item and b==dest)
        reverse=sorted(p for x,p,b in edges if x==dest and b==item)
        other=sorted({b for x,p,b in edges if x==item and b!=dest})
        stage=cause(ok,dest,item,forward,reverse,other)
        detail.append(dict(**pre,anchor=anchor,member=k,reference=source["name"],relation=rel,
                           pred_anchor=dest or "-",pred_member=item or "-",reason=stage,
                           anchor_iou=f'{by[anchor]["iou"]:.6f}' if dest else "-",
                           member_iou=f'{by[k]["iou"]:.6f}' if item else "-",
                           forward="|".join(forward)or "-",reverse="|".join(reverse)or "-",
                           other="|".join(other)or "-",exact_relation=int(rel in forward),
                           both_directions=int(bool(forward and reverse)),**evidence))
    parts=Counter(r["reason"]for r in detail)
    linked=len(targets.intersection(ids))
    reported=len(ids)
    check(parts["linked"]==linked and sum(parts.values())==n,"link count")
    result=dict(id=case["question"],status="answered",anchor=dest,reported=ids,count=reported,
                expected=n,expected_found=sorted(targets),matched=linked,count_ok=reported==n,
                members_ok=reported==linked==n,absolute_error=abs(reported-n))
    check(answer==(result if dest else missing),"inventory answer changed")
    counts={k:parts[k] for k in FIELDS}
    record=dict(**common,expected=n,matched_boxes=len(targets),both=len(targets) if dest else 0,**counts,
                reported=reported if dest else "-",absolute_error=abs(reported-n) if dest else "-",
                count_ok=int(n==reported)if dest else "-",members_ok=int(n==reported==linked)if dest else "-",
                f1=ratio(2*linked,n+reported) if dest else "-",
                exact_relation=sum(r["exact_relation"] for r in detail),
                both_directions=sum(r["both_directions"] for r in detail),**evidence)
    check(record["both"]==sum(counts[x]for x in FIELDS[4:]),"endpoint counts")
    return record,detail


def rollup(rows,keys):
    grouped=defaultdict(list)
    for r in rows:
        grouped[tuple(r[k] for k in keys)].append(r)
    for key,records in sorted(grouped.items()):
        have=[r for r in records if r["status"]=="answered"]
        counts={k:sum(r[k]for r in records) for k in ("expected","matched_boxes","both",*FIELDS,"exact_relation","both_directions")}
        check(sum(counts[k] for k in FIELDS)==counts["expected"],"incomplete membership partition")
        truth=sum(r["expected"] for r in have)
        returned=sum(r["reported"] for r in have)
        yield dict(**dict(zip(keys,key,strict=True)),cases=len(records),
                   graph_fail=sum(r["graph_status"]!="ok"for r in records),
                   anchor_miss=sum(r["graph_status"]=="ok" and r["status"]=="anchor_missing"for r in records),
                   answered=len(have),empty=sum(not r["reported"]for r in have),**counts,
                   answered_members=truth,reported=returned,correct_count=sum(r["count_ok"] for r in have),
                   correct_set=sum(r["members_ok"]for r in have),
                   answered_mae=ratio(sum(r["absolute_error"]for r in have),len(have)),
                   answered_f1=ratio(2*counts["linked"],truth+returned),
                   member_recall=ratio(counts["linked"],counts["expected"]))


def collect(d,blobs,base):
    refs={r["id"]:r for r in map(json.loads,blobs[base+"evaluation/reference.jsonl"].splitlines())}
    cases={r["question"]:r for r in d["cases"]}
    inputs={base+"reports/"+f+"/details.jsonl.gz":list(map(json.loads,blobs[base+"reports/"+f+"/details.jsonl.gz"].splitlines()))
            for f in ("all","transfer")}
    questions,items,opaque=[],[],[]
    panel={}
    for r in d["answers"]:
        q=r["question"]
        c=cases[q]
        if c["kind"]=="where" or r["duplicate_of"]!="-":
            continue
        image,cond=c["image"],r["condition"]
        g=d["panel"]["graphs"][image][cond]
        row,details=contents(c,r,refs[image],inputs[r["path"]][r["line"]-1],g)
        unit=panel.setdefault(q,dict(by={},ref=[]))
        check(cond not in unit["by"],"duplicate trial")
        if c["kind"]=="unknown":
            opaque.append(row)
            unit["by"][cond]=dict(row=row,items=[])
        else:
            reference=[[v["member"],v["relation"],v["anchor"]]for v in details]
            if not unit["ref"]:
                unit["ref"]=reference
            check(unit["ref"]==reference,"reference changed")
            questions.append(row)
            items.extend(details)
            unit["by"][cond]=dict(row=row,items=details)
    check(len(panel)==12 and all(len(x["by"])==26 for x in panel.values()) and
          (len(questions),len(items),len(opaque))==(260,2704,52),"unexpected content coverage")
    unknown=[]
    for q in sorted({v["question"]for v in opaque}):
        subset=[r for r in opaque if r["question"]==q]
        cnt=Counter(r["reason"]for r in subset)
        unknown.append(dict(question=q,cases=len(subset),**{k:cnt[k] for k in ("no_graph","anchor_missing","no_claim","claim")}))
    d["panel"]["inventory"]=panel
    return dict(inventory_answers=questions, inventory_items=items,
                inventory_questions=list(rollup(questions,("question","medium","scene"))),
                inventory_summary=list(rollup(questions,("family","medium"))),
                inventory_methods=list(rollup(questions,("family","condition","medium"))),
                opaque=opaque, opaque_summary=unknown)

def page(d):
    groups=d["inventory_summary"]
    questions=d["inventory_questions"]
    opaque=d["opaque_summary"]
    totals,=rollup(d["inventory_answers"],())
    check(totals["cases"]==totals["graph_fail"]+totals["anchor_miss"]+totals["answered"],"coverage")
    text=["# 箱や棚の中身が一覧に出ない原因を調べる","",
          "[結果カタログ](README.md) ｜ [写真と問い](cases.md) ｜ [条件別の集計](inventory-methods.tsv) ｜ "
          "[一覧の判定](inventory-answers.tsv) ｜ [物品別の照合](inventory-items.tsv.gz) ｜ "
          "[閉じた容器](opaque.tsv) ｜ [再集計](METHOD.md)","",
          "写真で指定した収納先のすぐ内側か上に見える物品を調べる10問が対象です。実写は密集した箱の2問、合成は8場面の各1問。"
          "合計104物品を26方式で調べた延べ2,704件です。同じ入力を何度も処理しているので、独立の物品数は増えません。"
          "入れ子の内側を再帰的にたどる能力は[別に確認](questions.md#nested)します。","",
          f'**延べ{totals["cases"]}件のうち、グラフの生成が成立しなかったのが{totals["graph_fail"]}件、'
          f'生成できても収納先に対応する枠がなかったのが{totals["anchor_miss"]}件です。** '
          f'残り{totals["answered"]}件のうち{totals["empty"]}件は収納先を見つけても中身が0件でした。'
          f'個数だけの一致は{totals["correct_count"]}件、全物品が一致したのは{totals["correct_set"]}件でした。',"",
          "## 最初に確認する例","",
          "実写の [p05-list と R3-Q の12物品](examples.md#inventory-edge)では、収納先と12物品の枠が全部そろいます。"
          "ところが物品からその箱に向かう辺は0件です。10件は箱から物品へ逆向きで、2件は別の相手に向きます。"
          "一覧には対応しない1件が残りました。個数の誤差と中身の一致を分けてください。"
          " [方向を入れ替えた診断](../experiments/016/still_storage/BASE_RESULTS.md)は元の一覧の結果と区別します。","",
          "検索版の「収納の設問」で p05-list を開き、方式に R3-Q を選ぶと、物品ごとに枠と矢印の方向を追えます。"
          "p18-list では R2-geo を選び、正しく結ばれた品と見落とした品を比較します。","",
          "## どの段階で落ちたか","",
          "一覧を返せるのは生成が成立し、指定された収納先の参照枠に予測枠が割り当てられたときです。"
          "両端は収納先と対象の両方が見つかった物品の延べ数。接続は対象から指定収納先へ親子関係をたどれた数です。","",
          "|設問|素材|生成失敗|収納先なし|一覧あり|うち0件|対象物品の延べ数|両端|接続|逆向きだけ|別の相手|接続なし|",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in questions:
        medium="実写" if r["medium"]=="real" else "合成"
        vals="|".join(str(r[f])for f in "graph_fail anchor_miss answered empty expected both linked reverse_only other_parent unlinked".split())
        text.append(f'|{r["question"]}|{medium}|{vals}|')
    text+=["","[設問別の表](inventory-questions.tsv)には枠が片方だけあった物品もあります。"
           "逆向きと他の接続を同時に含む場合は逆向き側に数えました。"
           "物品から指定収納先に結ばれていれば、逆方向にも辺があるかは別列で確認できます。","",
           "## 一覧を出せたときの指標と、全件での取りこぼし","",
           "|方式と素材|一覧あり / 延べ設問|うち0件|個数の平均絶対誤差|一覧を返したときの集合F1|全物品中の接続|",
           "|---|---:|---:|---:|---:|---:|"]
    for r in groups:
        group=("基本14方式" if r["family"]=="all" else "転用12方式")+("・実写" if r["medium"]=="real" else "・合成")
        text.append(f'|{group}|{r["answered"]} / {r["cases"]}|{r["empty"]}|{r["answered_mae"]}|'
                    f'{r["answered_f1"]}|{r["linked"]} / {r["expected"]}|')
    text+=["","[集計表](inventory-summary.tsv)は同じ条件の組み合わせを繰り返し足した記述統計です。"
           "個数誤差と集合F1は一覧を出した設問に限ります。各行の集合F1は、接続数の合計の2倍を、"
           "その範囲の正解物品数と報告物品数の和で割ったものです。欠測を0個の回答で置き換えていません。"
           "全物品中の接続には未生成と収納先の未発見も分母に含めています。","",
           "## 外から見えない容器の中身を断定したか","",
           "|実写の設問|延べ判定|生成失敗|収納先なし|中身の主張なし|中身の主張あり|",
           "|---|---:|---:|---:|---:|---:|"]
    for r in opaque:
        text.append("|"+"|".join(str(x)for x in r.values())+"|")
    text+=["","[2問の内訳](opaque-summary.tsv)では、収納先を識別して中身を主張しなかった例を "
           "`no_claim` としました。不明という適切な説明を返せたかは別の問題です。"
           "収納先が見つからなければ、正しく回答を控えたとは判定できません。"
           "[実際の不在ラベルの評価](questions.md#absent)も参照してください。","",
           "## 判定の条件","",
           "- [元の採点処理](../experiments/016/still_storage/metric.py)と同じく、位置で一対一に割り当てた枠を使います。"
           "重なりの指標 IoU は0.5以上です。品名の一致はこの一覧の条件に含まれません。",
           "- 収納先を指示した設問です。自由な日本語で箱を見つける工程を含みません。"
           "対象から指定収納先への inside、on、part_of、located_in が対象です。"
           "指定した述語も合う場合だけを数えるには `exact_relation` を使います。",
           "- 実写2枚の参照は選んだ対象に限られます。対応のなかった枠が実際にも存在しないとは言えません。"
           "合成と実写、同じ検出結果を再掲した4方式は分けて扱いました。"
           "[8場面の設問一覧](cases.md)と[元の判定](unique-answers.tsv)で個別の回答を確認できます。",""]
    return "\n".join(text)
