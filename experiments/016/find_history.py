"""Japanese lookup on frozen predictions. Questions and answer keys are excluded from graph construction."""
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import read,sha,digest,stream_rows,ROOT

# A small development lexicon. All filters are extracted from the input text.
NAMES={
    "bottle":"ボトル 小瓶 瓶 びん ペットボトル bottle bottles vial flask",
    "box":"箱 小箱 外箱 内箱 梱包 荷箱 容器 段ボール コンテナ box boxes cardboard carton case crate container bin basket",
    "cup":"カップ マグカップ コップ mug cup mugs cups",
    "can":"缶 can cans tin",
    "battery":"電池 乾電池 バッテリー battery batteries",
    "book":"本 書籍 書物 背表紙 book books volume novel",
    "notebook":"ノート メモ帳 notebook notepad",
    "monitor":"モニター ディスプレイ monitor screen",
    "keyboard":"キーボード 文字入力 文字を打ち込む キーの並んだ keyboard",
    "phone":"携帯 スマホ スマートフォン 電話 phone smartphone cellphone",
    "desk":"机 机上 テーブル 天板 desk table desktop worktop",
    "shelf":"棚 書架 本棚 ラック shelf shelves shelving rack bookshelf bookcase",
    "sofa":"ソファ sofa couch","chair":"椅子 いす chair",
    "bag":"袋 バッグ bag pouch","cable":"ケーブル コード cable cord wire",
    "camera":"カメラ camera","tray":"トレー tray","pen":"ペン pen pencil",
    "mouse":"マウス mouse","computer":"パソコン PC computer laptop",
    "tape":"テープ tape","package":"包み パッケージ package parcel",
    "cabinet":"戸棚 キャビネット cabinet cupboard","drawer":"引き出し drawer",
    "jar":"ジャー ガラス瓶 jar","room":"部屋 room",
}
COLORS={"赤":"red","青":"blue","白":"white","黒":"black","黄":"yellow","緑":"green","茶":"brown",
        "銀":"silver","灰":"gray","金色":"gold","紫":"purple","橙":"orange"}
LINKS={"on","inside","located_in","part_of","held_by"}
ALL_MODES={"find":1,"contents":3,"recursive":3,"last":4,"movement":4,"gap":4,
           "confirm":3,"within":3,"left":3,"right":3,"adjacent":3}


def norm(x):
    return unicodedata.normalize("NFKC",str(x)).casefold().strip()


def word(s,token):
    if token.isascii():
        return bool(re.search(r"(?<![a-z0-9])"+re.escape(token)+r"(?![a-z0-9])",s))
    return token in s


def mentions(s):
    spans=[]
    for cat,words in NAMES.items():
        for raw in words.split():
            token=norm(raw)
            start=s.find(token)
            if start>=0 and word(s,token):
                spans.append((start,start+len(token),cat))
    # Do not read the book in 'bookcase' or the 本 in 本棚 as a second target.
    return sorted(set(x for x in spans if not any(
        y[0]<=x[0] and x[1]<=y[1] and y[:2]!=x[:2] for y in spans)))


def parse(text):
    s=norm(text)
    marks=re.findall(r"[「『“\"]([^「」『』“”\"]+)[」』”\"]",s)
    items=mentions(s)
    mode="find"
    for k,patterns in [
        ("gap",("秒後","秒経過した瞬間")),("movement",("どう変わ","場所の変化","移動前","移動先")),
        ("last",("最後に直接","自体が最後","最後に映","最後に見","最終確認")),
        ("contents",("に直接置","の直下","中身の一覧","の中身","何が入")),
        ("confirm",("画像だけ","画像からだけ","画像のみ","画像に限る","内側にあるかどうか")),
        ("within",("含まれるか","入っている物まで","に入っていますか")),
        ("recursive",("何点ずつ","収納の階層","全階層","再帰","中の全品","総数")),
        ("left",("の左","の向かって左")),("right",("の右","の向かって右")),
        ("adjacent",("の隣","のとなり","のすぐそば"))]:
        if any(x in s for x in patterns):
            mode=k
            break
    category=items[-1][2] if items else ""
    scope=None
    if mode in ("contents","adjacent","left","right") and items:
        category=items[0][2]
    if mode in ("within","confirm","recursive") and len(items)>1:
        inverted=mode=="confirm" and "内側に" in s
        scope=items[-1 if inverted else 0][2]
        category=items[0 if inverted else -1][2]
    named=marks[-1] if marks else None
    bound=None
    if scope and mode in ("within","confirm"):
        bound=next(iter(re.findall(r"「([^」]+)」の箱",s)),None)
        named=next(iter(re.findall(r"「([^」]+)」と記された",s)),None)
    step=re.search(r"上から(\d+)段",s)
    color=next((v for k,v in COLORS.items() if k in s),None)
    return dict(mode=mode,category=category,code=named,scope=scope,scope_code=bound,
                color=color,level_from_top=int(step[1]) if step else None)


