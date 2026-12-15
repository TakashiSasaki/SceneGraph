"""Additional QS/GS prompts from single-30. Only Q and G can start a server."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
import action as a
from action import digest, packed, read, sha, stream_rows

SCOPE = "individual"
REGISTER = HERE/"registration"/SCOPE
VERSIONS = [*a.VERSIONS, Path(__file__).resolve(), HERE/"PLAN.md"]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def versions(files):
    require(len(files) == len({p.name for p in files}), "ambiguous recipe")
    return {p.relative_to(a.ROOT).as_posix():sha(p) for p in files}


def local(path, data, save):
    require(path.is_relative_to(HERE) and path.resolve() == path, "wrong output directory")
    a.put(path, data, save)


def controls():
    configs = {}
    for scope in ("solo", "augmented"):
        reg = PARENT/"registration"/scope
        cfg = read(reg/"config.json")
        jobs = list(a.jobs_for(cfg["sources"], scope))
        require(cfg["scope"] == scope and cfg["run"] == a.folder(scope).name
                and cfg["source"] == sha(a.ROI) and cfg["schema"] == a.SCHEMA
                and cfg["max_tokens"] == 512 and cfg["sheet_version"] == 1
                and cfg["code"] == versions(a.VERSIONS) and cfg["count"] == len(jobs) == 408
                and cfg["study"] == digest(jobs) and list(stream_rows(reg/"tasks.jsonl")) == jobs,
                "different " + scope + " registration")
        configs[scope] = cfg
    solo, aug = configs["solo"], configs["augmented"]
    require(solo["dino"] is None and aug["dino"] == sha(a.CAND) and
            dict(solo, **{k:aug[k] for k in ("scope","run","study","dino")}) == aug,
            "incompatible control inputs")
    return configs


def copy_sheets(rows, inputs, save):
    groups = defaultdict(list)
    for item in inputs:
        groups[item["clip"]].append(item)
    schedule = [(clip,start,views) for clip,seq in groups.items() for start,views in a.windows(seq)]
    require(len(groups) == 25 and len(rows) == len(schedule) == 204, "wrong windows")
    for row, (clip, start, views) in zip(rows, schedule, strict=True):
        ident = f"{clip}_{start:06d}"
        fields = ("frame","id","t_us","pts","time_base","sha256")
        expected = [{k:v[k] for k in fields} for v in views]
        rel = ".local/grids/" + ident + ".jpg"
        require(row == dict(id=ident, clip=clip, start=start, views=expected, path=rel,
                            sha256=row["sha256"]), "changed grid order or source")
        data = (PARENT/rel).read_bytes()
        require(digest(data) == row["sha256"], "wrong shared grid")
        local(HERE/rel, data, save)


def candidates(inputs, models):
    cfg = read(PARENT/"registration/config.json")
    receipt = read(a.CAND.parent/"receipt.json")
    expected = [r for r in inputs if r["detection"]]
    require(cfg["run"] == "uniform-v1" and cfg["source"] == sha(a.ROI)
            and cfg["versions"] == models and cfg["sources"] == expected
            and cfg["queries"] == a.d.QUERIES and cfg["cuts"] == [30,20]
            and receipt["job"] == digest(cfg), "different detector configuration")
    files = receipt["hashes"]
    require(set(files) == {"attempts.jsonl.gz", a.CAND.name}
            and all(sha(a.CAND.parent/k) == v for k,v in files.items()), "changed detector archive")
    with gzip.open(a.CAND) as fh:
        pred = list(map(json.loads, fh))
    require(digest([dict(id=r["id"], condition=r["condition"]) for r in pred]) == cfg["units"]
            and len(pred) == cfg["outputs"] == 2480, "detector coverage")
    selected = [r for r in pred if r["condition"] == "single-30"]
    by_id = {}
    for item,row in zip(expected, selected, strict=True):
        keys = [a.d.job_id(item, "single", i) for i in range(5)]
        require(all(item[k] == row[k] for k in ("id","clip","frame","t_us"))
                and row["requests"] == keys and row["status"] in ("ok","upstream_failed")
                and (row["status"] == "ok" or not row["nodes"]), "wrong individual request")
        scores = [n["score"] for n in row["nodes"]]
        require(scores == sorted(scores, reverse=True)
                and all(n["label"] in a.WORDS and .30 < n["score"] <= 1 for n in row["nodes"]),
                "wrong score, order or vocabulary")
        by_id[row["id"]] = row
    require(len(by_id) == len(selected) == 620, "incomplete individual archive")
    return by_id


def individual_jobs(rows, by_id):
    for row in rows:
        prompt = a.PROMPT + a.AUGMENT + a.hints(row, by_id)
        for model in "QG":
            code = model+"S"
            yield dict(task_id=code+"/"+row["id"], condition=code, stage=model,
                       unit=row["id"], image=row["sha256"], query=prompt)


def config(save=False, verify_models=True):
    prior = controls()
    base = prior["augmented"]
    if verify_models:
        require(a.r.check_model_files() == base["models"], "different model files")
    inputs = list(stream_rows(a.ROI))
    lookup = candidates(inputs, base["models"])
    rows = base["sources"]
    copy_sheets(rows, inputs, save)
    jobs = list(individual_jobs(rows, lookup))
    require(len({x["task_id"] for x in jobs}) == len(jobs) == 408, "task count")
    cfg = dict(base, scope=SCOPE, run=a.folder(SCOPE).name, code=versions(VERSIONS),
               study=digest(jobs), detector="single-30",
               detector_receipt=sha(a.CAND.parent/"receipt.json"),
               controls={k:digest(v) for k,v in prior.items()})
    for name, data in [("tasks.jsonl",jobs),("config.json",[cfg])]:
        local(REGISTER/name, b"".join(packed(row)+b"\n" for row in data), save)
    print(SCOPE, len(rows), len(jobs), digest(cfg), flush=True)
    return cfg, jobs


@contextmanager
def isolated():
    # Original server, journal, model settings, replay and event validation.
    with patch.object(a, "HERE", HERE), patch.object(a.base, "MEDIA", HERE), \
            patch.object(a, "VERSIONS", VERSIONS):
        require(a.folder(SCOPE).resolve() == HERE/".local/runs/interactions-individual-v1"
                and (HERE/"predictions"/SCOPE).resolve() == HERE/"predictions"/SCOPE, "unsafe output")
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze","check","Q","G","derive"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    require(not args.save or args.stage=="derive", "--save applies to derive")
    cfg, jobs = config(args.stage == "freeze")
    with isolated():
        if args.stage in ("Q","G"):
            a.run(cfg, jobs, args.stage)
        elif args.stage == "derive":
            a.derive(cfg, jobs, args.save)


if __name__ == "__main__":
    main()
