"""Explicit 3D transformations for a separate synthetic development cohort."""
from copy import deepcopy
from math import cos, radians, sin
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"render3d"))
from generate import containment, digest, make, require

SWAP = (("s1-2","s2-2"), ("o0","o4"), (), ("f0","f3"), ("s1-0","s2-1"),
        ("p0-0","p1-0"), ("p0-2","p1-2"), ("s0","s1"))
PHASES = (("baseline","repeat","item"), ("baseline","repeat","group"),
          ("baseline","repeat","removed","new"))
CLOCKS = dict(baseline=0, repeat=60000, item=120000, group=120000, removed=120000, new=125000)


def objects(spec):
    return {obj["id"]:obj for obj in spec["inventory"]}


def geometry(spec, key):
    index = objects(spec)[key]["index"]
    return [p for p in spec["parts"] if p[1] == index]


def anchor(spec, key):
    first = geometry(spec, key)[0]
    x,y,z = first[2]
    return x,y,z-first[3][2]/2


def delta(a,b):
    return tuple(round(x-y,9) for x,y in zip(a,b,strict=True))


def translate(spec, keys, move):
    for k in keys:
        for part in geometry(spec,k):
            part[2] = [round(value+d,9) for value,d in zip(part[2],move,strict=True)]


def descendants(spec, root):
    children = [root]
    for key in children:
        children.extend(x["id"] for x in spec["inventory"] if x["parent"] == key)
    return children


def swap(spec, a, b):
    inv = objects(spec)
    require(spec["variant"] == 1 or inv[a]["category"] == inv[b]["category"], "different classes")
    dv = delta(anchor(spec,b),anchor(spec,a))
    left, right = descendants(spec,a), descendants(spec,b)
    require(set(left).isdisjoint(right), "overlapping groups")
    translate(spec, left, dv)
    translate(spec, right, [-v for v in dv])
    for key in ("parent","relation"):
        inv[a][key],inv[b][key] = inv[b][key],inv[a][key]
    return left+right


def item_move(spec):
    scene = spec["scene"]
    target = make(scene,0,2,spec["view"])
    if scene >= 5:
        # Use just the destination of the marked item. The original T2 also swapped the bins.
        translate(target, ["focus"], delta(anchor(spec,"bin1"),anchor(target,"bin1")))
    dv = delta(anchor(target,"focus"),anchor(spec,"focus"))
    translate(spec, ["focus"], dv)
    obj = objects(spec)["focus"]
    obj.update({key:objects(target)["focus"][key] for key in ("parent","relation")})
    return ["focus"] + (swap(spec,*SWAP[scene]) if SWAP[scene] else [])


def move_group(spec):
    scene = spec["scene"]
    if scene in (0,4):
        return swap(spec,"s1-2","s0-2") + swap(spec,"focus","s0-3")
    if scene >= 5:
        return swap(spec, "bin1", "bin2")
    if scene == 1:
        keys, dv = descendants(spec,"tray"), (-.3,-.20,0)
    elif scene == 2:
        keys, dv = descendants(spec,"side"), (-.35,-1.,0)
    else:
        keys, dv = ["f1","focus","f3"], (0,.36,0)
    translate(spec,keys,dv)
    return keys


def remove(spec):
    item = objects(spec)["focus"]
    idx = item["index"]
    require(descendants(spec,"focus")==["focus"], "cannot remove a parent")
    spec["inventory"].remove(item)
    for n in spec["inventory"]:
        n["index"] -= int(n["index"] > idx)
    spec["parts"] = [p for p in spec["parts"] if p[1]!=idx]
    for p in spec["parts"]:
        p[1] -= int(p[1]>idx)
    return ["focus"]


def replace(spec):
    n = objects(spec)["focus"]
    old = n["code"]
    new = ("XI" if old=="IX" else "X8") if old else None
    parts = geometry(spec,"focus")
    color = parts[0][4]
    for p in parts:
        if p[4] == color:
            p[4] = "007663"
        if p[0] == "text" and old and p[6] == old:
            p[6] = new
    require(not old or any(p[6]==new for p in parts),"missing replacement code")
    n.update(id="replacement",code=new,name=n["name"].replace(old,new) if old else "緑の携帯電話")
    return ["focus","replacement"]


def identity(spec):
    return {k: digest([dict(o,index=None),[[p[0],*p[2:]] for p in geometry(spec,k)]])
            for k,o in objects(spec).items()}


def make_record(scene, variant, phase, view):
    require(phase in PHASES[variant], "unknown phase")
    base = make(scene,variant,0,view)
    spec = deepcopy(base)
    if phase != "baseline":
        pos, aim, lens = spec["camera"]
        rad = radians(8 if variant != 1 else -8)
        x,y = pos[0]-aim[0],pos[1]-aim[1]
        spec["camera"] = [[aim[0]+cos(rad)*x-sin(rad)*y,aim[1]+sin(rad)*x+cos(rad)*y,pos[2]],aim,lens]
    moved = []
    if phase not in ("baseline","repeat"):
        moved = {"item":item_move, "group":move_group, "removed":remove, "new":replace}[phase](spec)
        spec["phase"] = 2
    elif phase=="repeat":
        spec["phase"] = 1
    old, now = identity(base), identity(spec)
    different = {k for k in set(old)|set(now) if old.get(k)!=now.get(k)}
    require(set(moved)==different and len(moved)==len(different),"unexpected changes "+str(different))
    require([x["index"] for x in spec["inventory"]] == list(range(1,len(now)+1)), "index shift")
    require(all(0<=p[1]<=len(now) for p in spec["parts"]), "unmapped part")
    for n in objects(spec).values():
        seen = {n["id"]}
        while n["parent"] is not None:
            require(n["parent"] not in seen,"cycle")
            n = objects(spec)[n["parent"]]
            seen.add(n["id"])
    containment(spec)
    sid = f"vst{3*scene+variant+1:02d}"
    i = PHASES[variant].index(phase)*2+view
    meta = dict(id=f"{sid}_{i:08d}",clip_id=sid,frame_id=f"{sid}:{i:08d}",scene=scene,
                variant=variant,phase=spec["phase"],view=view,t_ms=CLOCKS[phase]+700*view,
                visit=phase, changed=sorted(moved), source_t0=f"r{3*scene+variant+1:02d}_{view:08d}")
    return meta,spec


def cases():
    for scene in range(8):
        for v, visits in enumerate(PHASES):
            for phase in visits:
                pair = [make_record(scene,v,phase,view) for view in range(2)]
                a,b = (x[1] for x in pair)
                require(identity(a)==identity(b), "scene changed between views")
                yield from pair
