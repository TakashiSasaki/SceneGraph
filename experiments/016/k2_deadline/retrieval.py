"""CPU-only deadline retrieval. Read sealed detector evidence, keep vector batches per time."""
import argparse
from functools import lru_cache
from unittest.mock import patch
from selection import HERE, EXP, ROOT, LOCAL, BOX, inputs, require, read, digest, sha
import run_rank as rank
import archive_detector
from sources import D, Archive, detector, enc
from records import base
from scan_inputs import check_png

PARENTS = {"box-k2-v1":"causal-v1", "box-gap-v1":"causal-v1",
           "tum-pilot-v1":"tum-v1", "ego-pilot-v1":"ego-v1"}
PRIOR = {(2,"control"):"prefix-v1", (2,"causal"):"causal-v1",
         (4,"causal"):"box-v1"}


def config(name):
    path = EXP/"k2_rank"/"reports"/name
    receipt = read(path/"receipt.json")
    cfg = read(path/"registry.json")
    require(sha(path/"registry.json")==receipt["files"]["registry.json"] and
            digest(cfg)==receipt["config_sha256"] and cfg["split"]=="development",
            "invalid parent registration")
    return cfg


@lru_cache(maxsize=8)
def archive(name):
    root = archive_detector.DEST if name in archive_detector.RUNS else EXP
    src = Archive(root/"runs"/name)
    require(src.cfg["queries"]==base.VOCAB and read(src.folder/"manifest.json")["split"]=="development"
            and src.pin==config(PARENTS[name])["provenance"]["source_pins"][name],
            "wrong detector or changed source: "+name)
    return src


def by_frame(parents, index):
    table = {}
    for src in parents:
        for ident,s in src.sources.items():
            fid = s["frame_id"]
            f = index[fid]
            require(fid not in table and all(f[k]==s[k] for k in ("clip_id","t_ms","sha256")) and
                    ident==fid.replace(":","_") and s["time_s"]==(f["t_ms"]-f["offset_ms"])/1000,
                    "wrong, repeated or mistimed image "+fid)
            if f["path"]:
                require(s["path"]==f["path"], "wrong catalog location")
            table[fid] = src, ident
    return table


def box_frames():
    index = inputs()[-1]
    table = by_frame([archive("box-k2-v1"),archive("box-gap-v1")], index)
    require(table.keys()=={fid for fid,r in index.items() if r["clip_id"]==BOX},
            "incomplete detector sampling")
    return table


def prepare(job, variant, table):
    require(variant in ("causal","control"), "invalid treatment")
    chosen = job[variant]
    clip, limit = job["clip"], job["at"]
    rows, images, pins = [], {}, {}
    index = inputs()[-1]
    for fid,f in chosen.items():
        require(fid in table and f["clip_id"]==clip and f["t_ms"]<=limit,
                "missing or late detector input "+fid)
        src, ident = table[fid]
        require(src.cfg["queries"]==base.VOCAB and src.cfg["dataset"]==index[fid]["dataset"],
                "different vocabulary or dataset")
        check_png(src.raw(ident), index[fid])
        pins[src.name] = src.pin
        images[ident] = src.sources[ident]
        rows.extend(detector(src, ident, c) for c in D)
    require(len(rows)==len(chosen)*len(D) and len(images)==len(chosen), "missing observations")
    qs = [dict(q, query_id=q["query_id"]+("-prefix" if job["cut"]!=4 else "")) for q in job["queries"]]
    source = dict(metadata=chosen, observed=rows, questions=qs, frames=images, conditions=list(D),
                  expected={clip:len(chosen)}, source_pins=pins, source="K2-"+variant)
    groups = rank.make_partitions(source)
    plan = rank.encoder_input(source,groups)
    require(all(set(g["info"]["retained_frames"])==chosen.keys() and g["info"]["at_ms"]==limit
                for g in groups) and all(images[i["id"]]["t_ms"]<=limit for i in plan["inputs"]["images"]),
            "incomplete or late rank input")
    files = [HERE/n for n in ("selection.py","retrieval.py")]
    files += [EXP/"k2_rank"/n for n in ("run_rank.py","sources.py","candidates.py","cut_rank.py")]
    files += [EXP/n for n in ("history.py","bridge.py","recognition.py","rerank.py","frames.py",
               "local_compare/records.py","frame_inputs/reports/lock.json","frame_inputs/replay_inputs.py")]
    files += [EXP.parent/"015/sg_log.py",enc.META]
    cfg = dict(args=dict(clip=clip,limit=limit,variant=variant), version="deadline-v1",
               inputs={k:len(v) for k,v in plan["inputs"].items()}, batch=enc.BATCH,
               split="development", ground_truth=False, cpu=True,
               code={p.relative_to(ROOT).as_posix():sha(p) for p in files},
               evidence=digest(rows), groups=digest(groups), plan=digest(plan), models=read(enc.META),
               provenance={k:v for k,v in source.items() if k not in ("metadata","observed")})
    return source, rows, groups, plan, cfg


def execute(job,variant,table,action):
    """One independent call per deadline/selection. Never concatenate future batches."""
    prior = PRIOR.get((job["cut"],variant)) if job["clip"]==BOX else None
    name = prior or ("cut-"+job["clip"].replace("_","-")+"-"+str(job["cut"])+"-"+variant)
    location = EXP/"k2_rank" if prior else HERE
    prepared = None if action=="replay" else prepare(job,variant,table)
    # Redirect only the local report/encoder outputs of the existing ranker.
    with patch.multiple(rank, REPORTS=location/"reports", LOCAL=location/".local"):
        path,folder = rank.address(name)
        if action=="build" and not prior and not (path/"receipt.json").exists():
            with patch.object(rank, "prepared", return_value=prepared):
                rank.build(name,{})
        cfg,parts,rows = rank.replay(name)
        if prepared:
            _,records,groups,plan,actual = prepared
            if prior:
                # Parent expected/source counts can include the rest of a clip.
                # Compare actual inputs, tracks, events and embeddings in full.
                def content(group):
                    return {k:v for k,v in group.items() if k!="info"}
                require([content(p) for p in groups]==[content(p) for p in parts] and
                        actual["plan"]==cfg["plan"] and actual["models"]==cfg["models"] and
                        sorted(records,key=lambda r:r["task_id"])==
                        sorted(rank.rows_from(path/"observations.jsonl.gz"),key=lambda r:r["task_id"]),
                        "parent deadline inputs differ")
            else:
                require(actual==cfg, "different local rank inputs")
            with rank.np.load(path/"vectors.npz",allow_pickle=False) as vec:
                rank.verify_raw(folder,cfg,read(path/"receipt.json"),plan,dict(vec))
    require(len(parts)==2 and len(rows)==40 and
            all(g["info"]["at_ms"]==job["at"] and set(g["info"]["retained_frames"])==job[variant].keys()
                for g in parts), "different deadline")
    return name,parts,rows,path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("build","check","replay"))
    a = p.parse_args()
    table = {} if a.action=="replay" else box_frames()
    for job in inputs()[2][BOX]:
        for variant in ("causal","control") if job["cut"]<4 else ("causal",):
            name,parts,rows,path = execute(job,variant,table,a.action)
            print(name,job["at"],len(job[variant]),len(rows),"verified",flush=True)
    for src in {src for src,_ in table.values()}:
        src.check_pin()


if __name__=="__main__":
    main()
