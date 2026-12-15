"""Register, execute and audit bare S/B/F/T. No scoring or loading reference annotations."""
import argparse
from collections import Counter
import gzip
import importlib.metadata
import io
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

from PIL import Image
import reconstruct as tensors
from reconstruct import require

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent / "media"
BATCH = HERE.parents[1] / "objects_transfer/batches"
sys.path.insert(0,str(BATCH))
import group as g
from group import digest, packed, read, sha, stream_rows

RUN = HERE / ".local/runs/objects-replica-v1"
REPORT = HERE / "reports"
INPUT = MEDIA / "images.jsonl"
INPUT_SHA = "5841e88d0917e65a2b654f6e3700ad91f8f1573f7fb2fb00181491d10805fe87"
OLD_ROWS = "dcd026385fc3d7272176e1d1cb41dda108850bca547372d50b02ef0bc52e8e5b"
PRIOR = BATCH / "reports"
KEYS = ("fixed","two","five","ten")
METHODS = ["bare-"+key for key in KEYS]
WORDING = {"fixed":g.b.QUERIES["bare"],**{k:g.chunks("bare")[k] for k in KEYS[1:]}}
RECIPE = [Path(__file__).resolve(),Path(tensors.__file__),HERE/"PLAN.md",
          *(p for p in g.RECIPE if p.name != "PLAN.md")]
PINS = {g.b.HERE/"registration/manifest.json":"52b0143ed501f695b7809b9b9aef6c0859a79921eb85548e6ab0f6da412d295e",
        BATCH/"registration.json":"face4dc95753dcbdd9e3dab44998c3c097d89dcdb920884027a401b352f49e9d",
        BATCH/"consensus/PLAN.md":"5b0a9e96aec48d8cad45d900f0b02551a82f968aea1314bb75ff37de561a3b1c",
        PRIOR/"receipt.json":"467c45ec17e562c1eaed1b5a6318b219d823e8773409f9537aa6aa29654977f2",
        g.d.ASSETS:"3fec8603d1027bd9a3e3b74746a6a56cac74999446ba1658b5c56e1736c377f7"}


def baseline():
    for p, pin in PINS.items():
        require(sha(p)==pin,"old config changed: "+str(p))
    batch = read(BATCH/"registration.json")
    single = read(g.b.HERE/"registration/manifest.json")
    require(batch["code"] == {p.name:sha(p) for p in g.RECIPE} and
            batch["parent"] == digest(single) and batch["sources"] == single["sources"]
            and len(batch["sources"])==56 and single["queries"] == g.b.QUERIES and
            batch["queries"]["bare"] == g.chunks("bare"),"old implementation drift")
    return single,batch


def check_images(rows, old, media):
    require(0<len(rows)<=90, "empty or oversized source list")
    for field in ("id","sha256"):
        keys = {r[field] for r in rows}
        require(len(keys)==len(rows) and not keys.intersection(r[field] for r in old),
                "duplicate or old image "+field)
    with patch.object(g.b,"MEDIA",media):
        for r in rows:
            ident = r["id"]
            require(set(r)=={"id","path","width","height","sha256"} and
                    re.fullmatch("[0-9a-f]{16}",ident) and r["path"]==f".local/images/{ident}.jpg"
                    and type(r["width"]) is type(r["height"]) is int, "wrong input schema")
            raw = g.b.frame_bytes(r)
            with Image.open(io.BytesIO(raw)) as im:
                require(im.format=="JPEG" and im.size==(r["width"],r["height"]) and
                        im.getexif().get(274,1)==1,"wrong JPEG or dimensions")
                im.verify()


def schedule(rows):
    jobs,units = [],[]
    for row in rows:
        for k, words in WORDING.items():
            units.append(dict(id=row["id"],condition="bare-"+k))
            for j,query in enumerate(words):
                tid = g.b.tid("bare",row["id"],j) if k=="fixed" else g.ident("bare",k,row,j)
                jobs.append(dict(task_id=tid,condition="D-bare" if k=="fixed" else "bare-"+k,
                                 stage="D",unit=row["id"],image=row["sha256"],query=query))
    require(len(jobs)==18*len(rows)==len({j["task_id"] for j in jobs})
            ==len({(j["image"],j["query"]) for j in jobs}),"request collision")
    return jobs,units


def jsonlines(seq):
    return b"".join(packed(x)+b"\n" for x in seq)


