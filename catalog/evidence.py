"""Read immutable evidence and construct the cross-references used in all views."""
import csv
import fnmatch
import gzip
import hashlib
import os
import io
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import cohorts
import condition_index
import lineage
import graph_index
import early_benchmark
import record_index
import examples
import basis
import target_index
import ledgers
import journal_index
import inventory_index
import server_index
import queue_index
import report_tables
from capture import HERE, ROOT

GITHUB = "https://github.com/TakashiSasaki/SceneGraph"
BASE = "experiments/016/still_storage/"
LEDGER = "reproduce/inventory/evidence-field-order-20261226/conditions.tsv"
SCENES = {
    "shelf": "棚", "crowded": "多数の物が入った箱", "room": "部屋", "desk": "机",
    "books": "本棚", "warehouse": "倉庫", "boxes": "複数の箱", "nested": "多段収納",
}
SCENE_3D = {"crowded": "box", "books": "bookshelf"}
SUBSETS = {"all": "基本14方式", "detector": "検出4方式", "transfer": "転用12方式"}
KINDS = {"where": "所在", "list": "一覧", "unknown": "中身不明"}


def check(test, reason):
    if not test:
        raise ValueError(reason)


def read_tsv(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter="\t"))


def source(name):
    return read_tsv((HERE / "src" / (name + ".tsv")).read_bytes())


def compact(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data, cwd=ROOT)


def series(path):
    # Cross-series handoff materials belong with the shared planning documents.
    if path.startswith("experiments/analysis/"):
        return "experiments"
    parts = path.split("/")
    return parts[1] if parts[0] == "experiments" and len(parts) > 2 else parts[0]


def partial_clone():
    result = subprocess.run(["git", "config", "--local", "--get-regexp", r"^remote\..*\.promisor$"],
                            cwd=ROOT, stdout=subprocess.PIPE, check=False)
    check(result.returncode in (0, 1), "cannot read Git promisor configuration")
    return any(line.lower().split()[-1] == b"true" for line in result.stdout.splitlines() if line.strip())


def tree(rev, sparse=None):
    files, cached = {}, {}
    if sparse is None:
        sparse = partial_clone()
    if sparse:
        # Asking ls-tree for -l on a filtered clone would fetch every blob.
        # Reuse published sizes after verifying the exact path and blob in Git.
        receipt = json.loads((HERE / "receipt.json").read_bytes())
        check(receipt["revision"] == rev, "Refresh only from the complete evidence repository")
        ledger = gzip.decompress((HERE / "files.tsv.gz").read_bytes())
        check(hashlib.sha256(ledger).hexdigest() == receipt["products"]["files.tsv.gz"], "file sizes")
        cached = {r["path"]: (r["git_blob"], r["bytes"]) for r in read_tsv(ledger)}
    for row in git("ls-tree", "-rz" if sparse else "-rlz", rev, "--", "experiments", "reproduce").split(b"\0"):
        if not row:
            continue
        info, path = row.decode("utf-8").split("\t", 1)
        if sparse:
            _, typ, blob = info.split()
            stored, size = cached.pop(path)
            check(blob == stored, f"Blob changed: {path}")
        else:
            _, typ, blob, size = info.split()
        check(typ == "blob", path)
        files[path] = dict(path=path, series=series(path), bytes=int(size), git_blob=blob)
    check(not cached, "file list changed")
    check({f"{i:03}" for i in range(1, 17)} | {"experiments", "reproduce"}
          == {x["series"] for x in files.values()}, "check series coverage")
    return files