def classify(label):
    m=mentions(norm(label))
    return m[-1][2] if m else norm(label)


def marked(text,mark):
    return bool(mark) and word(norm(text),norm(mark))


def make_scene(row):
    fields=("id","clip_id","t_ms","frame_id","task_id","source_ref","outcome","condition","sha256","run_id")
    data={k:row[k] for k in fields}
    data.update(nodes={},links=defaultdict(list),problems=[])
    if row["outcome"]!="ok":
        return data
    for n in row["nodes"]:
        nid=n["id"]
        if nid in data["nodes"]:
            raise ValueError("duplicate node")
        x,y,a,b=n["bbox"]
        if not (0<=x<a<=1 and 0<=y<b<=1):
            data["problems"].append(["invalid_box",nid])
            continue
        data["nodes"][nid]=dict(id=nid,label=n["label"],category=classify(n["label"]),
                text=n.get("text",""),color=norm(n.get("color","")),bbox=n["bbox"],score=n.get("score"))
    for e in row["edges"]:
        x,y,p=e["subject_id"],e["object_id"],e["predicate"]
        if x==y or x not in data["nodes"] or y not in data["nodes"]:
            data["problems"].append(["invalid_edge",x,y])
        elif p in LINKS and [p,y] not in data["links"][x]:
            data["links"][x].append([p,y])
    return data


def trace(scene,nid):
    chain=[]
    seen=set()
    issue=None
    while nid:
        if nid in seen:
            issue="cycle"
            break
        seen.add(nid)
        parents=scene["links"].get(nid,[])
        node=scene["nodes"][nid]
        chain.append(dict(**node,relation=parents[0][0] if len(parents)==1 else None))
        if len(parents)>1:
            issue="conflicting_parents"
            break
        if not parents:
            break
        nid=parents[0][1]
    return list(reversed(chain)),issue


def relative(scene,reference,mode,view_known):
    # left and right refer only to this image, never to physical orientation across cameras.
    if not view_known:
        return []
    chain,issue=trace(scene,reference)
    if issue or len(chain)<2:
        return []
    parent=chain[-2]["id"]
    siblings=[]
    for nid,n in scene["nodes"].items():
        path,err=trace(scene,nid)
        if not err and len(path)>=2 and path[-2]["id"]==parent:
            x,y,a,b=n["bbox"]
            siblings.append(((x+a)/2,nid,y,b))
    siblings.sort()
    i=next(i for i,s in enumerate(siblings) if s[1]==reference)
    cx,_,top,bottom=siblings[i]
    out=[]
    for offset in ([-1] if mode=="left" else [1] if mode=="right" else [-1,1]):
        j=i+offset
        if 0<=j<len(siblings):
            x,key,y,b=siblings[j]
            if x!=cx and min(b,bottom)>max(y,top):
                out.append(key)
    return out


