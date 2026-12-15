"""One joint prompt, only the five words of the original single-word requests. No evaluation data."""
import argparse
from collections import Counter
from contextlib import contextmanager, redirect_stdout
import io
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
REG = PARENT/"registration"
RUN = HERE/".local/runs/five-v1"
PRED = HERE/"predictions"
sys.path[:0] = [str(PARENT), str(PARENT.parent/"objects_replica/record")]
import detect as old
from detect import base, digest, packed, read, sha, stream_rows, replay
import reconstruct as tensors

QUERY = "book. bag. box. bottle. pen."
QUERIES = {"five": [QUERY]}
CUTS = (30, 20)
PINS = {
    HERE/"PLAN.md": "beab15d5729b46337a5249fd9bddee1d0cf0e7d7f1c382c9b8a0796d4b69109e",
    PARENT/"detect.py": "4f0709a551355c2f6c97ca15666713351774d977d653c85b341c3e4d0cf524e3",
    REG/"config.json": "593a6f09b5e7b64df887e0cf3cc0d94d7194f23ca0c97cbe245e2a65b13eb52b",
    REG/"tasks.jsonl": "822a1fd1fbcf5d66ac2b55afd22c905a157fe45c29a03fb4669cb2edbf9c6bb7",
    REG/"predictions.jsonl": "993ecee1109bb210b06aa7a701d6d06884b03bf26216615b65249dc8f2cdda59",
    old.ROI: "59c84c2eaac7e4d596ecfc1c24dd49d96aa6a008bf63775dbd09a8b44f50a1dc",
    Path(tensors.__file__): "8a55ca6e9f1b9f8c50e0fa93f0ba6ced360969dd09dc0ff91030cc30f8aff0b6",
}
RECIPE = [x for x in old.RECIPE if x.name != "PLAN.md"] + [
    HERE/"PLAN.md", Path(__file__).resolve(), Path(tensors.__file__)]


def check(ok, why):
    if not ok:
        raise ValueError(why)


def original():
    for p, pin in PINS.items():
        check(sha(p) == pin, "changed pinned source "+p.name)
    cfg = read(REG/"config.json")
    check(old.HERE == PARENT and old.CUTS == CUTS and cfg["cuts"] == list(CUTS)
          and cfg["queries"] == old.QUERIES and " ".join(cfg["queries"]["single"]) == QUERY
          and cfg["source"] == sha(old.ROI), "different reference method or vocabulary")
    check(cfg["code"] == {p.relative_to(old.ROOT).as_posix(): sha(p) for p in old.RECIPE},
          "changed detection method")
    rows = cfg["sources"]
    check(len(rows) == len({r["id"] for r in rows}) == 620, "wrong reference cohort")
    check(digest(list(old.schedule(rows))) == cfg["requests"] == digest(list(stream_rows(REG/"tasks.jsonl")))
          and digest(list(stream_rows(REG/"predictions.jsonl"))) == cfg["units"], "wrong reference registration")
    return cfg


@contextmanager
def five():
    """Redirect the original code's folders and schedule without modifying its files."""
    check(len({p.name for p in RECIPE}) == len(RECIPE), "recipe collision")
    with patch.multiple(old, HERE=HERE, RUN=RUN, QUERIES=QUERIES, RECIPE=RECIPE), \
            patch.object(base, "MEDIA", old.MEDIA):
        yield


def config(save=False):
    previous = original()
    files = {}

    def collect(path, content, _):
        check(path.parent == HERE/"registration" and path.name not in files, "registration path error")
        files[path.name] = content

    # Reuse input sampling, image hashing, model verification and schedule generation.
    with five(), patch.object(old, "put", collect), redirect_stdout(io.StringIO()):
        cfg, jobs = old.config(False)
    check(all(previous[k] == cfg[k] for k in ("source", "sources", "cuts", "versions")),
          "input or model changed")
    check(len(jobs) == cfg["n"] == 620 and cfg["outputs"] == 1240 and cfg["queries"] == QUERIES
          and cfg["run"] == RUN.name and set(files) == {"config.json","tasks.jsonl","predictions.jsonl"},
          "incorrect five-way registration")
    check(jobs == [dict(task_id=f"D/five/{x['id']}/0", condition="five", stage="D", unit=x["id"],
                        image=x["sha256"], query=QUERY) for x in previous["sources"]], "unexpected jobs")
    for name, data in files.items():
        old.put(HERE/"registration"/name, data, save)
    print("registered", RUN.name, cfg["n"], "queries", cfg["outputs"], "outputs", digest(cfg), flush=True)
    return cfg, jobs


