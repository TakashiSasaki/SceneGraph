"""Temporal query replay with per-frame failure attribution and K4 controls."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
from pathlib import Path

import split as s
from split import EXP, HERE, BOX, digest, packed, sha, read, frames, arm, save_or_compare
from recognition import graph_request, stream_rows
from history import index_frames
from bridge import convert, answer

PHASES = {"base":["K0","K1","K2"], "equal":["K0","K1","K1_equal","K2"],
          "shuffle":["K2","K4"], "all":list(s.METHODS)}


def read_out(folder, cond, expected, fresh):
    manifest = read(folder/"manifest.json")
    cfg = manifest["config"]
    fp = manifest["config_sha256"]
    if fp != digest(cfg) or manifest["run_id"] != folder.name or cond not in cfg["conditions"]:
        raise ValueError("manifest mismatch")
    src = {r["frame_id"]:r for r in cfg["sources"]}
    if len(src) != len(cfg["sources"]):
        raise ValueError("duplicate sources")
    if fresh and (list(src) != list(expected) or cfg.get("block",cfg.get("selection")) != "shuffle"):
        raise ValueError("shuffle source order")
    tasks = {t["task_id"]:t for t in stream_rows(folder/"tasks.jsonl") if t["condition_id"]==cond}
    reused = {k for t in tasks.values() if t["state"]=="reused" for k in t["output_artifact_ids"]}
    arts = {a["artifact_id"]:a for a in stream_rows(folder/"artifacts.jsonl")
            if a["task_id"].startswith(cond+"/") or cond.startswith("R2-") or a["artifact_id"] in reused}
    seen = set()
    if fresh and not cond.endswith(("-local", "-global")):
        order = [a["task_id"] for a in stream_rows(folder/"attempts.jsonl")
                 if a["event"]=="start" and a["attempt_no"]==1]
        if order != [cond+"/"+k.replace(":","_") for k in expected]:
            raise ValueError("K4 submission order changed")
    results = {}
    for p in stream_rows(folder/"predictions.jsonl"):
        fid = p["frame_id"]
        if p["condition"] != cond or fid not in expected:
            continue
        tid = cond+"/"+fid.replace(":","_")
        t = tasks[tid]
        if (p["run_id"] != folder.name or t["config_sha256"] != fp or p["task_id"] != tid
                or fid in seen or t["state"] not in ("finished","reused") or t["outcome"] != p["outcome"]):
            raise ValueError("task mismatch")
        if fresh and t["state"] != "finished":
            raise ValueError("shuffle requires fresh inference")
        seen.add(fid)
        frame = expected[fid]
        for k in ("sha256","clip_id","frame_id","t_ms"):
            if frame[k] != src[fid][k] or frame[k] != p[k]:
                raise ValueError("wrong prediction clock or bytes")
        ref = arts[t["response_artifact_id"]]["path"]
        if ref != p["source_ref"] or t["response_artifact_id"] not in t["output_artifact_ids"]:
            raise ValueError("response linkage")
        for aid in t["output_artifact_ids"]:
            art = arts[aid]
            f = (folder/art["path"]).resolve()
            if not f.is_relative_to(folder.resolve()) or sha(f) != art["sha256"]:
                raise ValueError("bad artifact")
        blob = read(folder/ref)
        raw = blob["result"] or {}
        if blob["outcome"] != t["outcome"] or blob["request_sha256"] != t["request_sha256"]:
            raise ValueError("corrupt response")
        if p["outcome"] != "ok" and (p["nodes"] or p["edges"]):
            raise ValueError("invalid result given credit")
        if p["outcome"]=="ok" and any(raw[k]!=p[k] for k in ("nodes","edges")):
            raise ValueError("wrong graph")
        if cond in ("R1-Q","R1-G"):
            spec = dict(graph_request(cond[-1],b""),image_sha256=frame["sha256"])
            if digest([fp,spec]) != t["request_sha256"] or read((folder/ref).with_name("input.json"))!=spec:
                raise ValueError("one-pass input differs")
        results[fid] = dict(p, source_ref=(folder.relative_to(EXP)/ref).as_posix(),
                            output_sha256=arts[t["response_artifact_id"]]["sha256"])
    if set(results)!=set(expected):
        raise ValueError(f"{folder.name} {cond} missing {len(set(expected)-seen)} records")
    return results, cfg.get("assets",cfg.get("weights"))


def collect(dataset, clip, methods, cond, model, kind, reference):
    rows = s.groups()[dataset,clip]
    batches = defaultdict(dict)
    for method in methods:
        for r in s.schedule(rows,method):
            block = s.part(r,method)
            fresh = method=="K4" and not reference
            if not fresh and method=="K4":
                block = "k2"
            path = s.location(dataset, clip, block, model, kind)
            batches[path,fresh][r["frame_id"]] = r
    data = {True:{}, False:{}}
    weights = set()
    for (path,fresh), expected in batches.items():
        result, assets = read_out(path,cond,expected,fresh)
        if set(data[fresh]) & set(result) or not assets:
            raise ValueError("mixed or unidentified inputs")
        data[fresh].update(result)
        weights.add(digest(assets))
    if len(weights)!=1:
        raise ValueError("mixed models")
    return data


def analyze(frameset, pred, method, mode, questions):
    chosen = [f for f in frameset if method in f["selected"]]
    selected = {f["frame_id"]:pred[f["frame_id"]] for f in chosen}
    if mode=="independent":
        feed = sorted(chosen,key=lambda f:f["k4_order"]) if method=="K4" else chosen
        events, conflicts = [], Counter()
        for frame in feed:
            obs, _, errors = convert([frame],selected,"independent")
            events.extend(obs)
            conflicts.update(errors)
    else:
        events, _, conflicts = convert(chosen,selected,"features")
    index = index_frames(chosen,events,condition=method)
    answers = [answer(index,q,4) for q in questions]
    for q, a in zip(questions,answers,strict=True):
        if a["at_ms"]!=q["at_ms"] or any(h["last_seen_ms"]>q["at_ms"] for h in a["ranked"]):
            raise ValueError("evidence beyond cutoff")
    counts = Counter(e["entity_id"] for e in events)
    stats = dict(method=method,association=mode,frames=len(chosen),
                 ok=sum(v["outcome"]=="ok" for v in selected.values()),
                 empty=sum(v["outcome"]=="ok" and not v["nodes"] for v in selected.values()),
                 truncated=sum(v["outcome"]=="truncated" for v in selected.values()),
                 invalid=sum(v["outcome"]=="invalid" for v in selected.values()),
                 events=len(events),tracks=len(counts),singleton=sum(n==1 for n in counts.values()),
                 parents=sum(bool(e.get("parent_id")) for e in events),
                 unknown_parents=conflicts.get("multiple_parents",0),
                 returned=sum(bool(a["ranked"]) for a in answers),
                 ambiguous=sum(a["state"]=="ambiguous" for a in answers))
    return stats, answers


def encode(table):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(table[0]), delimiter="\t", quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return out.getvalue().encode()


def compressed(data):
    b = io.BytesIO()
    with gzip.GzipFile(fileobj=b, mode="wb", mtime=0, compresslevel=4) as out:
        out.write(packed(data))
    return b.getvalue()


def study(dataset, clip, phase, model, kind, save, reference=False):
    methods = PHASES[phase]
    cond = model if reference else arm(model,kind)
    rows = [f for f in frames.lines(EXP/(dataset+"_frames.jsonl")) if f["clip_id"]==clip]
    qs = [q for q in frames.lines(EXP/"queries"/(dataset+".jsonl")) if q["segment"]==clip]
    if len(qs)!=10 or len({q["query_id"] for q in qs})!=10:
        raise ValueError("wrong questions")
    pred = collect(dataset, clip, methods, cond, "Q" if reference else model, kind, reference)
    stats, packets, times, repeated = [], {}, [], []
    for method in methods:
        source = pred[method=="K4" and not reference]
        modes = ["independent"] if method=="K4" else ["features","independent"]
        for mode in modes:
            segment, answers = analyze(rows,source,method,mode,qs)
            stats.append(segment)
            packets[method+"/"+mode] = answers
            times.append(dict(method=method,association=mode,
                              **{q["query_id"]:a["ranked"][0]["last_seen_ms"] if a["ranked"] else "-"
                                 for q, a in zip(qs,answers,strict=True)}))
    if "K4" in methods and not reference:
        for fid, after in sorted(pred[True].items()):
            before = pred[False][fid]
            same = [k for k in ("nodes","edges","outcome") if before[k]==after[k]]
            repeated.append(dict(frame_id=fid,k2=before["outcome"],k4=after["outcome"],
                                 nodes_same="nodes" in same,edges_same="edges" in same,
                                 both_valid=before["outcome"]==after["outcome"]=="ok"))
    if reference:
        prior = read(EXP/"measurements/box-temporal-full-v1.json")
        for v in stats:
            method = v["method"]
            if method!="K4" and v["association"]=="independent":
                continue
            old = prior["conditions"][cond+"-"+method]["variants"]["independent1" if method=="K4" else "forward1"]
            if any(v[k]!=old[k] for k in ("events","tracks","singleton","frames","returned")):
                raise ValueError("disagrees with existing detector analysis")
    target = HERE/"reports"/clip/cond/phase
    files = {"metrics.tsv":encode(stats),"last_ms.tsv":encode(times),"answers.json.gz":compressed(packets)}
    if repeated:
        files["repeat.tsv"] = encode(repeated)
    files["sources.json.gz"] = compressed({str(k):{fid:[p["task_id"],p["source_ref"],p["output_sha256"],p["outcome"]]
                                                 for fid,p in group.items()} for k, group in pred.items()})
    pins = [Path(__file__),HERE/"split.py",EXP/"history.py",EXP/"bridge.py",
            EXP/"queries"/(dataset+".jsonl"),EXP/(dataset+"_frames.jsonl"), HERE/"registration/summary.json"]
    files["hashes.json"] = packed({**{p.name:sha(p) for p in pins}, **{k:digest(x) for k,x in files.items()}})+b"\n"
    for file, data in files.items():
        save_or_compare(target/file,data,save)
    print(clip,cond,[(x["method"],x["ok"],x["tracks"],x["returned"]) for x in stats if
                     x["association"]=="features" or x["method"]=="K4"],flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=["ego","tum"])
    p.add_argument("clip")
    p.add_argument("phase",choices=list(PHASES))
    p.add_argument("model",choices=["Q","G","R2-D","R2-low"])
    p.add_argument("--kind",choices=s.KINDS,default="one-global")
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    if (a.dataset,a.clip) not in s.groups():
        p.error("unknown clip")
    ref = a.model.startswith("R2")
    if ref and (a.clip!=BOX or a.kind!="one-global"):
        p.error("detector references use the box clip and existing predictions only")
    study(**vars(a),reference=ref)
