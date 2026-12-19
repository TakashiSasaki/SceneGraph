"""Arrange existing IDs into equally many first-pass requests. No access to references."""
from collections import Counter
from hashlib import sha256
import numpy as np

ORDERS=("registered","shuffle","morton","tight","confidence")
EXTRAS=("same","vote")


def morton(n):
    a,b,c,d=n["bbox"]
    x,y=(max(0,min(1023,int(512*z))) for z in (a+c,b+d))
    return sum((((x>>i)&1)+2*((y>>i)&1))<<(2*i) for i in range(10))


def proposals(nodes,holder):
    """Three enclosing candidates per ID, with or without detector confidence."""
    parents=sorted((x for x in nodes if holder(x)),key=lambda x:x["id"])
    tight={x["id"]:[] for x in nodes}
    conf=tight.copy()
    if not parents:
        return tight,conf
    a,b,c,d=np.asarray([x["bbox"] for x in parents],dtype=np.float64).T
    areas=(c-a)*(d-b)
    scores=np.asarray([float(x.get("score",0)) for x in parents])
    for x in nodes:
        u,v,w,h=x["bbox"]
        area=(w-u)*(h-v)
        if area<=0:
            continue
        cx,cy=(u+w)/2,(v+h)/2
        idx=np.flatnonzero((areas>=1.2*area)&(a<=cx)&(c>=cx)&(b<=cy)&(d>=cy))
        if not len(idx):
            continue
        cover=(np.minimum(w,c[idx])-np.maximum(u,a[idx]))*(np.minimum(h,d[idx])-np.maximum(v,b[idx]))/area
        keep=cover>=.65
        idx=idx[keep]
        fit=cover[keep]-.06*np.log(areas[idx]/area)
        for out,rank in ((tight,fit),(conf,fit+.25*scores[idx])):
            best=idx[np.argsort(-rank,kind="stable")[:3]]
            out[x["id"]]=[parents[j]["id"] for j in best]
    return tight,conf


def pack(nodes,preferred,holder):
    ids=[]
    seen=set()
    for n in sorted(nodes,key=lambda n:(holder(n),-float(n.get("score",0)),morton(n),n["id"])):
        k=n["id"]
        if k in seen:
            continue
        ids.append(k)
        seen.add(k)
        for p in preferred[k]:
            if len(ids)%12==0:
                break
            if p not in seen:
                seen.add(p)
                ids.append(p)
    return ids


def vote(group,preferred):
    counts=Counter()
    for k in group:
        for i,p in enumerate(preferred[k]):
            if p not in group:
                counts[p]+=3-i
    return sorted(counts,key=lambda x:(-counts[x],x))[:3]


def layouts(nodes,stage,holder):
    index={n["id"]:n for n in nodes}
    if len(index)!=len(nodes):
        raise ValueError("duplicate ID")
    eligible=[n for n in nodes if n["kind"] in ("container","area","furniture")]
    def context(group):
        return [n["id"] for n in stage.context_for([index[x] for x in group],eligible)]
    source=[[n["id"] for n in group] for group in stage.choose_groups(nodes,12)]
    budgets=[len(context(g)) for g in source]
    tight,conf=proposals(nodes,holder)
    orders=dict(registered=[k for group in source for k in group],
                shuffle=sorted(index,key=lambda k:sha256(("C02/"+k).encode()).digest()),
                morton=sorted(index,key=lambda k:(morton(index[k]),k)),
                tight=pack(nodes,tight,holder),confidence=pack(nodes,conf,holder))
    for order,ids in orders.items():
        if len(ids)!=len(index) or set(ids)!=index.keys():
            raise ValueError("changed primary set")
        groups=[ids[i:i+12] for i in range(0,len(ids),12)]
        if len(groups)!=len(source):
            raise ValueError("changed number of calls")
        for extra in EXTRAS:
            out=[]
            for i,main in enumerate(groups):
                aux=context(main)[:budgets[i]] if extra=="same" else vote(main,conf)
                if len(aux)>3 or len(set(aux+main))!=len(main)+len(aux) or not set(aux)<=index.keys():
                    raise ValueError("invalid helper set")
                out.append((main,aux))
            yield order,extra,out
