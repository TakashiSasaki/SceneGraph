"""Prepare and verify exact HTTP bodies. No reference labels or GPU calls on import."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import household_run as household
import recognition as rec
import schema_order as original
from local_compare.records import Archive, lines, require
from recognition import ROOT, digest, packed, read, sha, write

ARMS = ("root", "root_and_fields", "relations")
PARENT = "household-common-v1"
RUN = "household-schema-v1"
REPEAT = EXP/"measurements/household-repeat-v1-plan.json"
FOLDER = HERE/".local"/RUN


def spec_for(model, raw, arm):
    require(model in ("Q","G") and arm in ("baseline", *ARMS), "unknown variant")
    spec = rec.graph_request(model, raw)
    if arm == "relations":
        schema = spec["schema"]
        schema["properties"]["relations"] = schema["properties"].pop("edges")
        schema["required"] = ["relations" if k == "edges" else k for k in schema["required"]]
    return spec


def layout(wire):
    schema = json.loads(wire)["response_format"]["json_schema"]["schema"]
    props = schema["properties"]
    return dict(root=list(props), required=schema["required"],
                fields={k:list(v["items"]["properties"]) for k,v in props.items()},
                required_fields={k:v["items"]["required"] for k,v in props.items()})


def serialized(canonical, arm):
    if arm == "relations":
        obj = json.loads(canonical)
        require(canonical == packed(obj) and layout(canonical)["root"] == ["nodes","relations"],
                "renamed schema is not sorted")
        return canonical
    require(arm in ("baseline","root","root_and_fields"), "unexpected ordering")
    return original.wire(canonical, arm)


def request(model, raw, arm):
    spec = spec_for(model, raw, arm)
    before = original.canonical_payload(rec.graph_request(model,raw),raw)
    canonical = original.canonical_payload(spec,raw)
    wire = serialized(canonical,arm)
    require(packed(json.loads(wire)) == canonical and (canonical == before) == (arm != "relations"),
            "wrong canonical equality")
    require((wire == canonical) == (arm in ("baseline","relations")), "wrong byte equality")
    info = dict(arm=arm, baseline_sha256=digest(before), canonical_sha256=digest(canonical),
                wire_sha256=digest(wire), wire_bytes=len(wire), layout=layout(wire))
    return dict(spec, transport=info)


def materialize():
    scope = read(REPEAT)
    all_rows,cfg = household.plan("common")
    chosen = [min((s for s in all_rows if s["clip_id"] == c), key=lambda s:s["t_ms"])
              for c in sorted({s["clip_id"] for s in all_rows})]
    require(scope["parent"] == PARENT and scope["parent_config"] == cfg and scope["sources"] == chosen
            and len(chosen) == 3 and scope["selection"] == "earliest frame in each input clip", "selection drift")
    manifest = read(EXP/"runs"/PARENT/"manifest.json")
    parent = manifest["config"]
    require(manifest["run_id"] == PARENT and manifest["config_sha256"] == digest(parent)
            and manifest["split"] == "development" and parent["dataset"] == "ycb-video"
            and parent["selection"] == "fixed_"+digest(cfg)[:20] and parent["sources"] == all_rows
            and parent["queries"] == cfg["queries"] and parent["conditions"] == cfg["conditions"], "parent drift")
    files = [Path(__file__), HERE/"run_household.py", HERE/"order_probe.py", EXP/"schema_order.py",
             EXP/"recognition.py", EXP/"local_compare/records.py", EXP/"household_run.py",
             EXP/"household_eval/survey_score.py", EXP/"household_eval/survey_reference.py",
             *(EXP.parent/"015"/name for name in ("vision.py","sg_log.py","run_core.py"))]
    code = {f.name:sha(f) for f in files}
    for name in ("recognition.py","vision.py","sg_log.py","run_core.py"):
        require(code[name] == parent["code"][name], "parent code changed " + name)
    planned = []
    for m in "QG":
        for row in chosen:
            raw = (ROOT/row["path"]).read_bytes()
            require(digest(raw) == row["sha256"], "frame drift")
            parent_tid = f"R1-{m}/{row['id']}"
            for arm in ARMS:
                req = request(m,raw,arm)
                condition = f"R1-{m}-{arm}"
                planned.append(dict(task_id=condition+"/"+row["id"], condition=condition,
                                    id=row["id"], parent=parent_tid, request=req))
    require(len(planned) == len({p["task_id"] for p in planned}) ==
            len({p["request"]["transport"]["wire_sha256"] for p in planned}) == 18, "trial coverage")
    config = dict(run=RUN, sources=chosen, source_lock=sha(REPEAT), parent=PARENT, code=code,
                  parent_config_sha256=digest(parent), assets_sha256=digest(parent["assets"]),
                  models=list("QG"), arms=list(ARMS), conditions=sorted({p["condition"] for p in planned}),
                  planned=18, requests_sha256=digest(lines(planned)))
    return config,planned


def normalized(model, data, arm):
    key = "relations" if arm == "relations" else "edges"
    require(isinstance(data,dict) and set(data)=={"nodes",key} and
            isinstance(data["nodes"],list) and isinstance(data[key],list), "response schema keys")
    return rec.decode(model, dict(nodes=data["nodes"],edges=data[key]))


def send(server, folder, req, raw):
    """Use the same vision.Server call. Capture the actual HTTP request body before and after requests."""
    info = req["transport"]
    arm = info["arm"]
    require(arm in ARMS and req == request(server.m,raw,arm), "non-planned request")
    old = server.client.post
    receipts = []

    def post(url, **opts):
        canonical = opts["data"]
        require(digest(canonical) == info["canonical_sha256"], "different client payload")
        wire = serialized(canonical,arm)
        require(digest(wire) == info["wire_sha256"] and len(wire)==info["wire_bytes"]
                and layout(wire) == info["layout"], "wire mismatch")
        write(folder/"wire.bin", wire)
        opts["data"] = wire
        result = old(url, **opts)
        require(result.request.body == wire, "HTTP library changed request body")
        receipts.append(dict(info, prepared_body_sha256=digest(result.request.body)))
        write(folder/"wire.json", receipts[-1])
        return result

    server.client.post = post
    try:
        result = server.call(folder, req, raw, "graph")
    finally:
        server.client.post = old
    require(len(receipts) == 1 and result["payload_sha256"] == info["canonical_sha256"], "call mismatch")
    if "_outcome" not in result:
        try:
            result.update(normalized(server.m,result["data"],arm))
        except (ValueError,KeyError,TypeError,AttributeError,IndexError) as ex:
            result.update(_outcome="invalid",error=str(ex))
    return dict(result,wire=receipts[0])


def baseline_ticket(src, model, frame):
    """Verify one original request and selected raw response. Never call the original server."""
    tid = f"R1-{model}/{frame['id']}"
    require(src.sources[frame["id"]] == frame, "wrong parent frame")
    req = request(model,src.raw(frame["id"]),"baseline")
    info = req.pop("transport")
    row = src.row(tid)
    spec,out,ref,_ = src.evidence(tid)
    task = src.tasks[tid]
    require(spec == req and task["parent_task_ids"] == [] and task["input_artifact_ids"] == [frame["sha256"]]
            and out["payload_sha256"] == info["wire_sha256"] == info["canonical_sha256"]
            and out.get("response_sha256") and out["response_sha256"] == sha((src.folder/ref).with_name("response.bin")),
            "baseline payload or response changed "+tid)
    if row["outcome"] == "ok":
        check = rec.decode(model,out["data"])
        require(all(out[k] == check[k] for k in check), "baseline decode changed")
    return dict(task_id=tid, outcome=row["outcome"], request_sha256=task["request_sha256"],
                source_ref=ref, output_sha256=sha(src.folder/ref), response_sha256=out["response_sha256"],
                transport=info)


def baseline(config):
    src = Archive(EXP/"runs"/PARENT)
    require(src.fp == config["parent_config_sha256"], "wrong baseline")
    tickets = [baseline_ticket(src,m,frame) for m in config["models"] for frame in config["sources"]]
    require(len(tickets)==6, "missing baseline")
    src.check_pin()
    return src,tickets
