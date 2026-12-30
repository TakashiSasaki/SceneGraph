"""Common worker. Joined with one entry point by prepare.py, before Kaggle submission."""
import collections
import csv
import gzip
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timezone


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as f:
        f.write(data)
    return digest(data)


def cmd(args, cwd, timeout=360):
    proc = subprocess.run(list(map(str, args)), cwd=cwd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors='replace',
                          timeout=timeout, env={**os.environ, "GIT_TERMINAL_PROMPT":"0",
                          "PYTHONDONTWRITEBYTECODE":"1", "PYTHONUTF8":"1"})
    if proc.returncode:
        print(proc.stdout[-1800:], flush=True)
        raise RuntimeError(f"{args[0]} exited {proc.returncode}")
    return proc.stdout.strip()


def checkout(root, patterns):
    repo = 'https://github.com/TakashiSasaki/SceneGraph.git'
    root.mkdir()
    def git(*args):
        return cmd(['git','-c','credential.helper=','-c','core.autocrlf=false',*args],root)
    git('init','-q')
    git('remote','add','origin',repo)
    git('config','remote.origin.promisor','true')
    git('config','remote.origin.partialclonefilter','blob:none')
    git('fetch','--depth=1','--no-tags','--filter=blob:none','origin',SPEC["base"])
    git('sparse-checkout','set','--no-cone',*patterns)
    git('switch','-q','--detach','FETCH_HEAD')
    require(git('rev-parse','HEAD') == SPEC["base"],'source version')
    print('SOURCE', SPEC['base'],flush=True)


def run(work, target):
    started = time.perf_counter()
    report = dict(run_id=SPEC["run_id"], success=False, device="unverified", outputs={},
                  started_utc=utc(), base=SPEC["base"], machine_shape=SPEC['machine_shape'],
                  python=platform.python_version(), platform=platform.platform(), cpu=os.cpu_count())
    print("START", SPEC["run_id"], report["started_utc"], flush=True)
    try:
        require(sys.version_info >= (3,11),'Python 3.11 or later required')
        for p in ("numpy","scipy","pillow","requests","torch","torchvision","transformers"):
            try:
                report.setdefault("versions",{})[p] = importlib.metadata.version(p)
            except importlib.metadata.PackageNotFoundError:
                pass
        root = work/"project"
        checkout(root, PATTERNS)
        report['checkout_s'] = time.perf_counter()-started
        task(root, target, report)
        report['success'] = True
    except Exception as exc:
        report['error'] = type(exc).__name__ + ": " + str(exc)[:400]
        traceback.print_exc()
        raise
    finally:
        report.update(finished_utc=utc(), elapsed_s=time.perf_counter()-started)
        sha = save(target/"result.json", report)
        print("RESULT",SPEC["run_id"],sha,"success",report["success"],"bytes",(target/"result.json").stat().st_size,flush=True)


def launch():
    with tempfile.TemporaryDirectory(prefix="sg017-") as d:
        run(Path(d),Path("/kaggle/working"))
