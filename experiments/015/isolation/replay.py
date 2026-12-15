"""Read-only semantic replay of experiment 015 core. No Journal, server or model."""
import argparse
import base64
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP / "coverage_plan"), str(EXP)]
import numpy as np
from PIL import Image

from audit import Trial, taken, require, RESULTS
from sg_log import ROOT, read, digest, packed, sha
import graphs as g
import vision as v
import detector as d


def same(actual, expected, where):
    require(packed(actual) == packed(expected), "mismatch " + where)


def validate_recipe(tr):
    require(not tr.drift, "manifest code changed " + str(tr.drift))
    same([x for x in tr.cfg["conditions"] if x["scope"] == "core"],
         [dict(x, scope="core", replicate=0) for x in g.FIXED], "conditions")
    require(len(g.FIXED) == 36 and sum(c["solo_method"] != "-" for c in g.FIXED) == 14,
            "unexpected condition set")
    for w in v.WEIGHTS:
        p = Path(w["path"])
        same(tr.cfg["weights"][p.parent.name + "/" + p.name], w["expected"], "model manifest")
    for w in read(d.ASSETS)["files"]:
        same(tr.cfg["weights"]["grounding-dino-tiny/" + w["name"]], w["sha256"], "D manifest")
    needed = set()
    for t in tr.tasks.values():
        if t["state"] not in RESULTS:
            continue
        k = t["task_id"]
        if k.startswith("link/"):
            needed.add("links" + k.split("/")[1])
        if k.startswith("graph/"):
            needed.add("assemble")
        if k.startswith(("Q/", "G/")):
            needed.add(k[0])
        if k.startswith("D00/"):
            needed.add("D")
    found = set()
    for event in taken(tr.path / "checks.jsonl"):
        stage = event["stage"]
        name = "D" if stage == "DX" else stage
        if event["event"] != "start" or name not in needed:
            continue
        files = ["run_core.py"]
        if name == "D":
            files.append("run_detector.py")
        if name in ("linksQ", "linksG", "assemble"):
            files.append("graphs.py")
        for f in files:
            require(event["files"][f] == sha(tr.path / "recipe" / stage / f) == sha(EXP / f),
                    "recipe changed " + stage + "/" + f)
        found.add(name)
    require(found == needed, "missing recipes " + str(needed - found))


def payload_sha(spec, image):
    msg = []
    if image is not None:
        url = "data:image/jpeg;base64," + base64.b64encode(image).decode()
        msg.append({"type": "image_url", "image_url": {"url": url}})
    msg.append({"type": "text", "text": spec["prompt"]})
    body = dict(model="local", messages=[dict(role="user", content=msg)], **spec["settings"])
    if spec["schema"]:
        body["response_format"] = dict(type="json_schema",
                                       json_schema=dict(name="scene", schema=spec["schema"]))
    return digest(body)


def check_server(model, name, cmd, props, path):
    require(re.fullmatch(model + "-[a-f0-9]{12}", name), "unexpected server " + name)
    idx = 0 if model == "Q" else 2
    weights, projection = [w["path"] for w in v.WEIGHTS[idx:idx+2]]
    require(cmd.count("-m") == cmd.count("--mmproj") == 1, "server flags " + name)
    same(cmd[:5], [str(v.BINARY), "-m", weights, "--mmproj", projection], "server weights " + name)
    same(props["model_path"], weights, "server props " + name)
    same(path, weights, "response model " + name)


def check_vlm(tid, stage, spec, image, result, files, raw):
    same(result["payload_sha256"], payload_sha(spec, image), "sent payload " + tid)
    if stage == "P":
        require(files["crop.jpg"].read_bytes() == image, "changed crop " + tid)
    else:
        require("crop.jpg" not in files, "unexpected crop " + tid)
    item = raw["choices"][0]
    content = item["message"]["content"]
    same(result["text"], content, "response text " + tid)
    require(item["finish_reason"] == result["finish_reason"] == "stop"
            and result["http_status"] == 200, "unsuccessful response " + tid)
    if spec["schema"]:
        data = json.loads(content)
        same(result["data"], data, "response JSON " + tid)
        if stage in ("objects", "joint"):
            same(result["nodes"], v.normalize(spec["model"], data, stage == "joint"),
                 "normalized candidates " + tid)