def config(save=False):
    _,batch = baseline()
    lock = read(HERE/"control.json")
    require(lock["code"]==recipe() and lock["matched"]==224 and lock["npz"]==1008
            and lock["records"]==OLD_ROWS,
            "first verify the old 56-image replay")
    raw = INPUT.read_bytes()
    require(raw.endswith(b"\n") and digest(raw)==INPUT_SHA,"incomplete or changed inputs")
    rows = list(map(json.loads,raw.splitlines()))
    check_images(rows,batch["sources"],MEDIA)
    jobs,units = schedule(rows)
    for asset in read(g.d.ASSETS)["files"]:
        require(sha(g.d.WEIGHTS/asset["name"])==asset["sha256"],"changed DINO model or tokenizer")
    cfg = dict(run=RUN.name,phase="replica-bare",source=digest(raw),sources=rows,conditions=METHODS,
               labels=list(g.b.LABELS),queries=WORDING,calls=len(jobs),jobs=digest(jobs),outputs=len(units),
               units=digest(units),code=recipe(),control=sha(HERE/"control.json"),model=sha(g.d.ASSETS),
               versions={k:importlib.metadata.version(k) for k in
                         ("torch","torchvision","numpy","transformers","tokenizers","Pillow")})
    g.re.store({"tasks.jsonl":jsonlines(jobs),"units.jsonl":jsonlines(units),
                "registration.json":packed(cfg)+b"\n"},HERE,save)
    print("registered",len(rows),"images",len(jobs),"requests",len(units),"outputs",digest(cfg),flush=True)
    return cfg,jobs


def recipe():
    files = {p.name:sha(p) for p in RECIPE}
    require(len(files)==len(RECIPE),"recipe filename collision")
    return files


def run(cfg,jobs):
    # Reuse the previous GPU lock, writer lock, pending-task selection, recovery and GPU monitor.
    with patch.object(g,"RUN",RUN),patch.object(g,"RECIPE",RECIPE),patch.object(g.b,"MEDIA",MEDIA):
        g.run(cfg,jobs)


def aggregate(rows,results):
    return {r["id"]:{"bare-"+k:g.one(r,"bare",k,results,results) for k in KEYS} for r in rows}


def flatten(archive):
    return (dict(id=i,method=k,**v) for i,arm in archive.items() for k,v in arm.items())


def raw_replay(jobs,selected,files,receipts):
    """Only selected, valid rows reach the common candidate builder."""
    tok = tensors.native_tokenizer(g.d)
    res,checks = {},[]
    evidence = {a["task"]:a for a in receipts if a["selected"]}
    require(len(evidence)==sum(a["selected"] for a in receipts),"duplicate selected attempt")
    for job in jobs:
        tid = job["task_id"]
        info = evidence[tid]
        require((tid in selected)==(info["outcome"]=="ok"),"outcome mismatch")
        if tid not in selected:
            continue
        folder = files[tid]
        path = (folder/info["path"]).resolve()
        aid = info["attempt"]
        require(path==folder/"raw"/aid[:2]/aid/"output.json" and sha(path)==info["sha256"],
                "foreign or changed output")
        spec = g.re.expected(job,None)
        res[tid],item = tensors.from_npz(path.parent/"raw.npz",selected[tid],spec,tok,sha)
        checks.append(dict(task=tid,attempt=aid,**item))
    return res,checks


def stats(checks):
    return dict(npz=len(checks),rows=sum(x["rows"] for x in checks),
                score_differences=sum(x["score_differences"] for x in checks),
                maximum_score_difference=max((x["maximum_score_difference"] for x in checks),default=0.))


def control(save=False):
    """Old 56-image cohort only. Verify original config and attempt history before comparison."""
    import torch
    torch.set_num_threads(1)
    single,batch = baseline()
    rows = batch["sources"]
    prior = read(PRIOR/"receipt.json")
    require(digest(batch)==prior["cfg"] and sha(g.PRIOR/"receipt.json")==prior["prior"] and
            sha(g.b.INPUT)==single["source"]==batch["source"] and
            read(g.PRIOR/"receipt.json")["job"]==digest(single),"prior source changed")
    jobs,_ = schedule(rows)
    expected = {j["task_id"]:j for j in jobs}
    selected,folders,attempts = {},{},[]
    for folder,cfg,original,report in [(g.b.FOLDER,single,list(g.b.plan(rows)),g.PRIOR),
                                      (g.RUN,batch,list(g.plan(rows)),PRIOR)]:
        require(digest(original)==cfg.get("jobs",cfg.get("requests")),"prior job plan changed")
        results,_,log = g.re.audit(folder,cfg,original,False)
        path = report/"attempts.jsonl.gz"
        require(sha(path)==read(report/"receipt.json")["files"][path.name] and
                gzip.decompress(path.read_bytes())==jsonlines(log),"prior attempt history changed")
        for j in original:
            tid = j["task_id"]
            if tid in expected:
                require(j==expected[tid] and tid not in folders,"query mismatch")
                selected[tid],folders[tid] = results[tid],folder
        attempts.extend(a for a in log if a["task"] in expected)
    rebuilt,checks = raw_replay(jobs,selected,folders,attempts)
    archive = aggregate(rows,rebuilt)
    candidate = PRIOR/"records.jsonl.gz"
    require(sha(candidate)==prior["files"][candidate.name],"changed candidate archive")
    with gzip.open(candidate,"rb") as f:
        old = [r for r in map(json.loads,f) if r["method"] in METHODS]
    # Compare the full native records, including all request references and traces.
    actual = list(flatten(archive))
    require(len(checks)==len(jobs)==1008 and len(actual)==224 and old==actual
            and digest(jsonlines(actual))==OLD_ROWS
            and all(r["status"]=="ok" for r in actual),"old replay mismatch")
    evidence = dict(code=recipe(),prior=sha(candidate),registration=sha(BATCH/"registration.json"),
                    images=len(rows),matched=len(actual),records=digest(jsonlines(actual)),
                    nodes={k:sum(len(x[k]["nodes"]) for x in archive.values()) for k in METHODS},
                    replay=digest(jsonlines(checks)),**stats(checks))
    print("old CPU control", {k:v for k,v in evidence.items() if k!="code"},flush=True)
    g.re.store({"control.json":packed(evidence)+b"\n"},HERE,save)
    return evidence


