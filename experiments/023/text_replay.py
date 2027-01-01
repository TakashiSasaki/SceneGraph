"""Separate, post-hoc evaluation of the optional scene text monitor."""
import argparse
from collections import Counter
import gzip
import io
import json
import re
from urllib.request import urlopen
import zipfile

from ego_replay import source
from label_watch import observe
from replay import HERE, WORK, put, require, rows, sha, table, tsv

TUM = "sg018-stage-tum-20261231-a2"
NAME = "fs-v1-tum-freiburg1_desk-equal-Q.zip"
DIGEST = "6906e21082b93cbc1b9ca3ec8e2845e6de1e6e541c993a5bd73aa42907e174a6"
SIZE = 6493471
URL = "https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-018-stage-tum-20261231-a2/" + NAME


def inputs(download):
    previous = table(gzip.decompress((HERE/"ego.tsv.gz").read_bytes()))
    for (r, raw), old in zip(source(download), previous, strict=True):
        require(r["attempt"] == old["attempt"] and r["response_sha256"] == old["response_sha256"],
                "different EgoViz response")
        yield "ego-"+r["model"], r, raw, old
    info, calls = rows(TUM, 1531)
    require(info["name"] == NAME and info["bytes"] == SIZE and info["sha256"] == DIGEST, "receipt")
    path = WORK/TUM/"remote"/NAME
    if path.is_file():
        data = path.read_bytes()
    elif download:
        with urlopen(URL, timeout=90) as f:
            data = f.read(SIZE+1)
    else:
        raise FileNotFoundError(f"{NAME} missing; --download reads the release in memory")
    require(len(data) == SIZE and sha(data) == DIGEST, "TUM archive")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for r in calls:
            key = r["attempt"]
            require(r["model"] == "Q" and re.fullmatch(r"[a-f0-9]{32}", key), "TUM identity")
            yield "tum-Q", r, z.read(f"raw/{key[:2]}/{key}/response.bin"), None


def measure(sample, r, raw, old):
    require(sha(raw) == r["response_sha256"], "HTTP response hash")
    obj = json.loads(raw)
    tokens = int(r["generated_tokens"] or 0)
    text = ""
    if r["outcome"] == "http_error":
        require("error" in obj and not tokens, "HTTP error")
    else:
        choice, = obj["choices"]
        text = choice["message"]["content"]
        require(choice["finish_reason"] == r["finish"] and obj["usage"]["completion_tokens"] == tokens,
                "metadata")
    events = [{"choices": [{"delta": {"content": text[i:i+37]}}]} for i in range(0, len(text), 37)]
    a, b = [], []
    require(list(observe(events, a.append, relations=True)) == events, "original pass-through")
    require(list(observe(events, b.append, relations=True, scene_text=True)) == events, "pass-through")
    require(a == [h for h in b if h["kind"] != "text"], "original alert changed")
    strong = min((h["at"] for h in a if h.get("minimum") == 3072 or h.get("minimum_text") == 3072),
                 default=0)
    if old is not None:
        require(strong == int(old["strong"]) and int(old["chars"]) == len(text), "baseline change")
    extra = {h["minimum"]: h for h in b if h["kind"] == "text"}
    values = {key: r[key] for key in ("attempt", "frame", "stage", "outcome", "response_sha256")}
    values.update(sample=sample, tokens=tokens, chars=len(text), strong=strong)
    for threshold in (512, 3072):
        h = extra.get(threshold, {})
        values[f"text{threshold}"] = h.get("at", 0)
        values[f"period{threshold}"] = h.get("period", 0)
    values["combined"] = min((pos for pos in [strong, values["text3072"]] if pos), default=0)
    return values


def report(data):
    require(len(data) == len(set(r["attempt"] for r in data)), "duplicates")
    require(Counter(r["sample"] for r in data) == {"ego-Q": 2362, "ego-G": 985, "tum-Q": 1010}, "coverage")
    for sample, frames in [("ego-Q", 82), ("ego-G", 26), ("tum-Q", 61)]:
        group = [r for r in data if r["sample"] == sample]
        require(len(set(r["frame"] for r in group)) == frames, "images")
        for name, subset in [
            ("cap", [r for r in group if int(r["tokens"]) == 4096]),
            ("ok", [r for r in group if r["outcome"] == "ok"]),
            ("other", [r for r in group if int(r["tokens"]) != 4096 and r["outcome"] != "ok"]),
        ]:
            out = dict(sample=sample, group=name, requests=len(subset))
            for rule in ("text512", "text3072", "strong", "combined"):
                alarms = [r for r in subset if int(r[rule])]
                out[rule+"_flags"] = len(alarms)
                out[rule+"_early"] = sum(int(r[rule]) < int(r["chars"]) for r in alarms)
            yield out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--download", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target, summary = HERE/"text.tsv.gz", HERE/"text-summary.tsv"
    if args.offline or args.download:
        raw = tsv([measure(*row) for row in inputs(args.download)])
        if args.write:
            put(target, raw, compress=True)
        require(raw == gzip.decompress(target.read_bytes()), "different warnings")
    else:
        require(not args.write, "original responses required")
        raw = gzip.decompress(target.read_bytes())
    result = tsv(list(report(table(raw))))
    if args.write:
        put(summary, result)
    require(result == summary.read_bytes(), "different totals")
    print(result.decode().strip())
