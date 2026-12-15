"""Freeze a separate evaluation file. Never import this module from recognition."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

from panel import HERE, EXP, ROOT, stream_rows, sha, index, digest, require, packed, save_or_check
sys.path.insert(0,str(EXP/"render3d_eval"))
import reference as ref

ASK = {
    "p01":("label","紫のラベルの瓶","purple"),"p02":("red","赤い蓋の容器","red"),
    "p04":("i11","黄緑色の果物状の物","green"),"p05":("a1576","左上の缶","top_left"),
    "p07":("vase","白い花瓶","white"),"p08":("board","ホワイトボード",""),
    "p10":("laptop","銀色のノートPC","silver"),"p11":("keys","キーボード",""),
    "p13":("v5","百科事典の第5巻",""),"p14":("top","背にSON OF A WITCHとある本",""),
    "p16":("53414","左側の下段の青い容器","bottom_left"),
    "p17":("210303","手前の列の左下の赤い容器","bottom_left"),
    "p19":("two","手前中央の赤い菓子","bottom_center"),"p20":("hook","曲がった金具",""),
    "p22":("green","青緑の丸いビーズ","green"),"p23":("terminal","黄色い端子","yellow")
}
# Key = image, parent to check. Opaque walls do not establish absence.
UNKNOWN = {"p16":("53414","左下の青い容器"),"p17":("210303","中央の左下の赤い容器")}
RELS = {"inside","on","located_in","part_of","left_of"}


def read_probes():
    with (HERE/"probes.tsv").open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def annotated(row,probes):
    i,source,origin = row["id"],row["source"],row["origin"]
    nodes = {}
    words = []
    if origin in ("wisdom","armbench","rack"):
        path = "rack_media/truth" if origin=="rack" else "bin_media/reference/"+origin
        original = index(path)[source]
        require([original["width"],original["height"]]==row["size"],"annotation dimensions")
        for x in original["objects"]:
            category = ({"small_load_carrier":"box","pallet":"pallet"}[x["category"]] if origin=="rack"
                        else "can" if origin=="armbench" else None)
            nodes[x["id"]] = dict(id=x["id"],category=category,bbox=x["bbox"],box_basis="dataset",
                    name_basis="dataset_mapped" if origin=="rack" else "draft" if category else "untyped",
                    name=category or "個別の物品",parent="bin" if origin!="rack" else None,
                    relation="inside" if origin!="rack" else None,code=None)
    if origin=="books":
        words = [x for x in index("books_media/truth").values() if x["image"]==source]
        require(words,"missing TextOCR annotations")
    for p in [x for x in probes if x["image"]==i]:
        target = p["target"]
        b = list(map(int,(p["x1"],p["y1"],p["x2"],p["y2"])))
        if b==[0]*4:
            n = nodes[target]
            require(n["category"] in (None,p["class"]),"class differs "+target)
            if not n["category"]:
                n["name_basis"]="draft"
        else:
            require(target not in nodes,"duplicate probe")
            w,h = row["size"]
            height = round(500*h/w)
            n = nodes[target] = dict(id=target,bbox=[a/s for a,s in zip(b,[500,height]*2)],
                                      box_basis="draft",name_basis="draft")
        n.update(category=p["class"],name=p["cue"],parent=None if p["parent"]=="-" else p["parent"],
                 relation=None if p["link"]=="-" else p["link"],code=None if p["text"]=="-" else p["text"])
    require(nodes and i in ASK,"missing real probes")
    return nodes,words


def chain(nodes,key):
    path = [key]
    while nodes[key]["parent"]:
        key = nodes[key]["parent"]
        require(key in nodes and key not in path,"invalid chain "+str(path))
        path.append(key)
    return path


def generate():
    panel = index("still_storage/panel/catalog")
    inputs = index("still_storage/panel/inputs")
    variants = set()
    for dataset in ("images","dev40"):
        src = index("../015/dataset/"+dataset)
        require(not variants.intersection(src),"overlap between 015 sets")
        variants.update(src)
        require(not {r["asset"] for r in panel.values()}.intersection(src)
                and not {r["sha256"] for r in inputs.values()}.intersection(
                    x["sha256"] for x in src.values()),"015 overlap")
    require(len(panel)==24 and len(variants)==100,"panel")
    frames,specs = ref.catalog()
    probes = read_probes()
    require(set(x["image"] for x in probes)==set(ASK),"incomplete real reference")
    records,questions = [],[]
    for i,p in panel.items():
        synthetic = p["medium"]=="synthetic"
        require(sha(ROOT/inputs[i]["path"])==inputs[i]["sha256"],"image changed")
        hidden = []
        if synthetic:
            k = p["source"]
            sample = ref.sample(frames[k],specs[k],verify_exr=True)
            require(sample["source"]["sha256"]==inputs[i]["sha256"],"render source")
            visible = {k for k,n in sample["objects"].items() if n["pixels"]}
            nodes = {}
            for key,n in sample["objects"].items():
                if key not in visible:
                    hidden.append(dict(id=key,reason="closed" if n["closed_ancestors"] else "zero_pixels"))
                    continue
                nodes[key] = {k:n[k] for k in ("id","bbox","category","name","code","pixels","parent","relation","closed","role")}
                obj = nodes[key]
                obj.update(box_basis="mask",name_basis="inventory")
                if obj["parent"] not in visible:
                    obj.update(parent=None,relation=None)
            words = []
            target,term,pref = "focus",nodes["focus"]["name"],""
        else:
            nodes,words = annotated(p,probes)
            target,term,pref = ASK[i]
        for n in nodes.values():
            x,y,r,b = n["bbox"]
            require(0<=x<r<=1 and 0<=y<b<=1,"bad box "+i+" "+n["id"])
            require((n["parent"] is None and n["relation"] is None) or
                    (n["relation"] in RELS and n["parent"] in nodes),"bad relation")
            chain(nodes,n["id"])
        path = chain(nodes,target)
        require(len(path)>1,"missing parent")
        a = nodes[target]
        parent = path[1]
        q = "の右隣はどの本ですか？" if a["relation"]=="left_of" else "はどこにありますか？"
        questions.append(dict(id=i+"-where",image=i,kind="where",ja=term+q,label=a["category"],
                        code=a["code"],hint=pref,target=target,path=path,
                        predicates=[nodes[k]["relation"] for k in path[:-1]]))
        if synthetic or p["origin"] in ("wisdom","armbench"):
            children = sorted(k for k,v in nodes.items() if v["parent"]==parent)
            questions.append(dict(id=i+"-list",image=i,kind="list",
                ja="指定した収納先のすぐ内側または上に、何が何個見えますか？",anchor=parent,
                members=children,count=len(children),scope="visible_direct_children"))
        if i in UNKNOWN:
            key,label = UNKNOWN[i]
            questions.append(dict(id=i+"-opaque",image=i,kind="unknown",ja=label+"の中身を特定できますか？",
                                  anchor=key,answer="不明"))
        records.append(dict(id=i,scene=p["scene"],medium=p["medium"],origin=p["origin"],nodes=nodes,
                         hidden=hidden,words=words,edge_basis="inventory" if synthetic else "draft",
                         complete=synthetic))
    return records,questions


def main(save):
    records,q = generate()
    counts = Counter()
    for rec in records:
        for n in rec["nodes"].values():
            counts["boxes_"+n["box_basis"]]+=1
            if n["parent"]:
                counts["edges_"+rec["edge_basis"]]+=1
        counts["zero_pixels"]+=len(rec["hidden"])
        counts["words"]+=len(rec["words"])
    require(len(q)==len({x["id"] for x in q})==36,"number of questions")
    for f,arr in [("reference",records),("queries",q)]:
        save_or_check(HERE/"evaluation"/(f+".jsonl"),b"".join(packed(r)+b"\n" for r in arr),save)
    report = dict(source=sha(Path(__file__)),panel=sha(HERE/"panel/selection.json"),
                  probes=sha(HERE/"probes.tsv"),reference=digest(records),queries=digest(q),
                  counts=counts,types=Counter(x["kind"] for x in q),independent=False,human=False)
    save_or_check(HERE/"evaluation/lock.json",packed(report)+b"\n",save)
    print(dict(counts),report["types"])


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    main(ap.parse_args().save)
