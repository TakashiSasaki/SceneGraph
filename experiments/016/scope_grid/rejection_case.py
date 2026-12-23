"""Read or export a single failed review and verify its input, output and image without a model."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from context_error import rejection

HERE = Path(__file__).resolve().parent
RUN = "scope-grid-G-t1-d2-b20-v1"
TASK = "r1-local/review/0/r22_00000004"
ATTEMPT = "3b88babeabf445d3a3a767ddebd5d55e"
ORIGIN = Path("raw") / ATTEMPT[:2] / ATTEMPT
FOLDER = HERE / "rejections"
FILES = ("input.json", "output.json", "crop.jpg", "response.bin")
START = "Input boxes use xyxy at 0..1. "
FINISH = "observations using only visible evidence. "


def check(test, why):
    if not test:
        raise ValueError(why)


def packed(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data if isinstance(data, bytes) else packed(data)).hexdigest()


def payload(spec, image):
    url = "data:image/jpeg;base64,"+base64.b64encode(image).decode()
    msg = [dict(type="image_url", image_url=dict(url=url)), dict(type="text", text=spec["prompt"])]
    return dict(model="local", messages=[dict(role="user", content=msg)], **spec["settings"],
                response_format=dict(type="json_schema", json_schema=dict(name="scene", schema=spec["schema"])))


def source_rows(folder, filename):
    with (folder/filename).open("rb") as src:
        for line in src:
            if line.endswith(b"\n"):
                yield json.loads(line)


def attempt(folder):
    tasks = {}
    targets = {TASK, "r1-local/review-merged/r22_00000004", "R1-G-staged-local/r22_00000004"}
    for t in source_rows(folder, "tasks.jsonl"):
        if t["task_id"] in targets:
            tasks[t["task_id"]] = t
    check(set(tasks) == targets and all(t["state"] == "finished" for t in tasks.values()), "unsealed review")
    selected = tasks[TASK]
    check(selected["selected_attempt_id"] == ATTEMPT and selected["outcome"] == "http_error", "unselected")
    end, = [a for a in source_rows(folder, "attempts.jsonl")
            if a["attempt_id"] == ATTEMPT and a["event"] == "end"]
    check(end["task_id"] == TASK and end["run_id"] == RUN and end["outcome"] == "http_error"
          and end["request_sha256"] == selected["request_sha256"]
          and end["output_artifact_ids"] == selected["output_artifact_ids"], "attempt changed")
    indexes = {i: row for row in source_rows(folder, "artifacts.jsonl")
               if (i := row["artifact_id"]) in selected["output_artifact_ids"]}
    hashes = {}
    for i in selected["output_artifact_ids"]:
        art = indexes[i]
        name = Path(art["path"]).name
        check(art["attempt_id"] == ATTEMPT and art["task_id"] == TASK
              and name in FILES and art["path"] == (ORIGIN/name).as_posix()
              and (folder/ORIGIN/name).stat().st_size == art["size"], "unexpected evidence")
        hashes[name] = art["sha256"]
    check(set(hashes) == set(FILES), "missing files")
    trail = []
    for key in sorted(targets-{TASK}):
        step = tasks[key]
        aid = step["selected_attempt_id"]
        raw = (folder/"raw"/aid[:2]/aid/"output.json").read_bytes()
        failure, = [r for r in json.loads(raw)["result"]["incomplete"] if r["task"] == TASK]
        check(failure["reason"] == "invalid_graph", "lost rejected call")
        trail.append(dict(task=key, attempt=aid, output=digest(raw), outcome=step["outcome"], failure=failure))
    check(tasks["R1-G-staged-local/r22_00000004"]["outcome"] == "incomplete", "incorrect completion")
    return dict(run=RUN, task=TASK, attempt=ATTEMPT, source_ref=(ORIGIN/"output.json").as_posix(),
                stage="review", outcome="http_error", tokens=None, hit_limit=False, seconds=end["duration_s"],
                utc=end["utc"], config=selected["config_sha256"], request=selected["request_sha256"],
                files=hashes, downstream=trail)


def components(text):
    check(text.count(START) == text.count(FINISH) == 1, "unexpected review format")
    head, rest = text.split(START)
    boxes, last = json.JSONDecoder().raw_decode(rest)
    mid, suffix = rest[last:].split(FINISH)
    earlier = json.loads(suffix)
    check(packed(boxes).decode() == rest[:last] and packed(earlier).decode() == suffix,
          "noncanonical candidate list")
    return head+START, boxes, mid+FINISH, earlier


def verified(root=FOLDER):
    info = json.loads((root/"event.json").read_bytes())
    expected = json.loads((HERE/"registration/settings.json").read_bytes())["configs"][RUN]
    check(info["run"] == RUN and info["task"] == TASK and info["attempt"] == ATTEMPT
          and info["config"] == expected and info["stage"] == "review", "different task")
    record = {k: (root/ORIGIN/k).read_bytes() for k in FILES}
    check(info["files"] == {k: digest(b) for k,b in record.items()}, "artifact mismatch")
    spec = json.loads(record["input.json"])
    result = json.loads(record["output.json"])["result"]
    refuse = rejection(SimpleNamespace(name=RUN, folder=root), info)
    image = record["crop.jpg"]
    check(digest([expected, spec]) == info["request"] and spec["image_sha256"] == digest(image)
          and digest(payload(spec, image)) == result["payload_sha256"] and spec["model"] == "G"
          and spec["stage"] == "review", "different payload")
    return spec, image, refuse


def export():
    run = HERE.parent/"runs"/RUN
    event = attempt(run)
    for name in FILES:
        source = (run/ORIGIN/name).read_bytes()
        check(digest(source) == event["files"][name], "changed original")
        target = FOLDER/ORIGIN/name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as dst:
                dst.write(source)
        check(target.read_bytes() == source, "changed export")
    path = FOLDER/"event.json"
    if not path.exists():
        with path.open("xb") as dst:
            dst.write(packed(event)+b"\n")
    check(path.read_bytes() == packed(event)+b"\n", "different event")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--export", action="store_true", help="only for the original ledger")
    if p.parse_args().export:
        export()
    spec, image, refusal = verified()
    _, candidates, _, prior = components(spec["prompt"])
    print(TASK, refusal, "prompt characters", len(spec["prompt"]))
    for title, nodes in (("candidates", candidates), ("previous", prior["nodes"])):
        sizes = {n["id"]: len(n["label"]) for n in nodes}
        print(title, len(nodes), "label characters", sum(sizes.values()), "longest",
              max(sizes, key=sizes.get), max(sizes.values()))
