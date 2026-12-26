"""Compare the registered retrievals on official validation tracks and actions."""
import argparse
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import rank_valid as v
from rank_valid import HERE,MEDIA,ARMS,check,read,sha,digest,packed,stream_rows,replay,c,r,s
from credible import e

ALL_PAIRS = tuple((a,b) for a in ("book","bottle","pen","bag") for b in ("bag","box"))


def check_selection(records,times,meta,audit,ids):
    """pick.py records the sampling method in selected and the family in round_order."""
    labels = {x["video"]:x["family"] for x in records}
    selected = audit["round_order"]
    check(len(records)==len(labels)==len(ids)==len(times)==len(selected) and
          sorted(labels)==ids and set(labels)==set(times),"validation video IDs")
    check(meta["selected"]=={v:"valid-stratified" for v in ids},"sampling method")
    check(labels==dict(selected) and all(v in audit["assigned"][family] for v,family in selected),
          "validation families")


def load_refs(times):
    p = MEDIA/".local/reference.jsonl"
    meta = read(MEDIA/"sampling.json")
    check(sha(p)==meta["reference"] and meta["split"]=="valid","wrong annotations")
    records = list(stream_rows(p))
    audit = MEDIA/".local/selection_audit.json"
    ids = MEDIA/"selected_ids.txt"
    check(sha(audit)==meta["selection_audit_sha256"] and sha(ids)==meta["video_ids"],
          "changed validation selection")
    check_selection(records,times,meta,read(audit),ids.read_text(encoding="utf8").splitlines())
    for x in records:
        m = x["metadata"]
        check(m["video_id"]==x["video"] and not m["is_cup_game"] and m["split"]=="valid",
              "validation metadata")
    s.validate_lengths({x["video"]:x for x in records},times,read(MEDIA/"frame_exceptions.json"))
    return records


def detect(data,refs,times,relations):
    lookup = {(a["condition"],a["clip"],a["frame"]):a for a in data}
    expected = {(k,v,f) for v,t in times.items() for k in ARMS for f in s.grid(len(t))}
    check(len(data)==len(lookup) and lookup.keys()==expected,"detector scope")
    clips = {x["video"]:x for x in refs}
    check(set(clips)==set(times) and len(refs)==len(times),"reference cohort")
    store = defaultdict(list)
    with patch.object(s,"CONDITIONS",ARMS),patch.object(s,"RELATIONS",relations):
        for clip,item in sorted(clips.items()):
            for arm in ARMS:
                s.evaluate_clip(store,lookup,arm,item,times[clip])
        s.summaries(store,clips)
        s.comparisons(store)
    return store


def detection_files(store):
    plain = ("summary","classes","clips","tracks","events","event_summary","pairs")
    files = {key+".tsv":s.encode(store[key]) for key in plain}
    for key in ("frames","boxes","event_frames","changes"):
        header = "base test metric scope level clip track_or_action frame change".split() if key=="changes" else None
        files[key+".tsv.gz"] = s.encode(store[key],header,compress=True)
    return files


def event_pairs(store,times):
    groups = defaultdict(dict)
    for x in store["events"]:
        k = (x["clip"],x["action"])
        check(k not in groups[x["condition"]],"duplicate event")
        groups[x["condition"]][k] = x
    clips = sorted(times)
    w = e.bootstrap(clips)
    for cut in ("30","20"):
        for a,b in (("five","single"),("grouped","five"),("grouped","single")):
            left,right = a+"-"+cut,b+"-"+cut
            for key in ("both","forward"):
                yield dict(base=left,test=right,metric=key,
                           **e.paired(groups[left],groups[right],clips,w,key))


def question_files(queries,controls,refs,times):
    annotations = {a["video"]:s.references(a)[0] for a in refs}
    rows = e.evaluate(queries,annotations,times)
    with patch.object(r,"CONDITIONS",list(ARMS)):
        contrasts = list(e.contrasts(rows))
    details = []
    for a in controls:
        q = dict(a,orders={name:[a["original"][i] for i in idx] for name,idx in a["orders"].items()})
        for mode in c.MODES:
            details.append(e.assess_one(q,annotations[q["clip"]],times[q["clip"]],mode))
    std = [x for x in rows if x["condition"].startswith("single-") and x["rule"]=="latest"]
    check(std==[x for x in details if x["rule"]=="latest"],"baseline mismatch")
    check(len(rows)==len(times)*180 and len(details)==len(times)*380,"question coverage")
    groups = defaultdict(dict)
    for x in details:
        if x["positive"]:
            key = x["clip"],x["label"]
            group = groups[x["limit"],x["condition"],x["rule"]]
            check(key not in group,"duplicate control")
            group[key] = x
    clips = sorted(times)
    w = e.bootstrap(clips)
    pairs = []
    for (end,k,mode),values in sorted(groups.items()):
        for metric in ("second_1","second_3"):
            pairs.append(dict(limit=end,condition=k,rule=mode,metric=metric,
                              **e.paired(groups[end,k,"latest"],values,clips,w,metric)))
    check(len(contrasts)==108 and len(pairs)==152,"paired scope")
    return {"search_summary.tsv":s.encode(list(e.summarize(rows))),
            "search_queries.tsv.gz":s.encode(rows,compress=True),"search_paired.tsv":s.encode(contrasts),
            "control_summary.tsv":s.encode(list(e.summarize(details))),
            "control_queries.tsv.gz":s.encode(details,compress=True),"control_pairs.tsv":s.encode(pairs)}


def measure(data,times,queries,controls,refs):
    common = detect(data,refs,times,s.RELATIONS)
    extra = detect(data,refs,times,ALL_PAIRS)
    check(common["boxes"]==extra["boxes"] and common["tracks"]==extra["tracks"]
          and common["frames"]==extra["frames"],"event definition affected detector")
    outputs = detection_files(common)
    outputs["paired_events.tsv"] = s.encode(list(event_pairs(common,times)))
    for k in ("summary","events","event_summary","pairs"):
        outputs["expanded_"+k+".tsv"] = s.encode(extra[k])
    outputs["expanded_paired_events.tsv"] = s.encode(list(event_pairs(extra,times)))
    outputs.update(question_files(queries,controls,refs,times))
    return outputs


def score(save):
    data,times,queries,controls,plan = v.rank(False)
    refs = load_refs(times)
    files = measure(data,times,queries,controls,refs)
    report = dict(rank=digest(plan),reference=sha(MEDIA/".local/reference.jsonl"),n=len(times),
                  script=sha(Path(__file__)),evaluator=sha(Path(e.__file__)),seed=e.SEED,draws=e.DRAWS,
                  numpy=e.np.__version__,hashes={k:digest(val) for k,val in files.items()})
    files["receipt.json"] = packed(report)+b"\n"
    replay.store(files,HERE/"tables",save)
    print(files["summary.tsv"].decode(),digest(report))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    score(p.parse_args().save)
