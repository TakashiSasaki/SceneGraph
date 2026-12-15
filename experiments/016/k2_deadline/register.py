"""Read-only coverage against four detector ledgers. No substitution for missing frames."""
from collections import Counter, defaultdict
import argparse
import csv
import io
from selection import HERE, EXP, BOX, inputs, sha, packed, digest, require
from retrieval import archive, box_frames, by_frame, D, detector, check_png, rank

PLAN = HERE/"plan"


def tsv(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf8")


def compare(path,blob,save):
    if save:
        rank.frozen(path,blob)
    require(path.read_bytes()==blob, "changed "+str(path))


def pilots(index):
    refs = by_frame([archive("ego-pilot-v1"),archive("tum-pilot-v1")],index)
    require(len(refs)==len({index[k]["clip_id"] for k in refs})==14, "unexpected pilot scope")
    return {k:v for k,v in refs.items() if index[k]["clip_id"]!=BOX}


def register():
    clips,_,jobs,index = inputs()
    refs = {**pilots(index),**box_frames()}
    evidence = {}
    source = {}
    for fid,(s,ident) in refs.items():
        source[s.name] = s.pin
        check_png(s.raw(ident),index[fid])
        evidence[fid] = [detector(s,ident,c) for c in D]
    for s in {s for s,_ in refs.values()}:
        s.check_pin()
    actions, details = [], []
    choices = defaultdict(list)
    for cid,entries in jobs.items():
        for job in entries:
            cutoff,detail = job["at"],job["details"]
            per_job = dict(dataset=index[next(iter(job["causal"]))]["dataset"], clip=cid,
                           quarter=job["cut"], at_ms=cutoff, frames=detail["total"], last_ms=detail["last"],
                           shared=len(detail["in_both"]), lost=len(detail["offline_only"]),
                           added=len(detail["prefix_only"]))
            for key in ("control","causal"):
                ids = list(job[key])
                per_job[key] = len(ids)
                per_job[key+"_missing"] = len(set(ids)-refs.keys())
                for fid in ids:
                    choices[fid].append([key,job["cut"]])
            actions.append(per_job)
            details.append(dict(clip=cid,quarter=job["cut"],queries=job["queries"],**detail))
    registry = []
    for fid,r in index.items():
        if fid not in choices:
            continue
        src,ident = refs.get(fid,(None,fid.replace(":","_")))
        mode = "full-k2" if "K2" in r["selected"] else "additional"
        registry.append(dict(dataset=r["dataset"],clip_id=r["clip_id"],frame_id=fid,t_ms=r["t_ms"],
                             id=ident, sha256=r["sha256"], rgb_sha256=r["rgb_sha256"],
                             selected=choices[fid],mode=mode, source=src.name if src else None,
                             outcomes={e["condition"]:e["outcome"] for e in evidence.get(fid,[])},
                             detector_tasks=[c+"/"+ident for c in D]))
    missing = [r for r in registry if not r["source"]]
    count = Counter((r["dataset"],r["mode"]) for r in missing)
    cfg = dict(split="development", name="deadline-r2-v1",scope=list(D), independent=False,
               catalog=sha(EXP/"frame_inputs/reports/lock.json"),pins=source,
               at_ms_rule="floor(registered question at_ms * quarter / 4), inclusive",
               verified_images=len(evidence), verified_predictions=digest(evidence),
               requested_images=len(registry),available_images=len(registry)-len(missing),
               missing_images=len(missing),unavailable_per_group={ds:dict((m,count[ds,m])
                       for m in ("full-k2","additional")) for ds in ("tum","ego")},
               complete_causal_groups=sum(1 for a in actions if a["causal_missing"]==0),
               changed_earlier_groups=sum(1 for a in actions if a["added"] or a["lost"]),
               missing_frame_ids=digest([r["frame_id"] for r in missing]),
               groups=len(actions), inputs=digest(registry),selection=digest(details))
    return cfg,actions,details,registry,missing


def save_or_check(save):
    cfg,actions,details,registry,missing = register()
    compare(PLAN/"schedule.tsv",tsv(actions),save)
    compare(PLAN/"selection.jsonl.gz",rank.archive(details),save)
    compare(PLAN/"inputs.jsonl.gz",rank.archive(registry),save)
    compare(PLAN/"missing.tsv",tsv([dict(dataset=r["dataset"],clip_id=r["clip_id"],frame_id=r["frame_id"],
            t_ms=r["t_ms"],mode=r["mode"],sha256=r["sha256"],
            causal_quarters=",".join(str(q) for k,q in r["selected"] if k=="causal")) for r in missing]),save)
    compare(PLAN/"registry.json",packed(cfg)+b"\n",save)
    print({k:v for k,v in cfg.items() if k not in ("pins","catalog","verified_predictions","inputs",
                                                  "selection","missing_frame_ids")})


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    save_or_check(p.parse_args().save)
