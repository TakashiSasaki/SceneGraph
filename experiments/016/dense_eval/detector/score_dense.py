"""CPU-only two-pass replay. Freeze all proposals before opening any synthetic annotations."""
import argparse
from collections import Counter
import csv
import io
import os
from pathlib import Path

os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
from run_dense import (HERE,ROOT,FOLDER,MEDIA,ARMS,MAIN,QUERIES,LABELS,manifest,registration,original_worker,
                       require,sha,digest,read,packed,stream_rows,fixed)
from dense_post import reduce_photo
import replay

RANK = HERE/"records"
SCORE = HERE/"results"
FILES = ("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","model.jsonl","checks.jsonl")
TIMES = ("preprocess_s","forward_s","postprocess_s","save_s","elapsed_seconds")


def tsv(rows):
    rows = list(rows)
    out = io.StringIO()
    w = csv.DictWriter(out,list(rows[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def store(folder,outputs,meta,save):
    for name,data in outputs.items():
        fixed(folder/name,data,save)
    proof = dict(meta,files={k:digest(v) for k,v in outputs.items()})
    fixed(folder/"proof.json",packed(proof)+b"\n",save)
    return proof


def costs(jobs,receipts,results):
    submitted = {j["task_id"]:j for j in jobs}
    details = []
    for row in receipts:
        job = submitted[row["task"]]
        payload = results.get(row["task"],{}) if row["selected"] else {}
        details.append(dict(row,mode=job["condition"][2:],image=job["unit"],query=job["query"],
                       **{k:payload.get(k) for k in (*TIMES,"raw_bytes","raw_sha256","peak_allocated_bytes")}))
    totals = []
    for mode in QUERIES:
        subset = [r for r in details if r["mode"]==mode]
        selected = [r for r in subset if r["selected"]]
        require(len(selected)==len({r["task"] for r in subset}),"unpaired D attempts")
        success = [r for r in selected if r["outcome"]=="ok"]
        totals.append(dict(mode=mode,planned=len(selected),attempts=len(subset),successful=len(success),
                           failed=len(selected)-len(success),unknown_seconds=sum(r["seconds"] is None for r in subset),
                           attempt_seconds=sum(r["seconds"] or 0. for r in subset),
                           **{k:sum(r[k] for r in success) for k in TIMES},
                           raw_bytes=sum(r["raw_bytes"] for r in success)))
    return details,totals


def process(cfg,jobs,results,states,receipts):
    values,traces = [],[]
    for row in cfg["sources"]:
        arms,raw = reduce_photo(row,results,states)
        traces.extend(raw)
        for method in ARMS:
            values.append(dict(id=row["id"],sha256=row["sha256"],condition=method,**arms[method]))
    require(len(values)==cfg["output_count"],"wrong frame count")
    attempts,timing = costs(jobs,receipts,results)
    blobs = {"attempts.jsonl.gz":replay.compress(attempts),"timing.tsv":tsv(timing),
             "records.jsonl.gz":replay.compress(values),"traces.jsonl.gz":replay.compress(traces)}
    return values,blobs


def rank(save):
    cfg = manifest()
    jobs = registration(cfg)
    before = {k:sha(FOLDER/k) for k in FILES}
    with original_worker():
        results,states,receipts = replay.audit(FOLDER,cfg,jobs,False)
    models = list(stream_rows(FOLDER/"model.jsonl"))
    require(models and all(m["stage"]=="D" and m["environment"]["asset"]==cfg["weights"] for m in models),
            "model log differs")
    data,blobs = process(cfg,jobs,results,states,receipts)
    require(before=={k:sha(FOLDER/k) for k in FILES},"parent changed during replay")
    meta = dict(split="development",configuration=digest(cfg),archive=before,attempts=len(receipts),
                calls=Counter(states.values()),records=len(data),conditions=len(ARMS),
                outcomes=Counter(r["status"] for r in data),code=sha(Path(__file__)),
                load_seconds=[m["environment"]["load_seconds"] for m in models])
    proof = store(RANK,blobs,meta,save)
    print("verified",proof["calls"],"D requests",proof["outcomes"],"predictions",digest(proof),flush=True)
    return data,proof


def score(save):
    records,proof = rank(False)
    import dense_metrics as metrics
    ref = MEDIA/"reference.jsonl"
    manifest_path = MEDIA/"provenance.json"
    source = read(manifest_path)
    require(source["reference"]==sha(ref) and source["inputs"]==sha(MEDIA/"inputs.jsonl"),"wrong labels")
    rows = list(stream_rows(ref))
    lookup = {r["id"]:r for r in rows}
    require(len(lookup)==len(rows)==32 and lookup.keys()=={r["id"] for r in records} and
            Counter(r["band"] for r in rows)==source["conditions"] and
            Counter(o["label"] for r in rows for o in r["objects"])==source["categories"] and
            sum(len(r["objects"]) for r in rows)==source["visible"]==695 and
            sum(len(r["hidden"]) for r in rows)==source["hidden"]==1,"wrong synthetic population")
    scored,summary,by_type,bands,pairs = metrics.summarize(records,lookup)
    outputs = {"images.jsonl.gz":replay.compress(scored),"summary.tsv":tsv(summary),
               "by_type.tsv":tsv(by_type),"by_band.tsv":tsv(bands),"pairs.tsv":tsv(pairs)}
    metadata = dict(split="development",proposals=digest(proof),reference=sha(ref),provenance=sha(manifest_path),
                    code={p.relative_to(ROOT).as_posix():sha(p) for p in (
                        Path(__file__),Path(metrics.__file__),Path(metrics.matching.__file__))},
                    primary=MAIN,labels=list(LABELS),iou=.5)
    receipt = store(SCORE,outputs,metadata,save)
    print("verified",len(scored),"image scores",digest(receipt))
    for row in summary:
        if row["condition"] in MAIN:
            print(row)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("rank","score"))
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    (rank if args.step=="rank" else score)(args.save)