def check_query(tid, spec, answer, path, size):
    with np.load(path, allow_pickle=False) as z:
        for k in ("query", "image_sha256"):
            same(answer[k], spec[k], "D answer " + k + " " + tid)
            same(z[k].item(), spec[k], "D array " + k + " " + tid)
        same(z["image_size_wh"].tolist(), list(size), "D dimensions " + tid)
        same([answer["width"], answer["height"]], list(size), "D output dimensions " + tid)
        for k in ("input_ids", "offset_mapping"):
            same(answer[k], z[k].tolist(), "D tokens " + tid)
        p = z["pred_boxes"].astype(float)
        x, y, w, h = p.T
        boxes = np.stack((x-w/2, y-h/2, x+w/2, y+h/2), axis=1) * (list(size) * 2)
        score = 1 / (1 + np.exp(-np.clip(z["logits"].max(axis=1).astype(float), -80, 80)))
        expected = np.flatnonzero(score > .20).tolist()
        same([r["index"] for r in answer["rows"]], expected, "D row list " + tid)
        for r in answer["rows"]:
            i = r["index"]
            require(np.allclose(boxes[i], r["xyxy"], rtol=0, atol=.001) and
                    abs(score[i] - r["score"]) < 1e-6, "D coordinates or scores " + tid)


def check_pool(ident, values, name, nodes):
    """Check candidate identity directly against each raw source, outside graphs.pools."""
    refs = {"OQ": "Q/objects/", "OG": "G/objects/", "JQ": "Q/joint/",
            "JG": "G/joint/", "D": "D00/"}
    parts = name.split("+")
    available = {}
    for part in parts:
        src = values.get(refs[part] + ident)
        if src is None:
            require(nodes is None, "missing source " + name)
            return
        for n in src["nodes"]:
            uid = part + "/" + n["id"]
            require(uid not in available, "duplicate original " + uid)
            available[uid] = dict(n, uid=uid, origin=part)
    kept = set()
    for n in nodes:
        uid = n["uid"]
        require(uid in available and uid not in kept, "unexpected candidate " + uid)
        same(n, available[uid], "source node " + uid)
        kept.add(uid)
    require(all(uid in kept for uid in available if uid.startswith(parts[0] + "/")),
            "lost primary candidate " + name)


def check_shown(tid, group, spec, meta, method):
    """Verify the candidate list visible to a VLM independently of the request builder."""
    by_uid = {n["uid"]: n for n in group}
    displayed = meta["display"]
    require(len(group) == len(displayed) and set(by_uid) == set(displayed.values()), "display " + tid)
    same(spec["source_scope"], sorted({n["origin"] for n in group}), "cache scope " + tid)
    visible = json.loads(spec["prompt"].split("Candidates: ", 1)[1].split("\nDescription: ", 1)[0])
    same([n["id"] for n in visible], list(displayed), "display ids " + tid)
    for n in visible:
        src = by_uid[displayed[n["id"]]]
        same(n["label"], src["label"], "visible label " + tid)
        if method != "P":
            same(n["bbox"], src["bbox"], "visible box " + tid)


def trace(tr, root, seen, ident, models):
    """Include execution parents and logical dependencies, with cycle detection."""
    done, stack = set(), set()

    def visit(t):
        if t in done:
            return
        require(t not in stack, "cycle " + t)
        require(t in seen, "unreplayed producer " + t)
        require(tr.tasks[t]["unit_id"] == ident, "other image " + t)
        require(t not in tr.models or tr.models[t] in models, "other model " + t)
        stack.add(t)
        for parent in tr.parents.get(t, ()):
            visit(parent)
        stack.remove(t)
        done.add(t)
    visit(root)
    return sorted(done)


