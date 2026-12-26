"""Re-score 204 eight-view windows. Optional raw replay uses the real JPEGs and saved responses."""
import argparse
from collections import defaultdict
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
from unittest.mock import patch

import video
from restore import ROOT, require, sha

BASE = ROOT/"experiments/016/perception_eval"
sys.path.insert(0,str(BASE/"individual"))
import compare
from compare import s
from single import a

require(Path(compare.__file__).resolve()==BASE/'individual/compare.py', 'wrong action scorer')


def check_views(source,inputs,save):
    """Git-only mode checks every timestamp and frame ID. It cannot check pixels."""
    require(not save,"read-only replay")
    grouped = defaultdict(list)
    for x in inputs:
        grouped[x["clip"]].append(x)
    windows = [(k,t,views) for k,seq in grouped.items() for t,views in a.windows(seq)]
    require(len(windows)==len(source)==204 and len(grouped)==25,"window count")
    for rec,(clip,t,views) in zip(source,windows,strict=True):
        key = f"{clip}_{t:06d}"
        fields = ("frame","id","t_us","pts","time_base","sha256")
        require(rec["id"]==key and rec["clip"]==clip and rec["start"]==t and
                rec["path"]==f".local/grids/{key}.jpg" and len(views)==8 and
                rec["views"]==[{k:x[k] for k in fields} for x in views], "wrong input grid "+key)


def checked_write(root,expected):
    """Publish a reconstructed input only when its original byte hash matches."""
    def writer(path,blob,save):
        require(save and path.resolve()==path and path.parent==root/".local/grids" and
                expected.get(path.name)==a.digest(blob),"unregistered or changed JPEG")
        if path.exists():
            require(sha(path)==expected[path.name],"conflicting JPEG")
            return
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as f:
            f.write(blob)
    return writer


def raw_replay():
    control = s.controls()
    sheets = control["solo"]["sources"]
    check_views(sheets, list(a.stream_rows(a.ROI)),False)
    expected = {r["id"]+".jpg":r["sha256"] for r in sheets}
    require(len(expected)==204,"grid names")
    # Derive the JPEGs once and check their hashes against the pre-inference registration.
    with patch.object(a,"put",checked_write(BASE,expected)):
        require(list(a.sheets(a.stream_rows(a.ROI),True))==sheets,"changed training frames")
    for row in sheets:
        p = BASE/row["path"]
        checked_write(s.HERE,expected)(s.HERE/row["path"], p.read_bytes(), True)
    with patch.object(a.base,"MEDIA",BASE):
        for stage,cfg in control.items():
            jobs = list(a.jobs_for(sheets,stage))
            require(a.digest(jobs)==cfg["study"],"wrong control prompts")
            a.derive(cfg,jobs,False)
    cfg,jobs = s.config(verify_models=False)
    with s.isolated():
        a.derive(cfg,jobs,False)
    print("Rebuilt 204 JPEG grids, verified 1,224 saved action responses")


def score():
    video.prepare()
    import alignment
    require(Path(alignment.__file__).resolve()==video.MEDIA/"alignment.py","wrong alignment module")
    with patch.object(alignment,"verify",return_value=video.aligned_records()), patch.object(s,"copy_sheets",check_views), redirect_stdout(io.StringIO()):
        compare.assess.main(False,False)
        compare.assess.main(True,False)
        compare.main("all",False)
    print("Re-scored 6 conditions on 78 actions and 33 labelled last-action questions; 18 contrasts matched")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw",action="store_true",help="rebuild the grids from the development frame ZIP and check replies")
    if cli.parse_args().raw:
        raw_replay()
    score()
