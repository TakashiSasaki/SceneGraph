"""Get the exact files used for Qwen, Gemma, Grounding DINO and the Windows llama.cpp runtime."""
import argparse
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from restore import ROOT, HERE, CACHE, fetch, require, valid, sha

EX = ROOT/"experiments"
WEIGHTS = ROOT/".local/weights"
RUNTIME = ROOT/".local/runtime/b13056"
CPU_RUNTIME = ROOT/".local/runtime/b13056-cpu"
CPU = dict(url="https://github.com/ggml-org/llama.cpp/releases/download/b13056/llama-b13056-bin-win-cpu-x64.zip",
           bytes=25635717, sha256="9cbd45d376128061f586b3c84b964ea85161a956607d4d6297f94b2780451a09")
CUDA = dict(url="https://github.com/ggml-org/llama.cpp/releases/download/b13056/cudart-llama-bin-win-cuda-12.4-x64.zip",
            bytes=391443627, sha256="8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")


def read(path):
    return json.loads(path.read_bytes())


def models():
    q = read(EX/"001/results/qwen-4b/model.json")
    q2 = read(EX/"001/results/qwen-2b/model.json")
    g = read(EX/"013/model.json")
    d = read(EX/"001/results/dino-smoke/model.json")
    for a in q2["files"]:
        yield "Q2", WEIGHTS/"qwen-2b"/a["name"], a
    for a in q["files"]:
        yield "Q", WEIGHTS/"qwen-4b"/a["name"], a
    # Match the original parent directory name in run_core.check_model_files().
    yield "G", WEIGHTS/"models"/g["model"]["name"], dict(g["model"],bytes=4977171584)
    yield "G", WEIGHTS/"gemma4-e4b"/g["projector"]["name"], g["projector"]
    for a in d["files"]:
        url = f"https://huggingface.co/{d['repo']}/resolve/{d['revision']}/{a['name']}"
        yield "D", WEIGHTS/"grounding-dino-tiny"/a["name"], dict(a,url=url)


def install_runtime(offline, cpu=False):
    binary_dir = CPU_RUNTIME if cpu else RUNTIME
    wanted = read(HERE/("cpu-files.json" if cpu else "runtime-files.json"))
    missing = set()
    for name, key in wanted.items():
        p = binary_dir/name
        if p.exists():
            require(sha(p)==key, "wrong runtime file "+str(p))
        else:
            missing.add(name)
    if missing:
        if offline:
            raise FileNotFoundError("missing runtime files: "+str(sorted(missing)))
        binary_dir.mkdir(parents=True,exist_ok=True)
        for meta in ((CPU,) if cpu else (read(EX/"007/runtime.json"), CUDA)):
            target = CACHE/PurePosixPath(meta["url"]).name
            print("verifying",target.name,flush=True)
            fetch(meta["url"],target,meta["bytes"],meta["sha256"])
            with ZipFile(target) as z:
                for info in z.infolist():
                    name = PurePosixPath(info.filename).name
                    if name not in missing:
                        continue
                    path = binary_dir/name
                    data = z.read(info)
                    import hashlib
                    require(hashlib.sha256(data).hexdigest()==wanted[name], "wrong DLL or executable: "+name)
                    with path.open("xb") as f:
                        f.write(data)
                    missing.remove(name)
    require(not missing, "release did not provide "+str(sorted(missing)))
    extra = {p.name for p in binary_dir.glob("*.dll")} - set(wanted)
    require(not extra, "unexpected runtime libraries "+str(sorted(extra)))
    print("verified runtime",len(wanted),"files",flush=True)


def setup(groups, offline):
    for group, target, meta in models():
        if group in groups:
            print(group, "verifying", target.name, meta["bytes"],flush=True)
            fetch(meta["url"],target,meta["bytes"],meta["sha256"],offline)
    if "runtime" in groups:
        install_runtime(offline)
    if "cpu" in groups:
        install_runtime(offline,cpu=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups", nargs="+",choices=["Q","Q2","G","D","runtime","cpu","all"])
    p.add_argument("--verify",action="store_true",help="Only check installed assets")
    a = p.parse_args()
    setup(["D","Q","Q2","G","runtime","cpu"] if "all" in a.groups else a.groups, a.verify)
    print("verified", *a.groups)


if __name__ == "__main__":
    main()
