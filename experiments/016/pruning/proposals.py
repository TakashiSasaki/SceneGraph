"""Choose unordered pairs using box geometry alone. Neither labels nor relationships enter here."""
from bisect import insort
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import isfinite

# A direction is retained for auditing how the pair entered the queue.
METHODS = {
    "all":(),
    "near3":("near3",),
    "lr":("lr",),
    "lr_near3":("lr","near3"),
    "parent1":("parent1",),
    "parent3":("parent3",),
    "parent3_lr":("parent3","lr"),
    "priority":("parent3","lr","near3")
}


@dataclass(frozen=True)
class Box:
    x:float
    y:float
    r:float
    b:float
    w:float
    h:float
    area:float
    cx:float
    cy:float


def region(rect,size):
    if len(rect)!=4 or not all(isfinite(x) for x in rect):
        raise ValueError("invalid rectangle")
    x,y,r,b = rect
    if not (0<=x<r<=1 and 0<=y<b<=1 and len(size)==2 and min(size)>0):
        raise ValueError("expected normalized box and positive dimensions")
    x,y,r,b = (v*s for v,s in zip(rect,tuple(size)*2))
    return Box(x,y,r,b,r-x,b-y,(r-x)*(b-y),(x+r)/2,(y+b)/2)


def geometry(child,other):
    """Ordered proposal keys. Whether a relation actually holds is left unresolved."""
    dx,dy = other.cx-child.cx,other.cy-child.cy
    distance = dx*dx+dy*dy
    x = max(0,min(child.r,other.r)-max(child.x,other.x))
    y = max(0,min(child.b,other.b)-max(child.y,other.y))
    fraction = x*y/child.area
    gap = other.y-child.b
    parent = None
    if other.area>child.area and fraction>=.75:
        # Tightest enclosing area first. A larger ancestor remains a secondary candidate.
        parent = (0,other.area,-fraction,distance)
    elif 0<=gap<=.20*child.h and other.w>=.5*child.w and x>=.50*min(child.w,other.w):
        # A nearby surface underneath the object, even if the surface is thin.
        parent = (1,gap,-x,distance)
    adjacent = None
    if (dx!=0 and abs(dy)<=.50*min(child.h,other.h) and
        max(child.h,other.h)<=2*min(child.h,other.h) and x<=.5*min(child.w,other.w)):
        adjacent = ("left" if dx<0 else "right", (abs(dx),abs(dy)))
    return distance,parent,adjacent


def take(best,key,index,cap):
    insort(best,(key,index))
    if len(best)>cap:
        best.pop()


def candidates(rectangles,size):
    """Scan n(n-1) directions. Keep at most eight directed candidate positions per node."""
    # Coordinates determine tie order. Only identical rectangles fall back to input order.
    order = sorted(range(len(rectangles)),key=lambda i:tuple(rectangles[i]))
    boxes = [region(rectangles[i],size) for i in order]
    top = [{k:[] for k in ("near","parent","left","right")} for _ in order]
    work = Counter()
    for a,b in combinations(range(len(order)),2):
        work["all_pairs"] += 1
        for i,j in ((a,b),(b,a)):
            work["directions"] += 1
            distance,parent,adjacent = geometry(boxes[i],boxes[j])
            take(top[i]["near"],distance,j,3)
            if parent:
                take(top[i]["parent"],parent,j,3)
                work["enclosing" if parent[0]==0 else "support"] += 1
            if adjacent:
                side,score = adjacent
                take(top[i][side],score,j,1)
                work["lateral"] += 1
    directed = {m:set() for m in ("parent1","parent3","lr","near3")}
    trace = []
    for i,row in enumerate(top):
        winner = {k:[order[j] for _,j in values] for k,values in row.items()}
        trace.append(dict(node=order[i],**winner))
        for label,indices in (("parent1",winner["parent"][:1]),("parent3",winner["parent"]),
                              ("lr",winner["left"]+winner["right"]),("near3",winner["near"])):
            directed[label].update((order[i],j) for j in indices)
    pools = {}
    for method,parts in METHODS.items():
        if method=="all":
            continue
        arcs = set().union(*(directed[k] for k in parts))
        pools[method] = {(min(i,j),max(i,j)) for i,j in arcs}
        work[method+"_directed"] = len(arcs)
    work["nodes"] = len(order)
    return pools,directed,work,trace


def loss_detail(child,parent,rectangles,size,directed):
    a,b = region(rectangles[child],size),region(rectangles[parent],size)
    _,key,_ = geometry(a,b)
    if (child,parent) in directed["parent3"]:
        stage = "child_parent_top3"
    elif key is not None:
        stage = "parent_rank_over_3"
    else:
        stage = "parent_geometry_filter"
    def reasons(i,j):
        return [name for name in directed if (i,j) in directed[name]]
    return dict(parent_stage=stage,forward=reasons(child,parent),reverse=reasons(parent,child))
