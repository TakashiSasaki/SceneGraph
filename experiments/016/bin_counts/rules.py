"""Exploratory filters. The only inputs to choose() are anonymous candidate positions and scores."""
import math

LARGE = .45
SMALL = .25
CONTAINED = .80
MIN_CHILDREN = 3
PRIMARY = "full"
POLICIES = {
    "original": {},
    "large_only": dict(large=True),
    "nms": dict(nms=.50),
    "nms_large": dict(nms=.50,large=True),
    "nms_group": dict(nms=.50,group=True),
    "nms_border": dict(nms=.50,border=.10),
    "nms_large_group": dict(nms=.50,large=True,group=True),
    "nms_large_border": dict(nms=.50,large=True,border=.10),
    "nms_group_border": dict(nms=.50,group=True,border=.10),
    "full": dict(nms=.50,large=True,group=True,border=.10),
    "full_nms70": dict(nms=.70,large=True,group=True,border=.10),
    "full_border05": dict(nms=.50,large=True,group=True,border=.05),
    "estimated_bin": dict(nms=.50,group=True,estimate=True),
}


def area(b):
    return (b[2]-b[0])*(b[3]-b[1])


def intersect(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def iou(a,b):
    v = intersect(a,b)
    return v/(area(a)+area(b)-v)


def center_in(b,margin,window=(0,0,1,1)):
    x,y,r,d = window
    cx,cy = (b[0]+b[2])*.5,(b[1]+b[3])*.5
    return x+margin*(r-x) <= cx <= r-margin*(r-x) and y+margin*(d-y) <= cy <= d-margin*(d-y)


def child(small,big):
    return area(small) <= SMALL*area(big) and intersect(small,big) >= CONTAINED*area(small)


def choose(proposals,policy):
    """Greedy cross-label NMS, then large boxes, groups and border. Preserve source order."""
    options = POLICIES[policy]
    if any(set(n) != {"bbox","score"} or type(n["score"]) not in (int,float)
           or not 0 <= n["score"] <= 1 or len(n["bbox"]) != 4
           or not all(type(v) in (int,float) and math.isfinite(v) for v in n["bbox"])
           or not 0 <= n["bbox"][0] < n["bbox"][2] <= 1
           or not 0 <= n["bbox"][1] < n["bbox"][3] <= 1 for n in proposals):
        raise ValueError("only normalized boxes and scores are allowed")
    boxes = [n["bbox"] for n in proposals]
    order = sorted(range(len(boxes)), key=lambda i:(-proposals[i]["score"],boxes[i],i))
    kept,removed = [],{}
    for i in order:
        if "nms" in options:
            same = next((k for k in kept if iou(boxes[i],boxes[k]) >= options["nms"]),None)
            if same is not None:
                removed[i] = dict(reason="duplicate",leader=same,iou=iou(boxes[i],boxes[same]))
                continue
        kept.append(i)
    anchor = None
    if options.get("estimate"):
        anchor = next((k for k in kept if area(boxes[k]) >= LARGE and
                       any(child(boxes[j],boxes[k]) for j in kept)),None)
    for i in kept:
        box = boxes[i]
        if options.get("large") and area(box) >= LARGE:
            removed[i] = dict(reason="large")
        elif anchor is not None:
            if area(box) >= LARGE:
                removed[i] = dict(reason="large")
            elif intersect(box,boxes[anchor]) < CONTAINED*area(box) or not center_in(box,.05,boxes[anchor]):
                removed[i] = dict(reason="outside_estimate")
    if options.get("group"):
        # Determine all children before removing any groups so traversal order has no effect.
        active = [k for k in kept if k not in removed]
        for i in active:
            inside = [k for k in active if child(boxes[k],boxes[i])]
            if len(inside) >= MIN_CHILDREN:
                removed[i] = dict(reason="group",children=inside)
    if "border" in options:
        for i in kept:
            if i not in removed and not center_in(boxes[i],options["border"]):
                removed[i] = dict(reason="border")
    return dict(selected=[i for i in range(len(boxes)) if i not in removed],anchor=anchor,
                removed=[dict(index=k,**removed[k]) for k in sorted(removed)])
