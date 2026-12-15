"""Only the sealed predictions and task metadata enter the plan. No scoring inputs."""
import argparse
from collections import Counter
import importlib.metadata
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import evaluate_core as core
from core_checkpoint import snapshot
import graphs as g
from run_core import select
from catalog import FIXED
from sg_log import ROOT, packed, digest, read, sha, stream_rows
from core_tables import check

PARENT = EXP / "runs/dev40-v1"
STAMP = EXP / "core_checkpoint/reports/dev40-v1-prefix.json"
BASE = ROOT / ".local/field-order-v1"
JOBS = BASE / "requests.jsonl"
LEDGER = HERE / "cells.tsv"
CONFIG = HERE / "registration.json"
PHASES = ("main", "dino", "relay")
VARIANTS = {"joint": ("fields", "root", "both"), "verify": ("global", "pair", "both")}
SCOPES = {c["condition_id"]: c for c in FIXED}


def partition(c):
    if c["method"] != "P" or len(c["models"]) == 1:
        return "main"
    if c["condition_id"] in ("A-D-PQ", "A-D-PG", "A-OQD-PQ", "A-OGD-PG"):
        return "dino"
    return "relay"


def variants(c):
    return VARIANTS.get(c["method"], ("fields",))


def inputs():
    return {str(f.relative_to(EXP).as_posix()): sha(f) for f in [
        STAMP, HERE/"PROTOCOL.md", HERE/"order_plan.py", HERE/"send_order.py", HERE/"results.py",
        EXP/"graphs.py", EXP/"vision.py", EXP/"sg_log.py", EXP/"catalog.py", EXP/"run_core.py",
        EXP/"conditions.tsv", EXP/"core_checkpoint/snapshot.py", EXP/"evaluate_core.py",
        EXP/"core_tables.py", EXP/"detector.py"]}


def source():
    stamp = read(STAMP)
    check(sha(PARENT/"manifest.json") == stamp["manifest"] and stamp["run"] == PARENT.name, "manifest")
    def sealed(p):
        check(p.parent == PARENT, "not a parent journal")
        yield from snapshot.prefix(p, stamp["logs"][p.name], True)
    with patch.object(core, "prefix", sealed):
        s = core.Snapshot(PARENT)
    for a in sealed(PARENT/"artifacts.jsonl"):
        if a["kind"] == "response" and s.tasks[a["task_id"]]["stage"] in ("P", "F", "text"):
            s.artifacts[a["artifact_id"]] = a
    check(s.config["phase"] == "dev40" and s.config["sources"] == select("dev40"), "population changed")
    check(all(sha(EXP/k) == v for k, v in s.config["code"].items()), "parent code")
    check(all(sha(PARENT/"recipe"/stage/"graphs.py") == sha(EXP/"graphs.py")
              for stage in ["linksQ", "linksG", "assemble"]), "graph generator")
    check(all(len(a) == 1 for a in s.history.values()), "multiple original attempts")
    return s


class Candidates:
    def __init__(self, s):
        self.s = s

    def result(self, tid):
        return self.s.result(tid, True)


def claims(s, c, ident, ps, arm):
    if c["method"] == "joint":
        return [(arm, g.source_ids(c["nodes"], ident)[0])]
    if c["method"] == "verify":
        # No new calls. The union of every potential verification comes from S3.
        m = c["relation_model"]
        return [("fields", t) for tag in ("F", "P")
                if arm == "both" or arm == {"F": "global", "P": "pair"}[tag]
                for t, _ in g.jobs(SCOPES[f"A-O{m}-{tag}{m}"], ident, ps[c["nodes"]])]
    return [("fields", t) for t, _ in g.jobs(c, ident, ps[c["nodes"]])]


