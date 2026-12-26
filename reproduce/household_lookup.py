"""Rebuild YCB-V retrieval from the stored E5 and SigLIP batches, without model weights or writes."""
import argparse
from collections import defaultdict
from contextlib import ExitStack, redirect_stdout
import gzip
import io
import json
import re
from pathlib import Path
import sys
from unittest.mock import patch

from build_evidence import ROOT, OUT, artifacts, journals, make, plain, require, sha
from restore import restore
from evidence_layout import lookup_files
import recognition_chain as chain

BASE = ROOT/"experiments/016"
sys.path.insert(0,str(BASE))
import household_rank as h
import household_rank_score as score
import household_global as glob
import household_select as select
import household_ambiguity as ambiguity
from household_rank import read, digest, stream_rows, packed, hs, np

ASSET = "016-household-lookup"
TERMS = {"solo":("household-search-solo-v1",["R1-Q","R1-G"]),
         "mix":("household-search-combined-v1",h.SPLITS["mix"]["common"])}


def side_files(split):
    yield from (ROOT/key for key in lookup_files(split))


def package():
    for split in TERMS:
        compare(split,True)
    d = BASE/"runs/household-rank-mix-v1"
    sources = [*journals(d),*artifacts(d),*plain(p for s in TERMS for p in side_files(s))]
    require(len(sources)==len({p for p,k,n in sources}),"duplicate evidence")
    make(ASSET,sources)
    meta = read(OUT/(ASSET+".json"))
    require(meta["files"]==len(sources) and not (OUT/(ASSET+".review")).exists(),"review retrieval evidence")
    restore(OUT/(ASSET+".zip"),meta,ROOT,verify=True)
    return ASSET,meta,["016-snapshots"]


def ledger(path):
    with path.open("rb") as f:
        for line in f:
            require(line.endswith(b"\n"),"unterminated journal entry")
            yield json.loads(line)


def reader(folder,fp):
    """Validate a closed, successful ranking journal without opening it for repair."""
    tasks,starts,ends,files = {},{},{},defaultdict(dict)
    for seq,x in enumerate(ledger(folder/"tasks.jsonl"),1):
        require(x["run_id"]==folder.name and x["config_sha256"]==fp and x["event_seq"]==seq,
                "changed ranking journal")
        tasks[x["task_id"]] = x
    for x in ledger(folder/"attempts.jsonl"):
        aid = x["attempt_id"]
        require(re.fullmatch("[a-f0-9]{32}",aid) and x["run_id"]==folder.name and
                x["event"] in ("start","end"),"different attempt")
        if x["event"]=="start":
            require(aid not in starts,"duplicate start")
            starts[aid] = (x["task_id"],x["request_sha256"])
        else:
            require(starts.get(aid)==(x["task_id"],x["request_sha256"]) and aid not in ends,"unexpected end")
            ends[aid] = x
    for a in ledger(folder/"artifacts.jsonl"):
        key,aid = a["path"],a["attempt_id"]
        file = Path(key).name
        require(key==f"raw/{aid[:2]}/{aid}/{file}" and file in
                ("input.json","output.json","scores.jsonl.gz","embeddings.npy") and
                a["artifact_id"]==digest([aid,key]) and file not in files[aid] and
                a["run_id"]==folder.name and a["task_id"]==starts[aid][0],"wrong rank attachment")
        files[aid][file] = a
    require(tasks and starts.keys()==ends.keys()==files.keys()=={x["selected_attempt_id"] for x in tasks.values()}
            and read(folder/"summary.json")["first_open"] is None,"open or unused attempt")
    checked = set()

    def get(tid,req,key):
        task = tasks[tid]
        require(tid not in checked and task["outcome"]=="ok","bad or duplicate task")
        require(set(files[task["selected_attempt_id"]])=={"input.json","output.json",key},
                "changed output format")
        checked.add(tid)
        data,path = chain.attempt(folder,task,req,ends,files,tasks)
        require(data["sha256"]==sha(path/key),"unmatched file")
        return path/key
    return tasks,checked,get


