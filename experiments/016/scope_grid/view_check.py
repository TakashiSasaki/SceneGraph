"""Pair the first full and cropped R5 judgments using the same ordered subject IDs."""
import argparse
import base64
from collections import Counter
import gzip
import io
import json
from pathlib import Path
import re
from PIL import Image

from proposal_check import (BY_ID, FRAME_IDS, complete_rows, compare, publish, require,
                            s, snapshot, tsv)

OUT = Path(__file__).resolve().parent / "views"
VIEWS = ("global", "local")
KEY = re.compile(r"r5-(global|local)/relationships/(\d+)/(r22_\d{8})")
CATEGORIES = ("ok", "truncated", "blank", "duplicate", "both", "other")


def artifact(folder, row, expected):
    f = folder / expected
    require(row["path"] == expected and f.resolve() == f and f.is_relative_to(folder), "path mismatch")
    raw = f.read_bytes()
    require(len(raw) == row["size"] and s.digest(raw) == row["sha256"], "artifact drift")
    return raw


def selected(folder, frames, config):
    # Read completed JSON lines only. Record markers are written after all group decisions.
    active, closed = {}, set()
    for row in complete_rows(folder/"tasks.jsonl"):
        key = row["task_id"]
        if key.split("/")[-1] not in frames:
            continue
        if row["stage"] == "record" and row["state"] == "finished":
            closed.add(key)
        if KEY.fullmatch(key):
            active[key] = row
    model = s.read(folder/"manifest.json")["config"]["model"]
    require(all(f"R5-{model}-D-{model}-{v}/{i}" in closed for v in VIEWS for i in frames),
            "one or both views still open")
    ends = {r["attempt_id"]: r for r in complete_rows(folder/"attempts.jsonl")
            if r["event"] == "end" and r["task_id"] in active}
    files = {r["artifact_id"]: r for r in complete_rows(folder/"artifacts.jsonl")
             if r["task_id"] in active}
    results = {}
    for key, task in active.items():
        aid = task["selected_attempt_id"]
        done = ends[aid]
        frame = key.split("/")[-1]
        require(task["config_sha256"] == config and task["state"] == "finished"
                and task["parent_task_ids"] == ["r5-pool/"+frame] and task["stage"] == "relationships"
                and re.fullmatch("[0-9a-f]{32}", aid) and done["task_id"] == key
                and task["outcome"] == done["outcome"] and task["request_sha256"] == done["request_sha256"]
                and done["output_artifact_ids"] == task["output_artifact_ids"], "unpaired task")
        prefix = f"raw/{aid[:2]}/{aid}/"
        data = {}
        for a in done["output_artifact_ids"]:
            art = files[a]
            name = Path(art["path"]).name
            require(art["task_id"] == key and art["attempt_id"] == aid and name not in data, "wrong artifact")
            data[name] = artifact(folder, art, prefix+name)
        require({"input.json","output.json","response.bin"} <= data.keys()
                and data.keys() <= {"input.json","output.json","response.bin","crop.jpg"}, "unexpected response")
        req, out = map(json.loads, (data["input.json"], data["output.json"]))
        reply = out["result"]
        require(s.digest([config, req]) == task["request_sha256"] == out["request_sha256"]
                and out["outcome"] == task["outcome"] and out["duration_s"] == done["duration_s"]
                and reply["http_status"] == 200 and reply["response_sha256"] == s.digest(data["response.bin"])
                and ("crop.jpg" not in data or s.digest(data["crop.jpg"]) == req["image_sha256"]), "body mismatch")
        results[key] = dict(task=key, attempt=aid, parent=done["parent_attempt_ids"], request=task["request_sha256"],
                            input_sha=s.digest(data["input.json"]), output_sha=s.digest(data["output.json"]),
                            response=reply["response_sha256"], payload=reply["payload_sha256"],
                            server=reply["server"], duration=done["duration_s"], seconds=reply["seconds"],
                            outcome=task["outcome"], raw=data["response.bin"].decode("utf8"))
    return results


