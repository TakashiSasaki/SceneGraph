"""Send the predeclared permutation of schema properties to the local server."""
import argparse
import base64
import json

import order_plan as plan
from order_plan import check, BASE, PHASES, PARENT, ROOT, digest, packed, read
from sg_log import Journal, lock, write, utc
from run_core import monitor, check_model_files
import vision

RUN = BASE/"inference"


def permutation(canonical, stage, variant):
    payload = json.loads(canonical)
    check(canonical == packed(payload), "noncanonical source")
    schema = payload["response_format"]["json_schema"]["schema"]
    root = schema["properties"]
    check(list(root) == (["edges", "nodes"] if stage == "joint" else ["edges"]), "root keys")
    check(variant in plan.VARIANTS.get(stage, ("fields",)), "unexpected variant")
    old = packed(root)
    edge = root["edges"]["items"]
    before = edge["properties"]
    fields = ["subject_id", "predicate", "object_id"] + (["quote"] if stage == "text" else [])
    check(list(before) == sorted(fields) and edge["required"] == fields, "edge keys")
    if variant in ("fields", "both"):
        edge["properties"] = {k: before[k] for k in fields}
    if variant in ("root", "both"):
        schema["properties"] = {k: root[k] for k in ("nodes", "edges")}
    def encode(o):
        return json.dumps(o, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    wire = encode(payload)
    check(len(wire) == len(canonical) and wire != canonical and packed(json.loads(wire)) == canonical
          and canonical.count(old) == 1 and wire == canonical.replace(old, encode(schema["properties"]), 1),
          "unexpected change")
    return wire


def request_bytes(spec, raw):
    msg = []
    if raw is not None:
        msg.append(dict(type="image_url", image_url={"url": "data:image/jpeg;base64,"+base64.b64encode(raw).decode()}))
    msg.append(dict(type="text", text=spec["prompt"]))
    return packed(dict(model="local", messages=[dict(role="user", content=msg)], **spec["settings"],
                       response_format=dict(type="json_schema", json_schema=dict(name="scene", schema=spec["schema"]))))


def material(cfg, ticket, paths, probe=None):
    aid = ticket["attempt"]
    check(aid and len(aid) == 32 and all(x in "0123456789abcdef" for x in aid), "attempt")
    folder = PARENT/"raw"/aid[:2]/aid
    blob = (folder/"output.json").read_bytes()
    check(digest(blob) == ticket["response"], "parent response changed")
    req, out = read(folder/"input.json"), json.loads(blob)
    check(digest([cfg["parent_fp"], req]) == out["request_sha256"] == ticket["request"]
          and out["outcome"] == ticket["outcome"] and req["model"] == ticket["model"]
          and req["settings"] == vision.SETTINGS, "parent request")
    stage = ticket["stage"]
    raw = None if stage == "text" else ((folder/"crop.jpg") if stage == "P" else paths[ticket["unit"]]).read_bytes()
    check(req["image_sha256"] == (digest(raw) if raw is not None else None), "picture differs")
    canonical = request_bytes(req, raw)
    check(out["result"]["payload_sha256"] == digest(canonical), "previous HTTP payload")
    if probe is not None and out["outcome"] == "ok":
        msg = out["result"]["text"]
        check(out["result"]["data"] == json.loads(msg), "parent output")
        probe(msg)
    wire = permutation(canonical, stage, ticket["arm"])
    info = dict(variant=ticket["arm"], original_sha256=digest(canonical), wire_sha256=digest(wire),
                size=len(wire))
    return dict(req, transport=info), raw, wire


def send(server, folder, req, raw, wire, stage):
    spec = dict(req)
    info = spec.pop("transport")
    check(info["wire_sha256"] == digest(wire), "wrong bytes")
    if stage == "P":
        write(folder/"crop.jpg", raw)
    old = server.client.post
    receipts = []
    def post(url, **kwargs):
        canonical = kwargs["data"]
        check(not receipts and digest(canonical) == info["original_sha256"] and
              permutation(canonical, stage, info["variant"]) == wire, "unexpected transport")
        write(folder/"wire.bin", wire)
        answer = old(url, **dict(kwargs, data=wire))
        check(answer.request.body == wire, "sent body changed")
        receipts.append(dict(info, sent=digest(answer.request.body)))
        write(folder/"wire.json", receipts[0])
        return answer
    server.client.post = post
    try:
        result = server.call(folder, spec, raw, stage)
    finally:
        server.client.post = old
    check(len(receipts) == 1 and result["payload_sha256"] == info["original_sha256"], "missing receipt")
    return dict(result, transport=receipts[0])


def reserve(log, jobs):
    for t in jobs:
        log.plan(t["task_id"], t["condition"], t["stage"], t["unit"], inputs=[t["request"]] if t["request"] else [],
                 meta=dict(parent=t["parent"], baseline_attempt=t["attempt"], phase=t["phase"], arm=t["arm"]))
    check(set(log.tasks) == {x["task_id"] for x in jobs}, "unexpected tasks")


def launch(phase):
    cfg, jobs = plan.load()
    paths = {v["id"]: ROOT/v["path"] for v in cfg["images"]}
    RUN.mkdir(parents=True, exist_ok=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"), lock(RUN/"writer.lock"):
        check(cfg["weights"] == check_model_files(), "runtime changed")
        manifest = RUN/"manifest.json"
        data = dict(run_id=RUN.name, config_sha256=digest(cfg), config=cfg)
        if not manifest.exists():
            write(manifest, dict(data, created=utc()))
        check(all(read(manifest)[k] == v for k, v in data.items()), "wrong run")
        log = Journal(RUN, digest(cfg))
        reserve(log, jobs)
        def pending(j):
            return log.tasks[j["task_id"]]["state"] in ("planned", "running")
        check(not any(pending(t) and PHASES.index(t["phase"]) < PHASES.index(phase) for t in jobs),
              "previous phase incomplete")
        todo = [t for t in jobs if t["phase"] == phase]
        print(phase, log.snapshot(), flush=True)
        for model in "QG":
            group = [j for j in todo if j["model"] == model and pending(j)]
            if not group:
                continue
            with monitor(log, phase+"/"+model), vision.Server(model, RUN).running() as server:
                for i, t in enumerate(group, 1):
                    key = t["task_id"]
                    if not t["attempt"]:
                        log.skip(key, "baseline description unavailable")
                        continue
                    req, raw, wire = material(cfg, t, paths)
                    log.execute(key, req, lambda f: send(server, f, req, raw, wire, t["stage"]))
                    if i % 100 == 0 or i == len(group):
                        print(phase, model, i, len(group), log.snapshot()["outcomes"], flush=True)
        check(not any(map(pending, todo)), "phase incomplete")
        print(phase, log.snapshot(), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=PHASES)
    launch(cli.parse_args().phase)
