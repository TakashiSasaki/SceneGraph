"""Fetch exactly the requested replay data, validate digests and install without overwriting runs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile
from evidence_layout import (BOX_ENCODER, CUT_RECHECK, CUT_CONTROL, CUT_VERIFIED_FILES,
                             DEADLINE_ROOTS, DEADLINE_FILES, RGB_CLIPS, K2_STAGE, K2_FILES, STAGE_SEARCH, STAGE_SEARCH_FILES, CHECKPOINT, CHECKPOINT_FILES, DEMO, DEMO_FILES, FIXTURE_MOVIE,
                             ALLOWED, AUX_DIRS, AUX_RECORD, AUX_RECIPE, REQUERY_CLIPS, LOOKUP_FILES, FINAL_STILLS, RECOGNITION, RECOGNITION_FILES, RENDER_VIEWS,
                             NESTED_FRAMES, NESTED_RECORD, NESTED_RUN)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / ".local" / "downloads"
BASE = "https://github.com/TakashiSasaki/SceneGraph/releases/download"
CHUNK = 1024 * 1024


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def valid(path, size, expected):
    return path.is_file() and (size is None or path.stat().st_size == size) and sha(path) == expected


def fetch(url, target, size, expected, offline=False):
    """Resume interrupted HTTPS downloads. Do not accept changed files or silent fallback versions."""
    require(url.startswith("https://") and re.fullmatch("[0-9a-f]{64}", expected), "bad download metadata")
    require(not target.is_symlink(), f"symlink at {target}")
    if target.exists():
        require(valid(target,size,expected), f"checksum or size mismatch, inspect existing {target}")
        return target
    if offline:
        raise FileNotFoundError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix+".partial")
    require(not temp.is_symlink(), f"symlink at {temp}")
    for i in range(4):
        offset = temp.stat().st_size if temp.is_file() else 0
        if size is not None and offset == size:
            break
        require(size is None or offset < size, f"oversized partial file {temp}")
        headers = {"Accept-Encoding":"identity", "User-Agent":"SceneGraph-reproduction"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            with urlopen(Request(url,headers=headers), timeout=120) as source:
                require(source.url.startswith("https://"), "non-HTTPS redirect")
                if source.status == 206:
                    require(source.headers.get("Content-Range","").startswith(f"bytes {offset}-"), "wrong HTTP range")
                elif source.status == 200:
                    offset = 0
                else:
                    raise ValueError("unexpected HTTP response")
                with temp.open("ab" if offset else "wb") as dest:
                    while data := source.read(CHUNK):
                        if size is not None and dest.tell()+len(data)>size:
                            raise ValueError(f"larger than pinned file {target.name}")
                        dest.write(data)
            if size is None or temp.stat().st_size == size:
                break
        except (OSError, URLError) as exc:
            if i == 3 or isinstance(exc, HTTPError) and exc.code in (401,403,404,416):
                raise
            time.sleep(2 ** i)
    require(valid(temp,size,expected), f"download does not match pinned sha256: {temp}")
    require(not target.exists(), f"concurrent download: {target}")
    temp.rename(target)
    return target


def destination(root, name):
    # Never use ZIP member paths for extraction. Only vetted logical paths are accepted.
    require(isinstance(name,str) and name.startswith(ALLOWED) and
            not any(c in name for c in ("\\",":","\0")), f"bad release path: {name!r}")
    parts = name.split("/")
    require(all(p not in ("", ".", "..") and (not p.startswith(".") or p==".local") and
                p.rstrip(". ")==p and not PureWindowsPath(p).is_reserved() for p in parts), "unsafe path "+name)
    path = root.joinpath(*parts)
    require(path.resolve()==path and path.is_relative_to(root) and not path.is_symlink(), "redirected path "+name)
    if name.startswith(STAGE_SEARCH):
        require(re.fullmatch(STAGE_SEARCH_FILES, name[len(STAGE_SEARCH):]),
                "unexpected TUM search artifact")
    if name.startswith(CHECKPOINT):
        require(name == FIXTURE_MOVIE or re.fullmatch(CHECKPOINT_FILES, name[len(CHECKPOINT):]),
                "unexpected checkpoint artifact")
    if name.startswith(DEMO):
        require(re.fullmatch(DEMO_FILES, name[len(DEMO):]), "unexpected synthetic input")
    auxiliary = next((prefix for prefix in AUX_DIRS if name.startswith(prefix)), None)
    if auxiliary:
        tail = name[len(auxiliary):]
        require(re.fullmatch(AUX_RECORD, tail) or
                (auxiliary.startswith("experiments/015/diagnostics/") and re.fullmatch(AUX_RECIPE, tail)),
                "unexpected diagnostic artifact "+name)
    if name.startswith(CUT_RECHECK):
        data=name[len(CUT_RECHECK):].split("/",2)
        require(len(data)==3 and data[0]in ("runs","reports") and data[1]in CUT_CONTROL and
                re.fullmatch(DEADLINE_FILES if data[0]=="runs" else CUT_VERIFIED_FILES,data[2]),
                "unexpected repeat file")
    if name.startswith(BOX_ENCODER):
        require(re.fullmatch(DEADLINE_FILES,name[len(BOX_ENCODER):]),"unexpected box search file")
    if name.startswith(DEADLINE_ROOTS):
        base=next(root for root in DEADLINE_ROOTS if name.startswith(root))
        require(re.fullmatch(DEADLINE_FILES,name[len(base):]),"unexpected deadline file")
    if name.startswith(K2_STAGE):
        require(re.fullmatch(K2_FILES,name[len(K2_STAGE):]),"unexpected K2 detector file")
    if name.startswith(RGB_CLIPS):
        require(name in RGB_CLIPS,"unexpected video attachment")
    household_source = name in {".local/data/household016/sources/LICENSE",
                                ".local/data/household016/sources/classes.txt",
                                ".local/data/household016/sources/YCB_LICENSE.txt"}
    if name.startswith(".local/data/household016/sources/"):
        require(household_source,"unexpected household metadata")
    if name.startswith(".local/data/household016/labels/"):
        require(re.fullmatch(r"\.local/data/household016/labels/mask(?:_visib)?/"
                             r"y0(?:49|50|59)_[0-9]{8}_00000[0-5]\.png",name),"unexpected mask")
    require(household_source or name == FIXTURE_MOVIE or name in RGB_CLIPS or path.suffix.lower() in {".bin",".npy",".npz",".tsv",".jsonl",".json",".gz",".png",
            ".jpg",".exr",".log",".md",".py",".mp4"}, "unexpected file type "+name)
    if name.startswith(".local/data/perception_valid016/videos/"):
        require(re.fullmatch(r"video_[0-9]+\.mp4",path.name) and len(parts)==5,"unexpected validation video")
    if name.startswith("experiments/016/perception_valid/media/.local/frames/"):
        require(re.fullmatch(r"video_[0-9]+_[0-9]{6}\.jpg",path.name) and parts[-2]=="frames"
                and len(parts)==7,"unexpected validation frame")
    if name.startswith(NESTED_FRAMES):
        require(re.fullmatch(r"n0[1-3]_[0-9]{8}\.png",name[len(NESTED_FRAMES):]),"unexpected unboxing frame")
    if name.startswith(NESTED_RUN):
        require(re.fullmatch(NESTED_RECORD,name[len(NESTED_RUN):]),"unexpected unboxing record")
    if name.startswith(RENDER_VIEWS):
        require(name in RENDER_VIEWS,"unexpected view attachment")
    if name.startswith(LOOKUP_FILES):
        require(name in LOOKUP_FILES,"unexpected household output")
    if name.startswith(FINAL_STILLS):
        rel=name[len(FINAL_STILLS):]
        require(rel.startswith(("public-v1/","render-v1/","extra-views-v1/")) and re.fullmatch(RECOGNITION_FILES,rel),
                "unexpected full recognition file")
    if name.startswith(RECOGNITION):
        require(re.fullmatch(RECOGNITION_FILES,name[len(RECOGNITION):]),"unexpected recognition file")
    if name.startswith(".local/cpu-still/"):
        require(len(parts)>=4 and re.fullmatch(r"cpu-[A-Za-z0-9_-]{1,32}", parts[2]) and
                path.suffix.lower() in {".bin",".npz",".json",".jsonl",".jpg",".log"},
                "unexpected CPU artifact")
    if path.suffix.lower()==".mp4" and name not in RGB_CLIPS:
        require(re.fullmatch(r"\.local/data/perception(?:_valid)?016/videos/video_[0-9]+\.mp4",name),"unexpected recording")
    if path.suffix.lower() in {".py",".md"}:
        require("recipe" in parts and ("runs" in parts or auxiliary), "unexpected source file "+name)
    return path


def verify_index(root, z, meta):
    rows = json.loads(z.read("index.json"))
    require(len(rows)==meta["files"] and sum(r[2] for r in rows)==meta["expanded"], "bad index size")
    keys, names = set(), set()
    entries = []
    for rel, key, size in rows:
        require(re.fullmatch(r"[a-f0-9]{64}", key) and isinstance(size,int) and size>=0, "invalid blob")
        require(rel.casefold() not in names, "duplicate logical file "+rel)
        names.add(rel.casefold())
        blob = "sha256/"+key
        require(z.getinfo(blob).file_size == size, "size differs "+rel)
        keys.add(blob)
        entries.append((destination(root,rel),key,size))
    require(len(keys)==meta["unique"] and len(z.namelist())==len(keys)+1 and
            set(z.namelist())==keys|{"index.json"}, "unexpected ZIP entries")
    return entries


def restore(archive, meta, root, verify=False, link=False):
    require(valid(archive,meta["bytes"],meta["sha256"]), f"unverified archive {archive}")
    seen = {}
    written = 0
    with ZipFile(archive) as z:
        entries = verify_index(root, z, meta)
        for path, key, size in entries:
            if path.exists() or verify:
                require(valid(path,size,key), f"missing or changed: {path}")
            else:
                path.parent.mkdir(parents=True,exist_ok=True)
                if link and key in seen:
                    os.link(seen[key],path)
                else:
                    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
                        temp = Path(tmp.name)
                        try:
                            h = hashlib.sha256()
                            with z.open("sha256/"+key) as data:
                                while buf := data.read(CHUNK):
                                    h.update(buf)
                                    tmp.write(buf)
                            require(tmp.tell()==size and h.hexdigest()==key, f"invalid payload {path}")
                            tmp.close()
                            # Same-directory exclusive creation; never overwrite an older run.
                            if os.name=="nt":
                                temp.rename(path)
                            else:
                                os.link(temp,path)
                        finally:
                            tmp.close()
                            temp.unlink(missing_ok=True)
                written += 1
            seen.setdefault(key,path)
    return written


def catalog():
    return json.loads((HERE/"assets.json").read_bytes())


def resolve(data, identifiers):
    names = []
    for ident in identifiers:
        for k in data["groups"].get(ident,[ident]):
            require(k in data["files"], f"unknown package {k}")
            if k not in names:
                names.append(k)
    return names


def install(data, names, cache=CACHE, offline=False, verify=False, download_only=False, link=False):
    for name in resolve(data,names):
        meta = data["files"][name]
        print(name, f"{meta['bytes']/2**20:.1f} MiB",flush=True)
        archive = cache/(name+".zip")
        url = f"{BASE}/{meta['release']}/{archive.name}"
        fetch(url,archive,meta["bytes"],meta["sha256"],offline)
        if not download_only:
            written = restore(archive,meta,ROOT,verify,link)
            print("  verified",meta["files"],"created",written,flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("packages",nargs="*")
    cli.add_argument("--cache",type=Path,default=CACHE)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--link",action="store_true",help="Hard-link identical immutable files within each ZIP")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true",help="Check installed files without restoring missing ones")
    mode.add_argument("--download-only",action="store_true")
    mode.add_argument("--list",action="store_true")
    args = cli.parse_args()
    data = catalog()
    if not args.packages or args.list:
        for key in [*data["groups"],*data["files"]]:
            names = resolve(data,[key])
            size,raw = [sum(data["files"][n][field] for n in names)/2**20 for field in ("bytes","expanded")]
            print(f"{key:<41} download {size:8.1f} MiB   expanded {raw:8.1f} MiB")
        return
    install(data,args.packages,args.cache,args.offline,args.verify,args.download_only,args.link)


if __name__ == "__main__":
    main()
