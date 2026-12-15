"""Register 160 image-only requests. Only the explicit D command can start a detector."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import io
import sys
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
MEDIA = EXP/"dense_media"
INPUT = MEDIA/"inputs.jsonl"
FOLDER = HERE/".local/runs/dense-d-v1"
REG = HERE/"registration"
sys.path.insert(0,str(EXP/"objects_transfer"))
import record
from record import d,boundary,ROOT,read,sha,stream_rows,digest,packed

LABELS = ("bottle","box","can","pouch")
SINGLE = [word+"." for word in LABELS]
QUERIES = {"single":SINGLE,"joint":[" ".join(SINGLE)]}
ARMS = {f"{mode}-b{int(th*100)}-{nms}-{edge}-{cap or 'all'}":
        dict(mode=mode,threshold=th,nms=.5 if nms=="nms50" else None,boundary=edge,cap=cap)
        for mode in QUERIES for th in (.30,.20) for nms in ("nms50","raw")
        for edge in ("original","omit","clip1px") for cap in (12,24,None)}
MAIN = [f"{mode}-b30-nms50-clip1px-all" for mode in QUERIES]
VER = [HERE/"PLAN.md",Path(__file__),HERE/"dense_post.py",Path(record.__file__),
       EXP/"objects_transfer/replay.py",EXP/"recognition.py",Path(boundary.__file__),
       *(EXP.parent/"015"/name for name in ("sg_log.py","run_detector.py","run_core.py",
                                            "detector.py","detector_extras.py"))]


def require(value,message):
    if not value:
        raise ValueError(message)


def frame_bytes(row):
    path = (ROOT/row["path"]).resolve()
    require(path.is_relative_to(ROOT) and path.relative_to(ROOT).as_posix()==row["path"],
            "noncanonical image path")
    raw = path.read_bytes()
    require(digest(raw)==row["sha256"] and row["id"]=="z"+row["sha256"][:16],"changed image")
    with Image.open(io.BytesIO(raw)) as im:
        require(im.format=="PNG" and im.size==(1280,720)==(row["width"],row["height"]),"wrong PNG size")
        im.verify()
    return raw


def inputs():
    rows = list(stream_rows(INPUT))
    require(len(rows)==len({r["id"] for r in rows})==len({r["sha256"] for r in rows})==32,
            "need 32 distinct inputs")
    for row in rows:
        require(set(row)=={"id","path","sha256","width","height"},"unexpected metadata")
        frame_bytes(row)
    return rows


def jobs(rows):
    for row in rows:
        for mode,queries in QUERIES.items():
            for i,q in enumerate(queries):
                yield dict(task_id=record.tid(mode,row["id"],i),condition="D-"+mode,stage="D",
                           unit=row["id"],image=row["sha256"],query=q)


def outputs(rows):
    for row in rows:
        for name,arm in ARMS.items():
            mode = arm["mode"]
            yield dict(id=row["id"],condition=name,
                       parents=[record.tid(mode,row["id"],i) for i in range(len(QUERIES[mode]))])


def manifest():
    rows = inputs()
    requests = list(jobs(rows))
    planned = list(outputs(rows))
    require(len(requests)==len({r["task_id"] for r in requests})==160 and
            len(planned)==len({(r["id"],r["condition"]) for r in planned})==2304,"incomplete design")
    asset = read(d.ASSETS)
    for f in asset["files"]:
        require(sha(d.WEIGHTS/f["name"])==f["sha256"],"changed detector weights")
    return dict(run_id=FOLDER.name,split="development",source=sha(INPUT),sources=rows,
                labels=list(LABELS),queries=QUERIES,arms=ARMS,primary=MAIN,text_threshold=.25,
                detector=sha(d.ASSETS),weights=asset,code={p.relative_to(ROOT).as_posix():sha(p) for p in VER},
                request_count=len(requests),requests=digest(requests),output_count=len(planned),
                outputs=digest(planned))


def fixed(path,data,save):
    require(path==path.resolve() and path.is_relative_to(HERE),"unexpected output path")
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as out:
            out.write(data)
    require(path.read_bytes()==data,"changed or missing "+path.name)


def registration(cfg,save=False):
    requests = list(jobs(cfg["sources"]))
    planned = list(outputs(cfg["sources"]))
    require(cfg["requests"]==digest(requests) and cfg["outputs"]==digest(planned),"different request order")
    fixed(REG/"manifest.json",packed(cfg)+b"\n",save)
    for name,entries in (("requests",requests),("outputs",planned)):
        fixed(REG/(name+".jsonl"),b"".join(packed(r)+b"\n" for r in entries),save)
    return requests


@contextmanager
def original_worker():
    # Limit the existing journal, GPU lock, restart and replay logic to this experiment.
    with patch.multiple(record,FOLDER=FOLDER,registration=registration,frame_bytes=frame_bytes,VER=VER):
        yield


def launch(cfg):
    require(FOLDER.resolve()==FOLDER,"wrong output folder")
    with original_worker():
        record.run(cfg,"D")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("plan","check","D"))
    args = parser.parse_args()
    cfg = manifest()
    registration(cfg,args.step=="plan")
    print("registered",cfg["request_count"],"forwards",cfg["output_count"],"reductions",digest(cfg),flush=True)
    if args.step=="D":
        launch(cfg)
