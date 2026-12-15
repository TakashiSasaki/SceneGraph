"""Freeze a read-only reinterpretation of original R1 replies before loading reference data."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(EXP/"local_compare"))
import household_run as h
import records
from records import Archive, digest, read, require, sha

r = h.r
MODES = ("strict", "named", "position")
BLANK = "[no label]"


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "repeated JSON key")
    return data


def no_constant(value):
    raise ValueError("invalid JSON constant")


def parse(text):
    obj = json.loads(text, object_pairs_hook=unique, parse_constant=no_constant)
    require(isinstance(obj, dict) and set(obj) == {"nodes", "edges"}
            and isinstance(obj["nodes"], list) and len(obj["nodes"]) <= len(r.NAMES)
            and isinstance(obj["edges"], list) and len(obj["edges"]) <= 192, "unexpected envelope")
    return obj


def check_node(model, node, counts):
    """Validate a node under the requested schema, preserving the original ID and coordinate order."""
    if not isinstance(node, dict) or set(node) != {"id","label","kind","bbox","color","text"}:
        return "shape", None
    if not all(isinstance(node[k], str) for k in ("id","label","kind","color","text")):
        return "field_type", None
    if counts[node["id"]] != 1:
        return "duplicate_id", None
    if node["kind"] not in r.KINDS or node["id"] not in r.NAMES:
        return "id_or_kind", None
    if not isinstance(node["bbox"], list):
        return "box", None
    blank = not node["label"].strip()
    # Never copy text, color or kind from anonymous boxes to recognition fields.
    candidate = (dict(node, label=BLANK, color="", text="", kind="unknown") if blank else node)
    try:
        saved = r.decode(model, dict(nodes=[candidate], edges=[]))["nodes"][0]
    except ValueError:
        return "box", None
    return ("anonymous" if blank else "named"), saved


def reinterpret(model, outcome, payload, strict):
    """Leave successful rows unchanged. No prefix parsing or promotion of stated truncations."""
    require(model in ("Q","G") and (outcome == "ok" or not strict), "invalid source")
    result = dict(reason="strict" if outcome=="ok" else "excluded", entries=[], anonymous=[],
                  candidates={mode:list(strict) for mode in MODES})
    if outcome not in ("ok","invalid") or payload.get("http_status") != 200 or payload.get("finish_reason") != "stop":
        require(outcome != "ok", "success without complete response")
        return result
    try:
        data = parse(payload["text"])
    except (KeyError, ValueError, TypeError, RecursionError):
        require(outcome != "ok", "malformed success")
        result["reason"] = "invalid_json_or_envelope"
        return result
    require(payload.get("data") == data, "original JSON drift")
    if outcome == "ok":
        checked = r.decode(model,data)
        require(checked["nodes"]==strict and all(checked[k]==payload[k] for k in checked), "strict drift")
        return result
    try:
        r.decode(model,data)
    except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        require(payload.get("error")==str(exc), "original failure changed")
    else:
        raise ValueError("invalid outcome without matching decode failure")
    result["reason"] = "complete_but_invalid"
    counts = Counter(n["id"] for n in data["nodes"] if isinstance(n,dict) and isinstance(n.get("id"),str))
    for i,n in enumerate(data["nodes"]):
        why, candidate = check_node(model,n,counts)
        result["entries"].append(dict(index=i, decision=why,
                                      id=n.get("id") if isinstance(n,dict) else None, sha256=digest(n)))
        if candidate is not None:
            result["candidates"]["position"].append(candidate)
            if why == "anonymous":
                result["anonymous"].append(candidate["id"])
            else:
                result["candidates"]["named"].append(candidate)
    return result


def frame(arc, src, model):
    condition = "R1-"+model
    tid = condition+"/"+src["id"]
    require(tid in arc.pred, "incomplete series, missing "+tid)
    row,task = arc.row(tid),arc.tasks[tid]
    req,out,ref,_ = arc.evidence(tid)
    require(not task["parent_task_ids"] and req == r.graph_request(model,arc.raw(src["id"])), "wrong graph request")
    if out.get("http_status")==200:
        body = read((arc.folder/ref).parent/"response.bin")
        c = body["choices"][0]
        require(out["response_sha256"] and c["message"]["content"] == out["text"]
                and out["finish_reason"] == c["finish_reason"] and out["usage"] == body["usage"], "response drift")
    info = reinterpret(model,row["outcome"],out,row["nodes"])
    return dict(id=src["id"], frame=src["frame_id"], task=tid, condition=condition, selected=task["selected_attempt_id"],
                source_ref=ref, raw_sha256=out.get("response_sha256"), request_sha256=task["request_sha256"],
                prediction_sha256=digest(row), outcome=row["outcome"], finish=out.get("finish_reason"),
                error=out.get("error"), **info)


def recover(model):
    src,cfg = h.plan("common")
    folder = EXP/"runs"/h.name("common")
    arc = Archive(folder)
    require(read(folder/"sampling.json")==cfg and arc.cfg["selection"]=="fixed_"+digest(cfg)[:20]
            and arc.cfg["dataset"]=="ycb-video" and arc.cfg["sources"]==src
            and arc.cfg["queries"]==cfg["queries"] and arc.cfg["conditions"]==cfg["conditions"]
            and read(folder/"manifest.json")["split"]=="development"
            and arc.cfg["code"]["recognition.py"]==sha(Path(r.__file__)), "run changed")
    frames = [frame(arc,s,model) for s in src]
    arc.check_pin()
    require(len({s["frame"] for s in frames}) == 24, "incomplete")
    return dict(model=model, scope="YCB-V development only, node diagnostics, unmodified original outcomes",
                run=arc.name, manifest=arc.pin["manifest.json"], sampling=sha(folder/"sampling.json"),
                code={p.name:sha(p) for p in map(Path,[__file__,r.__file__,h.__file__,records.__file__])},
                frames=frames)


def as_json(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def check(model, files, save):
    require(model in ("Q","G"), "model")
    folder = HERE/model
    if save:
        folder.mkdir(exist_ok=True)
    for name,data in files.items():
        path = folder/name
        if save and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        require(path.is_file() and path.read_bytes()==data, "missing or changed "+str(path))


def args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=("Q","G"))
    p.add_argument("--save", action="store_true",help="write missing files, never replace existing reports")
    return p.parse_args()


if __name__ == "__main__":
    a = args()
    result = recover(a.model)
    check(a.model,{"frozen.json":as_json(result)},a.save)
    print(a.model,digest(result),Counter(f["reason"] for f in result["frames"]))