def snapshot(folder,cfg):
    for filename,expected in cfg["code"].items():
        require(sha(folder/"recipe"/filename)==expected,"recipe changed: "+filename)
    names = ("manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl")
    for name in names[1:]:
        with (folder/name).open("rb") as f:
            f.seek(-1,2)
            require(f.read()==b"\n","partial source ledger")
    return {name:sha(folder/name) for name in names}


def export(folder,cfg,jobs,media):
    import torch
    torch.set_num_threads(1)
    pin = snapshot(folder,cfg)
    require(digest(jobs)==cfg["jobs"] and len(jobs)==cfg["calls"],"request registration")
    specs = {j["task_id"]:j for j in jobs}
    for task in stream_rows(folder/"tasks.jsonl"):
        require(task["meta"]=={"query":specs[task["task_id"]]["query"]} and
                task["state"] in ("planned","running","finished"),"changed query or shared request")
    for log in ("attempts","artifacts"):
        for event in stream_rows(folder/(log+".jsonl")):
            require(event["run_id"]==folder.name and event["task_id"] in specs,"foreign record")
    with patch.object(g.b,"MEDIA",media):
        results,states,attempts = g.re.audit(folder,cfg,jobs,False)
    require(len(states)==len(jobs)==sum(a["selected"] for a in attempts),"unselected request")
    rebuilt,checks = raw_replay(jobs,results,dict.fromkeys(states,folder),attempts)
    rows = cfg["sources"]
    archive = aggregate(rows,rebuilt)
    units = [dict(id=i,condition=k) for i,arm in archive.items() for k in arm]
    require(len(units)==cfg["outputs"] and digest(units)==cfg["units"] and
            archive==aggregate(rows,results),"candidate mismatch")
    files = {"records.jsonl.gz":g.re.compress(flatten(archive)),"attempts.jsonl.gz":g.re.compress(attempts),
             "arrays.jsonl.gz":g.re.compress(checks)}
    receipt = dict(run=folder.name,cfg=digest(cfg),source=cfg["source"],ledger=pin,images=len(rows),
                   calls=len(jobs),outputs=len(units),attempts=len(attempts),outcomes=Counter(states.values()),
                   seconds=sum(a["seconds"] or 0 for a in attempts),
                   missing_durations=sum(a["seconds"] is None for a in attempts),
                   statuses=Counter(r["status"] for r in flatten(archive)),
                   files={k:digest(v) for k,v in files.items()},**stats(checks))
    files["receipt.json"] = packed(receipt)+b"\n"
    require(snapshot(folder,cfg)==pin,"run changed during audit")
    return files,archive,receipt


def verify(save=False):
    cfg,jobs = config()
    files,archive,receipt = export(RUN,cfg,jobs,MEDIA)
    g.re.store(files,REPORT,save)
    print("verified",digest(files["receipt.json"]),receipt["outcomes"],receipt["statuses"])
    return archive,receipt


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("control","freeze","check","D","export","verify"))
    parser.add_argument("--save",action="store_true",help="create missing control or export files only")
    args = parser.parse_args()
    if args.save and args.stage not in ("control","export"):
        parser.error("--save is only for control or export")
    if args.stage == "control":
        control(args.save)
    elif args.stage in ("export","verify"):
        verify(args.save)
    else:
        cfg,jobs = config(args.stage=="freeze")
        if args.stage=="D":
            run(cfg,jobs)
