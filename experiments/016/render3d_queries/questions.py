"""Predeclare Japanese questions only. No rendered images, masks, predictions or answers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RENDER = HERE.parent/"render3d"
sys.path.insert(0,str(RENDER))
import layout


def raw(data):
    return (json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def save(path,data,check=False):
    body = b"".join(map(raw,data)) if isinstance(data,list) else raw(data)
    if path.exists():
        if path.read_bytes()!=body:
            raise ValueError("different published artifact "+str(path))
    elif check:
        raise ValueError("missing artifact "+str(path))
    else:
        with path.open("xb") as f:
            f.write(body)


def segment(scene,v):
    return f"r{scene*3+v+1:02d}"


def frames(cid,t):
    return [dict(frame_id=f"{cid}:{t*2+j:08d}",t_ms=t*60000+j*700) for j in (0,1)]


def cutoff(t):
    return t*60000+700


def worlds(scene,v):
    result = []
    for t in range(3):
        a,b = [layout.make(scene,v,t,view) for view in (0,1)]
        if a["inventory"]!=b["inventory"] or a["parts"]!=b["parts"]:
            raise ValueError("two different inventories within one time point")
        objects = {o["id"]:o for o in a["inventory"]}
        if len(objects)!=len(a["inventory"]):
            raise ValueError("duplicate inventory key")
        for key,obj in objects.items():
            pieces = [x for x in a["parts"] if x[1]==obj["index"]]
            glyphs = [x[6] for x in pieces if x[0]=="text"]
            if not pieces or (obj["code"] and obj["code"] not in glyphs):
                raise ValueError("absent part or label "+key)
            obj["anchor_xyz"] = next(p[2] for p in pieces if p[0]!="text")
        result.append(objects)
    return result


NAMES = dict(bottle="ボトル",can="缶",book="本",cup="マグカップ",box="小箱",
             notebook="ノート",phone="携帯電話",battery="電池",keyboard="キーボード")
BY_NAME = ("bottle","battery","book","notebook","book","battery","bottle","can")
BY_USE = (("cup","取っ手の付いた飲み物用のカップ","飲み物を入れる取っ手付きのカップ"),
          ("box","小さな梱包用の箱","小さい荷箱"),
          ("can","円筒形の缶","筒状の缶"),
          ("keyboard","文字入力に使うキーの並んだ機器","文字を打ち込むために使う機器"),
          ("book","背表紙のある書籍","背表紙が付いた書物"),
          ("can","筒状の缶","円筒形の缶"),
          ("bottle","キャップの付いたびん","ふた付きのびん"),
          ("battery","筒型の乾電池","円筒形の電池"))


def phrase(o):
    if o["category"]=="box" and o["closed"] is not None:
        return f'「{o["code"]}」の箱'
    name = NAMES[o["category"]]
    return f'「{o["code"]}」と記された{name}' if o["code"] else name


def location(o):
    if o["category"]=="shelf":
        return "収納棚の"+o["name"]+"目"
    if o["category"]=="box":
        return phrase(o)
    return "部屋全体" if o["id"]=="room" else o["name"]


def define(scene,v,periods):
    cid = segment(scene,v)
    initial,middle,end = periods
    focus = phrase(initial["focus"])
    mark_key = "tray" if scene==3 else "focus"
    mark = phrase(initial[mark_key])
    name = NAMES[BY_NAME[scene]]
    kind,alias,other = BY_USE[scene]
    source = initial["focus"]["parent"]
    box = f"bin{v}"
    direct = (source,"tray","desk","desk",source,box,box,box)[scene]
    scope = location(initial[direct])
    broad = ("rack","desk","room","desk","rack","rack","desk","desk")[scene]
    area = location(end[broad])
    what = end["focus"]["category"]
    noun = NAMES[what]
    prompts,variants,plans = [],[],[]

    def put(slot,op,t,p1,p2,**opts):
        key = f"{cid}-q{slot:02d}"
        base = dict(query_id=key,segment=cid,at_ms=cutoff(t) if t is not None else 30000)
        prompts.append(dict(**base,text=p1))
        variants.append(dict(**base,text=p2))
        plans.append(dict(**base,slot=slot,task=op,phase=t,**opts))

    put(1,"name",0,
        f"T0で、{name}がある場所を一つ教えてください。",
        f"最初の撮影で{name}を一つ探すとしたら、どこを見ればよいですか？",
        category=BY_NAME[scene])
    put(2,"alias",2,
        f"T2で、{alias}がある場所を一つ挙げてください。",
        f"最後の撮影で、{other}を一つ見つけるにはどこを探しますか？",category=kind)
    put(3,"mark",0,
        f"T0で、{mark}はどこにありますか？",
        f"最初の撮影で{mark}を探しています。置き場所を教えてください。",
        object=mark_key,printed=initial[mark_key]["code"])
    put(4,"location",2,
        f"T2で、{focus}の置き場所を周囲の目印から順に教えてください。",
        f"最後に撮った時点で{focus}までどうたどりますか？　途中の収納先も挙げてください。",
        object="focus")
    put(5,"direct",0,
        f"T0で、{scope}に直接置かれた物を種類ごとに挙げてください。入れ物の中身は除き、合計も教えてください。",
        f"最初の撮影で{scope}の直下にある物は何が何点、全部で何点ですか？　容器はそれ自体を1点とします。",
        scope=direct)
    put(6,"recursive",2,
        f"T2の{area}で、入れ物の中も含めて{noun}はどこに何点ずつありますか？　総数も教えてください。",
        f"最後の撮影で、{area}にある{noun}をすべて探してください。収納の階層ごとに場所と個数を示し、合計を出してください。",
        scope=broad,category=what)
    put(7,"last",1,
        f"T1終了までに{focus}そのものを最後に直接見られたのは、いつ、どこですか？",
        f"2回目の撮影が終わるまでで、{focus}自体が最後に映った時刻と場所を教えてください。",
        object="focus")
    put(8,"move",2,
        f"T0、T1、T2で{focus}の置き場所はどう変わりましたか？　移動時刻が分かる範囲も示してください。",
        f"{focus}の保管先を3回の撮影順にたどり、場所の変化と時刻をどこまで確認できるか教えてください。",
        object="focus",phases=[0,1,2])
    if scene in (1,3,5,6,7):
        outer = ("","tray","","tray","",box,box,box)[scene]
        scope1 = location(middle[outer])
        put(9,"closed",1,
            f"T1の画像だけで、{scope1}の中に{focus}があることを確認できますか？",
            f"2回目に撮った画像に限ると、{focus}が{scope1}の内側にあるかどうかは分かりますか？",
            object="focus",scope=outer,only_phase=1)
    else:
        put(9,"gap",None,
            f"最初の撮影開始からちょうど30秒後、{focus}はどこにありましたか？",
            f"T0の開始から30秒経過した瞬間の{focus}の所在は分かりますか？",object="focus")
    # Select a bounded surface or compartment where the same real object is absent.
    nt = 0 if scene in (1,3) else 2
    negative = (source,"spare",source,"tray",source,box,box,box)[scene]
    bounded = location(periods[nt][negative])
    put(10,"absence_check",nt,
        f"T{nt}で、{bounded}に{focus}はありますか？　中に入っている物まで含めて確認してください。",
        f"{['最初','2回目','最後'][nt]}の撮影時、{bounded}の範囲に{focus}が含まれるか調べてください。",
        scope=negative,object="focus")
    return prompts,variants,plans


def all_questions():
    a,b,c,world = [],[],[],{}
    for s in range(8):
        for v in range(3):
            phases = worlds(s,v)
            world[segment(s,v)] = phases
            rows,others,plan = define(s,v,phases)
            a.extend(rows)
            b.extend(others)
            c.extend(plan)
    return a,b,c,world
