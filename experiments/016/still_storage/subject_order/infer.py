"""Freeze the 4,829 used link calls and vary only the order of generated edge fields."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE))
import routes as rel
from panel import EXP, ROOT, require, packed, digest, sha, save_or_check
sys.path.insert(0, str(EXP.parent/"015/field_order"))
import send_order as wire
from sg_log import Journal, lock, read, write, utc
from isolation.replay import check_server

ARCHIVE = BASE/"reports/transfer"
SOURCE = BASE/".local/runs/transfer-v1"
RUN = SOURCE.with_name("subject-v1")
CONFIG = HERE/"registration.json"
TICKETS = HERE/"requests.jsonl.gz"
EXPECTED = {"QP": 4078, "GP": 700, "GF": 51}
RECORDS = ("graphs", "tasks")


def records(path):
    with gzip.open(path, "rb") as f:
        return [json.loads(line) for line in f]


def compact(rows):
    return gzip.compress(b"".join(packed(row)+b"\n" for row in rows), mtime=0)


def source():
    data = read(SOURCE/"manifest.json")
    cfg = data["config"]
    require(data["config_sha256"] == digest(cfg) and data["run_id"] == SOURCE.name and
            data["split"] == "development" and len(cfg["sources"]) == 24, "transfer manifest")
    images = {x["id"]: x for x in cfg["sources"]}
    require(len(images) == 24 and all(sha(ROOT/x["path"]) == x["sha256"] for x in images.values()),
            "image panel")
    graphs = records(ARCHIVE/"graphs.jsonl.gz")
    rows = records(ARCHIVE/"tasks.jsonl.gz")
    tasks = {x["id"]: x for x in rows}
    links = {k: v for k, v in tasks.items() if k.startswith("link/")}
    require(len(tasks) == len(rows) and len(graphs) == 288 and
            {g["task_id"] for g in graphs} == {a+"/"+i for a in cfg["arms"] for i in images} and
            Counter(g["outcome"] for g in graphs) == {"ok":188,"upstream_failed":100}, "graph panel")
    deps = {}
    for g in graphs:
        key = g["task_id"]
        row = tasks[key]
        require(row["stage"] == "graph" and row["outcome"] == g["outcome"] and
                g["image"] == images[g["id"]]["sha256"] and key == g["condition"]+"/"+g["id"], "graph key")
        order = [k for k in row["parents"] if k.startswith("link/")]
        require(all(k.split("/")[3] == g["id"] for k in order), "cross-image dependency")
        deps[key] = order
    require(set(links) == {k for group in deps.values() for k in group} and
            Counter(k.split("/")[1]+x["stage"] for k,x in links.items()) == EXPECTED, "link panel")
    cfg0 = dict(run_id=RUN.name, source=SOURCE.name, parent_fp=data["config_sha256"], assets=cfg["assets"],
                scope=EXPECTED, protocol=sha(HERE/"PROTOCOL.md"), sources=cfg["sources"],
                code={Path(f).relative_to(ROOT).as_posix():sha(f) for f in
                      (__file__, wire.__file__, rel.__file__, rel.old.__file__, wire.vision.__file__)},
                archives={k:sha(ARCHIVE/(k+".jsonl.gz")) for k in RECORDS}, dependencies=digest(deps))
    return cfg0, images, links, graphs, deps


def response(run, folder, spec, out):
    result = out["result"]
    raw = (folder/"response.bin").read_bytes()
    response0 = json.loads(raw)
    server = (run/"servers"/result["server"]).resolve()
    require(result["http_status"] == 200 and server.parent == run/"servers" and
            result["response_sha256"] == digest(raw), "response hash or server")
    check_server(spec["model"], server.name, read(server/"start.json")["cmd"],
                 read(server/"props.json"), response0["model"])
    choice = response0["choices"][0]
    text = choice["message"]["content"]
    require(result["text"] == text and result["finish_reason"] == choice["finish_reason"] and
            result.get("_outcome", "ok") == out["outcome"], "response body")
    if choice["finish_reason"] != "stop":
        require(out["outcome"] == "truncated" and "data" not in result, "truncation used")
        return None
    try:
        data = json.loads(text)
        if not isinstance(data.get("edges"), list):
            raise ValueError("missing edges")
        decoded = rel.relation_output(data, spec["coordinates"])
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as e:
        require(out["outcome"] == "invalid" and result["error"] == str(e), "unexplained failure")
        return None
    require(out["outcome"] == "ok" and result["data"] == data and
            all(result[k] == v for k,v in decoded.items()), "edge decoding")
    return decoded["edges"]


def material(cfg, images, row):
    tid, aid = row["id"], row["attempt"]
    _, model, stage, unit, tail = tid.split("/")
    folder = SOURCE/"raw"/aid[:2]/aid
    require(len(aid) == 32 and all(x in "0123456789abcdef" for x in aid) and
            row["path"] == (folder/"output.json").relative_to(SOURCE).as_posix() and
            row["stage"] == stage and row["meta"]["model"] == model and
            row["meta"]["signature"].startswith(tail) and row["state"] == "finished", "parent identity")
    spec = read(folder/"input.json")
    blob = (folder/"output.json").read_bytes()
    out = json.loads(blob)
    image = images[unit]
    raw = ((folder/"crop.jpg") if stage == "P" else ROOT/image["path"]).read_bytes()
    require(digest([cfg["parent_fp"], spec]) == out["request_sha256"] == row["input"] and
            row["outcome"] == out["outcome"] == "ok" and model == spec["model"] and
            spec["settings"] == wire.vision.SETTINGS and spec["image_sha256"] == digest(raw) and
            spec["coordinates"]["original_sha256"] == image["sha256"], "parent inputs")
    canonical = wire.request_bytes(spec, raw)
    require(digest(canonical) == out["result"]["payload_sha256"], "parent payload")
    body = wire.permutation(canonical, stage, "fields")
    info = dict(variant="fields", original_sha256=digest(canonical), wire_sha256=digest(body), size=len(body))
    original = response(SOURCE, folder, spec, out)
    req = dict(spec, transport=info)
    ticket = dict(id=tid, model=model, stage=stage, unit=unit, attempt=aid, parent=digest(blob),
                  request=digest(req), mapping=digest(spec["coordinates"]), **info)
    return ticket, req, raw, body, original


def assemble(graph, steps, answers):
    if graph["outcome"] != "ok":
        require(not graph["nodes"] and not graph["edges"], "upstream failure with predictions")
        return graph
    if any(answers[k] is None for k in steps):
        return dict(graph, outcome="relation_failed", nodes=[], edges=[])
    unique = {}
    for k in steps:
        for edge in answers[k]:
            unique.setdefault(rel.old.edge_key(edge), dict(edge, via=k))
    return dict(graph, edges=list(unique.values()))


def freeze(save=False):
    cfg, images, links, graphs, deps = source()
    tickets, originals = [], {}
    for k, row in links.items():
        ticket, _, _, _, originals[k] = material(cfg, images, row)
        tickets.append(ticket)
    require(len({x["request"] for x in tickets}) == len(tickets), "duplicate request")
    for g in graphs:
        require(assemble(g, deps[g["task_id"]], originals) == g, "parent reassembly "+g["task_id"])
    data = compact(tickets)
    save_or_check(TICKETS, data, save)
    cfg["requests"] = digest(data)
    save_or_check(CONFIG, packed(cfg)+b"\n", save)
    print("verified", len(tickets), "requests,", len(graphs), "graphs,", digest(cfg))


def load():
    cfg, images, links, graphs, deps = source()
    cfg["requests"] = sha(TICKETS)
    tickets = records(TICKETS)
    require(cfg == read(CONFIG) and [x["id"] for x in tickets] == list(links), "changed registration")
    return cfg, images, links, graphs, deps, tickets


def meta(t):
    return dict(attempt=t["attempt"], parent=t["parent"], mapping=t["mapping"], arm="fields")


def invoke(server, folder, req, raw, body, stage):
    try:
        result = wire.send(server, folder, req, raw, body, stage)
    except OSError as e:
        raise RuntimeError("transport error, no retry") from e
    if "_outcome" not in result:
        try:
            result.update(rel.relation_output(result["data"], req["coordinates"]))
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
            result.update(_outcome="invalid", error=str(e))
    return result


def pending(log, tickets, model):
    def waiting(t):
        return log.tasks[t["id"]]["state"] in ("planned", "running")
    todo = [t for t in tickets if waiting(t)]
    require(not any(log.tries.get(t["id"]) for t in todo), "unresolved attempt; reconcile before sending")
    require(model == "Q" or not any(t["model"] == "Q" for t in todo), "unfinished Q")
    return [t for t in todo if t["model"] == model]


def run(model):
    cfg, images, links, _, _, tickets = load()
    RUN.mkdir(parents=True, exist_ok=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"), lock(RUN/"writer.lock"):
        require(digest(wire.check_model_files()) == cfg["assets"], "model binaries")
        manifest = dict(config=cfg, config_sha256=digest(cfg), run_id=RUN.name,
                        experiment="016", split="development")
        save_or_check(RUN/"manifest.json", packed(manifest)+b"\n", True)
        log = Journal(RUN, digest(cfg))
        for t in tickets:
            log.plan(t["id"], t["model"]+t["stage"], t["stage"], t["unit"],
                     inputs=[t["parent"]], meta=meta(t))
        require(log.tasks.keys() == links.keys(), "unplanned task")
        todo = pending(log, tickets, model)
        print(model, len(todo), log.snapshot(), flush=True)
        if not todo:
            return
        with wire.monitor(log, "fields/"+model), wire.vision.Server(model, RUN).running() as server:
            for i, ticket in enumerate(todo, 1):
                k = ticket["id"]
                expected, req, raw, body, _ = material(cfg, images, links[k])
                require(expected == ticket, "source drift "+k)
                log.execute(k, req, lambda f: invoke(server, f, req, raw, body, ticket["stage"]), cacheable=False)
                require(log.tasks[k]["outcome"] in ("ok","invalid","truncated"), "transport failure "+k)
                if i % 100 == 0 or i == len(todo):
                    print(model, i, len(todo), log.snapshot()["outcomes"], flush=True)
        require(not pending(log, tickets, model), "unfinished model")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze","check","Q","G"))
    action = parser.parse_args().action
    if action in ("freeze","check"):
        freeze(action == "freeze")
    else:
        run(action)
