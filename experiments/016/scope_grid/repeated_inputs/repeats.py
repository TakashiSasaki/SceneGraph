"""Group repeated C02 calls by verified model inputs, then compare observed outputs."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from design import REG, TRIALS, s, require, tsv
from context_error import rejection
from diagnostic_proof import publish_result as publish

STAGES = {"zones", "objects", "names", "grounding", "relationships", "review"}


def server(root):
    cmd = s.read(root / "start.json")["cmd"].copy()
    require(cmd.count("--port") == 1 and cmd[cmd.index("--port") + 1].isdigit(), "missing port")
    cmd[cmd.index("--port") + 1] = "<port>"
    props = s.read(root / "props.json")
    props.pop("media_marker")
    return s.digest(dict(args=cmd, props=props))


def prepare(t, config):
    src, folder = t.folder, HERE.parent / "reports" / t.name
    proof = s.read(folder / "receipt.json")
    events = folder / "events.jsonl.gz"
    require(proof["config"] == config and proof["verified"] and s.sha(events) == proof["hashes"][events.name],
            "unverified event list")
    for f in ("attempts.jsonl", "manifest.json"):
        require(s.sha(src / f) == proof["pin"][f], "ledger drift")
    cfg = s.read(src / "manifest.json")["config"]
    require(s.digest(cfg) == config and cfg["model"] == t.model and not cfg["mock"], "model drift")
    inputs = {k: cfg[k] for k in ("weights", "code", "packages")}
    servers = {p.name: server(p) for p in (src / "servers").iterdir() if p.is_dir()}
    pins = {f"{p}/{k}": s.sha(src / "servers" / p / k) for p in servers for k in ("start.json", "props.json")}
    if t.threshold == 20:
        model = src / "model.jsonl"
        pins[model.name] = s.sha(model)
        environments = set()
        for row in s.stream_rows(model):
            env = row["environment"]
            env.pop("load_seconds")
            environments.add(s.digest(env))
        require(len(environments) == 1, "multiple detection environments")
        servers["grounding"] = environments.pop()
    envs = {k: s.digest(dict(**inputs, engine=v)) for k, v in servers.items()}
    attempts = {a["attempt_id"]: a for a in s.stream_rows(src / "attempts.jsonl") if a["event"] == "end"}
    provenance = dict(receipt=s.sha(folder / "receipt.json"), envs=envs, files=pins)
    rows = []
    count = Counter()
    with gzip.open(events, "rb") as fp:
        for line in fp:
            e = json.loads(line)
            stage = e["stage"]
            if stage not in STAGES:
                continue
            count[stage] += 1
            attempt = e["attempt"]
            end = attempts[attempt]
            require(e["task"] == end["task_id"] and e["run"] == end["run_id"] == t.name and
                    e["state"] == "finished" and not e["reused_from"] and e["seconds"] == end["duration_s"]
                    and end["request_sha256"] == e["request"] and end["outcome"] == e["outcome"] and
                    e["source_ref"] == f"raw/{attempt[:2]}/{attempt}/output.json", "wrong call origin")
            if stage == "grounding":
                env, payload, text, finish = envs["grounding"], None, e["files"]["raw.npz"], None
            else:
                data = (src / e["source_ref"]).read_bytes()
                require(s.digest(data) == e["files"]["output.json"], "changed result")
                y = json.loads(data)["result"]
                require(y["response_sha256"] == e["files"]["response.bin"], "missing recorded response")
                env, payload = envs[y["server"]], y["payload_sha256"]
                if e["outcome"] == "http_error":
                    refusal = rejection(t, e)
                    text, finish = y["response_sha256"], refusal["kind"]
                else:
                    require(y["http_status"] == 200, "unexpected HTTP status")
                    text, finish = s.digest(y["text"].encode("utf8")), y["finish_reason"]
            key = s.digest([t.model, stage, env, e["files"]["input.json"], payload])
            answer = s.digest([text, finish, e["hit_limit"], e["outcome"]])
            rows.append(dict(key=key, output=answer, attempt=attempt, run=t.name, task=e["task"], stage=stage,
                             seconds=e["seconds"], outcome=e["outcome"], utc=end["utc"]))
    require(dict(count) == {k: n for k, n in proof["stages"].items() if k in STAGES}, "lost calls")
    return rows, provenance


def analyze(rows):
    rows = sorted(rows, key=lambda x: (x["utc"], x["attempt"]))
    require(len(rows) == len({r["attempt"] for r in rows}), "double counting")
    first, outcomes, index = {}, defaultdict(set), []
    buckets = defaultdict(Counter)
    for row in rows:
        k = row["key"]
        leader = first.setdefault(k, row)
        repeat = leader is not row
        same = leader["output"] == row["output"]
        second = repeat and leader["run"] != row["run"]
        elapsed = row["seconds"]
        outcomes[k].add(row["output"])
        for tag in ("all", row["run"]):
            for stage in ("all", row["stage"]):
                b = buckets[tag, stage]
                b.update(calls=1, seconds=elapsed, repeats=int(repeat), across_runs=int(second),
                         repeat_seconds=elapsed*repeat, repeated_ok=int(repeat and row["outcome"] == "ok"),
                         same=int(repeat and same), same_seconds=elapsed*(repeat and same),
                         same_ok_seconds=elapsed*(repeat and same and row["outcome"] == "ok"),
                         changed=int(repeat and not same), ok_leader=int(repeat and leader["outcome"] == "ok"),
                         changed_after_ok=int(repeat and not same and leader["outcome"] == "ok"))
        if repeat:
            index.append(dict(run=row["run"], task=row["task"], later=row["attempt"], first=leader["attempt"],
                              first_run=leader["run"], first_task=leader["task"], first_result=leader["outcome"],
                              result=row["outcome"], seconds=elapsed, matched=int(same)))
    stats = []
    for (trial, stage), values in sorted(buckets.items()):
        require(values["same"] + values["changed"] == values["repeats"], "accounting")
        stats.append(dict(run=trial, stage=stage, **{k: round(v, 6) for k, v in values.items()}))
    return stats, index, sum(len(v) > 1 for v in outcomes.values())


def audit(model, n, save):
    cfgs = s.read(REG / "settings.json")["configs"]
    trials = [t for t in TRIALS if t.model == model][:n]
    rows, proofs = [], {}
    for t in trials:
        data, proofs[t.name] = prepare(t, cfgs[t.name])
        rows.extend(data)
    stats, repeats, disagree = analyze(rows)
    files = {"cost.tsv": tsv(stats), "repeats.tsv.gz": gzip.compress(tsv(repeats), mtime=0)}
    receipt = dict(model=model, trials=n, calls=len(rows), keys=len(rows)-len(repeats), changing_keys=disagree,
                   inputs=proofs, hashes={k: s.digest(v) for k, v in files.items()},
                   code={p.name: s.sha(p) for p in (Path(__file__), HERE/"PLAN.md")})
    files["proof.json"] = s.packed(receipt) + b"\n"
    for name, data in files.items():
        publish(HERE / "reports" / f"{model}-{n:02d}" / name, data, save)
    print(model, n, len(rows), "calls", len(repeats), "repeats", disagree, "changing keys")
    for r in stats:
        if r["run"] == "all":
            print(r["stage"], r["calls"], r["repeats"], r["changed"], round(r["repeat_seconds"], 1),
                  round(r["seconds"], 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=("G", "Q"))
    parser.add_argument("n", type=int, choices=range(2, 13))
    parser.add_argument("--save", action="store_true")
    audit(**vars(parser.parse_args()))