class Replay:
    def __init__(self, tr):
        self.tr = tr
        self.tasks = tr.tasks
        self.values = {}
        self.checked = {}
        self.servers = {}
        self.stats = Counter()
        self.rows = []

    def result(self, tid):
        # Only equality-checked values, including the replayed F graph for S7.
        return self.values.get(tid)

    def recorded(self, tid, stage, code, parents, meta, inputs):
        t = self.tasks.get(tid)
        if t is None:
            return False
        same([t["stage"], t["condition_id"], t["unit_id"], t["parent_task_ids"],
              t["meta"], t["input_artifact_ids"], t["replicate"]],
             [stage, code, self.ident, parents, meta, inputs, 0], "plan/display " + tid)
        return t["state"] in RESULTS

    def request(self, tid, spec):
        tr, t = self.tr, self.tasks[tid]
        ids = t["output_artifact_ids"]
        files = {Path(tr.art[a]["path"]).name: tr.path / tr.art[a]["path"] for a in ids}
        require(len(ids) == len(files) and ids[-1] == t["response_artifact_id"], "files " + tid)
        producer = self.tasks[t.get("reused_from", tid)]
        inputs = [self.tasks[p]["response_artifact_id"] for p in producer["parent_task_ids"]]
        same(tr.art[ids[0]]["parents"], inputs + producer["input_artifact_ids"], "physical input " + tid)
        for a in ids[1:-1]:
            same(tr.art[a]["parents"], [ids[0]], "raw artifact " + tid)
        same(tr.art[ids[-1]]["parents"], ids[:-1], "physical output " + tid)
        same(read(files["input.json"]), spec, "expected request " + tid)
        self.checked[tid] = (t["request_sha256"], t["response_artifact_id"])
        self.stats[t["stage"] + "_" + t["outcome"]] += 1
        if t["state"] == "reused":
            self.stats["reused"] += 1
        return files, read(files["output.json"])["result"] if t["outcome"] == "ok" else None

    def vlm(self, tid, stage, spec, image):
        files, result = self.request(tid, spec)
        if result is None:
            return
        name, model = result["server"], spec["model"]
        require(re.fullmatch(model + "-[a-f0-9]{12}", name), "server " + tid)
        if name not in self.servers:
            root = self.tr.path / "servers" / name
            self.servers[name] = read(root / "start.json")["cmd"], read(root / "props.json")
        raw = read(files["response.bin"])
        check_server(model, name, *self.servers[name], raw["model"])
        check_vlm(tid, stage, spec, image, result, files, raw)
        self.values[tid] = result

    def sources(self, rec, raw):
        for m in "QG":
            for s in ("objects", "joint", "description"):
                tid = f"{m}/{s}/{self.ident}"
                if self.recorded(tid, s, m + "-" + s, [], {}, self.inputs):
                    prompt, schema = (v.DESC, None) if s == "description" else v.detection(m, s == "joint")
                    self.vlm(tid, s, v.request(m, prompt, raw, schema), raw)
        base = "D00/" + self.ident
        sources = []
        with Image.open(io.BytesIO(raw)) as im:
            size = im.size
        for i, query in enumerate(d.QUERIES):
            tid = f"{base}/{i}"
            sources.append(tid)
            info = dict(query=query, path=rec["path"], image_sha256=rec["sha256"])
            if self.recorded(tid, "dino_query", "D00", [], info, []):
                spec = dict(model="Grounding DINO Tiny", query=query, image_sha256=rec["sha256"],
                            detector_format=1, weights_manifest_sha256=sha(d.ASSETS))
                files, answer = self.request(tid, spec)
                if answer is not None:
                    check_query(tid, spec, answer, files["raw.npz"], size)
                    self.values[tid] = answer
        if self.recorded(base, "dino_postprocess", "D00", sources, {}, []):
            spec = dict(condition="D00", tasks=sources, meta={},
                        responses=[self.tasks[t]["response_artifact_id"] for t in sources])
            _, answer = self.request(base, spec)
            if answer is not None:
                expected = d.baseline([self.values[t] for t in sources])
                same(answer, expected, "D00 baseline " + base)
                self.values[base] = expected

    def links(self, ps, raw):
        planned = {}
        for c in sorted(g.FIXED, key=lambda x: len(x["models"])):
            m, method, name = c["relation_model"], c["method"], c["nodes"]
            for tid, group in g.jobs(c, self.ident, ps[name]):
                # Repeated logical consumers may share a request, never different candidates.
                if tid in planned:
                    same(planned[tid], group, "shared group " + tid)
                    continue
                planned[tid] = group
                if tid not in self.tasks:
                    continue
                owners = sorted({n["origin"] for n in group})
                parents = g.source_ids("+".join(owners) if method == "P" else name, self.ident)
                description = None
                if method == "text":
                    parents.append(m + "/description/" + self.ident)
                    if self.result(parents[-1]) is None:
                        require(self.tasks[tid]["state"] == "upstream_failed", "description missing " + tid)
                        continue
                    description = self.values[parents[-1]]["text"]
                spec, image, meta = g.scoped_request(m, self.ident, raw, group, method, description)
                check_shown(tid, group, spec, meta, method)
                if self.recorded(tid, method, c["condition_id"], parents, meta, self.inputs):
                    self.vlm(tid, method, spec, image)
        unexpected = [k for k, t in self.tasks.items() if k.startswith("link/")
                      and t["unit_id"] == self.ident and k not in planned]
        require(not unexpected, "unexpected link " + str(unexpected[:1]))
        return planned

    def graph(self, ps, c):
        code, name, method = c["condition_id"], c["nodes"], c["method"]
        tid = "graph/" + code + "/" + self.ident
        recorded = self.recorded(tid, "graph", code, [], dict(nodes=name, method=method), self.inputs)
        t = self.tasks.get(tid, {})
        ns = ps[name]
        links = [k for k, _ in g.jobs(c, self.ident, ns)]
        row = dict(image=self.ident, condition=code, solo=c["solo_method"], allowed=c["models"],
                   candidates="?" if ns is None else len(ns), direct_links=len(links) if ns is not None else "?",
                   direct_checked=sum(k in self.checked for k in links), state=t.get("state", "unplanned"),
                   models="", tasks="", vlm="", reused="", edges="", verification="", trace_sha256="", graph_sha256="")
        self.rows.append(row)
        if not recorded:
            return
        parents, expected = g.summarize(self, c, self.ident, ps)
        require(expected is not None and all(k in self.checked for k in parents), "missing data " + tid)
        deps = [g.dependency(self, p) for p in parents]
        _, output = self.request(tid, dict(condition=c, dependencies=deps))
        require(t["state"] == "finished" and not t["cacheable"], "graph cache " + tid)
        if output is None:
            row["state"] = t["outcome"]
            return
        same(output, expected, "assembled graph " + tid)
        self.values[tid] = expected
        allowed = set(c["models"].split("+"))
        ancestors = trace(self.tr, tid, self.checked, self.ident, allowed)
        actual = {self.tr.models[k] for k in ancestors if k in self.tr.models}
        require(len(ns) < 2 or actual == allowed, "missing producer " + tid)
        require(all(n["origin"] in name.split("+") for n in output["nodes"]), "unexpected source " + tid)
        # Check edge evidence across the verification graph as well as the direct links.
        for edge in output["edges"]:
            for key in ("task_id", "verification_task_id"):
                if key in edge:
                    src = edge[key]
                    require(src in ancestors, "unlinked edge " + tid)
                    if self.tasks[src]["stage"] == "joint":
                        shown = {n["uid"] for n in ns}
                    else:
                        shown = set(self.tasks[src]["meta"]["display"].values())
                    require({edge["subject_id"], edge["object_id"]} <= shown, "unseen endpoint " + tid)
        missing = [k for k in ancestors if self.tasks[k].get("outcome") != "ok"]
        row.update(state="matched_partial" if missing else "matched", models="+".join(sorted(actual)),
                   tasks=len(ancestors), vlm=sum(self.tr.models.get(k) in ("Q", "G") for k in ancestors),
                   reused=sum(self.tasks[k]["state"] == "reused" for k in ancestors),
                   edges=len(output["edges"]), verification=len(output["verification"]),
                   trace_sha256=digest([(k, self.checked[k]) for k in ancestors]), graph_sha256=digest(output))

    def run(self):
        validate_recipe(self.tr)
        for rec in self.tr.cfg["sources"]:
            self.ident = rec["id"]
            self.inputs = [rec["sha256"]]
            raw = (ROOT / rec["path"]).read_bytes()
            same(digest(raw), rec["sha256"], "source " + self.ident)
            self.sources(rec, raw)
            ps = g.pools(self, self.ident)
            for name, nodes in ps.items():
                check_pool(self.ident, self.values, name, nodes)
            planned = self.links(ps, raw)
            if all(ps[k] is not None for k in ("OQ", "OG", "JQ", "JG", "D")):
                self.stats["links_expected_unique"] += len(planned)
            else:
                self.stats["unknown_pools"] += 1
            for c in sorted(g.FIXED, key=lambda x: x["method"] == "verify"):
                self.graph(ps, c)
        core = ("graph/", "link/", "D00/", "Q/", "G/")
        for k, t in self.tasks.items():
            if k.startswith(core) and t["state"] in RESULTS:
                require(k in self.checked, "unaudited output " + k)
        counts = {}
        for title, pick in (("solo", True), ("combined", False)):
            counts[title] = dict(Counter(r["state"] for r in self.rows if (r["solo"] != "-") == pick))
        summary = dict(run=self.tr.path.name, fingerprint=self.tr.fp, events=self.tr.seq,
                       image_count=len(self.tr.cfg["sources"]), states=counts, checked=dict(self.stats),
                       servers=sorted(self.servers), graph_count=len(self.rows),
                       unique_checked=len(self.checked), evidence_sha256=digest(self.checked),
                       graphs_code_sha256=sha(EXP / "graphs.py"))
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=self.rows[0], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(self.rows)
        return {"conditions.tsv": out.getvalue().encode(),
                "summary.json": (json.dumps(summary, sort_keys=True, indent=2) + "\n").encode()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", choices=["smoke-v1", "dev8-v1", "dev40-v1"])
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="write a new immutable event snapshot")
    mode.add_argument("--check", action="store_true", help="compare the current event snapshot")
    args = cli.parse_args()
    tr = Trial(EXP / "runs" / args.run)
    files = Replay(tr).run()
    dest = HERE / "reports" / (args.run + "-" + str(tr.seq))
    if args.save:
        dest.mkdir(parents=True, exist_ok=False)
        for filename, body in files.items():
            with (dest / filename).open("xb") as f:
                f.write(body)
    if args.check:
        for filename, body in files.items():
            require((dest / filename).read_bytes() == body, "report changed " + filename)
    print(files["summary.json"].decode())


if __name__ == "__main__":
    main()
