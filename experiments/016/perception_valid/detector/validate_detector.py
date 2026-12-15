"""Run the prespecified three prompt groups on validation images. Never read annotations."""
import argparse
from collections import Counter
from contextlib import contextmanager,redirect_stdout
import io
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent/"media"
DEV = HERE.parents[1]/"perception_eval"
sys.path.insert(0,str(DEV/"five"))
import run_five as five
from run_five import old,base,read,digest,sha,packed,check,replay,stream_rows
RUN = HERE/".local/runs/detector-valid-v1"
QUERIES = {"grouped":old.QUERIES["grouped"],"five":[five.QUERY],"single":old.QUERIES["single"]}
ARMS = tuple(f"{g}-{v}" for g in QUERIES for v in old.CUTS)
RECIPE = [p for p in old.RECIPE if p.name not in ("PLAN.md","decode.py","pick.py")] + [
    HERE.parent/"PLAN.md",Path(__file__).resolve(),Path(five.__file__),Path(five.tensors.__file__),
    MEDIA/"decode.py"]


@contextmanager
def environment():
    check(len(RECIPE)==len({p.name for p in RECIPE}),"recipe name collision")
    with patch.multiple(old,HERE=HERE,MEDIA=MEDIA,RUN=RUN,ROI=MEDIA/"inputs.jsonl",QUERIES=QUERIES,RECIPE=RECIPE), \
            patch.object(base,"MEDIA",MEDIA):
        yield


def config(save):
    baseline = read(DEV/"registration/config.json")
    control = read(DEV/"five/registration/config.json")
    check(baseline["queries"]==old.QUERIES and control["queries"]==five.QUERIES and
          " ".join(QUERIES["single"])==five.QUERY and len(QUERIES["grouped"])==5 and
          ARMS==("grouped-30","grouped-20","five-30","five-20","single-30","single-20"),"condition drift")
    clips = (MEDIA/"selected_ids.txt").read_text().splitlines()
    development = (DEV.parent/"perception_media/selected_ids.txt").read_text().splitlines()
    check(0<len(clips)<=25 and len(set(clips))==len(clips) and not set(clips).intersection(development),
          "invalid or reused clips")
    prev = {x["sha256"] for x in baseline["sources"]}
    stats = read(MEDIA/"reproduction.json")
    check(set(stats["clips"])==set(clips) and sha(MEDIA/"inputs.jsonl")==stats["inputs"],"media changed")
    files = {}
    def collect(path,content,_):
        check(path.parent==HERE/"registration" and path.name not in files,"registration destination")
        files[path.name] = content
    with environment(),patch.object(old,"put",collect),redirect_stdout(io.StringIO()):
        cfg,jobs = old.config(False)
    n = len(cfg["sources"])
    check(n==stats["detection"] and len(jobs)==11*n==cfg["n"] and cfg["outputs"]==6*n
          and cfg["versions"]==baseline["versions"]==control["versions"]
          and cfg["cuts"]==baseline["cuts"]==control["cuts"] and cfg["run"]==RUN.name,"count or model")
    check(len({x["id"] for x in cfg["sources"]})==n and
          all(x["sha256"] not in prev for x in cfg["sources"]),"duplicate detection frame")
    check(set(files)=={"tasks.jsonl","predictions.jsonl","config.json"},"registration")
    for name,data in files.items():
        old.put(HERE/"registration"/name,data,save)
    print(RUN.name,len(clips),n,len(jobs),cfg["outputs"],digest(cfg),flush=True)
    return cfg,jobs


def derive(cfg,jobs,save):
    initial = five.snapshot(RUN,cfg)
    starts = [a["task_id"] for a in stream_rows(RUN/"attempts.jsonl")
              if a["event"]=="start" and a["attempt_no"]==1]
    check(starts==[t["task_id"] for t in jobs],"missing or reordered tasks")
    tasks = {t["task_id"]:t for t in jobs}
    for t in stream_rows(RUN/"tasks.jsonl"):
        check(t["meta"]=={"query":tasks[t["task_id"]]["query"]} and not t.get("cacheable",False)
              and t["state"] in ("planned","running","finished"),"prompt mismatch or reuse")
    for name in ("attempts","artifacts"):
        check(all(a["run_id"]==cfg["run"] for a in stream_rows(RUN/(name+".jsonl"))),"foreign records")
    outputs,states,receipts = replay.audit(RUN,cfg,jobs,False)
    decoded = five.reconstruct(RUN,jobs,outputs,receipts)
    rows = list(old.predict(cfg["sources"],decoded,states))
    check(rows==list(old.predict(cfg["sources"],outputs,states)) and len(rows)==cfg["outputs"] and
          digest([dict(id=x["id"],condition=x["condition"]) for x in rows])==cfg["units"],"candidate drift")
    files = {"attempts.jsonl.gz":replay.compress(receipts),"candidates.jsonl.gz":replay.compress(rows)}
    report = dict(job=digest(cfg),tasks=Counter(states.values()),attempts=len(receipts),
                  seconds=sum(x["seconds"] or 0 for x in receipts),outputs=Counter(x["status"] for x in rows),
                  hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(report)+b"\n"
    check(five.snapshot(RUN,cfg)==initial,"journal changed")
    replay.store(files,HERE/"predictions",save)
    print(report,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["freeze","check","D","derive"])
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    if args.save and args.stage!="derive":
        parser.error("--save is for derive")
    cfg,jobs = config(args.stage=="freeze")
    with environment():
        if args.stage=="D":
            old.run(cfg,jobs)
        elif args.stage=="derive":
            derive(cfg,jobs,args.save)
