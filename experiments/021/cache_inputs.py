"""Stage the first Colab interval's verified inputs on the same dedicated VM."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").digest()


def stage_file(src,dst):
    """Only publish complete files. A previously interrupted copy can be repaired."""
    if src.is_symlink() or not src.is_file() or dst.is_symlink():
        raise ValueError("unexpected source or cache entry")
    dst.parent.mkdir(parents=True,exist_ok=True)
    size=src.stat().st_size
    if dst.exists():
        if not dst.is_file():raise ValueError("not a regular file")
        if dst.samefile(src) or (dst.stat().st_size==size and digest(dst)==digest(src)):
            return "reused"
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix=".stage-") as temp:
        part=Path(temp)/dst.name
        if src.stat().st_dev==dst.parent.stat().st_dev:
            os.link(src,part)
            action="linked"
        else:
            shutil.copyfile(src,part)
            action="copied"
        if part.stat().st_size!=size or (not part.samefile(src) and digest(part)!=digest(src)):
            raise ValueError("cache transfer mismatch")
        if dst.exists():
            # Preserve the earlier bytes until this experiment's dedicated VM is released.
            with tempfile.NamedTemporaryFile(dir=dst.parent,prefix=".incomplete-",delete=False) as prev:
                prior=Path(prev.name)
            os.replace(dst,prior)
        os.replace(part,dst)
    return action


def collect_assets():
    workers=[p for p in Path("/tmp").glob("sg021-*") if (p/"input/verified-assets.json").is_file()]
    if len(workers)!=1:raise ValueError("expected one source")
    src=workers[0]
    cache=Path("/content/sg021-assets")
    cache.mkdir(exist_ok=True)
    if cache.is_symlink():raise ValueError("unexpected cache")
    manifest=json.loads((src/"input/verified-assets.json").read_bytes())
    indices=list((src/"input").glob("verified-[te]*.json"))
    if len(indices)!=1 or indices[0].name not in ("verified-tum.json","verified-ego.json"):
        raise ValueError("unknown source dataset")
    index=json.loads(indices[0].read_bytes())
    items=[src/"input"/k for k in [*manifest,*index["files"]]]
    wheels=sorted((src/"wheels").glob("*.whl"))
    if not items or not wheels:raise ValueError("missing input files")
    stats={}
    for source in items+wheels:
        key=source.relative_to(src)
        target=cache/key
        if not target.resolve().is_relative_to(cache) or not source.resolve().is_relative_to(src):
            raise ValueError("invalid cache path")
        action=stage_file(source,target)
        stats[action]=stats.get(action,0)+1
    print("cached",len(manifest),len(index["files"]),len(wheels),stats,
          "GiB free",round(shutil.disk_usage(cache).free/2**30,2),flush=True)


if __name__=="__main__":
    collect_assets()
