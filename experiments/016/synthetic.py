"""Synthetic drawing/observation fixtures only. No learned predictor runs here."""
import argparse
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from frames import digest, save

SCENES = ["棚","多物体の箱","部屋","机","本棚","倉庫ラック","複数箱","多段収納"]
SIZE = 1280, 840
TIMES = [0,120,240,370,550,630,900,1020,1370,1580,1950,2100]
FOCUS = ["青いケーブル","白いアダプター","リモコン","USBメモリ","旅の記録 第3巻",
         "部品 AF42","予備電池","銀色の留め具"]
OTHERS = ["ペン","定規","クリップ","消しゴム","赤いコード","袋","メモ帳","鍵","小袋","予備品"]
COLORS = ["#80b7ed","#ffda8d","#f3ab9c","#b8e0c1","#d2bcf8","#9bd7d2"]


def grid(box, cols, rows, i, padding=7):
    a,b,c,d=box
    x,y=i%cols,i//cols
    w,h=(c-a)/cols,(d-b)/rows
    return [round(a+w*x)+padding,round(b+h*y)+padding,
            round(a+w*(x+1))-padding,round(b+h*(y+1))-padding]


def inventory(scene, phase):
    """A layout in pixel coordinates for each physical state."""
    s=scene+1
    nodes={}
    def add(key,name,kind,parent,rect,relation="inside"):
        nodes[key]=dict(name=name,kind=kind,parent=parent,rect=rect,relation=relation)
    add("room",SCENES[scene],"place",None,[10,10,1270,830],None)
    area=[20,60,1260,820]
    destinations=[]
    count=[18,30,18,24,36,36,20,12][scene]
    if s in (1,3,4,5):
        names={1:[f"{r}段{c}区" for r in range(1,4) for c in ("左","右")],
               3:["机","ソファ","チェスト"],4:["天板","書類トレー","ペン皿"],
               5:["上段","下段"]}[s]
        cols={1:2,3:3,4:3,5:1}[s]
        for j,name in enumerate(names):
            key=f"loc{j}"
            add(key,name,"place" if s!=4 or j==0 else "container","room",
                grid(area,cols,len(names)//cols,j),"part_of" if s in (1,5) else "located_in")
            destinations.append(key)
    elif s==2:
        add("bin","収納箱","container","room",[30,70,980,800],"located_in")
        add("tray","仮置き皿","container","room",[1000,70,1240,800],"located_in")
        destinations=["bin"]
    elif s in (6,7,8):
        cols=3 if s!=8 else 2
        for j in range(2):
            add(f"row{j}",f"ラック{j+1}段","place","room",grid(area,1,2,j),"part_of")
        for j in range(cols*2):
            slot=(j+cols)%(2*cols) if j%cols==0 and phase==2 and s in (6,8) else j
            row=f"row{slot//cols}"
            x,y,r,b=nodes[row]["rect"]
            key=f"box{j}"
            add(key,f"C{j+17}","container",row,grid([x,y+32,r,b],cols,1,slot%cols),"on")
            if s==8:
                for k,title in enumerate(("内箱","小袋")):
                    a,z,c,d=nodes[key]["rect"]
                    add(f"b{j}.{k}",f"{title}{j+1}","container",key,[a+10,z+35,c-10,d-9])
                    key=f"b{j}.{k}"
            if not (s==7 and j==5):
                destinations.append(key)
    groups={key:[] for key in destinations}
    for i in range(count):
        dest=destinations[i%len(destinations)]
        if phase==2 and s not in (6,8) and i==0:
            dest="tray" if s==2 else destinations[1]
        groups.setdefault(dest,[]).append(i)
    for parent,group in groups.items():
        x,y,r,b=nodes[parent]["rect"]
        cols=len(group) if s==5 else max(1, round((len(group)*(r-x)/(b-y))**.5))
        rows=(len(group)+cols-1)//cols
        for j,i in enumerate(group):
            name=FOCUS[scene] if not i else OTHERS[i%len(OTHERS)]
            if i and s==5:
                name=f"記録集 第{i//2+1}巻"
            if i and s==6:
                name=f"部品 B{i+10}"
            if i and s==7 and i%4==0:
                name="電池"
            add(f"piece{i}",name,"item",parent,grid([x,y+35,r,b],cols,rows,j,4),
                "on" if s in (1,3,5) or parent=="loc0" and s==4 else "inside")
    return nodes


@lru_cache(maxsize=48)
def font(path,size):
    return ImageFont.truetype(path,size)


def picture(nodes,phase,frame,face):
    im=Image.new("RGB",SIZE,"#e2e8eb")
    draw=ImageDraw.Draw(im)
    dx,dy=(frame%4-1)*3,(frame%3-1)*2
    boxes={}
    for i,(key,node) in enumerate(nodes.items()):
        level=node["kind"]
        if phase==1 and level=="item":
            continue
        a,b,r,d=node["rect"]
        rect=(a+dx,b+dy,r+dx,d+dy)
        boxes[key]=[x/y for x,y in zip(rect,SIZE*2)]
        color={"place":"#edf4f6","container":"#d1dee5","item":COLORS[i%len(COLORS)]}[level]
        if key=="piece0":
            color=COLORS[0]
        draw.rounded_rectangle(rect,6,fill=color,outline="#465e71",width=2)
        label=node["name"]
        if level=="item" and d-b>2*(r-a):
            label="\n".join(label.replace(" ",""))
        width=max(map(len,label.splitlines()))
        sz=max(9,min(20,(r-a-12)//width,(d-b-12)//len(label.splitlines())-3))
        draw.multiline_text((a+dx+5,b+dy+4),label,font=font(face,sz),fill="#132a3a",spacing=1)
    if phase==1:
        # An opaque cover occludes the objects. This is never a verified empty shelf.
        draw.rectangle((12,57,1268,828),fill="#c2cddd",outline="#54616e",width=3)
        draw.text((530,376),"カバーで遮蔽",font=font(face,26),fill="#384858")
        boxes={"room":boxes["room"]}
    if frame==7:
        # A short glimpse absent at the 1-in-5 sampling points.
        draw.rectangle((985,10,1230,54),fill="#c7f05a")
        draw.text((1000,16),"緑のタグ",font=font(face,22),fill="#19310e")
        boxes["flash"]=[985/1280,10/840,1230/1280,54/840]
    return im,boxes


def questions(scene, worlds):
    sid=f"s{scene+1:02d}"
    name=FOCUS[scene]
    def uid(key):
        return sid+"."+key
    def path(world,key):
        route=[]
        while world[key]["parent"]:
            key=world[key]["parent"]
            route.append(key)
        return route
    def answer(phase, offset=0):
        world=worlds[phase]
        route=path(world,"piece0")
        t=phase*10000+offset
        return dict(ids=[uid("piece0")],path=[world[k]["name"] for k in reversed(route)],
                    seen=[t,t],evidence=[dict(ids=[uid(k)],start_ms=t,end_ms=t)
                                        for k in ["piece0",*route]])
    w=worlds[0]
    location=w["piece0"]["parent"]
    title=w[location]["name"]
    outer=path(w,"piece0")[-2] if len(path(w,"piece0"))>1 else location
    qa=[
        (0,name+"はどこ",{},dict(acceptable=[answer(0)])),
        (2,"試用品"+sid+"はどこ",{},dict(acceptable=[answer(2)])),
        (2,name+"はどこ",{"filter":{"mark":"A"}},dict(acceptable=[answer(2)])),
        (0,name+"の場所",{},dict(acceptable=[answer(0)])),
        (0,title+"の直下",{},dict(list_type="contents",members=[uid(k) for k,n in w.items()
                                                               if n["parent"]==location])),
        (0,w[outer]["name"]+"の全階層",{},dict(list_type="recursive",members=[uid(k) for k,n in w.items()
                                                     if n["kind"]=="item" and outer in path(w,k)])),
        (1,name+"を最後に見た場所",{},dict(acceptable=[answer(0, TIMES[-1])])),
        (2,name+"の移動",{"from_ms":0},dict(acceptable=[dict(answer(2),before=answer(0)["path"],
                                            evidence=answer(2)["evidence"]+answer(0)["evidence"])])),
        (1,name+"はどこ",{},dict(state="unknown")),
        (0,"紫色の手袋はどこ",{"scope":uid(location)},dict(state="absent")),
    ]
    for number,(phase,text,opt,expected) in enumerate(qa,1):
        key=f"{sid}-q{number:02d}"
        yield (dict(query_id=key,scene_id=sid,text=text,at_ms=phase*10000,**opt),
               {"query_id":key,"at_ms":phase*10000,"state":"confirmed",**expected})


def create(folder,face):
    if folder.exists():
        raise FileExistsError(folder)
    media=folder/"media"
    media.mkdir(parents=True)
    clips,events,asks,answers,truth=[],[],[],[],[]
    for scene in range(len(SCENES)):
        sid=f"s{scene+1:02d}"
        worlds=[inventory(scene,phase) for phase in range(3)]
        for phase,world in enumerate(worlds):
            clip_id=sid+f"_t{phase}"
            clip=dict(scene_id=sid,session_id=f"T{phase}",camera_id="synthetic",
                      clip_id=clip_id,offset_ms=phase*10000,kind="photos",photos=[])
            clips.append(clip)
            eval_boxes={k:{} for k in world if world[k]["kind"]=="item"}
            eval_boxes["flash"]={}
            for i,t in enumerate(TIMES):
                image,boxes=picture(world,phase,i,str(face))
                dst=media/f"{clip_id}_{i:02d}.png"
                image.save(dst)
                clip["photos"].append(dict(path=f"media/{dst.name}",sha256=digest(dst),relative_ms=t))
                frame_id=f"{clip_id}:{i:08d}"
                for key,box in boxes.items():
                    if key in eval_boxes:
                        eval_boxes[key][frame_id]=box
                    # Scripted observations, not outputs from a detector. Deliberately miss
                    # the single-frame tag so that the diagnostic has a known error.
                    if key=="flash":
                        continue
                    n=world[key]
                    features={"name":n["name"]}
                    if key=="piece0":
                        features.update(mark="A",aliases=["試用品"+sid])
                    events.append(dict(event_id=frame_id+"."+key,entity_id=sid+"."+key,
                                       frame_id=frame_id,kind=n["kind"],features=features,bbox=box,
                                       parent_id=sid+"."+n["parent"] if n["parent"] else None,
                                       relation=n["relation"],condition="scripted-synthetic",
                                       coverage="closed" if phase==1 else "complete",
                                       valid_until_ms=(phase+1)*10000))
            for key,boxes in eval_boxes.items():
                truth.append(dict(unit_id=clip_id+"."+key,observable=bool(boxes),boxes=boxes,
                                  name="緑のタグ" if key=="flash" else world[key]["name"]))
        for q,a in questions(scene,worlds):
            asks.append(q)
            answers.append(a)
    save(folder/"sources.json",dict(split="synthetic",clips=clips,font_sha256=digest(Path(face))))
    save(folder/"scripted_events.jsonl",events,many=True)
    save(folder/"questions.jsonl",asks,many=True)
    save(folder/"evaluation/answers.jsonl",answers,many=True)
    save(folder/"evaluation/detection.jsonl",truth,many=True)
    return dict(clips=len(clips),photos=sum(len(c["photos"]) for c in clips),
                scripted=len(events),questions=len(asks),units=len(truth))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--font",default="C:/Windows/Fonts/meiryo.ttc")
    args=cli.parse_args()
    print(create(args.folder,args.font))