def fetch_missing(files, names, fetch):
    ids = sorted({files[p]["git_blob"] for p in names})
    result = subprocess.check_output(
        ["git", "cat-file", "--batch-check=%(objecttype)"], cwd=ROOT,
        input=("\n".join(ids) + "\n").encode("ascii"), env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    states = result.splitlines()
    check(len(states) == len(ids), "failed to inspect locally available tables")
    missing = [sha for sha, state in zip(ids, states) if state != b"blob"]
    if not missing:
        return
    check(fetch, f"{len(missing)} sources missing. Use build.py --check --fetch-sources")
    check(git("remote", "get-url", "origin").decode().strip().removesuffix(".git") == GITHUB,
          "Only the SceneGraph public repository is supported by --fetch-sources")
    total = sum({f["git_blob"]: f["bytes"] for f in files.values() if f["git_blob"] in missing}.values())
    print(f"Fetching {len(missing)} source blobs ({total:,} bytes uncompressed)")
    git("-c", "credential.helper=", "-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin",
        "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin",
        data=("\n".join(missing) + "\n").encode("ascii"))


def batch(files, names):
    names = sorted(set(names))
    ids = [files[p]["git_blob"] for p in names]
    raw = io.BytesIO(git("cat-file", "--batch", data=("\n".join(ids) + "\n").encode("ascii")))
    result = {}
    for path, blob in zip(names, ids):
        head, typ, size = raw.readline().decode().split()
        check(head == blob and typ == "blob", f"Git read failed {path}")
        content = raw.read(int(size))
        check(len(content) == files[path]["bytes"] and raw.read(1) == b"\n", path)
        result[path] = gzip.decompress(content) if path.endswith(".gz") else content
    return result


def records(entries, strict=True):
    out = {}
    for row in entries:
        key = row["id"]
        check(key not in out and re.fullmatch("[a-z0-9-]+", key), key)
        check(not strict or (all(row.values()) and None not in row), f"invalid line {key}")
        out[key] = row
    return out


def crosswalk(files):
    qs = records(source("questions"))
    studies = records(source("studies"))
    by_doc, by_table, folders = {}, defaultdict(list), defaultdict(set)
    for key, s in studies.items():
        s["docs"] = [s["primary"]] + ([] if s["also"] == "-" else s["also"].split())
        s["tables"] = s["tables"].split()
        s["questions"] = []
        for p in s["docs"]:
            check(p in files and p.endswith(".md") and p not in by_doc, f"unmatched or duplicate {p}")
            check(s["series"] == series(p), f"wrong series {p}")
            by_doc[p] = key
            folders[p.rsplit("/", 1)[0]].add(key)
        for p in s["tables"]:
            check(p in files and not p.endswith(".md"), f"missing data {p}")
            by_table[p].append(key)
    diff = set(by_doc) ^ {p for p in files if p.lower().endswith(".md")}
    check(not diff, f"documents to review: {sorted(diff)}")
    for key, q in qs.items():
        q["studies"] = q["studies"].split()
        check(len(q["studies"]) == len(set(q["studies"])) > 0, key)
        for name in q["studies"]:
            check(name in studies, f"{key}: undefined reference {name}")
            studies[name]["questions"].append(key)
    check(all(s["questions"] for s in studies.values()), "unlinked study")
    related = []
    for rule in source("file_routes"):
        check(rule["study"] in studies, rule["study"])
        related.append((rule["study"], re.compile("|".join(fnmatch.translate(x) for x in rule["patterns"].split()))))
    for p, row in files.items():
        if p in by_doc:
            mode, ids = "document", [by_doc[p]]
        elif p in by_table:
            mode, ids = "direct", by_table[p]
        elif (key := next((k for k, pattern in related if pattern.match(p)), None)):
            mode, ids = "pattern", [key]
        else:
            d = p.rsplit("/", 1)[0]
            while d and d not in folders:
                d = d.rpartition("/")[0]
            ids = sorted(folders[d])
            # A nearby document is a navigation hint only. At broad roots
            # prefer a series entry point to dozens of unrelated references.
            mode = "directory"
            root = {"experiments/015": "overview", "experiments/016": "search",
                    "experiments": "status", "reproduce": "archive"}
            if d in root:
                ids, mode = [root[d]], "series"
            if not ids:
                ids = [next(k for k, s in studies.items() if s["series"] == series(p))]
                mode = "series"
        row.update(studies=" ".join(ids), match=mode,
                   extension="".join(PurePosixPath(p).suffixes[-2:]) if p.endswith(".gz")
                   else PurePosixPath(p).suffix or "-")
    return qs, studies, by_doc, by_table


def read_documents(blobs, by_doc, by_table, studies):
    docs = []
    for path, key in sorted(by_doc.items()):
        text = blobs[path].decode("utf-8-sig")
        title = next((v[2:].strip() for v in text.splitlines() if v.startswith("# ")), "")
        title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", title).replace("\t", " ").strip()
        if path.startswith("reproduce/releases/") or not title:
            title = PurePosixPath(path).stem
        docs.append(dict(study=key, series=series(path), role="主資料" if studies[key]["primary"] == path
                         else "関連", title=title, path=path))
    meta = []
    for path, keys in sorted(by_table.items()):
        fields, n = "-", "-"
        if path in blobs:
            if path.removesuffix(".gz").endswith((".tsv", ".csv")):
                stream = io.StringIO(blobs[path].decode("utf-8-sig"), newline="")
                rows = csv.reader(stream, delimiter="\t" if ".tsv" in path else ",")
                cols = next(rows)
                fields = " ".join(cols) if not any("\n" in x for x in cols) else "-"
                n = sum(1 for row in rows if row)
            elif path.removesuffix(".gz").endswith(".jsonl"):
                n = sum(1 for row in blobs[path].splitlines() if row)
                row = json.loads(blobs[path].split(b"\n", 1)[0])
                fields = " ".join(row.keys()) if isinstance(row, dict) else "-"
        meta.append(dict(studies=" ".join(keys), path=path, rows=n, fields=fields or "-"))
    return docs, meta


def get_cases(blobs):
    photos = records((json.loads(x) for x in blobs[BASE + "panel/catalog.jsonl"].splitlines()), strict=False)
    questions = records((json.loads(x) for x in blobs[BASE + "evaluation/queries.jsonl"].splitlines()), strict=False)
    check(len(photos) == 24 and Counter(p["scene"] for p in photos.values()) ==
          Counter({k: 3 for k in SCENES}), "scene coverage changed")
    check(Counter(x["kind"] for x in questions.values()) == {"where": 24, "list": 10, "unknown": 2},
          "check changes to query design")
    cases, details, seen = [], [], set()
    for qid, q in questions.items():
        photo = photos[q["image"]]
        scene = photo["scene"]
        cases.append(dict(question=qid, image=photo["id"], scene=scene, scene_3d=SCENE_3D.get(scene, scene),
                          medium=photo["medium"], kind=q["kind"], ja=q["ja"], source=photo["source"],
                          reference=compact({k: v for k, v in q.items() if k not in ("ja", "image", "kind", "id")})))
    for family, expected in zip(SUBSETS, (14, 4, 12)):
        n = Counter()
        path = BASE + "reports/" + family + "/details.jsonl.gz"
        for line, data in enumerate(blobs[path].splitlines(), 1):
            g = json.loads(data)
            photo = photos[g["id"]]
            check((g["scene"], g["medium"]) == (photo["scene"], photo["medium"]), f"{path}:{line}")
            for a in g["answers"]:
                qid = a["id"]
                key = (qid, family, g["condition"])
                check(key not in seen and questions[qid]["image"] == g["id"], f"inconsistent case {key}")
                n[qid] += 1
                seen.add(key)
                details.append(dict(question=qid, family=family, condition=g["condition"],
                                    graph_status=g["status"], answer_status=a["status"],
                                    path=path, line=line, answer=compact(a)))
        check(n == Counter({k: expected for k in questions}), f"incomplete cases {family}")
    return cases, details


def graphs(blobs, cases, answers, files):
    # Keep provenance even for the four R2 conditions printed twice.
    inputs = {x["id"]: x for x in map(json.loads, blobs[BASE + "panel/inputs.jsonl"].splitlines())}
    photos = {x["id"]: x for x in map(json.loads, blobs[BASE + "panel/catalog.jsonl"].splitlines())}
    ref = {x["id"]: x for x in map(json.loads, blobs[BASE + "evaluation/reference.jsonl"].splitlines())}
    check(set(inputs) == set(photos) == set(ref), "incomplete reference set")
    ranges = {p["sha256"]: p for p in source("photo_ranges")}
    check(set(ranges) == {p["sha256"] for p in inputs.values()}, "image offsets")
    per_image = {}
    for image, f in inputs.items():
        nodes = ref[image]["nodes"]
        check(".." not in f["path"].split("/") and
              re.fullmatch(r"(?:\.local/data|experiments/016/\.local)/[A-Za-z0-9._/-]+\.(?:jpg|png)", f["path"]),
              f["path"])
        credits = "experiments/016/" + photos[image]["credits"]
        check(credits in files, credits)
        per_image[image] = dict(path=f["path"], sha256=f["sha256"], credits=credits,
                                basis=ref[image]["edge_basis"], size=photos[image]["size"],
                                offset=int(ranges[f["sha256"]]["offset"]), length=int(ranges[f["sha256"]]["length"]),
                                nodes={k: [n["name"], n["bbox"]] for k, n in nodes.items()})
    for row in cases:
        photo = per_image[row["image"]]
        row.update(path=photo["path"], sha256=photo["sha256"], credits=photo["credits"])
        target = json.loads(row["reference"])
        keys = target.get("path") or [target["anchor"], *target.get("members", [])]
        check(all(k in photo["nodes"] for k in keys), row["question"])
    models, indexed = {}, {}
    for family, path in GRAPH_FILES.items():
        for line, raw in enumerate(blobs[path].splitlines(), 1):
            g = json.loads(raw)
            image, name = g["id"], g["condition"]
            check(g["image"] == inputs[image]["sha256"], f"wrong image {path}:{line}")
            k = image, name
            check((family == "detector") == (k in models), f"unexpected repetition {k}")
            if family == "detector":
                check(models[k] == g, f"detector input changed {k}")
            models[k] = g
            indexed[(family, *k)] = (path, line, g["outcome"])
    unique = {}
    image_ids = {c["question"]: c["image"] for c in cases}
    for a in answers:
        image = image_ids[a["question"]]
        path, line, status = indexed[a["family"], image, a["condition"]]
        check(a["graph_status"] == status, a["question"])
        a.update(graph_path=path, graph_line=line, duplicate_of="-")
        key = a["question"], a["condition"]
        if key in unique:
            first = unique[key]
            check(a["family"] == "detector" and first["family"] == "all" and
                  a["answer"] == first["answer"], f"answer mismatch {key}")
            a["duplicate_of"] = "all"
        else:
            unique[key] = a
    check(len(unique) == 936 and len(models) == 624, "check detector overlap")
    prediction = {}
    for (image, name), g in models.items():
        nodes = {n["id"]: [n["label"], n["bbox"]] for n in g["nodes"]}
        check(len(nodes) == len(g["nodes"]), f"duplicate ID {image} {name}")
        edges = [[e["subject_id"], e["predicate"], e["object_id"]] for e in g["edges"]]
        check(all(s in nodes and o in nodes for s, _, o in edges), f"bad edges {image} {name}")
        prediction.setdefault(image, {})[name] = dict(nodes=nodes, edges=edges)
    return dict(photos=per_image, graphs=prediction)


GRAPH_FILES = {"all": BASE + "baseline/all/graphs.jsonl.gz",
               "detector": BASE + "baseline/detector/graphs.jsonl.gz",
               "transfer": BASE + "reports/transfer/graphs.jsonl.gz"}


def assigned(path, rules):
    for rule in rules:
        if any(part in path for part in rule["path_parts"].split()):
            return rule["study"]
    raise ValueError(f"Unclassified run {path}")


def run_data(assets, studies):
    catalog = assets["files"]
    counters = source("archive_indices")
    history = source("archive_runs")
    local = source("workstation_runs")
    groups = assets["groups"]
    check(sorted(x["package"] for x in counters) == sorted(catalog), "refresh ZIP index")
    for entry in counters:
        name = entry["package"]
        check(entry["archive_sha256"] == catalog[name]["sha256"] and
              int(entry["files"]) == catalog[name]["files"] and
              int(entry["summaries"]) == sum(s["source"] == name for s in history), name)
    mapping = defaultdict(set)
    for row in history:
        check(row["source"] in catalog, row["source"])
    for rule in source("zip_routes"):
        for pattern in rule["packages"].split():
            for name in fnmatch.filter(list(catalog), pattern):
                mapping[name].update(rule["studies"].split())
    rules = source("run_routes")
    runs = []
    for d in history + local:
        study, sha = assigned(d["path"], rules), d["sha256"]
        check(study in studies, study)
        if d["source"] in catalog:
            mapping[d["source"]].add(study)
        if sha != "-":
            check(sum(int(d[k]) for k in ("finished", "reused", "upstream_failed", "open")) ==
                  int(d["tasks"]), d["path"])
            check(sum(int(d[k]) for k in ("ok", "invalid", "truncated", "other")) ==
                  int(d["tasks"]), d["path"])
        runs.append(dict(study=study, **d))
    other = source("archive_other")
    registered, original = source("archive_registrations"), source("workstation_registrations")
    runs = list(ledgers.merge_copies(runs, registered, original, catalog))
    ledgers.attach(runs, registered, other, original, set(catalog))
    for row in runs:
        if row["archive"]!="-":
            mapping[row["archive"]].update(row["linked_studies"].split())
        for package in row["summary_packages"].split():
            if package!="-":
                mapping[package].update(row["linked_studies"].split())
    packages = []
    for name, a in sorted(catalog.items()):
        check(mapping[name] and mapping[name] <= set(studies), f"Unassigned {name} {mapping[name]}")
        packages.append(dict(package=name, release=a["release"], files=a["files"], bytes=a["bytes"],
                             expanded=a["expanded"], studies=" ".join(sorted(mapping[name])),
                             groups=" ".join(k for k, v in groups.items() if name in v) or "-",
                             sha256=a["sha256"]))
    return sorted(runs, key=lambda x: (x["study"], x["path"], x["utc"])), packages, other


def observations(studies, blobs, rev, rows):
    """Pin one editorial reading note per study to exact lines of a report."""
    seen, notes, excerpts = set(), [], {}

    def numbers(text):
        return set(re.findall(r"[0-9]+(?:\.[0-9]+)?", text.replace(",", "")))

    for r in rows:
        key = r["study"]
        check(key in studies and key not in seen and all(r.values()), f"observation: {key}")
        seen.add(key)
        s = studies[key]
        path = r["path"]
        check(path in s["docs"], f"wrong observation source: {key}")
        lines = blobs[path].decode("utf-8-sig").splitlines()
        start, end = int(r["first"]), int(r["last"])
        check(1 <= start <= end <= len(lines), f"observation line range: {key}")
        text = "\n".join(lines[start - 1:end])
        checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
        check(text.strip() and checksum == r["excerpt_sha256"],
              f"review observation: {key} {path} lines {start}-{end}")
        extra = numbers(r["finding"]) - numbers(text)
        check(not extra, f"unmatched numbers in {key}: {sorted(extra)}")
        url = f"{GITHUB}/blob/{rev}/{quote(path, safe='/._-')}?plain=1#L{start}-L{end}"
        notes.append(dict(study=key, series=s["series"], name=s["name"], kind=s["kind"],
                          topic=r["topic"], finding=r["finding"], path=path, first=start,
                          last=end, url=url, excerpt_sha256=checksum, questions=" ".join(s["questions"])))
        excerpts[key] = text
    check(seen == set(studies), f"missing observations: {sorted(set(studies) - seen)}")
    return notes, excerpts


def make(rev, fetch=False):
    sparse = partial_clone()
    files = tree(rev, sparse)
    qs, studies, by_doc, by_table = crosswalk(files)
    needed = set(by_doc) | {LEDGER, "reproduce/assets.json", BASE + "panel/catalog.jsonl",
                             BASE + "evaluation/queries.jsonl"}
    needed.update(BASE + "reports/" + f + "/details.jsonl.gz" for f in SUBSETS)
    needed.update(p for p in by_table if p.removesuffix(".gz").endswith((".csv", ".tsv", ".jsonl"))
                  and files[p]["bytes"] < 3_000_000)
    needed.update(GRAPH_FILES.values())
    needed.update(cohorts.sources())
    needed.update(condition_index.NEEDED)
    needed.update(early_benchmark.NEEDED)
    needed.add(graph_index.ALIASES)
    needed.add("reproduce/inventory/response-time/photos.tsv")
    needed.add(early_benchmark.OTHERS+"sources.jsonl")
    needed.update([BASE + "panel/inputs.jsonl", BASE + "evaluation/reference.jsonl"])
    needed.update(queue_index.NEEDED)
    if sparse:
        fetch_missing(files, needed, fetch)
    blobs = batch(files, needed)
    scripts = {p for _,_,p in queue_index.entries(blobs)} - needed
    if sparse:
        fetch_missing(files, scripts, fetch)
    blobs.update(batch(files,scripts))
    docs, meta = read_documents(blobs, by_doc, by_table, studies)
    cases, details = get_cases(blobs)
    report_index, report_rows = report_tables.collect(blobs, docs, rev, GITHUB)
    notes, excerpts = observations(studies, blobs, rev, source("observations"))
    panel = graphs(blobs, cases, details, files)
    recorded = read_tsv(blobs["reproduce/inventory/response-time/photos.tsv"])
    matched = {r["source"]: (i, r) for i,r in enumerate(recorded,2)}
    check(len(matched)==len(recorded)==424, "registration images not unique")
    for case in cases:
        line, item = matched.get(case["sha256"], ("-", {}))
        case.update(shared_run=item.get("run","-"),shared_unit=item.get("unit","-"),shared_line=line)
    check({r["image"] for r in cases if r["shared_run"]=="-"}=={"p04","p05"},
          "review exact photo overlaps with the 424-image comparison")
    csets, overlap, members = cohorts.inventory(blobs, source("extra_views"), source("retakes"),
                                                   source("video_frames"))
    check(all(x["study"] in studies for x in csets), "unknown cohort study")
    assets = json.loads(blobs["reproduce/assets.json"])
    runs, packages, extra_records = run_data(assets, studies)
    final = queue_index.final_tum(runs)
    check(queue_index.sha(blobs[queue_index.TUM_SUMMARY]) == final["sha256"] == final["evidence_sha256"],
          "TUM summary in Git differs from the latest registration")
    conditions = read_tsv(blobs[LEDGER])
    check(all(c["evidence"] in files for c in conditions), "missing ledger")
    check(Counter(c["experiment"] for c in conditions) == {"015": 717, "016": 501}, "check historical ledger")
    conditions, trial_links, goals = condition_index.join(
        conditions, blobs, source("archive_registrations"), assets["files"].keys(), files,
        qs, studies, source("goal_routes"))
    result = dict(trial_links=trial_links, goals=goals, sampling=cohorts.sampling(members), reports=report_index, report_rows=report_rows,
                cohorts=csets, overlap=overlap, members=members, observations=notes, excerpts=excerpts,
                revision=rev, panel=panel, questions=list(qs.values()), studies=list(studies.values()),
                docs=docs, tables=meta, cases=cases, answers=details, runs=runs, packages=packages,
                conditions=conditions, files=list(files.values()), extra_records=extra_records)
    result.update(inventory_index.collect(result,blobs,BASE))
    result["examples"], result["example_rows"] = examples.collect(result, blobs, source("examples"))
    basis.attach(result["questions"],result["examples"],source("basis"))
    result["targets"] = target_index.collect(result, blobs, source("target_routes"), GITHUB)
    result.update(early_benchmark.collect(files, blobs, trial_links, studies))
    result.update(record_index.collect(runs,packages))
    result.update(journal_index.collect(runs, source, assets['files'].keys()))
    result.update(server_index.collect(source,assets["files"].keys(),result["journals"]))
    server_index.verify(result,blobs)
    result.update(queue_index.collect(blobs,source,assets["files"],result["questions"],studies))
    result.update(lineage.attach(trial_links, assets['files'].keys(), result['scores'], blobs))
    return result
