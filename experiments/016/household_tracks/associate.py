"""Track predicted rectangles from public RGB and timestamps only. No access to annotations."""
from itertools import pairwise
import unicodedata

import numpy as np
from scipy.optimize import linear_sum_assignment


CADENCES = ("adjacent", "stride2", "target15", "chronological")
METHODS = ("position", "camera_shift", "appearance")
LABELS = ("any", "same")
PARAMETERS = dict(max_near_ms=40, target_ms=15000, tolerance_ms=3000,
                  position_iou=.50, appearance=.92, rgb_weight=.35,
                  shift_min_peak=.03, shift_min_ratio=1.15, max_translation=.35)


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())


def schedules(frames):
    """Produce disjoint directed chains per schedule. Off-grid target slots remain missing."""
    require(len(frames)>=2 and len({f["clip_id"] for f in frames})==1, "one scene required")
    require(len(set(f["frame_id"] for f in frames))==len(frames) and
            all(a["t_ms"]<b["t_ms"] for a,b in pairwise(frames)), "duplicate or unordered frame")
    n = len(frames)
    near = [(i,i+1) for i in range(n-1)
            if frames[i+1]["t_ms"]-frames[i]["t_ms"]<=PARAMETERS["max_near_ms"]]
    require(near==[(i,i+1) for i in range(0,n,2)], "expected adjacent pairs")
    pairs = dict(adjacent=near, stride2=[(i,i+2) for i in range(n-2)], target15=[],
                 chronological=[(i,i+1) for i in range(n-1)])
    attempted = []
    for i in range(0,n-2,2):
        diff,j = min((abs(frames[k]["t_ms"]-frames[i]["t_ms"]-PARAMETERS["target_ms"]),k)
                     for k in range(i+2,n,2))
        ok = diff<=PARAMETERS["tolerance_ms"]
        attempted.append(dict(start=frames[i]["frame_id"],candidate=frames[j]["frame_id"],
                              difference_ms=diff,accepted=ok))
        if ok:
            pairs["target15"].append((i,j))
    out = {}
    for cadence,edges in pairs.items():
        links = dict(edges)
        ends = set(links.values())
        require(len(links)==len(ends)==len(edges),"ambiguous timing")
        chains = []
        for i in sorted(set(links)-ends):
            seq = [i]
            while seq[-1] in links:
                seq.append(links[seq[-1]])
            chains.append([frames[k]["frame_id"] for k in seq])
        require(sum(len(s)-1 for s in chains)==len(edges),"missing transitions")
        out[cadence] = chains
    return out,attempted


def shift(a,b):
    """Signed phase correlation. Reject weak/ambiguous or excessive whole-image translations."""
    require(a.shape==b.shape and a.ndim==2,"luminance shape")
    h,w = a.shape
    window = np.outer(np.hanning(h),np.hanning(w))
    fa,fb = [np.fft.fft2((arr-arr.mean())*window) for arr in (a,b)]
    prod = fb*fa.conj()
    phase = np.fft.ifft2(prod/np.maximum(1e-10,abs(prod))).real
    j,i = np.unravel_index(phase.argmax(),phase.shape)
    peak = float(phase[j,i])
    phase[np.ix_((j+np.arange(-2,3))%h,(i+np.arange(-2,3))%w)] = -1.
    ratio = peak/max(float(phase.max()),1e-10)
    dx = int(i if i<=w//2 else i-w)/w
    dy = int(j if j<=h//2 else j-h)/h
    trusted = (peak>=PARAMETERS["shift_min_peak"] and ratio>=PARAMETERS["shift_min_ratio"]
               and max(abs(dx),abs(dy))<=PARAMETERS["max_translation"])
    return dict(x=dx,y=dy,peak=round(peak,8),ratio=round(ratio,8),trusted=trusted)


def overlap(a,b):
    inter = max(0,min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def shifted(box,motion):
    if not motion["trusted"]:
        return box
    return [v+delta for v,delta in zip(box,[motion["x"],motion["y"]]*2)]


def features(before,after,motion):
    pairs = []
    for a in before:
        for b in after:
            iou = overlap(a["bbox"],b["bbox"])
            adjusted = overlap(shifted(a["bbox"],motion),b["bbox"])
            rgb = 1-sum(abs(x-y) for x,y in zip(a["rgb"],b["rgb"],strict=True))/(255*48)
            pairs.append(dict(a=a["id"],b=b["id"],same=norm(a["label"])==norm(b["label"]),
                              iou=iou,adjusted=adjusted,rgb=rgb))
    return pairs


def match(pairs,method,label):
    """Maximum admissible cardinality, then overlap (plus RGB similarity in appearance mode)."""
    require(method in METHODS and label in LABELS, "unsupported association")
    candidates = {}
    for p in pairs:
        if label=="same" and not p["same"]:
            continue
        value = p["adjusted"] if method=="camera_shift" else p["iou"]
        if value<PARAMETERS["position_iou"] and not (
                method=="appearance" and p["rgb"]>=PARAMETERS["appearance"]):
            continue
        if method=="appearance":
            value += PARAMETERS["rgb_weight"] * p["rgb"]
        k = p["a"],p["b"]
        require(k not in candidates,"duplicate detection")
        candidates[k] = (value,p)
    if not candidates:
        return []
    left = sorted({a for a,_ in candidates})
    right = sorted({b for _,b in candidates})
    weights = np.zeros((len(left),len(right)))
    bonus = 2*min(weights.shape)+1
    for (a,b),(value,_) in candidates.items():
        weights[left.index(a),right.index(b)] = bonus+value
    x,y = linear_sum_assignment(weights,maximize=True)
    links = []
    for i,j in zip(x,y):
        if not weights[i,j]:
            continue
        p = candidates[left[i],right[j]][1]
        links.append({k:round(v,7) if isinstance(v,float) else v for k,v in p.items()})
    return links


def link_chain(seq,nodes,lookup):
    """A link is allowed only to the immediately following observation in this chain."""
    require(len(seq)>1 and len(set(seq))==len(seq), "invalid sequence")
    tracks = {}
    for frame in seq:
        keys = [n["id"] for n in nodes[frame]]
        require(len(set(keys))==len(keys),"duplicate observation")
        tracks[frame] = {key:frame+"/"+key for key in keys}
    for a,b in pairwise(seq):
        links = lookup[a,b]
        require(len(links)==len({p["a"] for p in links})==len({p["b"] for p in links}),"non-bijective links")
        for p in links:
            require(p["a"] in tracks[a] and p["b"] in tracks[b],"unknown endpoint")
            tracks[b][p["b"]] = tracks[a][p["a"]]
    return tracks
