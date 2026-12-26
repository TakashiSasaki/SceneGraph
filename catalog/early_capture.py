"""Make a per-record index for experiments 001-014, including legacy formats.

Only the optional capture command opens all original files. Ordinary catalog
builds compare the recorded Git object IDs and use the compact local receipt.
"""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath as P
import re

HERE = Path(__file__).resolve().parent
DATA = HERE / "src/early_records.tsv.gz"
ORIGINAL = HERE / "src/early_sources.tsv.gz"
FAMILIES = {f"{i:03}" for i in range(1, 15)}
BASE = "experiments/014/"
NAMES = {"qwen": "Qwen3-VL 4B", "gemma": "Gemma 4 E4B", "dino": "Grounding DINO",
         "reltr": "RelTR", "pgsg": "PGSG", "qwen4": "Qwen4 35B Q2_K"}
COLUMNS = (
    "series", "batch", "model", "mode", "purpose", "image_id", "image_sha256",
    "unit", "group", "candidate", "input_sha256", "status", "finish", "max_tokens",
    "prompt_tokens", "completion_tokens", "time_kind", "seconds", "nodes", "edges",
    "raw_id", "swap", "direction", "answer", "part", "item", "request", "response", "parent_record", "parent_hash", "line_endings",
    "path", "git_blob",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_mode(data, expected):
    if sha(data) == expected:
        return "exact"
    lf = data.replace(b"\r\n", b"\n")
    if sha(lf.replace(b"\n", b"\r\n")) == expected:
        return "crlf"
    if sha(lf) == expected:
        return "lf"
    raise ValueError("source hash differs even with line ending normalization")


def text_rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf8")), delimiter="\t"))


def select(files):
    result = set()
    for name in files:
        p = P(name)
        parts = p.parts
        if parts[0] != "experiments" or parts[1] not in FAMILIES or len(parts) < 3:
            continue
        s, group = parts[1:3]
        if s == "001":
            if group == "images" and p.suffix in {".jpg", ".png"}:
                result.add(name)
            elif group == "results" and p.suffix in {".json", ".jsonl"}:
                result.add(name)
        elif s == "002":
            if p.name in ("result.json", "runs.json"):
                result.add(name)
        elif group.startswith("runs") and (
                p.suffix == ".json" or p.name.endswith("response.txt")):
            result.add(name)
        elif len(parts) == 3 and re.fullmatch(r"(images|groups(-oracle-random)?|pairs)\.jsonl", p.name):
            result.add(name)
    return result


def amount(x):
    return len(x) if isinstance(x, list) else "-"


def values(x):
    for key in ("seconds", "wall_seconds", "elapsed_seconds", "elapsed_seconds_e2e",
                "inference_seconds", "measured_seconds", "measured_forward_seconds",
                "measured_inference_seconds", "timings_seconds"):
        val = x.get(key)
        if val is not None:
            if isinstance(val, list):
                # Preserve repetitions. No mean of warmup and timed calls.
                return key, "|".join(map(str, val))
            return key, val
    return "-", "-"


def read_examples(arr):
    for line in arr.splitlines():
        yield json.loads(line)


class Collector:
    def __init__(self, files, blobs):
        self.files = files
        self.b = blobs
        self.records = []
        self.pictures = {}
        self.id_alias = {}
        self.ids = {}
        for name, data in blobs.items():
            if name.startswith("experiments/001/images/"):
                self.id_alias[sha(data)] = P(name).stem
        for name, data in blobs.items():
            if name.startswith("experiments/001/results/qwen-") and name.endswith("/runs.jsonl"):
                for x in read_examples(data):
                    if "image_sha256" in x:
                        self.id_alias[x["image_sha256"]] = x["image_id"]
                        self.ids[x["image_id"]] = x["image_sha256"]
        require(len(self.ids) == 36 and len(set(self.ids.values())) == 34, "001 source set")
        for r in read_examples(blobs["experiments/003/images.jsonl"]):
            self.pictures[r["id"]] = r["sha256"]
        require(len(self.pictures) == 40 and len(set(self.pictures.values())) == 40, "image inventory")
        require({r["id"]: r["sha256"] for r in read_examples(blobs["experiments/004/images.jsonl"])}
                == self.pictures, "004 image set changed")
        self.pairs = {r["key"]:r for r in read_examples(blobs[BASE+"pairs.jsonl"])}
        require(len(self.pairs) == 1102, "014 candidate pairs")
        self.raw_hashes = {p:sha(d) for p,d in self.b.items() if p.startswith(BASE+"runs/")}

    @lru_cache(maxsize=12)
    def groups(self, path):
        return list(read_examples(self.b[path]))

    def add(self, path, batch, model, mode, purpose, image, orig, payload, x, **more):
        t, elapsed = values(x)
        graph = x.get("graph") or x.get("normalized") or x
        usage = more.pop("usage", None) or x.get("usage") or {}
        fields = dict(series=path.split("/")[1], batch=batch, model=model, mode=mode,
                      purpose=purpose, image_id=image, image_sha256=orig, input_sha256=payload,
                      status=x.get("status") or ("exit="+str(x["exit_code"]) if "exit_code" in x else "recorded"),
                      finish=x.get("finish_reason") or "-", prompt_tokens=usage.get("prompt_tokens"),
                      completion_tokens=usage.get("completion_tokens"), time_kind=t, seconds=elapsed,
                      nodes=amount(graph.get("nodes")), edges=amount(graph.get("edges", graph.get("triples"))),
                      path=path, git_blob=self.files[path]["git_blob"])
        if path.startswith("experiments/001/"):
            require(self.ids[image] == orig, "source identity " + image)
        fields.update(raw_id=x.get("image_id", image), swap=x.get("swap"),
                      direction=x.get("direction", x.get("reverse")),
                      answer=x.get("answer") if path.startswith(("experiments/009/", "experiments/010/"))
                      and isinstance(x.get("answer"), str) and len(x["answer"]) <= 15 else "-")
        fields.update(more)
        require(fields.keys() <= set(COLUMNS), "bad fields")
        row = {k:str(fields[k]) if fields.get(k) not in (None, "") else "-" for k in COLUMNS}
        for k in ("request","response","parent_record"):
            require(row[k] == "-" or row[k] in self.files, k+" "+row[k])
        for k in ("input_sha256", "image_sha256", "parent_hash"):
            require(row[k] == "-" or re.fullmatch("[0-9a-f]{64}", row[k]), row[k])
        require(all(not any(c in v for c in "\t\r\n") for v in row.values()), path)
        self.records.append(row)

    def first(self, path, p):
        d = p.parent.name
        if p.name == "runs.jsonl":
            for i, x in enumerate(read_examples(self.b[path]), 1):
                image, m = x.get("image_id") or x["id"], d.split("-")[1].upper()
                raw = str(p.with_name(x["log"]))
                if "conditioned" in d:
                    q = str(p.with_name(image+"-input.json"))
                    req = json.loads(self.b[q])
                    require(req["image_id"] == image and not req["ground_truth_relation_supplied"], q)
                    src, payload = req["source_sha256"], req["marked_image_sha256"]
                    mode = "conditioned"
                else:
                    q, mode = "-", "direct"
                    src = payload = x["image_sha256"]
                self.add(path, d, "Qwen3-VL "+m, mode, "probe" if mode=="conditioned" else "main",
                         image, src, payload, x, unit="image", part="jsonl", item=i, response=raw, request=q)
        elif p.name in ("results.jsonl","dino-synthetic.jsonl"):
            for i, x in enumerate(read_examples(self.b[path]), 1):
                self.add(path, d if d != "results" else p.stem, NAMES["dino"], "detect",
                         "probe" if d == "results" else "main", x["image_id"], x["image_sha256"],
                         x["image_sha256"], x, part="jsonl", item=i, unit="image")
        elif d.startswith(("reltr-", "pgsg-")) and p.suffix == ".json":
            x = json.loads(self.b[path])
            if not isinstance(x, dict) or "image_id" not in x:
                return
            image = x["image_id"].removeprefix("openimages-v6-validation_").replace("coco2017_", "coco_")
            self.add(path, d, NAMES[d.split("-")[0]], "direct", "smoke" if "smoke" in d else "main",
                     image, x["image_sha256"], x["image_sha256"], x, unit="image")
        elif d == "dino-smoke" and p.name == "result.json":
            x = json.loads(self.b[path])
            self.single_smoke(path, d, x)

    def single_smoke(self, path, name, x):
        key = sha(self.b["experiments/001/images/synthetic/"+x["image"]])
        self.add(path, name, NAMES[name.split("-")[0]], "timing", "smoke", P(x["image"]).stem,
                 key, key, x, unit="image")

    def second(self, path, p):
        d = p.parent.name
        root = json.loads(self.b[path])
        if d.startswith("dino-"):
            for i, x in enumerate(root["runs"], 1):
                self.add(path, d, NAMES["dino"], "prompt", "probe", root["image_id"],
                         root["image_sha256"], root["image_sha256"], x,
                         part="runs", item=i, unit="prompt")
        else:
            for i, x in enumerate(root, 1):
                cap = x.get("max_tokens") or int(x["command"][x["command"].index("-n")+1])
                model = x["model"]
                raw = p.with_name(f"{model}-{cap}-"+("response.txt" if d == "qwen-cap-probe" else "answer.txt"))
                key = x["image_sha256"]
                self.add(path, d, "Qwen3-VL "+model.upper(), "prompt", "probe", self.id_alias[key], key, key,
                         x, part="array", item=i, unit="prompt", max_tokens=cap, response=str(raw))

    def standard(self, path, p, n, x):
        batch = "/".join(p.parts[2:-1])
        label = p.parent.name
        purpose = "smoke" if "smoke" in batch else "main"
        if p.parts[2] != "runs":
            purpose = "control"
        if label in ("dino", "reltr"):
            image = x["image_id"]
            key = self.pictures[image]
            require(key == x["image_sha256"], path)
            self.add(path, batch, NAMES[label], "detect" if label=="dino" else "direct",
                     purpose, image, key, key, x, unit="image")
            return
        token = "-" if n in (3, 4, 7) else "."
        request = str(p.with_name(p.stem+token+"request.json"))
        response = str(p.with_name(p.stem+token+"response.txt"))
        req = json.loads(self.b[request])
        key = req["image_sha256"]
        require(key == x.get("image_sha256", key), request)
        args = dict(unit="image", max_tokens=req["max_tokens"], request=request, response=response)
        # Failed HTTP requests can still have their own raw text or a reason.
        try:
            body = json.loads(self.b[response])
        except (ValueError, UnicodeError):
            require(x["status"] not in ("ok", "truncated"), response)
            body = {}
        if body.get("choices"):
            require(x.get("usage", body["usage"]) == body["usage"], response)
            finish = body["choices"][0].get("finish_reason")
            require(x.get("finish_reason", finish) == finish, response)
            args.update(usage=body["usage"], finish=finish)
        else:
            require(x["status"] != "ok", response)
        image = x.get("id")
        mode = x.get("mode", "direct")
        if n in (8,9,11,12):
            name = "groups-oracle-random" if batch=="runs-oracle-random" else "groups"
            g = x["group_index"]
            meta = self.groups(f"experiments/{n:03}/{name}.jsonl")[g]
            image = meta.get("image_id", meta.get("id"))
            require(g == req["group_index"] and image == req.get("image_id", image), request)
            crop = n in (11,12) or mode == "crop"
            require(key == (meta["crop_sha256"] if crop else meta["image_sha256"]), request)
            args.update(unit="group", group=g, candidate=meta["source"])
            if n == 9:
                mode = x["task"]
                args.update(unit="query")
            if n in (11,12):
                mode = "with-count" if n == 11 else "no-count"
        elif n == 10:
            mode = x["style"]
            args.update(unit="query", candidate=f'{x["swap"]}/{x["reverse"]}')
        elif n == 13:
            mode = "objects"
        original = self.pictures.get(image, key) if purpose == "smoke" else self.pictures[image]
        if n not in (8,11,12):
            require(req.get("source_image_sha256", key) == original, path)
        model = NAMES["qwen4" if n==7 else "gemma" if n==13 else "qwen"]
        self.add(path, batch, model, mode, purpose, image, original, key, x, **args)

    def pair(self, path, p, x):
        batch, model = p.parts[3], p.parent.name
        purpose = "smoke" if "smoke" in batch else ("main" if batch.endswith("_v2") else "earlier")
        settings = x["request_settings"]
        cap = settings["max_tokens"]
        require(cap == json.loads(self.b[BASE+"runs/"+batch+"/config.json"])["max_tokens"], path)
        body = json.loads(x["response_text"])
        require(x["http_status"] == 200 and body["choices"][0]["finish_reason"] == x["finish_reason"],
                "embedded response " + path)
        more = dict(usage=body["usage"], request=path, response=path, max_tokens=cap)
        if "mode" in x:
            mode, image = x["mode"], x["image_id"]
            require(x["image_sha256"] == self.pictures[image], path)
            more.update(unit="image")
            payload = x["image_sha256"]
        else:
            mode, info, key = p.parts[4], x["metadata"], p.stem
            image = key.partition("-")[0]
            if mode in ("describe","choice"):
                require(info["pair"] == key and self.pairs[key]["crop_sha256"] == info["crop_sha256"], path)
                more.update(unit="pair", group=key)
                payload = info["crop_sha256"]
            else:
                require(mode in ("extract_pair","extract_full"), mode)
                src = BASE + info["source"].replace("\\", "/")
                require(src in self.raw_hashes, "unpublished input " + src)
                parent = json.loads(self.b[src])
                left, model = model.split("_to_")
                require(parent["status"] == "ok" and P(src).parent.name == left, "bad input " + src)
                full = mode == "extract_full"
                require((parent.get("image_id") == key and P(src).stem == key+"-description"
                         and parent["mode"] == "description") if full else
                        (parent["metadata"]["pair"] == key and P(src).stem == key and "/describe/" in src),
                        "wrong parent unit " + path)
                more.update(unit="text-image" if full else "text-pair", candidate=NAMES[left],
                            group="-" if full else key, parent_record=src, parent_hash=info["source_sha256"],
                            line_endings=sha_mode(self.b[src], info["source_sha256"]))
                payload = "-"
        self.add(path, batch, NAMES[model], mode, purpose, image, self.pictures[image], payload, x, **more)

    def gather(self):
        for path in sorted(self.b):
            p = P(path)
            n = int(p.parts[1])
            if n == 1:
                if p.parts[2] == "results":
                    self.first(path,p)
            elif n == 2:
                self.second(path,p)
            elif (p.suffix == ".json" and not p.name.endswith("request.json")
                  and p.parts[2].startswith("runs")):
                x = json.loads(self.b[path])
                if not isinstance(x, dict) or "status" not in x:
                    continue
                if n == 14:
                    self.pair(path,p,x)
                else:
                    self.standard(path,p,n,x)
        # Raw detector timings live in a separate file in the first pilot.
        for name in ("dino", "reltr"):
            path = "experiments/001/results/"+name+"-smoke/raw.json"
            if path in self.b:
                self.single_smoke(path, name+"-smoke", json.loads(self.b[path]))
        used = {r["response"] for r in self.records}
        require(all(p in used for p in self.b if p.endswith("response.txt")), "unmatched response file")
        return sorted(self.records, key=lambda r:(r["path"], 0 if r["item"]=="-" else int(r["item"])))


def raw_table(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, list(rows[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf8")


def store(path, raw, write):
    if write:
        with path.open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
            z.write(raw)
    require(gzip.decompress(path.read_bytes()) == raw, "changed " + path.name)


def sources(files):
    return [dict(path=p, git_blob=files[p]["git_blob"]) for p in sorted(select(files))]


def main():
    import evidence
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--revision", help="default is the catalog source revision")
    cli.add_argument("--write", action="store_true", help="maintainer only, replace derived receipts")
    cli.add_argument("--fetch-sources", action="store_true", help="also fetch missing objects in a sparse clone")
    a = cli.parse_args()
    rev = a.revision or (HERE / "src/revision.txt").read_text(encoding="ascii").strip()
    sparse = evidence.partial_clone()
    files = evidence.tree(rev, sparse)
    paths = select(files)
    if sparse:
        evidence.fetch_missing(files, paths, a.fetch_sources)
    data = Collector(files, evidence.batch(files, paths)).gather()
    print("files",len(paths), "records", len(data), Counter(x["series"] for x in data))
    print("parent hashes", Counter(x["line_endings"] for x in data if x["parent_record"] != "-"))
    store(ORIGINAL, raw_table(sources(files)), a.write)
    store(DATA, raw_table(data), a.write)


if __name__ == "__main__":
    main()