def vectors(folder,split,original):
    # Use the unchanged registration, catalog and ranking code. The combined recognition run
    # is restored separately so it can coexist with an early, partially completed journal.
    prefix = BASE if original else chain.SNAPSHOTS.parent
    prior = hs.read_frames
    def frames(group,condition):
        with patch.object(hs,"HERE",prefix if group=="common" else BASE):
            return prior(group,condition)
    def manifest(path):
        if path.parent.name==hs.name("common") and path.name=="manifest.json":
            path = prefix/"runs"/path.parent.name/path.name
        return read(path)

    with patch.object(hs,"read_frames",frames),patch.object(h,"read",manifest):
        src,configs,rows,regions,batches = h.prepare(split)
    questions,inputs,docs,ptr = h.encoder_inputs(regions)
    meta = read(folder/"manifest.json")
    cfg = meta["config"]
    fp = digest(cfg)
    seal = read(folder/"frozen.json")
    require(fp==meta["config_sha256"]==seal["config"] and meta["run_id"]==folder.name
            and cfg["phase"]=="development" and cfg["name"]==split and cfg["conditions"]==h.SPLITS[split]
            and cfg["models"]==read(h.enc.META) and cfg["questions"]==questions and cfg["sources"]==configs
            and cfg["batch"]==h.enc.BATCH and cfg["levels"]==list(h.LEVELS) and cfg["methods"]==list(h.METHODS)
            and cfg["images"]==digest(src) and cfg["evidence"]==digest(rows) and cfg["inputs"]==digest(inputs)
            and cfg["regions"]==digest(regions),"different retrieval configuration")
    for module in (h,h.enc,h.associate):
        p = Path(module.__file__)
        require(cfg["code"][p.name]==sha(p),"changed ranking code")
    for name,obj in (("vectors",inputs),("regions",regions),("sources",rows)):
        require(read(folder/(name+".json"))==obj,"different "+name)

    tasks,checked,get = reader(folder,fp)
    arrays = {}
    for kind,items in inputs.items():
        parts = []
        repo = "intfloat/multilingual-e5-small" if kind=="e5" else "google/siglip-base-patch16-224"
        for i in range(0,len(items),h.enc.BATCH):
            batch = items[i:i+h.enc.BATCH]
            path = get(f"encode/{kind}/{i}",dict(items=batch,kind=kind,repo=repo),"embeddings.npy")
            x = np.load(path,allow_pickle=False)
            require(x.shape==(len(batch),384 if kind=="e5" else 768) and x.dtype==np.float32
                    and np.isfinite(x).all() and np.allclose(np.linalg.norm(x,axis=1),1,atol=1e-4),
                    "unexpected embedding")
            parts.append(x)
        arrays[kind] = np.concatenate(parts)
    parents = [t["response_artifact_id"] for t in tasks.values() if t["stage"]=="vector"]
    ranked = []
    for (condition,clip),ids in batches.items():
        tid = f"rank/{condition}/{clip}"
        path = get(tid,dict(ids=ids,vectors=parents),"scores.jsonl.gz")
        item = seal["files"][tid]
        require(item==dict(condition=condition,clip=clip,ids=ids,sha256=sha(path),
                           path=path.relative_to(folder).as_posix(),attempt=tasks[tid]["selected_attempt_id"]),
                "changed evidence for "+tid)
        result = list(h.rank(regions,ids,arrays,questions,docs,ptr))
        require(len(result)==84 and gzip.decompress(path.read_bytes())==b"".join(packed(x)+b"\n" for x in result),
                "changed candidate, score or rank")
        ranked.extend(dict(condition=condition,clip=clip,**x) for x in result)
    require(checked==tasks.keys() and len(batches)==len(seal["files"])==3*sum(map(len,h.SPLITS[split].values())),
            "missing clip or unused task")
    return folder,regions,ranked,sha(folder/"frozen.json")


def compare(split,original=False):
    source = vectors(BASE/"runs"/f"household-rank-{split}-v1",split,original)
    folder,regions,ranked,_ = source
    name,conditions = TERMS[split]
    tables = set()
    def compare_bytes(path,raw):
        require(path.is_file() and path.read_bytes()==raw,"missing or changed "+path.name)
        tables.add(path)
    def verified(part):
        require(part==split and sha(folder/"frozen.json")==source[-1],"wrong rank group")
        return source
    # The scorers normally save a table if it is missing. All writes become byte comparisons.
    with ExitStack() as stack,redirect_stdout(io.StringIO()):
        for module in (hs,ambiguity,score,select,glob):
            stack.enter_context(patch.object(module,"preserve",compare_bytes))
        stack.enter_context(patch.object(score,"replay",verified))
        prefix = BASE if original else chain.SNAPSHOTS.parent
        read_frames = hs.read_frames
        def get(group,condition):
            require(group=="common","unexpected lexical group")
            with patch.object(hs,"HERE",prefix):
                return read_frames(group,condition)
        stack.enter_context(patch.object(hs,"read_frames",get))
        truth = {r["frame_id"]:r for r in stream_rows(hs.INPUT.with_name("truth.jsonl"))}
        stack.enter_context(patch.object(ambiguity,"TRUTH",truth,create=True))
        ambiguity.masks.cache_clear()
        for step in (False,True):
            hs.execute(name,["common"],conditions,step)
        ambiguity.run(name)
        score.score(split)
        for stage in (select,glob):
            for step in ("rank","score"):
                stage.run(split,step)
    require(set(side_files(split))<=tables and len(tables)==16,"wrong number of checked reports")
    print(split,len(regions),"regions,",len(ranked),"rank batches,",len(ranked)*len(h.METHODS),
          "within-clip rankings,",len(tables),"matched files")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split",nargs="+",choices=tuple(TERMS))
    cli.add_argument("--original",action="store_true",help="read the local recognition journal")
    opt = cli.parse_args()
    for part in opt.split:
        compare(part,opt.original)
