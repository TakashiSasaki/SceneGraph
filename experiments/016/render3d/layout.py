"""Separate physical inventory from geometry and from inferred visibility. Distances in scene units."""
from random import Random

SCENES=["棚","多物体の箱","部屋","雑多な机","本棚","倉庫","複数の箱","入れ子収納"]
PALETTE=["e15c32","21748c","e7a536","73856d","404569","983b39","e8d9ac","c6d5cc"]
WOOD=["c18e61","98664b","cfa06a"]
BLACK="263238"
INK="172738"
CREAM="f8eac9"
METAL="68717c"
GOLD="eebd64"


def make(scene,v,t,view):
    assert scene in range(8) and v in range(3) and t in range(3) and view in range(2)
    n=scene*3+v
    rng=Random(20261215+n)
    seed=2300+n
    parts=[]
    objects={}
    wood=WOOD[v]
    target="focus"
    mark=["P7","H3","K6"][v]
    letter="ABC"[v]
    def add(key,name,class_,parent=None,edge="on",code=None,closed=None):
        assert key not in objects and (not parent or parent in objects)
        idx=len(objects)+1
        objects[key]=dict(id=key,index=idx,name=name,category=class_,parent=parent,
            relation=edge if parent else None,code=code,closed=closed)
        return idx
    def shape(key,pos,dims,col,k="cuboid",rot=(0,0,0),extra=""):
        assert min(dims)>0
        parts.append([k,objects[key]["index"] if key else 0,pos,dims,col,rot,extra])
    def words(key,pos,msg,size,col=INK,top=False):
        shape(key,pos,(size,size,size),col,"text",(0 if top else 90,0,0),msg)
    def flat(key,x,y,z,w,d,h,col):
        shape(key,(x,y,z+h/2),(w,d,h),col)
    def table(key,x,y,z,w,d,font):
        add(key,font,"desk","room","located_in")
        flat(key,x,y,z-.13,w,d,.13,wood)
        for ax in (-1,1):
            for ay in (-1,1):
                flat(key,x+ax*(w/2-.14),y+ay*(d/2-.14),0,.13,.13,z-.13,BLACK)
    def obj(key,x,y,z,u,parent,kind,paint,code=None,edge="inside"):
        name={"bottle":"ボトル","cup":"マグカップ","can":"缶","notebook":"ノート",
              "box":"小箱","battery":"電池","phone":"携帯電話","book":"本"}[kind]
        add(key,(code or "")+name,kind,parent,edge,code)
        def cyl(off,w,h,color):
            shape(key,(x,y,z+u*(off+h/2)),(u*w,u*w,u*h),color,"cylinder")
        if kind=="bottle":
            cyl(0,.65,1.05,paint)
            cyl(1.04,.39,.27,paint)
            cyl(1.25,.46,.18,BLACK)
            cyl(.30,.664,.49,CREAM)
            if code:
                words(key,(x,y-u*.336,z+.55*u),code,.21*u)
                words(key,(x,y,z+1.433*u),code,.15*u,CREAM,True)
        if kind in ("can","battery"):
            w=.64 if kind=="can" else .34
            cyl(0,w,1.,paint)
            cyl(0,w+.02,.055,"babec9")
            cyl(.89,w+.02,.11,"babec9")
            cyl(1.,w*.4,.035,BLACK)
        if kind=="cup":
            cyl(0,.72,.73,paint)
            cyl(.731,.65,.008,"38271e")
            shape(key,(x+.41*u,y,z+.37*u),(.52*u,.58*u,.16*u),paint,"ring",(90,0,0))
            if code:
                words(key,(x,y-.37*u,z+.42*u),code,.24*u,CREAM)
        if kind in ("box","notebook","phone","book"):
            h={"box":.65,"notebook":.10,"phone":.06,"book":.18}[kind]*u
            w=.57*u if kind=="phone" else .81*u
            flat(key,x,y,z,w,1.12*u,h,paint)
            if kind=="phone":
                flat(key,x,y,z+h,w*.92,.91*u,.012*u,"577a8b")
            elif kind=="box":
                flat(key,x,y,z+h,.185*u,1.1*u,.012*u,"eac282")
            else:
                flat(key,x,y,z+h*.16,w*1.01,1.08*u,h*.68,CREAM)
                flat(key,x-w*.5,y,z,.06*u,1.12*u,h,INK)
            if code:
                words(key,(x,y,z+h+.018*u),code,.22*u,CREAM,True)
    def bin_(key,x,y,z,w,d,h,parent,code,col,closed=False,edge="on"):
        add(key,"箱"+code,"box",parent,edge,code,closed)
        b=.045
        flat(key,x,y,z,w,d,b,col)
        for sign in (-1,1):
            flat(key,x+sign*(w-b)/2,y,z+b,b,d,h-b,col)
            flat(key,x,y+sign*(d-b)/2,z+b,w-b*2,b,h-b,col)
        size=min(.2,h*.36,w*.18)
        flat(key,x,y-d/2-.008,z+h*.29,2.6*size,.01,size*1.32,CREAM)
        words(key,(x,y-d/2-.014,z+h*.29+.66*size),code,size*.91)
        if closed:
            flat(key,x,y,z+h,w+.025,d+.025,.064,col)
            words(key,(x,y,z+h+.068),code,size*1.5,CREAM,True)
        return z+b
    def shelf(tiers,space,width,depth):
        add("rack","収納棚","bookshelf" if scene==4 else "rack","room","located_in")
        h=space*tiers+.28
        for s in (-1,1):
            flat("rack",s*(width/2+.055),0,0,.11,depth,h,METAL if scene==5 else wood)
        flat("rack",0,depth/2,0,width,.07,h,"745a4e" if scene!=5 else METAL)
        levels=[]
        for z in range(tiers+1):
            level=f"level{z}"
            if z<tiers:
                add(level,f"上から{tiers-z}段","shelf","rack","part_of")
                levels.append((level,.24+z*space))
            flat(level if z<tiers else "rack",0,0,.14+z*space,width,depth,.10,wood if scene!=5 else "e29041")
        return levels

    add("room",SCENES[scene]+letter,"room")
    flat("room",0,0,-.09,28,28,.09,"c6b498")
    flat("room",0,3.3,0,25,.14,14,["d2e0dd","e0dbc9","b7ccd6"][v])
    flat("room",-6.6,0,0,.15,25,13,"d9d5c7")
    for i in range(-10,11):
        flat("room",i*.65,0,0,.005,22,.001,"886b50")
    wide=((.8*(v-1),-8.7,3.45),(0,0,1.62),43)
    close=((1.4,-6,3.5),(0,0,1.7),49)
    if scene in (0,4):
        tiers=3
        rows=shelf(tiers,1.1,5.6,1.)
        isbook=scene==4
        slots=15 if isbook else 8
        step=5.30/slots
        source=(v,(v+2)%slots)
        dest=((v+1)%3,slots-3-v)
        marked=source if t==0 else dest
        for a,(parent,z) in enumerate(rows):
            for j in range(slots):
                pos=(a,j)
                col=rng.choice(PALETTE)
                h=rng.uniform(.68,.94)
                if pos in (source,dest) and pos!=marked:
                    continue
                x=step*(j-(slots-1)/2)
                main=pos==marked
                key=target if main else f"s{a}-{j}"
                if main:
                    close=((x*.7+.3,-4.,z+1.1),(x*.7,0,z+.34),48)
                if isbook:
                    index=j+1
                    code=("III","VI","IX")[v] if main else str(index)
                    add(key,("海の図鑑 "+code) if main else f"本{a}-{index}","book",parent,"on",code)
                    if main:
                        h=.9
                    shade="214062" if main or j in (2,4,6) else col
                    flat(key,x,0,z,step*.875,.68,h,shade)
                    flat(key,x,.005,z+.018,step*.77,.66,h-.012,CREAM)
                    for zz in (.13,h-.1):
                        flat(key,x,-.344,z+zz,step*.85,.009,.018,GOLD)
                    words(key,(x,-.352,z+h*.57),code,.109,GOLD)
                else:
                    obj(key,x,-.04,z,.58,parent,"bottle" if main else ["cup","can","bottle"][j%3],
                        "ad3536" if main else col,mark if main else None,"on")
    elif scene==1:
        table("desk",0,0,1,5.3,3.65,"テーブル")
        bed=bin_("tray",-.55,0,1,3.66,2.93,.72,"desk",letter+"1","a77a48",t==1)
        bed2=bin_("spare",1.92,0,1,.95,1.76,.70,"desk",letter+"2","568484")
        for j in range(30):
            focus=j==7+v*6
            if t==2 and focus:
                x,y=1.92,0
            else:
                x,y=-.55+.57*(j%6-2.5),.555*(j//6-2)
            other=t==2 and focus
            obj(target if focus else "o"+str(j),x,y,bed2 if other else bed,.41,
                "spare" if other else "tray","bottle" if focus else ("can","battery","box","bottle")[j%4],
                "b03432" if focus else rng.choice(PALETTE),mark if focus else None)
        wide=((1.6,-6.7,5.7),(0,0,1.25),43)
        close=((-.42,-1.2,7.2),(-.35,0,1.15),35)
    elif scene==2:
        table("desk",-1.95,.1,1.18,2.53,1.5,"机")
        table("side",2.5,.3,.91,1.44,1.25,"サイドテーブル")
        add("sofa","ソファ","sofa","room","located_in")
        flat("sofa",.59,1.32,.12,2.33,1.22,.55,"34726f")
        flat("sofa",.59,1.83,.56,2.33,.28,.95,"39716b")
        for s in (-1,1):
            flat("sofa",.59+s*1.06,1.32,.59,.25,1.22,.46,"629289")
        for j in range(2):
            flat("sofa",.07+.98*j,1.26,.64,.96,.91,.18,"5c8f8b")
        obj("book",-2.66,.31,1.18,.68,"desk","book","404569",None,"on")
        obj("can",2.83,.61,.91,.41,"side","can","7d482e",None,"on")
        for j,(x,y,z,par) in enumerate([(-1.4,0,1.18,"desk"),(.05,1.19,.82,"sofa"),(2.29,.12,.91,"side")]):
            if j==(v+t)%3:
                obj(target,x,y,z,.71,par,"box","b63b30",mark,"on")
                close=((x*.62,-4.6,4.45),(x*.84,y,z+.13),49)
        wide=((1.6,-9.3,4.45),(0,.75,.94),44)
    elif scene==3:
        table("desk",0,0,1,5.4,3.45,"作業机")
        add("monitor","モニター","monitor","desk")
        flat("monitor",.05,1.25,1,.9,.55,.06,BLACK)
        flat("monitor",.05,1.26,1,.12,.12,.56,METAL)
        flat("monitor",.05,1.18,1.42,2.32,.12,1.28,BLACK)
        flat("monitor",.05,1.11,1.49,2.16,.03,1.13,"375775")
        add("keys","キーボード","keyboard","desk")
        flat("keys",.03,.37,1,1.91,.58,.09,BLACK)
        for j in range(42):
            flat("keys",-.84+.129*(j%14),.22+.15*(j//14),1.09,.112,.117,.028,METAL)
        for j in range(8):
            if j==1+v:
                continue
            obj("f"+str(j),-2.15+.6*j,-1.15,1,.48,"desk",["battery","can","notebook"][j%3],
                rng.choice(PALETTE),None,"on")
        obj("coffee",-1.9,1,1,.82,"desk","cup","f5edd6",None,"on")
        obj("paper",-1.8,.03,1,.8,"desk","notebook","b05036",None,"on")
        bed=bin_("tray",1.95,.39,1,1.07,1.85,.28,"desk",letter+"4","477a77",t==1)
        inside=t!=0
        obj(target,1.95 if inside else -2.15+.6*(1+v),.36 if inside else -1.15,
            bed if inside else 1,.72,"tray" if inside else "desk","phone",INK,None,
            "inside" if inside else "on")
        wide=((-1.,-7.3,5.95),(0,.05,1.28),46)
        close=((1.24,-2.45,6.8),(.1,-.15,1.03),39)
    else:
        warehouse=scene==5
        multi=scene==6
        if warehouse:
            levels=shelf(2,1.65,6.4,2.03)
            places=[(-2.07+2.07*j,-.68 if p=="level0" else 0,z,p) for p,z in levels for j in range(3)]
            flat("level0",0,-1.37,.14,6.4,.72,.10,"e29041")
            w,d,h=1.86,1.76,.82
        else:
            table("desk",0,0,1,6.4,3.52,"長机")
            places=[(-2.01+2.01*j,0,1,"desk") for j in range(3)]
            w,d,h=1.85,2.4,.89
        # A gap separates the transfers. The box moves with its contents from T0 to T1.
        home=v
        other=(v+1)%3
        position=list(range(len(places)))
        if t>=1:
            position[home],position[other]=position[other],position[home]
        dest=home if t<2 else other
        for j,i in enumerate(position):
            x,y,z,parent=places[i]
            key=f"bin{j}"
            label=letter+str(j+1)
            cover=t==1 and j in (home,other)
            col=["336477","865849","427c69","485877","708687","915a45"][j]
            bed=bin_(key,x,y,z,w,d,h,parent,label,col,cover)
            if j==dest:
                if warehouse:
                    close=((x*.86,-3.7,2.85),(x*.9,-.73,.76),43)
                else:
                    close=((x*.93,-1.78,5.8),(x*.93,0,1.29),43)
            if warehouse or multi:
                for a in range(6):
                    if a==1 and j in (other,home):
                        if j!=dest:
                            continue
                        name=target
                    else:
                        name=f"p{j}-{a}"
                    obj(name,x+.51*(a%3-1),y-.36+.72*(a//3),bed,.475,key,
                        "bottle" if a==1 or multi else ["box","can","battery"][a%3],
                        "bd4332" if a==1 else rng.choice(PALETTE),mark if name==target else None)
            else:
                inner=f"inner{j}"
                bag=f"small{j}"
                mid=bin_(inner,x,y,bed,1.52,1.86,.63,key,"N"+str(j+1),"b98444",False,"inside")
                base=bin_(bag,x,y-.16,mid,1.19,1.17,.44,inner,"S"+str(j+1),"d3cbb7",False,"inside")
                if j==dest:
                    obj(target,x-.18,y-.21,base,.267,bag,"bottle","b83932",mark)
                obj("s"+str(j),x+.20,y-.23,base,.30,bag,"can","506577")
                obj("n"+str(j),x,y+.65,mid,.27,inner,"battery",INK)
        wide=((.48,-9.,3.52),(0,0,1.58),42) if warehouse else ((.52,-7.4,6.17),(0,0,1.41),41)
    return dict(scene=scene,variant=v,phase=t,view=view,seed=seed,parts=parts,inventory=list(objects.values()),
        camera=close if view else wide,lights=[((-4,-3,7),700+v*130,4),((4,-1,5.5),440,3.2)],
        size=[960,640],samples=6)