def ticket(s, c, phase, ident, arm, t):
    r = s.tasks[t]
    model = c["relation_model"]
    method = r["stage"]
    check(method in ("F", "P", "text", "joint") and r["unit_id"] == ident, "stage or image")
    check(t.startswith("link/"+model+"/") or t == model+"/joint/"+ident, "prediction model")
    physical = r.get("reused_from", t)
    before = s.tasks[physical]
    if len(c["models"]) == 1:
        for key in (t, physical):
            x = s.tasks[key]
            check(key.startswith(("link/"+model+"/", model+"/")) and
                  all(p.startswith(model+"/") for p in x["parent_task_ids"]), "mixed single model")
    unavailable = r["state"] == "upstream_failed"
    check(not unavailable or (method == "text" and r["reason"] == "description unavailable"), "missing source")
    check(unavailable or r["state"] in ("finished", "reused"), "unfinished source")
    a = None if unavailable else s.history[physical][0]
    if a:
        check(a["request_sha256"] == r["request_sha256"] == before["request_sha256"]
              and a["attempt_id"] == r["selected_attempt_id"], "physical origin")
    return dict(task_id=arm+"/"+t, parent=t, actual=physical, original=r["condition_id"],
                condition=c["condition_id"], unit=ident, model=model, stage=method, phase=phase, arm=arm,
                request=r.get("request_sha256"), attempt=a["attempt_id"] if a else None,
                response=s.artifacts[a["response_artifact_id"]]["sha256"] if a else None,
                metadata=digest(r["meta"]), outcome=r.get("outcome", r["state"]))


def build():
    s = source()
    claims_by_key = {}
    cells = ["phase\timage\tcondition\tvariant\tpool\tcandidates\tclaims\tclaim_set_sha256\n"]
    for phase in PHASES:
        for pic in s.config["sources"]:
            ident = pic["id"]
            ps = g.pools(Candidates(s), ident)
            check(all(x is not None for x in ps.values()), "missing baseline pool")
            for c in FIXED:
                if partition(c) != phase:
                    continue
                for arm in variants(c):
                    keys = []
                    for kind, t in claims(s, c, ident, ps, arm):
                        key = kind+"/"+t
                        if key not in claims_by_key:
                            claims_by_key[key] = ticket(s, c, phase, ident, kind, t)
                        j = claims_by_key[key]
                        check(j["unit"] == ident and j["model"] == c["relation_model"], "collision")
                        keys.append(key)
                    check(len(keys) == len(set(keys)), "duplicate calls")
                    cells.append("\t".join(str(x) for x in (phase, ident, c["condition_id"], arm, c["nodes"],
                                 len(ps[c["nodes"]]), len(keys), digest(sorted(keys)))) + "\n")
    check(len(cells) == 1761 and len(SCOPES) == 36 and
          Counter(map(partition, FIXED)) == Counter(main=22, dino=4, relay=10), "changed plan")
    jobs = list(claims_by_key.values())
    raw = b"".join(packed(j)+b"\n" for j in jobs)
    tsv = "".join(cells).encode()
    config = dict(id=BASE.name, parent=PARENT.name, parent_fp=s.fp, parent_seq=s.seq,
                  conditions={k: partition(c) for k, c in SCOPES.items()}, images=s.config["sources"],
                  weights=s.config["weights"], versions=s.config["versions"], code=inputs(),
                  requests=digest(raw), ledger=digest(tsv), cells=len(cells)-1,
                  total=len(jobs), missing=sum(not j["attempt"] for j in jobs),
                  by_group=Counter(j["phase"]+"/"+j["model"]+"/"+j["stage"] for j in jobs))
    return config, raw, tsv


def publish(path, blob, save):
    if save and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(blob)
    check(path.read_bytes() == blob, "changed file "+path.name)


def load():
    cfg = read(CONFIG)
    check(cfg["code"] == inputs() and cfg["ledger"] == sha(LEDGER) and cfg["requests"] == sha(JOBS),
          "registration mismatch")
    check(all(importlib.metadata.version(k) == v for k, v in cfg["versions"].items()), "version mismatch")
    check(cfg["images"] == select("dev40"), "source photos")
    return cfg, list(stream_rows(JOBS))


def plan(save):
    cfg, raw, tsv = build()
    publish(CONFIG, packed(cfg)+b"\n", save)
    publish(JOBS, raw, save)
    publish(LEDGER, tsv, save)
    load()
    print(digest(cfg), cfg["cells"], cfg["total"], cfg["missing"], cfg["by_group"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "check"))
    plan(p.parse_args().mode == "freeze")
