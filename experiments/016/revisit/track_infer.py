"""Predict within-sequence identities without inventory, reference masks or question metadata."""
from collections import defaultdict
import argparse
import gzip
import io
from pathlib import Path

from track_plan import (HERE, EXP, DESIGN, BASE, CUTS, MODES, STREAMS, tracker, require,
                        sha, digest, read, packed, check_plan, groups)
from records import Archive

OUT = HERE/"association"
PRED = OUT/"predicted.jsonl.gz"
PROOF = OUT/"source.json"
TABLES = HERE/"tables"


def save_or_verify(path, raw, save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    require(path.read_bytes()==raw, "different artifact "+str(path))


def encode(rows):
    fp=io.BytesIO()
    with gzip.GzipFile(fileobj=fp,mode="wb",mtime=0,compresslevel=6) as out:
        out.writelines(packed(x)+b"\n" for x in rows)
    return fp.getvalue()


def observe(arc, src, c):
    key=src["id"]
    require(c in tracker.CONDITIONS and src==arc.sources[key], "wrong source")
    raw=arc.raw(key)
    row=arc.row(c+"/"+key)
    require(row["outcome"]=="ok" and not row["edges"] and not row["text"], "requires plain detections")
    selected={k:row[k] for k in ("task_id","condition","outcome","edges","text")}
    selected["nodes"]=[{k:n[k] for k in ("id","bbox","label","kind")} for n in row["nodes"]]
    src={k:src[k] for k in ("id","clip_id","frame_id","t_ms","sha256")}
    frame=tracker.inputs.frame(src,selected,raw)
    return {k:frame[k] for k in ("clip_id","frame_id","t_ms","nodes")}


def restore(nodes, links):
    """Reconstruct every trajectory from the directed links in chronological order."""
    incoming={}
    outgoing=set()
    for a,b in links:
        require(a in nodes and b in nodes and nodes[a]["t"]<nodes[b]["t"] and a not in outgoing
                and b not in incoming, "branch, collision or time reversal")
        incoming[b]=a
        outgoing.add(a)
    ids={}
    for uid in sorted(nodes,key=lambda u:(nodes[u]["t"],u)):
        ids[uid]=ids[incoming[uid]] if uid in incoming else "track."+uid
    require(len(nodes)-len(links)==len(set(ids.values())), "unexpected component count")
    return ids


def infer(frames, visits):
    solutions=tracker.predict(frames)
    nodes={n["uid"]:n for f in frames for n in f["nodes"]}
    origin=solutions["long_position"]
    for mode,s in solutions.items():
        require(restore(nodes,s["links"])==s["tracks"],"tracking disagreement "+mode)
        require({(j["before"],j["after"]) for j in s["joins"]}==
                {(a,b) for a,b in s["links"] if visits[nodes[a]["frame"]]!=visits[nodes[b]["frame"]]},
                "wrong long links")
    for mode in CUTS:
        joins, removed=[],[]
        for j in origin["joins"]:
            a,b=nodes[j["before"]],nodes[j["after"]]
            gap=visits[b["frame"]]-visits[a["frame"]]
            require(gap>0 and j["similarity"]==tracker.tracking.visual(a,b),"mismatched join")
            rgb=j["similarity"]<.92
            cut=(rgb and mode!="reject_gap") or (gap>1 and mode!="reject_rgb")
            (removed if cut else joins).append(dict(j,weak_rgb=rgb,skipped=gap-1))
        dropped={(j["before"],j["after"]) for j in removed}
        links=[pair for pair in origin["links"] if tuple(pair) not in dropped]
        require(len(links)+len(removed)==len(origin["links"]),"missing link")
        solutions[mode]=dict(links=links,tracks=restore(nodes,links),joins=joins,removed=removed)
    require(tuple(solutions)==MODES,"missing tracking mode")
    return solutions


def run(save):
    plan=check_plan()
    proof=read(TABLES/"proof.json")
    base=read(BASE)
    arc=Archive(EXP/"runs"/base["run"])
    require(arc.pin==proof["files"] and arc.fp==proof["config"] and proof["plan"]==sha(BASE)
            and proof["photos"]==160 and proof["detection_requests"]==800, "need verified detection evidence")
    results=[]
    for clip,batches in groups(base["photos"]):
        visits={f["frame_id"]:i for i,b in enumerate(batches) for f in b}
        for c in tracker.CONDITIONS:
            frames={f["id"]:observe(arc,f,c) for b in batches for f in b}
            for view in STREAMS:
                seq=[frames[k] for k in plan["selections"][clip][view]]
                input_sha=digest(seq)
                solutions=infer(seq,visits)
                require(input_sha==digest(seq),"mutated input")
                for mode,val in solutions.items():
                    task=dict(clip=clip,detector=c,stream=view,mode=mode)
                    require(task==plan["tasks"][len(results)], "wrong task order")
                    results.append(dict(task=task,source_sha256=input_sha,**val))
    arc.check_pin()
    require(len(results)==len(plan["tasks"])==1296, "incomplete trajectory log")
    raw=encode(results)
    info=dict(plan=sha(DESIGN),detector_proof=sha(TABLES/"proof.json"),code=sha(Path(__file__)),
              trajectories=digest(raw),tasks=len(results),links=sum(len(x["links"]) for x in results),
              dropped=sum(len(x.get("removed",[])) for x in results))
    save_or_verify(PRED,raw,save)
    save_or_verify(PROOF,packed(info)+b"\n",save)
    print(len(results),info["links"],info["dropped"],digest(info))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
