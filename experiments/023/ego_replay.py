"""Replay frozen EgoViz responses in two mock SSE chunk sizes, without inference."""
import argparse
from collections import Counter
from email.message import Message
import gzip
import io
import json
import re
from statistics import median
from urllib.request import urlopen
import zipfile

from label_watch import observe
from replay import HERE, WORK, period, put, repeat, require, rows, sha, table, tsv
from stream_watch import watch_response


RUN = "sg018-stage-ego-20261230-a2"
BASE = "https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-018-stage-ego-20261230-a2/"
PIN = {
    1070: ("Q", 2362, 14318042, "3a571e184edf04f1bb46e5edd6bdd1409528a9c7ac3ca8c18d7b3d615c276f67"),
    1076: ("G", 985, 8460363, "f372acdfc187eb3e5fda1cda2d2fd75c18679b270a3d6566c79522fbcd7b41a3"),
}
SIZES = (37, 1024)
RULES = ("label512", "label3072", "edge", "strong")


def sse(obj):
    return b"data: " + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode() + b"\n\n"


def transmit(text, finish, usage, step):
    body = io.BytesIO()
    for i in range(0, len(text), step):
        body.write(sse({"choices": [{"delta": {"content": text[i:i+step]}}]}))
    body.write(sse({"choices": [{"delta": {}, "finish_reason": finish}]}))
    body.write(sse({"choices": [], "usage": usage}))
    body.write(b"data: [DONE]\n\n")
    body.seek(0)
    body.status = 200
    body.headers = Message()
    body.headers["Content-Type"] = "text/event-stream"
    alerts = []
    stream = list(watch_response(body, alerts.append, relations=True))
    copy = "".join(c["choices"][0]["delta"]["content"] for c in stream[:-2])
    require(copy == text and stream[-2]["choices"][0]["finish_reason"] == finish
            and stream[-1]["usage"] == usage, "stream changed output")
    for a in alerts:
        require(a["received_chars"] == min(len(text), ((a["at"] + step - 1)//step)*step),
                "wrong arrival position")
    return [{k: v for k, v in a.items() if k not in {"received_chars", "event", "elapsed_ns", "received_ns"}}
            for a in alerts]


def measure(r, raw):
    require(sha(raw) == r["response_sha256"], "response hash")
    obj = json.loads(raw)
    tokens = int(r["generated_tokens"] or 0)
    text = ""
    alerts = []
    if r["outcome"] == "http_error":
        require("error" in obj and tokens == 0 and r["finish"] == "-", "unexpected HTTP error")
    else:
        choice, = obj["choices"]
        text = choice["message"]["content"]
        require(isinstance(text, str) and choice["finish_reason"] == r["finish"]
                and obj["usage"]["completion_tokens"] == tokens, "response metadata")
        list(observe([{"choices": [{"delta": {"content": text}}]}], alerts.append, relations=True))
        for step in SIZES:
            require(transmit(text, r["finish"], obj["usage"], step) == alerts, "chunk-dependent alert")
    terminal = repeat(text)
    require(terminal == period(text), "terminal check")
    capped = tokens == 4096
    if capped:
        require(r["outcome"] == "truncated" and terminal == int(r["repeat_period_at_limit"]), "cap")
    out = {k: r[k] for k in ("attempt", "model", "frame", "stage", "outcome", "response_sha256")}
    out.update(tokens=tokens, chars=len(text), cap_period=terminal if capped else 0)
    label = {v["minimum"]: v["at"] for v in alerts if v["kind"] == "label"}
    strong_edges = [v["at"] for v in alerts if v["kind"] == "edge" and v["minimum_text"] == 3072]
    out.update(label512=label.get(512, 0), label3072=label.get(3072, 0), edge=min(strong_edges, default=0))
    out["strong"] = min((i for i in [out["label3072"], out["edge"]] if i), default=0)
    return out


def source(download):
    for number, (model, count, size, digest) in PIN.items():
        info, calls = rows(RUN, number)
        name = "fs-v1-ego-ego_f050810aa8ba-k2-" + model + ".zip"
        require(len(calls) == count and info["name"] == name
                and info["bytes"] == size and info["sha256"] == digest, "archive receipt")
        path = WORK/RUN/"remote"/name
        if path.is_file():
            data = path.read_bytes()
        elif download:
            with urlopen(BASE + name, timeout=90) as f:
                data = f.read(size+1)
        else:
            raise FileNotFoundError(f"{name} missing; --download reads the release in memory")
        require(len(data) == size and sha(data) == digest, "archive mismatch")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for row in calls:
                key = row["attempt"]
                require(row["model"] == model and re.fullmatch(r"[a-f0-9]{32}", key), "identity")
                yield row, z.read(f"raw/{key[:2]}/{key}/response.bin")


def replay(download):
    for r, raw in source(download):
        yield measure(r, raw)


def summary(records):
    require(Counter(r["model"] for r in records) == {m: n for m, n, *_ in PIN.values()}, "coverage")
    require(len({r["attempt"] for r in records}) == len(records), "duplicate request")
    groups = {m: [r for r in records if r["model"] == m] for m in ("Q", "G")}
    q, g = [list(dict.fromkeys(r["frame"] for r in groups[model])) for model in ("Q", "G")]
    require(len(q) == 82 and len(g) == 26 and q[:26] == g, "expected a matched 26-frame prefix")
    groups["Q26"] = [r for r in groups["Q"] if r["frame"] in g]
    for sample, part in groups.items():
        subsets = {
            "all": part,
            "cap_periodic": [r for r in part if int(r["cap_period"])],
            "cap_all": [r for r in part if int(r["tokens"]) == 4096],
            "ok": [r for r in part if r["outcome"] == "ok"],
            "other": [r for r in part if r["outcome"] != "ok" and int(r["tokens"]) != 4096],
        }
        for group, rr in subsets.items():
            for rule in RULES:
                flagged = [r for r in rr if int(r[rule])]
                early = [r for r in flagged if int(r[rule]) < int(r["chars"])]
                left = [100*(1-int(r[rule])/int(r["chars"])) for r in early]
                entry = dict(sample=sample, group=group, rule=rule, requests=len(rr),
                             frames=len(set(r["frame"] for r in rr)), flags=len(flagged),
                             flagged_frames=len(set(r["frame"] for r in flagged)), early=len(early),
                             missed=len(rr)-len(early),
                             median_at=median(int(r[rule]) for r in early) if early else "-",
                             median_left_pct=round(median(left), 3) if left else "-")
                for step in SIZES:
                    entry["early_sse_"+str(step)] = sum(((int(r[rule])+step-1)//step)*step < int(r["chars"])
                                                       for r in early)
                yield entry


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--download", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    dest = HERE/"ego.tsv.gz"
    report = HERE/"ego-summary.tsv"
    if args.offline or args.download:
        source = tsv(list(replay(args.download)))
        if args.write:
            put(dest, source, compress=True)
        require(gzip.decompress(dest.read_bytes()) == source, "per-attempt record mismatch")
    else:
        require(not args.write, "need original replies")
        source = gzip.decompress(dest.read_bytes())
    totals = list(summary(table(source)))
    if args.write:
        put(report, tsv(totals))
    require(report.read_bytes() == tsv(totals), "different summary")
    print(tsv([r for r in totals if r["rule"] == "strong"]).decode().strip())
