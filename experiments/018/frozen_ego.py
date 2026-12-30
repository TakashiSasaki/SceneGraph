"""Audit jobs 492..498 from the released DINO snapshot while 477 appends VLM records elsewhere."""
import hashlib,json,os,sys,tempfile,zipfile
from pathlib import Path
from cpu import ROOT,run

def file_sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def snapshot(wd):
    src=ROOT/"experiments/016"
    def link(p,dest=None):
        p=p.resolve(strict=True)
        out=(wd/(dest if dest is not None else p.relative_to(ROOT))).resolve()
        if not p.is_relative_to(ROOT) or not out.is_relative_to(wd) or not p.is_file():
            raise ValueError("unexpected input path")
        out.parent.mkdir(exist_ok=True,parents=True)
        if not out.exists():os.link(p,out)
        elif not out.samefile(p):raise ValueError("duplicate destination")
    exp=ROOT/"experiments"
    for key in ("001/results/dino-smoke/model.json","003/config.json","014/preflight.json","015/conditions.tsv"):
        link(exp/key)
    for sub in ("015","016","016/frame_inputs","016/frame_dino","016/frame_one","016/objects_replica/record"):
        for f in (exp/sub).glob("*.py"):link(f)
    for sub in ("frame_inputs/reports","frame_stage/plan","frame_dino/plan"):
        for f in (src/sub).iterdir():
            if f.is_file():link(f)
    for name in ["conditions.tsv","ego_attribution.json",*[d+s for d in ("tum","ego") for s in ("_sources.json","_frames.jsonl")],
                 "inputs/tum.jsonl","inputs/ego.jsonl"]:
        link(src/name)
    link(ROOT/".local/weights/grounding-dino-tiny/tokenizer.json")
    clips=json.loads((src/"ego_sources.json").read_bytes())["clips"]
    for clip in clips:link(src/clip["path"])
    for row in (src/"inputs/ego.jsonl").read_text("utf8").splitlines():
        p=ROOT/json.loads(row)["path"]
        if p.is_file():link(p)
    archive=ROOT/".local/evidence/k2-detector-ego.zip"
    ref=json.loads((ROOT/"reproduce/assets.json").read_bytes())["files"]["k2-detector-ego"]
    if file_sha(archive)!=ref["sha256"]:raise ValueError("changed snapshot archive")
    with zipfile.ZipFile(archive) as z:
        index=json.loads(z.read("index.json"))
    prefix=".local/k2-detectors-016/runs/ego-k2-v1/"
    for path,h,n in index:
        if not path.startswith(prefix) or ".." in Path(path).parts:raise ValueError("unexpected entry")
        p=ROOT/path
        if p.stat().st_size!=n or file_sha(p)!=h:raise ValueError("frozen file mismatch "+path)
        link(p,Path("experiments/016/runs/ego-k2-v1")/path[len(prefix):])
    print("verified snapshot",ref["sha256"],len(index),flush=True)

if __name__=="__main__":
    out=Path(sys.argv[1]).resolve()
    if not out.is_relative_to(ROOT/".local/018") or out.exists():raise ValueError("new result directory required")
    with tempfile.TemporaryDirectory(dir=out.parent,prefix="k2-") as root:
        wd=Path(root).resolve()
        if wd.parent!=out.parent:raise ValueError("wrong staging path")
        snapshot(wd)
        run(out,"frozen",wd)