def locate(graphs,text,at_ms,level=4,view_known=False):
    if level not in (1,2,3,4) or at_ms<0:
        raise ValueError("invalid time or index level")
    q=parse(text)
    mode=q["mode"]
    scenes=[s for s in graphs if s["t_ms"]<=at_ms]
    if len({(s["condition"],s["clip_id"]) for s in scenes})>1:
        raise ValueError("mixed conditions or clocks")
    reply=dict(parsed=q,at_ms=at_ms,level=level,state="unknown",ranked=[],past=[],n_frames=len(scenes),
               failures=sum(s["outcome"]!="ok" for s in scenes))
    if ALL_MODES[mode]>level:
        return dict(reply,state="unsupported")
    if not q["category"] or not scenes:
        return reply
    if mode in ("left","right","adjacent") and not view_known:
        return dict(reply,reason="orientation_unconfirmed")
    if mode=="gap":
        return dict(reply,reason="unobserved_interval")
    if mode=="confirm" and not any(abs(s["t_ms"]-at_ms)<=700 for s in scenes):
        return dict(reply,reason="unobserved_interval")
    for s in scenes:
        age=at_ms-s["t_ms"]
        if age>700 and mode not in ("last","movement"):
            continue
        for nid,n in s["nodes"].items():
            if n["category"]!=q["category"]:
                continue
            words=n["text"]+" "+n["label"]
            color=any((x in n["color"] and c==q["color"]) for x,c in COLORS.items()) or q["color"]==n["color"]
            code=marked(words,q["code"])
            if level>=2 and ((q["code"] and not code) or (q["color"] and not color)):
                continue
            chain,error=trace(s,nid) if level>=3 else ([n],None)
            if level>=3 and q["scope"] and not any(
                    a["category"]==q["scope"] and (not q["scope_code"] or
                    marked(a["text"]+" "+a["label"],q["scope_code"])) for a in chain[:-1]):
                continue
            if q["level_from_top"] and level>=3 and not any(
                    re.search(r"\b"+str(q["level_from_top"])+r"\b",a["text"]) for a in chain):
                continue
            members=[]
            if mode=="contents":
                for sub in s["nodes"]:
                    p,e=trace(s,sub)
                    if not e and len(p)>1 and p[-2]["id"]==nid:
                        members.append(sub)
            if mode in ("left","right","adjacent"):
                members=relative(s,nid,mode,view_known)
                if not members:
                    continue
            row=dict(frame=s["frame_id"],time=s["t_ms"],task=s["task_id"],run=s["run_id"],
                     ref=s["source_ref"],node=nid,bbox=n["bbox"],path=chain,issue=error,
                     members=members,score=n["score"],code_matched=level>=2 and code,
                     located=level>=3 and len(chain)>1 and not error)
            reply["ranked"].append(row)
    def sort_key(x):
        recency=-x["time"] if level==4 else 0
        score=-(x["score"] or 0.)
        return (recency if mode=="last" else 0,not x["located"],bool(x["issue"]),score,
                recency,x["frame"],x["node"])
    reply["ranked"].sort(key=sort_key)
    if reply["ranked"]:
        reply["state"]="candidate"
        if mode in ("contents","recursive"):
            reply["count_scope"]="per_frame_only"
            reply["counts"]={s["frame_id"]:sum((len(r["members"]) if mode=="contents" else 1)
                    for r in reply["ranked"] if s["frame_id"]==r["frame"]) for s in scenes
                    if any(r["frame"]==s["frame_id"] for r in reply["ranked"])}
        if mode=="movement":
            reply["past"]=sorted({r["time"] for r in reply["ranked"]})
            reply["continuity"]="unverified"
    return reply


def load_run(run,condition,segment):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",run):
        raise ValueError("unsafe ID")
    folder=HERE/"runs"/run
    manifest=read(folder/"manifest.json")
    cfg=manifest["config"]
    if digest(cfg)!=manifest["config_sha256"] or condition not in cfg["conditions"]:
        raise ValueError("wrong condition or run")
    inputs={r["id"]:r for r in cfg["sources"] if r["clip_id"]==segment}
    tasks={t["task_id"]:t for t in stream_rows(folder/"tasks.jsonl") if t["task_id"].startswith(condition+"/")}
    artifacts={a["artifact_id"]:a for a in stream_rows(folder/"artifacts.jsonl") if a["kind"]=="response"}
    scenes=[]
    for row in stream_rows(folder/"predictions.jsonl"):
        if row["condition"]!=condition or row["clip_id"]!=segment:
            continue
        f=inputs.pop(row["id"])
        task=tasks[row["task_id"]]
        path=(ROOT/f["path"]).resolve()
        if (row["run_id"]!=run or row["task_id"]!=condition+"/"+row["id"] or
             any(row[k]!=f[k] for k in ("t_ms","frame_id","sha256","time_s")) or
             not path.is_relative_to(ROOT) or sha(path)!=f["sha256"] or
             task.get("outcome",task["state"])!=row["outcome"]):
            raise ValueError("bad observation")
        if row["source_ref"]:
            a=artifacts[task["response_artifact_id"]]
            src=(folder/a["path"]).resolve()
            if src!=folder/row["source_ref"] or not src.is_relative_to(folder) or sha(src)!=a["sha256"]:
                raise ValueError("invalid source")
            raw=read(src)
            result=raw["result"] or {}
            if raw["request_sha256"]!=task["request_sha256"] or any(
                    result.get(k,[])!=row[k] for k in ("nodes","edges")):
                raise ValueError("different graph")
        elif row["outcome"]=="ok":
            raise ValueError("missing source")
        scenes.append(make_scene(row))
    if not scenes or inputs:
        raise ValueError("incomplete prediction set")
    return sorted(scenes,key=lambda s:s["t_ms"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("condition")
    p.add_argument("segment")
    p.add_argument("question")
    p.add_argument("--at",type=int)
    p.add_argument("--level",type=int,default=4)
    p.add_argument("--image-coordinates",action="store_true")
    args=p.parse_args()
    graphs=load_run(args.run,args.condition,args.segment)
    at=graphs[-1]["t_ms"] if args.at is None else args.at
    ans=locate(graphs,args.question,at,args.level,args.image_coordinates)
    print(json.dumps({**ans,"total":len(ans["ranked"]),"ranked":ans["ranked"][:3]},ensure_ascii=False))
