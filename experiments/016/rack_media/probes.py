"""Development-only Japanese probes. Keep derived COCO answers and visual proposals in separate files."""
import argparse
from acquire import HERE,require
from prepare import rows,lines,packed,digest,verify

# Typed after image inspection. IDs reference external rectangles, never external relation labels.
CASES = {
    "rack01":(
        "緑の棚で、左寄りの木パレットの上面に並ぶ白札付きの濃い青の箱を示してください。",
        "棚の左寄りで、同じ木パレットに直接載って見える濃紺の容器はどれですか。",
        "53406",["53414","53418"],"棚の緑の横梁にある木パレット。下側の青箱2個が接して見える。",
        "その上にも青い箱が重なっていますか。中の品名はこの画像から読めますか。",
        "もう一段の青い容器を確認できますか。入っている物を一意に特定できますか。",
        ["53413","53417"],"下段2個の上に白い札のある青箱があるように見える。品名や収納数は未確認。"),
    "rack02":(
        "右の青箱の山を上下に分ける木パレットと、その直上の正面の箱を示してください。",
        "右手の荷の中ほどで木製の台に接して見える上側の青い容器はどれですか。",
        "32930",["64333","64334"],"右の山を上下に分ける木パレット。そのすぐ上の正面に青い箱が2個見える。",
        "その木パレットの下にも青箱がありますか。奥の列の数まで数えられますか。",
        "右の台の真下にも青箱が見えますか。隠れた奥行き方向の総数も分かりますか。",
        ["64345","64338"],"パレットの下にも青箱が見える。奥の列の総数は断定できない。"),
    "rack03":(
        "中央にある透明な包装の赤い箱が載っている木パレットを示してください。",
        "赤い箱がフィルムでまとまって見える荷の下の木製の台はどれですか。",
        "210326",["210303","210304"],"中央の赤い箱の下に木の台が見える。隣のパレットや荷の影が重なる。",
        "中央の赤い箱と右端の高い列は同じパレットに載っていますか。",
        "中央の荷と右端の赤箱の山で、下に見える台は同一ですか。",
        ["210318","210324"],"右端にも別のパレット候補。ぼけと手前の枠の重なりがあり接触関係は要確認。"),
    "rack04":(
        "通路の左手前で赤い箱が木パレットに接する位置を示してください。",
        "左のラック手前で、下の木の台とその上の赤い容器はどれですか。",
        "211780",["211808","211809"],"手前の木パレット上に赤箱が2個並び、さらに上に傾いた赤箱が見える。",
        "上に傾いた赤い箱の口付近には何が見えますか。中身の品名まで特定できますか。",
        "傾いた赤箱から見えているものと、画像から判断しにくい内容を分けてください。",
        ["211807"],"白色や半透明の包装状の物が見える。箱に入っているか、品名や点数は未確認。"),
    "rack05":(
        "黄色い保護材がある手前の柱の右で、床の灰色パレットと直上の赤い箱を示してください。",
        "手前の黄色い柱のすぐ右で、下の赤箱を受ける灰色の台はどれですか。",
        "274647",["274685"],"左寄り手前の灰色パレットに赤い箱が見える。さらに上に開口した赤箱が重なる。",
        "この列の手前にある上側の赤箱は上から見えますか。空だと言えますか。",
        "手前の赤い容器の開口部は見えますか。内容量の判定は可能ですか。",
        ["274684"],"上側の箱の開口部は見えるが、底面全体は隠れており空と確認できない。"),
    "rack06":(
        "中央の黄色い柱のすぐ右で、赤い箱の積み重ねとその下の灰色パレットを示してください。",
        "黄色い柱の右の下段にある、白ラベル付き赤箱を支える台はどれですか。",
        "273712",["273729"],"中央の下段の積み重ねの右手前の赤箱と、その下のオレンジ色の札がある灰色パレット。",
        "右上の黄色い梁のすぐ上の赤箱は、札に何と書かれていますか。どの品が入っていますか。",
        "上段右寄りの赤い容器の橙色の札を読んでください。中身も特定できますか。",
        ["273706"],"札は「02 163」に見えるが要確認。棚番と容器番号の区別や箱内の品名は確認できない。"),
}


def public_targets(doc):
    centers = [(o,(o["bbox"][0]+o["bbox"][2])/2,(o["bbox"][1]+o["bbox"][3])/2) for o in doc["objects"]]
    left = [o["id"] for o,x,_ in centers if o["category"]=="small_load_carrier" and x<.5]
    pallets = [(o["id"],y) for o,x,y in centers if o["category"]=="pallet"]
    bottom = max(y for _,y in pallets)
    lowest = [key for key,y in pallets if y==bottom]
    require(len(lowest)==1,"expected a unique lowest center")
    return [(left,"小型コンテナのうち、枠の中心が画像の左半分にあるものは何個ですか。",
             "画像の中央線より左側に中心がある小型の運搬容器を数えてください。"),
            (lowest,"枠の中心が画面で最も下にあるパレットを示してください。",
             "画面下端までの距離が、中心で比べて最も短いパレットはどれですか。")]


def build():
    docs = rows(HERE/"truth.jsonl")
    queries,derived,proposals = [],[],[]
    for doc in docs:
        key = doc["id"]
        def add(num,text,alternate):
            qid = key+f"-q{num:02d}"
            queries.append(dict(query_id=qid,frame_id=doc["frame_id"],text=text,alternate=alternate))
            return qid
        for n,(ids,text,alt) in enumerate(public_targets(doc),1):
            qid = add(n,text,alt)
            derived.append(dict(query_id=qid,source="computed_from_LOCO_bboxes",ids=ids,count=len(ids),
                                compare="count" if n==1 else "bbox_IoU_0.5"))
        a,b,parent,children,note,c,d,objs,detail = CASES[key]
        names = {o["id"]:o["category"] for o in doc["objects"]}
        require(names[parent]=="pallet" and all(names[k]=="small_load_carrier" for k in children),"proposal types")
        require(all(k in names for k in objs),"unknown object")
        proposals.append(dict(query_id=add(3,a,b),source="AI_visual_proposal",needs_review=True,
                         physical_truth=False,proposed_pallet=parent,proposed_loads=children,note=note))
        proposals.append(dict(query_id=add(4,c,d),source="AI_visual_proposal",needs_review=True,
                         physical_truth=False,inspect_ids=objs,note=detail))
    qids = {q["query_id"] for q in queries}
    expected = {r["query_id"] for r in derived+proposals}
    require(qids==expected and len(qids)==len(queries)==len(derived)+len(proposals)==24,"probe coverage")
    files = {"questions.jsonl":lines(queries),"derived.jsonl":lines(derived),"review.jsonl":lines(proposals)}
    files["questions-lock.json"] = packed(dict(inputs=digest((HERE/"inputs.jsonl").read_bytes()),
                  truth=digest((HERE/"truth.jsonl").read_bytes()),queries=len(queries),
                  derived=len(derived),provisional=len(proposals),physical_truth=0,
                  files={k:digest(v) for k,v in files.items()}))
    return files


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true")
    verify(build(),p.parse_args().create)
    print("24 development questions checked, 12 derived / 12 provisional")