def snapshot(folder, cfg):
    check(folder.resolve() == folder and folder.name == cfg["run"], "wrong run location")
    for name, value in cfg["code"].items():
        check(sha(folder/"recipe"/Path(name).name) == value, "wrong copied recipe "+name)
    files = ("manifest.json", "tasks.jsonl", "attempts.jsonl", "artifacts.jsonl")
    for name in files[1:]:
        with (folder/name).open("rb") as f:
            f.seek(-1, 2)
            check(f.read() == b"\n", "incomplete ledger "+name)
    return {k: sha(folder/k) for k in files}


def reconstruct(folder, jobs, results, receipts):
    """Replay each selected raw array and check native decoding on CPU, including all three text cuts."""
    import torch
    torch.set_num_threads(1)
    tokenizer = tensors.native_tokenizer(base.d)
    selected = {a["task"]: a for a in receipts if a["selected"]}
    check(len(selected) == len(jobs) == sum(a["selected"] for a in receipts), "missing selected attempt")
    restored = {}
    for t in jobs:
        tid = t["task_id"]
        chosen = selected[tid]
        check((tid in results) == (chosen["outcome"] == "ok"), "mixed success states")
        if tid not in results:
            continue
        aid = chosen["attempt"]
        path = (folder/chosen["path"]).resolve()
        check(path == folder/"raw"/aid[:2]/aid/"output.json" and sha(path) == chosen["sha256"],
              "wrong response path or content")
        restored[tid], _ = tensors.from_npz(path.parent/"raw.npz", results[tid],
                                           replay.expected(t, None), tokenizer, sha)
    return restored


def outputs(folder, cfg, jobs):
    pin = snapshot(folder, cfg)
    check(digest(jobs) == cfg["requests"] and len(jobs) == cfg["n"], "wrong request list")
    ids = [j["task_id"] for j in jobs]
    starts = []
    for e in stream_rows(folder/"attempts.jsonl"):
        if e["event"] == "start" and e["attempt_no"] == 1:
            starts.append(e["task_id"])
    check(starts == ids, "incomplete requests or wrong order")
    for t in stream_rows(folder/"tasks.jsonl"):
        check(t["meta"] == {"query": QUERY} and t["state"] in ("planned", "running", "finished")
              and t.get("cacheable", False) is False, "wrong prompt or unexpected cache reuse")
    for name in ("attempts", "artifacts"):
        check(all(x["run_id"] == folder.name for x in stream_rows(folder/(name+".jsonl"))), "foreign run")
    data, states, receipts = replay.audit(folder, cfg, jobs, False)
    rebuilt = reconstruct(folder, jobs, data, receipts)
    rows = list(old.predict(cfg["sources"], rebuilt, states))
    check(rows == list(old.predict(cfg["sources"], data, states)), "native vs replayed candidates")
    check(digest([dict(id=r["id"], condition=r["condition"]) for r in rows]) == cfg["units"]
          and len(rows) == cfg["outputs"], "wrong prediction order")
    files = {"attempts.jsonl.gz": replay.compress(receipts), "candidates.jsonl.gz": replay.compress(rows)}
    receipt = dict(job=digest(cfg), tasks=Counter(states.values()), attempts=len(receipts),
                   seconds=sum(x["seconds"] or 0 for x in receipts), outputs=Counter(x["status"] for x in rows),
                   hashes={k: digest(v) for k, v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    check(snapshot(folder, cfg) == pin, "run changed while deriving candidates")
    return rows, files, receipt


def derive(cfg, jobs, save=False):
    with five():
        rows, files, receipt = outputs(RUN, cfg, jobs)
    replay.store(files, PRED, save)
    print(receipt, flush=True)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("freeze", "check", "D", "derive"))
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.save and args.stage != "derive":
        p.error("--save is for derive only")
    cfg, jobs = config(args.stage == "freeze")
    if args.stage == "D":
        with five():
            old.run(cfg, jobs)
    if args.stage == "derive":
        derive(cfg, jobs, args.save)


if __name__ == "__main__":
    main()