def request(model, view, photo, raw, group):
    """Rebuild tight rectangles from unrounded group boxes without reading any model output."""
    size = photo.size
    full = [0, 0, *size]
    rect = full if view == "global" else list(s.dx.crop_rectangle(size, [x["bbox"] for x in group], .12))
    image = raw if rect == full else s.dx._region(photo, rect)
    boxes = [dict(n, bbox=s.local_box(n["bbox"], rect, size)) for n in group]
    req = s.base.graph_request(model, image, boxes)
    ids = sorted(n["id"] for n in group)
    req["prompt"] += (" Only these IDs are primary subjects: "+s.packed(ids).decode()+
                      ". Other candidates can be parents. For each child select at most one directly observed "
                      "immediate parent. Never point at itself. Use no edge if uncertain. Return each kept ID once.")
    return dict(req, rect=rect, stage="relationships"), image


def payload(spec, raw):
    content = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,"+base64.b64encode(raw).decode()}},
               {"type": "text", "text": spec["prompt"]}]
    message = dict(model="local", messages=[dict(role="user", content=content)], **spec["settings"])
    message["response_format"] = dict(type="json_schema", json_schema=dict(name="scene", schema=spec["schema"]))
    return s.digest(message)


def decode(model, group, text, finish):
    if finish != "stop":
        return "truncated", dict(_outcome="truncated")
    extra = {}
    reason = "other"
    try:
        data = json.loads(text)
        extra["data"] = data
        ids = [n["id"] for n in data["nodes"]]
        empty = any(not n["label"].strip() for n in data["nodes"])
        duplicate = len(ids) != len(set(ids))
        reason = "both" if empty and duplicate else "blank" if empty else "duplicate" if duplicate else "other"
        value = s.base.decode(model, data, group)
        extra.update(value, hit_limit=len(data["edges"]) >= 192)
        return "ok", extra
    except (TypeError, KeyError, IndexError, AttributeError, ValueError) as exc:
        return reason, dict(extra, _outcome="invalid", error=str(exc))


def replay(row, model, group, cfg, req, image, full_check):
    require(s.digest([cfg, req]) == row["request"] and s.digest(s.packed(req)+b"\n") == row["input_sha"],
            "request reconstruction")
    require(s.digest(row["raw"].encode()) == row["response"] and
            re.fullmatch(model+"-[a-f0-9]{12}", row["server"]), "wrong response")
    if full_check:
        require(payload(req, image) == row["payload"], "wrong HTTP request")
    body = json.loads(row["raw"])
    choice = body["choices"][0]
    content, finish = choice["message"]["content"], choice["finish_reason"]
    category, extra = decode(model, group, content, finish)
    result = dict(server=row["server"], http_status=200, seconds=row["seconds"], payload_sha256=row["payload"],
                  response_sha256=row["response"], finish_reason=finish, usage=body.get("usage"),
                  text=content, **extra)
    out = dict(outcome=result.get("_outcome", "ok"), result=result, retryable=False, error=None,
               duration_s=row["duration"], request_sha256=row["request"])
    require(out["outcome"] == row["outcome"] and s.digest(s.packed(out)+b"\n") == row["output_sha"],
            "reconstructed output differs")
    return dict(status=category, nodes=len(extra.get("nodes", [])), edges=len(extra.get("edges", [])),
                empty=int(category == "ok" and not extra["nodes"]),
                prompt=body["usage"]["prompt_tokens"], tokens=body["usage"]["completion_tokens"],
                us=round(row["seconds"]*1e6), attempt=row["attempt"])


def summarize(pairs, part="all"):
    out = dict(part=part, pairs=len(pairs))
    for view in VIEWS:
        counts = Counter(r[view+"_status"] for r in pairs)
        for key in CATEGORIES:
            out[view+"_"+key] = counts[key]
        for key in ("empty","prompt","tokens","us","nodes","edges"):
            out[view+"_"+key] = sum(r[view+"_"+key] for r in pairs)
    for label, a, b in [("both_ok", True, True), ("gain", False, True), ("loss", True, False),
                        ("neither", False, False)]:
        out[label] = sum((r["global_status"] == "ok") == a and (r["local_status"] == "ok") == b for r in pairs)
    require(out["both_ok"]+out["gain"]+out["loss"]+out["neither"] == len(pairs), "unpaired comparison")
    return out


