"""Post hoc flags for actual C02 generations. Do not mutate or repeat any inference."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import statistics
import sys

from signals import RULES, detect

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from design import BY_ID, TRIALS, require, s, tsv
from context_error import rejection
from diagnostic_proof import publish_result as publish

STAGES = {"zones", "objects", "names", "relationships", "review"}


def source(t):
    base = HERE.parent / "reports" / t.name
    seal = s.read(base / "receipt.json")
    require(seal["run"] == t.name and seal["verified"], "unverified input")
    filename = "events.jsonl.gz"
    require(s.sha(base / filename) == seal["hashes"][filename], "event drift")
    total, seen = Counter(), set()
    with gzip.open(base / filename, "rb") as incoming:
        for line in incoming:
            e = json.loads(line)
            stage = e["stage"]
            total[stage] += 1
            if stage not in STAGES:
                continue
            a = e["attempt"]
            require(e["run"] == t.name and e["reused_from"] is None and a not in seen and len(a) == 32
                    and e["source_ref"] == f"raw/{a[:2]}/{a}/output.json", "wrong origin")
            seen.add(a)
            out = t.folder / e["source_ref"]
            raw = out.read_bytes()
            require(s.digest(raw) == e["files"]["output.json"], "changed output " + str(out))
            row = json.loads(raw)
            result = row["result"]
            require(e["outcome"] == row["outcome"] and e["seconds"] == row["duration_s"]
                    and row["request_sha256"] == e["request"]
                    and result["response_sha256"] == e["files"]["response.bin"], "inconsistent " + str(out))
            if e["outcome"] == "http_error":
                refused = rejection(t, e)
                yield dict(task=e["task"], stage=stage, attempt=a, source=e["source_ref"],
                           sha256=e["files"]["output.json"], outcome=e["outcome"], limit=False,
                           finish=None, seconds=e["seconds"], tokens=None, chars=0, flags={}, rejection=refused)
                continue
            require(result["http_status"] == 200 and e["tokens"] == result["usage"]["completion_tokens"],
                    "bad generation " + str(out))
            text = result["text"]
            flags = detect(text)
            for i in set(flags.values()):
                require(0 < i <= len(text) and detect(text[:i]) == {k: v for k, v in flags.items() if v <= i}
                        and detect(text[:i-1]) == {k: v for k, v in flags.items() if v < i}, "lookahead " + a)
            yield dict(task=e["task"], stage=stage, attempt=a, source=e["source_ref"], sha256=e["files"]["output.json"],
                       outcome=e["outcome"], limit=e["hit_limit"], finish=result["finish_reason"], seconds=e["seconds"],
                       tokens=e["tokens"], chars=len(text), flags=flags)
    require(total == seal["stages"] and sum(total.values()) == seal["tasks"] and seen, "missing calls")


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        for stage in ("all", r["stage"]):
            groups[stage, r["outcome"]].append(r)
    result = []
    for (stage, outcome), calls in sorted(groups.items()):
        for rule in RULES:
            found = [r for r in calls if rule in r["flags"]]
            tails = [r["chars"] - r["flags"][rule] for r in found]
            p = [k / r["chars"] for k, r in zip(tails, found, strict=True)]
            result.append(dict(stage=stage, outcome=outcome, rule=rule, calls=len(calls), flags=len(found),
                               seconds=round(sum(r["seconds"] for r in calls), 6),
                               flagged_seconds=round(sum(r["seconds"] for r in found), 6),
                               tokens="NA" if outcome == "http_error" else sum(r["tokens"] for r in calls), chars=sum(r["chars"] for r in calls),
                               tail=sum(tails), nonempty=sum(k > 0 for k in tails),
                               median_tail_fraction=round(statistics.median(p), 6) if p else "NA"))
    return result


def audit(t, save):
    data = list(source(t))
    rows = summary(data)
    files = {"calls.jsonl.gz": gzip.compress(b"".join(s.packed(row) + b"\n" for row in data), mtime=0),
             "summary.tsv": tsv(rows)}
    doc = dict(run=t.name, calls=len(data), stages=Counter(x["stage"] for x in data),
               receipt=s.sha(HERE.parent / "reports" / t.name / "receipt.json"),
               code={n: s.sha(HERE / n) for n in ("audit.py", "signals.py", "PLAN.md")},
               hashes={k: s.digest(b) for k, b in files.items()})
    files["proof.json"] = s.packed(doc) + b"\n"
    for name, raw in files.items():
        publish(HERE / "reports" / t.name / name, raw, save)
    print(t.name, {r["outcome"]: (r["flags"], r["calls"]) for r in rows
                   if r["rule"] == "main" and r["stage"] == "all"}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["Q", "G", *BY_ID])
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for trial in TRIALS:
        if args.target in (trial.name, trial.model):
            audit(trial, args.save)
