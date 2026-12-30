"""Replay the historical DINO box control, isolated from subsequently appended local VLM logs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from prepare import HERE,ROOT,PREV,WORK

def worker():
    ctx={}
    code=(PREV/"worker.py").read_text("utf8")+"\n"
    code+=(HERE/"inputs.py").read_text("utf8").split("VERIFY=r")[0]+"\n"
    code+=(HERE/"lookup.py").read_text("utf8")
    exec(compile(code,"018-query-worker","exec"),ctx)
    return ctx

def check(archive):
    namespace=worker()
    if not archive.is_file():raise FileNotFoundError(archive)
    WORK.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage(WORK).free<6*2**30:raise OSError("insufficient working space")
    paths=[":(glob)"+s[1:]+("**" if s.endswith("/") else "") for s in namespace["PATTERNS"]]
    files=subprocess.check_output(["git","ls-files","-z","--",*paths],cwd=ROOT)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="control-") as temp:
        wd=Path(temp).resolve()
        if wd.parent!=WORK.resolve():raise ValueError("unexpected checkout")
        subprocess.run(["git","checkout-index","--prefix="+wd.as_posix()+"/","-z","--stdin"],
                       cwd=ROOT,input=files,check=True)
        cache=wd/".local/evidence"
        cache.mkdir(exist_ok=True,parents=True)
        os.link(archive,cache/"016-inventory.zip")
        namespace["normalize"](wd)
        namespace["release_parents"](wd,"ego",control_only=True)
        env={**os.environ,"PYTHONPATH":str(ROOT/"experiments/016/.local/video"),
             "CUDA_VISIBLE_DEVICES":"","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
             "OMP_NUM_THREADS":"1","PYTHONUTF8":"1"}
        return namespace["control"](wd,env)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=ROOT/".local/evidence/016-inventory.zip")
    check(parser.parse_args().archive.resolve())
