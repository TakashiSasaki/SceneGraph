"""Install one public DINO ZIP in an isolated checkout and run the original CPU deep verification."""
import argparse
import ast
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import archives
from capture import ROOT,WORK,RECORDS,require,read,packed,put
from control import worker

def replay(number,cache,record=False):
    start=time.perf_counter()
    now=datetime.now(timezone.utc).isoformat()
    path,=RECORDS.glob(f"sg018-*/job-{number:04d}.json")
    row=read(path)
    rid=path.parent.name
    name=row["archive"]["name"]
    dataset,clip,part=row["args"]
    require(2*row["frames"]==row["audit"]["records"] and name.startswith("fd-v1-"),"not a DINO partition")
    namespace=worker()
    specs=[":(glob)"+s[1:]+("**" if s.endswith("/") else "") for s in namespace["PATTERNS"]]
    files=subprocess.check_output(["git","ls-files","-z","--",*specs],cwd=ROOT)
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="review-") as d:
        wd=Path(d).resolve()
        require(wd.parent==WORK.resolve(),"unexpected checkout")
        subprocess.run(["git","checkout-index","--prefix="+wd.as_posix()+"/","-z","--stdin"],input=files,
                       check=True,cwd=ROOT)
        namespace["normalize"](wd)
        exp=wd/"experiments/016"
        old=ROOT/"experiments/016"
        video,=[v for v in read(exp/(dataset+"_sources.json"))["clips"] if v["clip_id"]==clip]
        destination=(exp/video["path"]).resolve()
        require(destination.is_relative_to(wd),"invalid movie path")
        for target in [destination,wd/".local/weights/grounding-dino-tiny/tokenizer.json"]:
            source=(ROOT/target.relative_to(wd)).resolve(strict=True)
            require(source.is_relative_to(ROOT),"bad source")
            target.parent.mkdir(parents=True,exist_ok=True)
            os.link(source,target)
        with patch.object(archives,"ROOT",wd):
            archives.process(rid,number,cache,offline=True,install_run=True)
        t=time.perf_counter()
        p=subprocess.run([sys.executable,"-B","-X","utf8","-u","experiments/016/frame_dino/run_dino.py",
                          "verify",dataset,clip,part],cwd=wd,stdin=subprocess.DEVNULL,check=True,
                         env={**os.environ,"CUDA_VISIBLE_DEVICES":"","PYTHONPATH":str(old/".local/video"),
                              "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"},
                         stdout=subprocess.PIPE,text=True,encoding="utf8")
        audit=ast.literal_eval(p.stdout.strip().splitlines()[-1])
        require(audit==row["audit"],"CPU audit differs from Kaggle")
        receipt=dict(number=number,sha256=row["archive"]["sha256"],started_utc=now,
                     ended_utc=datetime.now(timezone.utc).isoformat(),verify_s=time.perf_counter()-t,
                     with_setup_s=time.perf_counter()-start,audit=audit,python=sys.version.split()[0])
        if record:put(path.parent/f"pc-replay-{number:04d}.json",packed(receipt))
    print("PC audit matches",number,audit["frames"],audit["arrays"],round(receipt["verify_s"],2))

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int)
    cli.add_argument("--cache",required=True,type=Path)
    cli.add_argument("--record",action="store_true")
    args=cli.parse_args()
    replay(args.number,args.cache.resolve(),args.record)
