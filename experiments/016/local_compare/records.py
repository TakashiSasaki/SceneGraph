"""Read-only validation for archived 016 recognition runs. Never open a parent with Journal."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import recognition as base
import staged
from recognition import ROOT, digest, packed, read, sha, stream_rows, write

FILES = ("manifest.json", "predictions.jsonl", "tasks.jsonl", "attempts.jsonl", "artifacts.jsonl")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lines(rows):
    return b"".join(packed(r) + b"\n" for r in rows)


class Archive:
    """Task -> selected attempt -> immutable evidence, for just the accessed tasks."""
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.name = self.folder.name
        self.pin = {f: sha(self.folder / f) for f in FILES}
        man = read(self.folder / "manifest.json")
        self.cfg = man["config"]
        self.fp = digest(self.cfg)
        require(man["run_id"] == self.name and self.fp == man["config_sha256"], "changed manifest")
        self.sources = {s["id"]: s for s in self.cfg["sources"]}
        require(len(self.sources) == len(self.cfg["sources"]) > 0, "missing or duplicate source")
        self.tasks = {}
        for i, row in enumerate(self.rows("tasks"), 1):
            require(row["event_seq"] == i and row["config_sha256"] == self.fp, "broken task log")
            self.tasks[row["task_id"]] = row
        self.ends = {r["attempt_id"]: r for r in self.rows("attempts") if r["event"] == "end"}
        self.art = {r["artifact_id"]: r for r in self.rows("artifacts")}
        self.pred = {}
        for r in self.rows("predictions"):
            tid = r["task_id"]
            require(tid == r["condition"] + "/" + r["id"] and tid not in self.pred, "duplicate/wrong row " + tid)
            self.pred[tid] = r
        self.verified = {}

    def rows(self, name):
        path = self.folder / (name + ".jsonl")
        with path.open("rb") as f:
            f.seek(-1, 2)
            require(f.read() == b"\n", "unfinished " + name)
        for row in stream_rows(path):
            require(row["run_id"] == self.name, "foreign row in " + name)
            yield row

    def check_pin(self):
        require(self.pin == {f: sha(self.folder / f) for f in FILES}, "source run changed during read")

    def raw(self, ident):
        src = self.sources[ident]
        file = (ROOT / src["path"]).resolve()
        require(file.is_relative_to(ROOT), "outside workspace")
        data = file.read_bytes()
        require(digest(data) == src["sha256"], "image changed " + ident)
        return data

    def evidence(self, tid):
        if tid in self.verified:
            return self.verified[tid]
        t = self.tasks[tid]
        require(t["state"] in ("finished", "reused"), "no selected attempt " + tid)
        producer = t.get("reused_from", tid)
        aid = t["selected_attempt_id"]
        end = self.ends[aid]
        require(end["task_id"] == producer and all(t[k] == end[k] for k in
                ("outcome", "response_artifact_id", "output_artifact_ids", "request_sha256")), "wrong attempt " + tid)
        hashes = {}
        for key in t["output_artifact_ids"]:
            a = self.art[key]
            path = (self.folder / a["path"]).resolve()
            require(a["attempt_id"] == aid and a["task_id"] == producer
                    and path.parent == self.folder / "raw" / aid[:2] / aid
                    and digest([aid, a["path"]]) == key and sha(path) == a["sha256"], "bad artifact " + tid)
            hashes[path.name] = a["sha256"]
        ref = self.art[t["response_artifact_id"]]["path"]
        file = self.folder / ref
        require(file.name == "output.json" and {"output.json", "input.json"} <= hashes.keys(), "missing raw " + tid)
        req, ans = read(file.parent / "input.json"), read(file)
        require(ans["request_sha256"] == digest([self.fp, req]) == t["request_sha256"]
                and ans["outcome"] == t["outcome"], "broken request " + tid)
        payload = ans["result"] or {}
        for k, f in (("response_sha256", "response.bin"), ("raw_sha256", "raw.npz")):
            if k in payload:
                require(hashes.get(f) == payload[k], "missing/changed " + f)
        if "data" in payload and "response_sha256" in payload:
            content = read(file.parent / "response.bin")["choices"][0]["message"]["content"]
            require(payload["data"] == json.loads(content), "response decode mismatch " + tid)
        ev = (req, payload, ref, ans["duration_s"])
        self.verified[tid] = ev
        return ev

    def row(self, tid):
        require(tid in self.pred, "not yet exported " + tid)
        r, t = self.pred[tid], self.tasks[tid]
        s = self.sources[r["id"]]
        require(all(s[k] == r[k] for k in ("clip_id", "frame_id", "sha256", "t_ms", "time_s"))
                and r["outcome"] == t.get("outcome", t["state"]), "wrong source/outcome " + tid)
        if t["state"] == "upstream_failed":
            require(not r["source_ref"] and not r["nodes"] and not r["edges"], "failed row contains results")
        else:
            req, result, ref, _ = self.evidence(tid)
            used = result if r["outcome"] == "ok" else {}
            require(r["source_ref"] == ref and all(r[k] == used.get(k, []) for k in ("nodes", "edges")),
                    "prediction does not match raw " + tid)
        return r


class Source(Archive):
    def __init__(self, name):
        super().__init__(staged.run_path(name))
        man = read(self.folder / "manifest.json")
        require(man["split"] == "development" and self.cfg["queries"] == base.VOCAB,
                "requires recognition.py development sources")
        self.checked_parents = set()

    def verify_parent(self, tid, raw):
        r = self.row(tid)
        if tid in self.checked_parents or r["outcome"] != "ok":
            return r
        req, out, _, _ = self.evidence(tid)
        if r["condition"] == "R2-D":
            parents = self.tasks[tid]["parent_task_ids"]
            require(parents == [f"D/{r['id']}/{i}" for i in range(len(base.VOCAB))], "wrong D sequence")
            detections = []
            for p, q in zip(parents, base.VOCAB, strict=True):
                result = self.evidence(p)[1]
                require(result["query"] == q and result["image_sha256"] == r["sha256"]
                        and result.get("raw_sha256"), "D source mismatch")
                detections.append(result)
            nodes, trace = base.detector_nodes(detections)
            require((nodes, trace) == (r["nodes"], out["trace"]), "D postprocess mismatch")
        else:
            model = r["condition"][-1]
            require(out.get("response_sha256") and req == base.graph_request(model, raw), "R1 prompt mismatch")
            decoded = base.decode(model, out["data"])
            require(all(decoded[k] == out[k] for k in decoded), "R1 decode mismatch")
        self.checked_parents.add(tid)
        return r

    def pool(self, condition, ident, raw):
        """Recreate the EXACT order and ID space of a previous global request, including suppressed boxes."""
        tid = condition + "/" + ident
        row = self.row(tid)
        names = base.upstream(condition)
        parents = [name + "/" + ident for name in names]
        require(parents == self.tasks[tid]["parent_task_ids"] and digest(raw) == row["sha256"], "parent scope " + tid)
        rows = [self.verify_parent(t, raw) for t in parents]
        missing = {r["condition"]: r["outcome"] for r in rows if r["outcome"] != "ok"}
        require(bool(missing) == (row["outcome"] == "upstream_failed"), "missing parent " + tid)
        pool, trace = ([], []) if missing else base.merge([(r["condition"], r["nodes"]) for r in rows])
        if not missing:
            req, out, _, _ = self.evidence(tid)
            goal = (dict(base.graph_request(condition[-1], raw, pool), source_scope=names, trace=trace)
                    if pool else dict(no_candidates=True, parents=parents))
            require(req == goal, "original candidate request changed " + tid)
            if pool and row["outcome"] == "ok":
                decoded = base.decode(condition[-1], out["data"], pool)
                require(out.get("response_sha256") and all(decoded[k] == out[k] for k in decoded), "decode " + tid)
        refs = {t: self.tasks[t].get("response_artifact_id") for t in [*parents, tid]}
        return dict(nodes=pool, trace=trace, parents=parents, missing=missing, source_task=tid,
                    source_outcome=row["outcome"], source_refs=refs, pool_sha256=digest(pool))
