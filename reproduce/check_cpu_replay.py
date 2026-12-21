"""Replay the 015 single-image trial through the CPU runner with archived model outputs.

Run after installing inference.txt, CPU PyTorch and torchvision and restoring the smoke group.
No models are loaded. The test substitutes the archived DINO tensors and HTTP responses,
and requires the same payloads, per-method scores and a second run without any new calls.
"""
import json
from pathlib import Path
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
import collections
import shutil
import tempfile

import cpu_still as cpu
import cpu_dino
from cpu_still import EX, log, v
from restore import require


def main():
    orig = EX/"015/runs/smoke-v1"
    expect = log.read(EX/"015/measurements/smoke-v1.json")
    stored = {}
    queries = {}
    for row in log.stream_rows(orig/"tasks.jsonl"):
        if row["state"]!="finished" or row["stage"] in ("graph","dino_postprocess"):
            continue
        ident = row["selected_attempt_id"]
        path = orig/"raw"/ident[:2]/ident
        spec = log.read(path/"input.json")
        if row["stage"]=="dino_query":
            queries[spec["query"]] = path
        else:
            reply = log.read(path/"output.json")["result"]
            key = (spec["model"],reply["payload_sha256"])
            stored.setdefault(key, collections.deque()).append((path,reply["response_sha256"]))
    require(len(queries)==10 and sum(len(q) for q in stored.values())==972, "wrong archive")
    order = []
    active = []
    class ArchivedDetector:
        def __init__(self, threads):
            self.environment = {"device":"archived"}
        def predict(self, raw, query, target):
            path = queries.pop(query)
            reply = log.read(path/"output.json")["result"]
            require(reply["image_sha256"]==log.digest(raw), "image")
            shutil.copyfile(path/"raw.npz", target)
            require(reply["raw_sha256"]==log.sha(target), "prediction")
            return reply

    original_server = v.Server

    @contextmanager
    def archived(model, folder, threads):
        require(not active, "overlapping servers")
        active.append(model)
        order.append(model)
        srv = original_server(model,folder)
        srv.url = "http://127.0.0.1:0"
        def post(url, data, **kw):
            path,sha = stored[(model,log.digest(data))].popleft()
            body = (path/"response.bin").read_bytes()
            require(log.digest(body)==sha,"response")
            return SimpleNamespace(ok=True,content=body,status_code=200,json=lambda:json.loads(body))
        srv.client.post = post
        try:
            yield srv
        finally:
            srv.client.close()
            active.pop()

    with tempfile.TemporaryDirectory() as tmp, patch.object(cpu,"setup",lambda *a,**k: None), \
            patch.object(cpu,"server",archived), patch.object(cpu_dino,"CpuDetector",ArchivedDetector):
        folder = Path(tmp).resolve()
        args = SimpleNamespace(phase="smoke",threads=4,verify=False,prepare_only=False,step="D")
        cpu.run(folder,args)
        args.step = "graphs"
        cpu.run(folder,args)
        require(order==["Q","G","Q"] and not active and not queries and not any(stored.values()), "requests")
        actual = log.read(folder/"repeat-score.json")
        require(actual["first"]==expect["first"] and actual["selected"]==expect["selected"], "evaluation")
        require(log.read(folder/"summary.json")["outcomes"]=={"ok":1019}, "task outcomes")
        cpu.run(folder,args)
        require(order==["Q","G","Q"], "reloaded on resume")
        args.verify=True
        cpu.run(folder,args)
        print("same 10 DINO requests and 972 HTTP payload digests, 36 methods, clean resume",flush=True)


if __name__=="__main__":
    main()
