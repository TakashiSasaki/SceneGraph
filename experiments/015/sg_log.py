"""Durable per-request journal for local SceneGraph experiments."""
import contextlib
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
import traceback
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def utc():
    return datetime.now(timezone.utc).isoformat()


def packed(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else packed(data)).hexdigest()


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(data, bytes):
        data = packed(data) + b"\n"
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".partial")
    with tmp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if sha(tmp) != digest(data):
        raise IOError(f"hash mismatch: {tmp}")
    os.replace(tmp, path)


@contextlib.contextmanager
def lock(path):
    """Windows byte lock goes away when the owner exits, even on abnormal exit."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def stream_rows(path, repair=False):
    if not path.exists():
        return
    with path.open("r+b" if repair else "rb") as f:
        while True:
            start = f.tell()
            line = f.readline()
            if not line:
                return
            if not line.endswith(b"\n"):
                if repair:
                    write(path.with_suffix(f".{uuid.uuid4().hex}.fragment"), line)
                    f.truncate(start)
                return
            yield json.loads(line)


class Journal:
    def __init__(self, folder, fingerprint):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.base = dict(schema_version=1, run_id=self.folder.name)
        self.fingerprint = fingerprint
        self.seq = 0
        self.tasks, self.cache, self.tries = {}, {}, {}
        self.done = {}
        for row in stream_rows(self.folder / "tasks.jsonl", True):
            if row["event_seq"] != self.seq + 1 or row["config_sha256"] != fingerprint:
                raise ValueError("different run configuration or broken event sequence")
            self.seq += 1
            self.tasks[row["task_id"]] = row
        for row in stream_rows(self.folder / "attempts.jsonl", True):
            if row["event"] == "start":
                self.tries.setdefault(row["task_id"], []).append(row)
            else:
                self.done[row["attempt_id"]] = row
        self.artifacts = {r["artifact_id"]: r for r in stream_rows(self.folder / "artifacts.jsonl", True)}
        for r in self.tasks.values():
            if r["state"] in ("finished", "reused"):
                self.verify(r)
                if r["outcome"] == "ok" and r["state"] == "finished" and r["cacheable"]:
                    self.cache[r["request_sha256"]] = r

    def append(self, name, **fields):
        record = {**self.base, "utc": utc(), **fields}
        with (self.folder / (name + ".jsonl")).open("ab") as f:
            f.write(packed(record) + b"\n")
            f.flush()
            os.fsync(f.fileno())
        return record

    def update(self, task, state, **changes):
        self.seq += 1
        values = {k: v for k, v in task.items() if k not in ("utc", "event_seq", "state")}
        values.update(changes, state=state, event_seq=self.seq)
        row = self.append("tasks", **values)
        self.tasks[row["task_id"]] = row
        return row

    def plan(self, tid, condition, stage, unit, parents=(), inputs=(), meta=None):
        data = dict(task_id=tid, condition_id=condition, stage=stage, unit_id=unit,
                    replicate=0, parent_task_ids=list(parents), input_artifact_ids=list(inputs),
                    config_sha256=self.fingerprint, meta=meta or {})
        if tid in self.tasks:
            if any(self.tasks[tid][k] != v for k, v in data.items()):
                raise ValueError(f"planned task changed: {tid}")
            return
        self.update(data, "planned")

    def store(self, path, aid, kind, tid, parents=()):
        relative = path.relative_to(self.folder).as_posix()
        key = digest([aid, relative])
        record = dict(artifact_id=key, path=relative, kind=kind, sha256=sha(path),
                      size=path.stat().st_size, task_id=tid, attempt_id=aid, parents=list(parents))
        if key in self.artifacts:
            if any(self.artifacts[key][k] != v for k, v in record.items()):
                raise ValueError(f"changed artifact {relative}")
        else:
            self.artifacts[key] = self.append("artifacts", **record)
        return key

    def verify(self, row):
        for key in row["output_artifact_ids"]:
            art = self.artifacts[key]
            if sha(self.folder / art["path"]) != art["sha256"]:
                raise ValueError("corrupt output: " + art["path"])

    def result(self, tid):
        row = self.tasks[tid]
        if row.get("outcome") != "ok":
            return None
        return read(self.folder / self.artifacts[row["response_artifact_id"]]["path"])["result"]

    def skip(self, tid, reason, state="upstream_failed"):
        if self.tasks[tid]["state"] == "planned":
            self.update(self.tasks[tid], state, reason=reason)

    def snapshot(self):
        rows = list(self.tasks.values())
        data = {**self.base, "utc":utc(), "events":self.seq, "logical_tasks":len(rows),
                "states":dict(Counter(t["state"] for t in rows)),
                "outcomes":dict(Counter(t.get("outcome","pending") for t in rows)),
                "attempts":sum(map(len,self.tries.values())), "attempt_ends":len(self.done),
                "first_open":next((r["task_id"] for r in rows if r["state"] in ("planned","running")),None)}
        write(self.folder / "summary.json", data)
        return data

    def execute(self, tid, request, function, cacheable=True):
        task = self.tasks[tid]
        key = digest([self.fingerprint, request])
        if task["state"] in ("finished", "reused"):
            if task["request_sha256"] != key:
                raise ValueError(f"request changed: {tid}")
            return self.result(tid)
        if task["state"] not in ("planned", "running"):
            return None
        parents = [self.tasks[p] for p in task["parent_task_ids"]]
        if any(p.get("outcome") != "ok" for p in parents):
            raise ValueError(f"parent missing: {tid}")
        if task["state"] == "running" and task["request_sha256"] != key:
            raise ValueError(f"interrupted request changed: {tid}")
        if cacheable and key in self.cache and not self.tries.get(tid):
            prev = self.cache[key]
            self.update(task,"reused",reused_from=prev["task_id"],request_sha256=key,
                        selected_attempt_id=prev["selected_attempt_id"], outcome="ok",
                        response_artifact_id=prev["response_artifact_id"],
                        output_artifact_ids=prev["output_artifact_ids"],cacheable=True)
            return self.result(tid)
        if task["state"] == "planned":
            task = self.update(task, "running",request_sha256=key,cacheable=cacheable)
        history = self.tries.setdefault(tid, [])
        while True:
            if history and history[-1]["attempt_id"] in self.done:
                end = self.done[history[-1]["attempt_id"]]
                if not end["retryable"] or len(history) >= 3:
                    break
            recovering = bool(history and history[-1]["attempt_id"] not in self.done)
            if recovering:
                start = history[-1]
            else:
                start = self.append("attempts", attempt_id=uuid.uuid4().hex, task_id=tid,
                      attempt_no=len(history)+1, event="start", request_sha256=key,
                      parent_attempt_ids=[p["selected_attempt_id"] for p in parents],
                      retry_of=history[-1]["attempt_id"] if history else None)
                history.append(start)
            aid = start["attempt_id"]
            folder = self.folder / "raw" / aid[:2] / aid
            folder.mkdir(parents=True, exist_ok=True)
            request_path, answer = folder / "input.json", folder / "output.json"
            if not request_path.exists():
                write(request_path, request)
            if read(request_path) != request:
                raise ValueError(f"attempt input differs: {aid}")
            if not recovering:
                begin = perf_counter()
                try:
                    result = function(folder)
                    outcome = result.get("_outcome","ok")
                    blob = dict(result=result, outcome=outcome, retryable=False, error=None)
                except Exception as exc:
                    blob = dict(result=None, outcome="failed", error=traceback.format_exc(),
                                retryable=isinstance(exc, (OSError, TimeoutError)))
                blob.update(duration_s=perf_counter()-begin, request_sha256=key)
                write(answer, blob)
            elif not answer.exists():
                write(answer, dict(result=None,outcome="interrupted",error="No committed output",
                                   retryable=True,duration_s=None,request_sha256=key))
            blob = read(answer)
            if blob["request_sha256"] != key:
                raise ValueError("wrong output fingerprint")
            src = self.store(request_path,aid,"request",tid,
                             [p["response_artifact_id"] for p in parents]+task["input_artifact_ids"])
            extra = [self.store(p,aid,"raw",tid,[src]) for p in sorted(folder.iterdir())
                     if p.is_file() and p not in (request_path,answer) and p.suffix != ".partial"]
            dst = self.store(answer,aid,"response",tid,[src]+extra)
            end = self.append("attempts", **{k:v for k,v in start.items() if k not in ("utc","event")},
                         event="end", outcome=blob["outcome"], error=blob["error"], recovered=recovering,
                         duration_s=blob["duration_s"],retryable=blob["retryable"],
                         response_artifact_id=dst,output_artifact_ids=[src,*extra,dst],
                         log_ref=folder.relative_to(self.folder).as_posix())
            self.done[aid] = end
        self.verify(end)
        saved = self.update(task,"finished",selected_attempt_id=end["attempt_id"],
                        response_artifact_id=end["response_artifact_id"],outcome=end["outcome"],
                        output_artifact_ids=end["output_artifact_ids"])
        if end["outcome"]=="ok" and cacheable:
            self.cache[key] = saved
        return self.result(tid)
