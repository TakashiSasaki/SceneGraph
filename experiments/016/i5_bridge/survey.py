"""CPU-only audit for the TUM development pilot. Publish deterministic receipts, not model answers."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from io import StringIO
import json
import re
import sys

from plan import HERE,EXP,ARMS,METHODS,Segment,archive,ledger,seed,question,recipes,read,rq,require,digest,sha


def table(data):
    f = StringIO()
    writer = csv.DictWriter(f,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return f.getvalue().encode()


def lines(data):
    return b"".join(rq.packed(row)+b"\n" for row in data)


def control():
    """Use the existing DINO path unchanged. 13th condition is excluded from the twelve-arm survey."""
    path = EXP/"runs/box-requery-v2/manifest.json"
    cfg = read(path)["config"]
    captured, = cfg["plans"]
    seg = Segment("ego","ego_7115c084e3af")
    prompt = seg.select(["q03"])[0]
    result = {}
    for condition in ("R2-low","R2-geo"):
        before = rq.baseline("box-k2-v1","ego",seg.prefix,prompt,condition)
        q = rq.plan_question(prompt,seg.prefix,METHODS,before)
        if condition=="R2-low":
            require(digest(q)==digest(captured),"legacy seed drift")
        result[condition] = dict(source="box-k2-v1",probe=prompt,plan=digest(q),frames=len(q["windows"]),
                                 anchors=q["anchors"],index_id=before["index_id"])
    return dict(registered=sha(path),reproduced="R2-low",conditions=result)


def inspect_clip(src,clip,records,windows,bases,cases,frames,requests):
    ids = ledger()
    seg = Segment("tum",clip)
    work = defaultdict(list)
    for arm in ARMS:
        idx,meta = seed(src,seg,arm)
        source = clip+"/"+arm
        bases.append(dict(key=source,seed=meta))
        for q in seg.questions:
            plan = question(seg,(idx,meta),q)
            key = arm+"/"+q["query_id"]
            state = meta["status"]
            if state in ("full","pilot"):
                state += "_window" if plan["windows"] else "_no_seed"
            else:
                require(not plan["windows"],"invalid origin cannot supply a window")
            record = dict(key=key,condition_id=ids[arm],clip=clip,text=q["text"],deadline_ms=q["at_ms"],
                          source=source,k2=meta["required"],usable=meta["usable"],missing=len(meta["missing"]),
                          failed=len(meta["failed"]),state=state,seed_anchors=len(plan["anchors"]),
                          frames=len(plan["windows"]),requests=len(METHODS)*len(plan["windows"]))
            records.append(record)
            if not plan["windows"]:
                continue
            windows.append(dict(key=key,source=source,question=q,anchors=plan["anchors"],
                                result=plan["before"]["result"],frame_ids=plan["windows"],digest=digest(plan)))
            for method,fid in rq.tasks(plan,METHODS):
                work[fid].append((arm,method,plan))
    # Native frame re-decode and prompt preparation once per model, question and frame.
    for f,raw in rq.chronological(set(work),seg.decode_config()):
        fid = f["frame_id"]
        frames.append(dict(**f,png_sha256=digest(raw)))
        prepared = {}
        for arm,method,p in work.pop(fid):
            q = p["question"]
            require(f["t_ms"]<=q["at_ms"] and fid in p["windows"],"out-of-scope request")
            tid = rq.tid(p,method,fid)
            slot = (tid,tuple(p["aliases"]))
            if slot not in prepared:
                spec = rq.make_request(method[-1],p,raw,None)
                spec.update(question=q,method=method,candidate_omissions=0,frame_id=fid)
                prepared[slot] = digest(spec)
            requests.append(dict(source_arm=arm,task_id=tid,request_digest=prepared[slot],
                                 frame_id=fid,query_id=q["query_id"],method=method,state="not_run"))
            cases[prepared[slot]].append(arm)
    require(not work,"unreproduced frame")


def generate():
    source = archive("tum-pilot-v1")
    records,windows,bases,frames,requests = [],[],[],[],[]
    cases = defaultdict(list)
    clips = sorted({r["clip_id"] for r in source.sources.values()})
    require(len(clips)==6,"six independent pilot segments expected")
    for clip in clips:
        inspect_clip(source,clip,records,windows,bases,cases,frames,requests)
    source.check_pin()
    require(len(records)==len({r["key"] for r in records})==720,"missing pilot cells")
    require(len(requests)==sum(r["requests"] for r in records)==len({(r["source_arm"],r["task_id"]) for r in requests}),
            "duplicate or missing requests")
    require(len(frames)==len({r["frame_id"] for r in frames}),"frame duplication")
    require(all(len(arms)==len(set(arms)) for arms in cases.values()),"duplicate request in an arm")
    by_arm = []
    for arm in ARMS:
        cells = [r for r in records if r["key"].split("/")[0]==arm]
        states = Counter(r["state"] for r in cells)
        by_arm.append(dict(arm=arm,source_absent=states["absent"],upstream_failed=states["failed"],
                 pilot_no_seed=states["pilot_no_seed"],pilot_window=states["pilot_window"],
                 frames=sum(r["frames"] for r in cells),requests=sum(r["requests"] for r in cells)))
    extras = control()
    details = dict(source=source.name,source_pin=source.pin,design=ledger(),code=recipes(),requery=rq.recipes(),
                   program=sha(HERE/"survey.py"),condition_questions=len(records),states=Counter(r["state"] for r in records),
                   raw_frames_checked=len(frames),requests=len(requests),distinct_requests=len(cases),
                   multiplicity=Counter(str(len(v)) for v in cases.values()),gpu_calls=0,
                   question_windows=len(windows),queries_with_windows=len({w["question"]["query_id"] for w in windows}),
                   source_catalog=sha(EXP/"tum_sources.json"),frame_catalog=sha(EXP/"tum_frames.jsonl"),
                   questions=sha(EXP/"queries/tum.jsonl"),direct_anchors=sum(len(w["anchors"]) for w in windows))
    packed = gzip.compress(lines(requests),compresslevel=9,mtime=0)
    return {"questions.tsv":table(records),"arms.tsv":table(by_arm),"sources.jsonl":lines(bases),
            "windows.jsonl":lines(windows),"frames.jsonl":lines(frames),"requests.jsonl.gz":packed,
            "control.json":rq.packed(extras)+b"\n","summary.json":rq.packed(details)+b"\n"}


def validate(folder):
    hashes = read(folder/"sha256.json")
    require(set(hashes)=={"questions.tsv","arms.tsv","sources.jsonl","windows.jsonl","frames.jsonl",
                          "requests.jsonl.gz","control.json","summary.json"},"wrong package")
    for name,key in hashes.items():
        require(sha(folder/name)==key,"receipt mismatch "+name)
    summary = read(folder/"summary.json")
    require(summary["design"]==ledger() and summary["code"]==recipes() and summary["requery"]==rq.recipes()
            and summary["program"]==sha(HERE/"survey.py"),"program changed")
    with (folder/"questions.tsv").open(encoding="utf8",newline="") as f:
        cells = list(csv.DictReader(f,delimiter="\t"))
    require(len(cells)==len({r["key"] for r in cells})==summary["condition_questions"]==720,"cell count")
    require(Counter(r["state"] for r in cells)==summary["states"],"state mismatch")
    frames = {r["frame_id"]:r for r in rq.stream_rows(folder/"frames.jsonl")}
    require(len(frames)==summary["raw_frames_checked"],"decoded count")
    origins = {r["key"]:r["seed"] for r in rq.stream_rows(folder/"sources.jsonl")}
    expected = set()
    for w in rq.stream_rows(folder/"windows.jsonl"):
        q = w["question"]
        arm = w["key"].split("/")[0]
        seed_info = origins[w["source"]]
        require(seed_info["status"] in ("pilot","full") and 0<len(w["anchors"])<=3,"ineligible source")
        for rank,a in enumerate(w["anchors"],1):
            link = w["result"]["ranked"][rank-1]["links"][0]
            require(all(a[k]==link[k] for k in ("frame_id","t_ms","bbox")) and a["rank"]==rank and
                    a["start"]==max(0,a["t_ms"]-3000) and a["stop"]==min(q["at_ms"],a["t_ms"]+3000)
                    and any(ref["frame_id"]==a["frame_id"] and ref["outcome"]=="ok"
                            for ref in seed_info["sources"].values()),"unverified center")
        reconstructed = [f["frame_id"] for f in frames.values() if f["clip_id"]==q["segment"] and
                         any(a["start"]<=f["t_ms"]<=a["stop"] for a in w["anchors"])]
        require(reconstructed==w["frame_ids"],"window differs from recorded frames")
        for fid in w["frame_ids"]:
            expected.update((arm,method,q["query_id"],fid) for method in METHODS)
    seen,unique = set(),set()
    with gzip.open(folder/"requests.jsonl.gz","rt",encoding="utf8") as f:
        for raw in f:
            r = json.loads(raw)
            key = tuple(r[k] for k in ("source_arm","method","query_id","frame_id"))
            require(r["state"]=="not_run" and r["task_id"]=="/".join(key[1:]) and key not in seen,"unexpected response")
            seen.add(key)
            unique.add(r["request_digest"])
    require(seen==expected and len(seen)==summary["requests"] and len(unique)==summary["distinct_requests"]
            and summary["gpu_calls"]==0,"request inventory")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("create","check","replay"))
    p.add_argument("name")
    args = p.parse_args()
    require(re.fullmatch("[a-zA-Z0-9_-]{1,48}",args.name),"unsafe name")
    root = HERE/"reports"/args.name
    require(root.resolve()==root,"linked output")
    if args.action=="create":
        require(not root.exists(),"choose an unused folder")
        files = generate()
        root.mkdir(parents=True,exist_ok=False)
        files["sha256.json"] = rq.packed({k:digest(v) for k,v in files.items()})+b"\n"
        for name,data in files.items():
            with (root/name).open("xb") as fp:
                fp.write(data)
    summary = validate(root)
    if args.action=="replay":
        for name,raw in generate().items():
            require(raw==(root/name).read_bytes(),"replay mismatch "+name)
    print(args.action,summary["states"],"frames",summary["raw_frames_checked"],"requests",
          summary["requests"],"distinct",summary["distinct_requests"])


if __name__=="__main__":
    main()
