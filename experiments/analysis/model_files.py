"""Verify declared Qwen/Gemma/DINO weights, projectors and the Windows runtime without loading them."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from audit import Archive, CAT, HERE, emit, read, require, table, unique

ROOT = CAT.parent
MODELS = (
    ("Qwen3-VL 4B", "experiments/001/results/qwen-4b/model.json", "qwen-4b"),
    ("Gemma 4 E4B", "experiments/013/model.json", "gemma4-e4b"),
    ("Grounding DINO Tiny", "experiments/001/results/dino-smoke/model.json", "grounding-dino-tiny"),
    ("Qwen4 35B A3B", "experiments/007/model.json", "qwen4-q2"),
)


def metadata(source):
    return json.loads((ROOT / source).read_bytes())


def entries():
    for label, file, folder in MODELS:
        spec = metadata(file)
        for item in spec["files"] if "files" in spec else (spec["model"], spec["projector"]):
            parent = "models" if item == spec.get("model") else folder
            yield dict(scope="007" if folder == "qwen4-q2" else "test-v1 tum-k2-v1",
                       model=label, source=file, repository=spec["repo"], revision=spec["revision"],
                       key=parent + "/" + item["name"], sha256=item["sha256"])
    file = "reproduce/runtime-files.json"
    runtime = metadata(file)
    old = metadata("experiments/007/runtime.json")
    require(old["files"].items() <= runtime.items(), "007 runtime differs")
    for name, digest in sorted(runtime.items()):
        yield dict(scope="test-v1 tum-k2-v1", model="llama.cpp Windows CUDA", source=file,
                   repository="ggml-org/llama.cpp", revision=old["version"], key=name, sha256=digest)


def confirm_archives(records, directory):
    packages = unique(table("packages"), "package")
    runs = read(HERE / "runs.tsv")
    for name, field in [("test-v1", "weights"), ("tum-k2-v1", "assets")]:
        item, = [r for r in runs if r["run"] == name]
        pkg = item["config_zip"]
        z = Archive(directory / (pkg + ".zip"), packages[pkg]["sha256"])
        try:
            pin = z.data(item["config"], item["registration_sha256"])["config"][field]
        finally:
            z.z.close()
        expected = {r["key"]: r["sha256"] for r in records if name in r["scope"].split()}
        require(pin == expected, "asset set differs " + name)
        print(name, len(pin), pkg, "OK")


def local(records, gemma):
    size = 0
    for r in records:
        key = r["key"]
        if key.startswith("models/") and gemma:
            p = gemma
        elif "/" in key:
            p = ROOT / ".local/weights" / key
        else:
            p = ROOT / ".local/runtime/b13056" / key
        with p.open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()
        require(actual == r["sha256"], "different file " + key)
        size += p.stat().st_size
    print("verified locally", len(records), "files", size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--local", action="store_true", help="read installed files, including 007")
    parser.add_argument("--gemma", type=Path, help="explicit path to an installed Gemma GGUF")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = list(entries())
    unique(data, "key")
    print(dict(Counter(r["model"] for r in data)))
    if args.archives:
        confirm_archives(data, args.archives)
    if args.local:
        local(data, args.gemma)
    emit("model-files.tsv", data, args.write)
