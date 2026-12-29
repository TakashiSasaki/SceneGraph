"""Re-run initial scoring scripts in a temporary copy. Does not start a vision model."""
import argparse
from hashlib import sha256
from pathlib import Path, PurePosixPath
import json
import os
import subprocess
import sys
import tarfile
import tempfile

from audit import CAT, emit, require
from source_index import BASE, ROOT


def cases():
    yield "001", "verify_results.py", [], []
    for tag in ("openimages", "additional", "meals", "synthetic2d"):
        yield "001", "analyze_qwen_core.py", [tag], [
            f"results/qwen-{size}-{tag}-v1/format-analysis.json" for size in ("2b", "4b")]
    yield "002", "audit_saved_outputs.py", [], ["audit/saved-output-audit.json"]
    yield "002", "analyze_dino_probes.py", [], ["dino-phrase-probe/analysis.json"]
    yield "002", "analyze_cap_probe.py", [], ["qwen-cap-probe/analysis.json"]
    yield "002", "analyze_separated_probes.py", [], [f"{name}/analysis.json" for name in
        ("qwen-cap-probe-separated", "qwen-neutral-prompt-probe", "qwen-prompt-probe")]
    yield "003", "verify_materials.py", [], ["analysis/verification.json"]
    yield "003", "evaluate.py", [], ["analysis/summary.json", "analysis/per-image.jsonl"]
    for i in range(4, 14):
        key = f"{i:03}"
        if i != 10:
            yield key, "verify.py", [], ["verification.json"]
        script = "evaluate_followup.py" if i == 4 else "analyze.py" if i in (11, 12) else "evaluate.py"
        yield key, script, [], ["analysis.json"]
    yield "014", "analyze_v2.py", [], ["analysis_v2.json", "RESULTS_v2.md"]


def normalized(name, raw):
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if name.endswith(".jsonl"):
        value = [json.loads(line) for line in text.splitlines()]
    elif name.endswith(".json"):
        value = json.loads(text)
    else:
        return text.encode("utf-8")
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def prepare(fetch):
    sys.path.insert(0, str(CAT))
    import evidence
    if not evidence.partial_clone():
        return
    rev = (CAT / "src/revision.txt").read_text(encoding="ascii").strip()
    files = evidence.tree(rev, True)
    names = sorted(p for p, r in files.items() if "001" <= r["series"] <= "014")
    # Avoid thousands of individual lazy fetches. A shallow clone may lack BASE.
    folders = [f"experiments/{i:03}" for i in range(1, 15)]
    raw = evidence.git("ls-tree", "-rz", BASE, "--", *folders)
    old = {v.split("\t", 1)[1]: v.split("\t", 1)[0].split()[2]
           for v in raw.decode().split("\0") if v}
    require({p: files[p]["git_blob"] for p in names} == old, "initial sources changed")
    for i in range(0, len(names), 6000):
        evidence.fetch_missing(files, names[i:i+6000], fetch)


def export(dest):
    dirs = [f"experiments/{i:03}" for i in range(1, 15)]
    # Archive exports can apply the caller's end-of-line preference. Pin the reference bytes.
    cmd = ["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf",
           "archive", "--format=tar", BASE, "--", *dirs]
    count = 0
    with subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|", bufsize=1024 * 1024) as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                path = PurePosixPath(entry.name)
                require(entry.isfile() and not path.is_absolute() and ".." not in path.parts
                        and "\\" not in entry.name and ":" not in entry.name
                        and "/".join(path.parts[:2]) in dirs, entry.name)
                output = dest / path
                output.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(entry) as source, output.open("xb") as f:
                    f.write(source.read())
                count += 1
        proc.stdout.read()
        require(proc.wait() == 0, "git archive failed")
    print("exported", count, "files", BASE, flush=True)


def replay(folder):
    rows = []
    for key, script, args, outputs in cases():
        work = folder / "experiments" / key
        expected = {name: (work / name).read_bytes() for name in outputs}
        for name in expected:
            # Demand a newly produced result, even if the script were to skip a step.
            (work / name).unlink()
        run = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", str(work / script), *args],
                             cwd=folder, capture_output=True,
                             env={**os.environ, "PYTHONHASHSEED": "0", "CUDA_VISIBLE_DEVICES": ""})
        if run.returncode:
            raise ValueError(script + "\n" + run.stderr.decode("utf-8", errors="replace")[-1200:])
        for name, before in expected.items():
            after = (work / name).read_bytes()
            canonical = normalized(name, after)
            require(canonical == normalized(name, before), key + "/" + name + " result differs")
            rows.append(dict(series=key, script=script, args=" ".join(args) or "-", result=name,
                             reference_sha256=sha256(before).hexdigest(),
                             normalized_sha256=sha256(canonical).hexdigest()))
        print(key, script, *args, "OK", len(outputs), flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update only the replay receipt")
    parser.add_argument("--fetch-sources", action="store_true", help="fetch the pinned 001-014 files")
    args = parser.parse_args()
    prepare(args.fetch_sources)
    require(not sys.flags.optimize, "the original scripts need assertions enabled")
    with tempfile.TemporaryDirectory(prefix="scenegraph-check-") as temp:
        dest = Path(temp).resolve(strict=True)
        export(dest)
        emit("replayed.tsv", replay(dest), args.write)


if __name__ == "__main__":
    main()
