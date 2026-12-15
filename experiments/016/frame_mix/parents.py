"""Collect R1-one and DINO ancestry for R4 on the same original frame."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"frame_one"),str(EXP/"frame_stage"),str(EXP/"local_compare"),str(EXP)]
import split
import assess
import recognition as base
from records import Archive, digest, require, sha, read


def detector():
    sys.path.insert(0,str(EXP/"frame_dino"))
    try:
        import run_dino
        require(Path(run_dino.__file__).resolve()==EXP/"frame_dino/run_dino.py","wrong detector import")
        return run_dino
    finally:
        sys.path.remove(str(EXP/"frame_dino"))


def graph_inputs(dataset,clip,block,model,expected):
    place = split.location(dataset,clip,block,model,"one-global")
    tag = "R1-"+model
    predictions,assets = assess.read_out(place,tag,expected,block=="shuffle")
    arc = Archive(place)
    require(assets and len(predictions)==len(expected), "unverified model")
    for fid,row in expected.items():
        key = tag+"/"+split.metadata(row)["id"]
        src = arc.row(key)
        require(src["frame_id"]==fid and src["id"]==predictions[fid]["id"],"R1 mapping")
        req,result,ref,_ = arc.evidence(key)
        require(req==dict(base.graph_request(model,b""),image_sha256=row["sha256"]),"R1 request")
        if src["outcome"]=="ok":
            parsed = base.decode(model,result["data"])
            require(result.get("response_sha256") and all(result[k]==v for k,v in parsed.items()),
                    "R1 mismatch")
        require(all(src[k]==predictions[fid][k] for k in ("task_id","nodes","edges","outcome")),
                "R1 projection")
        predictions[fid] = src
        arc.verified.clear()
    arc.check_pin()
    return predictions,assets,place,arc.pin


def combine(original,model,a,b):
    ident = original["id"]
    tag = "R4-"+model
    categories = base.upstream(tag)
    sources = [a,b]
    for record,category in zip(sources,categories,strict=True):
        require(record["condition"]==category and record["task_id"]==category+"/"+ident
                and all(record[k]==original[k] for k in ("frame_id","clip_id","sha256","id","time_s","t_ms")),
                "wrong R4 source")
        require(record["outcome"]=="ok" or not record["nodes"] and not record["edges"],
                "failed input exposed predictions")
    failed = {r["condition"]:r["outcome"] for r in sources if r["outcome"]!="ok"}
    nodes,trace = ([],[]) if failed else base.merge([(v["condition"],v["nodes"]) for v in sources])
    parents = [v["task_id"] for v in sources]
    return dict(nodes=nodes,trace=trace,parents=parents,missing=failed,source_task=tag+"/"+ident,
                source_refs={v["task_id"]:dict(run=v["run_id"],path=v["source_ref"]) for v in sources},
                pool_sha256=digest(nodes))


def collect(dataset,clip,block,model):
    require(block in split.PARTS and model in ("Q","G"),"unknown method")
    rows = split.choose(dataset,clip,block)
    expected = {r["frame_id"]:r for r in rows}
    require(0<len(rows)==len(expected),"wrong frame schedule")
    single,assets,first,pin = graph_inputs(dataset,clip,block,model,expected)
    worker = detector()
    second = worker.location(dataset,clip,block)
    before = {k:sha(second/k) for k in ("manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl",
                                           "predictions.jsonl")}
    detector_rows = worker.verified(dataset,clip,block)
    require(before=={k:sha(second/k) for k in before} and pin=={k:sha(first/k) for k in pin},
            "upstream changed during validation")
    require(set(single)==set(detector_rows)==set(expected),"incomplete R4 parents")
    require(block!="shuffle" or list(detector_rows)==list(expected),"wrong fresh order")
    pools = {}
    for frame,row in expected.items():
        original = split.metadata(row)
        d = detector_rows[frame]["R2-D"]
        require(d["run_id"]==second.name and single[frame]["run_id"]==first.name,"wrong upstream run")
        pools[original["id"]] = combine(original,model,single[frame],d)
    sources = {folder.relative_to(EXP).as_posix():hashes for folder,hashes in ((first,pin),(second,before))}
    return dict(parent_hashes=sources,weights=assets,pools=digest(pools)),pools