def transitions(pairs, field):
    """Count responses with at least one decoded node or edge, keeping failed pairs."""
    require(field in ("nodes", "edges"), "unknown comparison")
    tally = Counter(tuple(r[v+"_status"] == "ok" and r[v+"_"+field] > 0 for v in VIEWS)
                    for r in pairs)
    return dict(field=field, pairs=len(pairs), both=tally[True, True], gain=tally[False, True],
                loss=tally[True, False], neither=tally[False, False])


def frame_rows(model, frame, parent, image_bytes, records, full_check):
    nodes = parent["record"]["result"]["nodes"]
    groups = s.choose_groups(nodes, 12)
    photo = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    require(s.digest(image_bytes) == parent["image"] and len(records) == 2*len(groups)
            and len({r["attempt"] for r in records}) == len(records)
            and all(n["kind"] == "unknown" for n in nodes), "wrong source, missing rows or R5 helpers")
    pairs = []
    for j, group in enumerate(groups):
        pair = dict(frame=frame, group=j, subjects=len(group), ids=",".join(n["id"] for n in group))
        for i, view in enumerate(VIEWS):
            row = records[2*j+i]
            require(row["task"] == f"r5-{view}/relationships/{j}/{frame}"
                    and row["parent"] == [parent["attempt"]], "wrong pairing or parent")
            req, data = request(model, view, photo, image_bytes, group)
            if view == "local":
                pair.update(same=int(req["rect"] == [0,0,*photo.size]), rect=",".join(map(str,req["rect"])))
            item = replay(row, model, group, parent["config"], req, data, full_check)
            pair.update({view+"_"+k: v for k, v in item.items()})
        pairs.append(pair)
    return pairs


def run(model, count, export=False, full_check=False):
    frames = FRAME_IDS[:count]
    pools = snapshot(model, "r5", frames, False)
    compare(model, "r5", pools)
    parents = {f: pools[f]["runs"][2] for f in frames}
    if export:
        run_id = parents[frames[0]]["run"]
        folder = BY_ID[run_id].folder
        head = s.read(folder/"manifest.json")
        require(s.digest(head["config"]) == head["config_sha256"] == parents[frames[0]]["config"]
                and head["run_id"] == run_id and head["config"]["model"] == model, "unregistered run")
        active = selected(folder, frames, head["config_sha256"])
    total = []
    for frame in frames:
        parent = parents[frame]
        photo = OUT/(frame+".png")
        target = OUT/(model+"-"+frame+".jsonl.gz")
        if export:
            image = s.ROOT/"experiments/016/.local/render3d-v2"/photo.name
            raw = image.read_bytes()
            require(s.digest(raw) == parent["image"], "image changed")
            count_groups = (len(parent["record"]["result"]["nodes"])+11)//12
            records = [active.pop(f"r5-{v}/relationships/{j}/{frame}") for j in range(count_groups) for v in VIEWS]
        else:
            raw = photo.read_bytes()
            with gzip.open(target) as src:
                records = list(map(json.loads, src))
        pairs = frame_rows(model, frame, parent, raw, records, full_check or export)
        if export:
            publish(photo, raw, True)
            lines = b"".join(s.packed(r)+b"\n" for r in records)
            if not target.exists():
                with target.open("xb") as f:
                    f.write(gzip.compress(lines, mtime=0))
            require(gzip.decompress(target.read_bytes()) == lines, "snapshot drift")
        publish(OUT/(model+"-"+frame+".tsv"), tsv(pairs), export)
        brief = [summarize(pairs)] + [summarize([r for r in pairs if r["same"] == flag], name)
                                      for flag, name in [(0, "crop"),(1, "same")]]
        publish(OUT/(model+"-"+frame+"-counts.tsv"), tsv(brief), export)
        total.extend(pairs)
        print(model, frame, *(brief[0][k] for k in ("pairs","global_ok","local_ok","gain","loss")), flush=True)
    if export:
        require(not active, "extra initial groups")
    for row in [summarize(total), summarize([p for p in total if p["same"]], "same")]:
        print(row)
    for field in ("nodes", "edges"):
        print(transitions(total, field))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=["G", "Q"])
    parser.add_argument("frames", type=int, choices=range(1,7))
    parser.add_argument("--export", action="store_true", help="require the original sealed records")
    parser.add_argument("--full-check", action="store_true", help="also rebuild HTTP body hashes")
    params = parser.parse_args()
    run(params.model, params.frames, params.export, params.full_check)
