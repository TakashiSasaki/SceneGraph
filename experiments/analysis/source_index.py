"""Locate exact program bytes referenced from the published 015/016 registrations."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess

from audit import Archive, CAT, HERE, digest, emit, group, read, require, table, unique

BASE = "bb30d1f13ea0a7029bcaf17612e840525d950def"
ROOT = CAT.parent
PLANS = {"probe-v1": "independent_media/probe_eval/plan.json",
         "scene-v1": "independent_media/scene_probe/plan.json",
         "transfer-v1": "still_storage/transfer/settings.json"}


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data, cwd=ROOT)


def history():
    """Index exact bytes, never substituting the current file of the same name."""
    data = git("-c", "core.quotepath=false", "log", "--format=commit %H", "--raw",
               "--reverse", "--no-abbrev", "--no-renames", BASE, "--", "*.py")
    objects = {}
    for line in data.decode("utf-8").splitlines():
        if line.startswith("commit "):
            commit = line.split()[1]
        elif line.startswith(":"):
            raw, path = line.split("\t", 1)
            oid = raw.split()[3]
            if oid != "0" * 40:
                objects.setdefault(oid, (commit, path))
    inputs = "".join(oid + "\n" for oid in objects).encode("ascii")
    raw = git("cat-file", "--batch", data=inputs)
    result = {}
    cursor = 0
    for oid, (commit, path) in objects.items():
        eol = raw.index(b"\n", cursor)
        name, kind, n = raw[cursor:eol].decode().split()
        require(name == oid and kind == "blob", oid)
        data = raw[eol + 1:eol + 1 + int(n)]
        cursor = eol + 2 + int(n)
        sha = digest(data)
        result.setdefault(sha, dict(sha256=sha, bytes=len(data), source="git",
                                    revision=commit, blob=oid, package="-", path=path))
    require(cursor == len(raw), "unexpected Git data")
    return result


def references(obj, prefix=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from references(v, prefix + (k,))
    elif isinstance(obj, list):
        for n, v in enumerate(obj):
            yield from references(v, prefix + (str(n),))
    elif isinstance(obj, str) and prefix:
        key = prefix[-1]
        if (key.endswith(".py") or key in ("code", "program", "code_sha256", "helper")) and \
                re.fullmatch("[0-9a-f]{64}", obj):
            yield "/".join(prefix), obj


def resolve_reference(r, z):
    meta = z.data(r["config"], r["registration_sha256"])
    links = list(references(meta))
    if links:
        return "registration", r["config"], r["registration_sha256"], links
    cfg = meta.get("config", meta)
    if "campaign" in cfg:
        source = r["config"].split("/conditions/")[0] + "/manifest.json"
        campaign = z.data(source)
        raw = json.dumps(campaign["config"], sort_keys=True, ensure_ascii=False,
                         separators=(",", ":")).encode()
        require(campaign["run_id"] == cfg["campaign"] and
                digest(raw) == campaign["config_sha256"] == cfg["campaign_sha256"], source)
        return "campaign", source, z.index[source][0], list(references(campaign))
    name = r["run"]
    source = "experiments/016/" + PLANS[name]
    raw = git("show", BASE + ":" + source)
    if name == "transfer-v1":
        canonical = json.dumps(json.loads(raw), sort_keys=True, ensure_ascii=False,
                               separators=(",", ":")).encode()
        require(digest(canonical) == cfg["settings"], source)
    else:
        require(digest(raw) == cfg["plan_sha256"], source)
    return "plan", source, digest(raw), list(references(json.loads(raw)))


def capture(directory, runs):
    versions = history()
    packages = unique(table("packages"), "package")
    grouped = defaultdict(list)
    for r in runs:
        grouped[r["config_zip"].split()[0]].append(r)
    linked = {}
    pointers = []
    for name, jobs in sorted(grouped.items()):
        z = Archive(directory / (name + ".zip"), packages[name]["sha256"])
        try:
            py = {sha: k for k, (sha, _) in sorted(z.index.items(), reverse=True) if k.endswith(".py")}
            for r in jobs:
                origin, path, checksum, links = resolve_reference(r, z)
                require(links, "no code references " + r["run"])
                for field, sha in links:
                    if sha not in linked:
                        if sha in versions:
                            linked[sha] = versions[sha]
                        else:
                            require(sha in py, "missing program " + sha + " " + r["run"])
                            src = py[sha]
                            data = z.fetch(src, sha)
                            linked[sha] = dict(sha256=sha, bytes=len(data), source="zip",
                                               revision="-", blob="-", package=name, path=src)
                    pointers.append(dict(registration_sha256=r["registration_sha256"], run=r["run"],
                                         link=origin, config_package=name, declared_in=path,
                                         declared_sha256=checksum, field=field, sha256=sha))
        finally:
            z.z.close()
    return sorted(pointers, key=lambda x: (x["run"], x["registration_sha256"], x["field"])), \
        [linked[key] for key in sorted(linked)]


def check(runs, pointers, versions):
    scope = unique(runs, "registration_sha256")
    by_run = group(pointers, "registration_sha256")
    by_hash = unique(versions, "sha256")
    require(scope.keys() == by_run.keys(), "coverage by registration")
    require({p["sha256"] for p in pointers} == by_hash.keys(), "missing or unreferenced source")
    origins = Counter()
    for key, entries in by_run.items():
        unique(entries, "field")
        origin = entries[0]["link"]
        origins[origin] += 1
        for entry in entries:
            require(entry["run"] == scope[key]["run"] and entry["link"] == origin, "origin")
            require(entry["config_package"] in scope[key]["config_zip"].split(), "wrong package")
            if origin == "registration":
                require(entry["declared_sha256"] == key, "registration mismatch")
    print("settings", len(scope), dict(origins))
    print("references", len(pointers), "versions", len(versions),
          dict(Counter(v["source"] for v in versions)))


def show_or_copy(name, pointers, versions, directory, destination):
    selected = [r for r in pointers if r["run"] == name or r["registration_sha256"] == name]
    require(selected, "unknown run")
    keys = set(r["registration_sha256"] for r in selected)
    if len(keys) != 1:
        raise ValueError("select a registration SHA-256 from " + ", ".join(sorted(keys)))
    unique_versions = unique(versions, "sha256")
    selected_hashes = sorted({r["sha256"] for r in selected})
    packages = unique(table("packages"), "package")
    bodies = {}
    for sha in selected_hashes:
        row = unique_versions[sha]
        locator = row["revision"] if row["source"] == "git" else row["package"] + ".zip"
        print(sha, locator, row["path"])
        if destination:
            if row["source"] == "git":
                data = git("show", row["revision"] + ":" + row["path"])
                require(git("rev-parse", row["revision"] + ":" + row["path"]).decode().strip()
                        == row["blob"], "wrong Git object")
            else:
                require(directory, "specify --archives to read " + locator)
                z = Archive(directory / locator, packages[row["package"]]["sha256"])
                try:
                    data = z.fetch(row["path"], sha)
                finally:
                    z.z.close()
            require(digest(data) == sha and len(data) == int(row["bytes"]), row["path"])
            leaf = Path(row["path"]).name
            require(re.fullmatch(r"[\w.-]+\.py", leaf), "bad filename")
            bodies[sha, leaf] = data
    if destination:
        # Original paths can collide across packages. Keep a distinct reference copy.
        destination.mkdir(parents=True, exist_ok=False)
        for (sha, leaf), data in bodies.items():
            folder = destination / sha
            folder.mkdir()
            with (folder / leaf).open("xb") as out:
                out.write(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path)
    p.add_argument("--rebuild", action="store_true", help="check Git history and public archives")
    p.add_argument("--write", action="store_true", help="regenerate only the two source indexes")
    p.add_argument("--run", metavar="NAME_OR_SHA256")
    p.add_argument("--copy-to", type=Path, help="write verified source copies into a new folder")
    args = p.parse_args()
    require(not args.write or args.rebuild, "--write requires --rebuild")
    require(not args.copy_to or args.run, "--copy-to requires --run")
    runs = read(HERE / "runs.tsv")
    if args.rebuild:
        require(args.archives, "--rebuild requires --archives")
        pointers, versions = capture(args.archives, runs)
    else:
        pointers, versions = read(HERE / "code-links.tsv"), read(HERE / "code-versions.tsv")
    check(runs, pointers, versions)
    if args.rebuild:
        emit("code-links.tsv", pointers, args.write)
        emit("code-versions.tsv", versions, args.write)
    if args.run:
        show_or_copy(args.run, pointers, versions, args.archives, args.copy_to)


if __name__ == "__main__":
    main()
