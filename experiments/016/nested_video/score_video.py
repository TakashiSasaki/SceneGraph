"""Join sealed ranks to development references. Keep time leakage and known-clip tests separate."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse
import csv
import io
import json
from math import comb
from video_index import HERE, MEDIA, OUT, fixed, digest, sha, read, require
from search import replay, RANK, FORMS

REPORT=HERE/"results"
K=(1,3,10)
WINDOW=(1000,3000)
GROUPS=("visible","parent_only","unknown")
CONTROLS=("earliest","latest","middle","hash")


def annotated():
    ref=read(MEDIA/"verification.json")
    path=MEDIA/"sample_frames.jsonl"
    require(ref["schedule"]==sha(path) and ref["sources"]==sha(MEDIA/"attribution.jsonl"),"changed reference schedule")
    shots={r["frame_id"]:r for r in map(json.loads,path.read_bytes().splitlines())}
    require(len(shots)==30,"missing or duplicate reference")
    rows=list(map(json.loads,(MEDIA/"queries.jsonl").read_bytes().splitlines()))
    require(Counter(r["status"] for r in rows)==dict(visible=6,parent_only=3,unknown=3)
            and len({r["id"] for r in rows})==12,"unexpected query groups")
    for r in rows:
        expected={"visible":"visible_frames","parent_only":"parent_frames","unknown":"context_frames"}[r["status"]]
        for name in ("visible_frames","parent_frames","context_frames"):
            require(bool(r[name])==(name==expected),"reference type mismatch")
        selected=[shots[x] for x in r[expected]]
        require(all(x["clip_id"]==r["clip_id"] and x["t_ms"]<=r["cutoff_ms"] for x in selected),
                "foreign or late reference")
        if r["status"]=="unknown":
            r["targets"]=[]
        else:
            r["targets"]=[x["t_ms"] for x in selected]
            require(max(r["targets"])==r["cutoff_ms"],"cutoff control changed")
    return rows,shots


def thin(order,gap=3000,k=10):
    # probe_video_rank.thin, adapted to a directly ordered list and ties by opaque digest.
    recent=defaultdict(list)
    chosen=[]
    for r in order:
        seen=recent[r["clip_id"]]
        if all(abs(t-r["t_ms"])>gap for t in seen):
            chosen.append(r)
            seen.append(r["t_ms"])
        if len(chosen)==k:
            break
    return chosen


def control_order(frames,method):
    stop={}
    for f in frames:
        stop[f["clip_id"]]=max(f["t_ms"],stop.get(f["clip_id"],0))
    def metric(f):
        t=f["t_ms"]
        if method=="earliest":
            return t
        if method=="latest":
            return -t
        if method=="middle":
            return abs(2*t-stop[f["clip_id"]])
        if method=="hash":
            return 0
        raise ValueError(method)
    return sorted(frames,key=lambda f:(metric(f),f["key"]))


def temporal_error(frame,q):
    if frame["clip_id"]!=q["clip_id"] or not q["targets"]:
        return None
    return min(abs(frame["t_ms"]-t) for t in q["targets"])


def measure(q,method,scope,order):
    require(order,"empty candidate list")
    best=order[0]
    row=dict(query=q["id"],group=q["status"],method=method,scope=scope,
             reference_clip=q["clip_id"],reference_ms="|".join(map(str,q["targets"])) or "-",
             candidates=len(order),top_clip=best["clip_id"],top_ms=best["t_ms"],top_frame=best["number"],
             eligible=int(bool(q["targets"])))
    if not q["targets"]:
        # Only list the forced retrieval. Context is not a positive example, including clip identity.
        return row
    first=next((i for i,f in enumerate(order,1) if f["clip_id"]==q["clip_id"]),None)
    row.update(clip_first=int(first==1),first_in_clip=first or "-",delta_ms=temporal_error(best,q))
    if row["delta_ms"] is None:
        row["delta_ms"]="-"
    for ms in WINDOW:
        def success(f):
            delta=temporal_error(f,q)
            return delta is not None and delta<=ms
        ranks=[i for i,f in enumerate(order,1) if success(f)]
        row[f"near_{ms}"]=len(ranks)
        row[f"rank_{ms}"]=ranks[0] if ranks else "-"
        for k in K:
            row[f"hit_{ms}_{k}"]=int(bool(ranks) and ranks[0]<=k)
        row[f"thin_{ms}_3"]=int(any(success(r) for r in thin(order)[:3]))
    return row


def evaluate(frames,rows,questions):
    # Filtering for target clip takes place only here, after all global searches have finished.
    frame_by_key={f["key"]:f for f in frames}
    outputs={row["key"]:row for row in rows}
    require(len(frame_by_key)==len(frames) and len(outputs)==len(rows)==len(questions)*3,"duplicates")
    controls={m:control_order(frames,m) for m in CONTROLS}
    cases=[]
    for q in questions:
        for method in (*FORMS,*CONTROLS):
            if method in FORMS:
                key=digest(q[method].encode("utf-8"))
                indices=outputs[key]["order"]
                require(len(indices)==len(frames) and set(indices)==frame_by_key.keys(),"incomplete global rank")
                order=[frame_by_key[x] for x in indices]
            else:
                order=controls[method]
            cases.append(measure(q,method,"all",order))
            known=[f for f in order if f["clip_id"]==q["clip_id"]]
            cases.append(measure(q,method,"known_clip",known))
        if q["targets"]:
            # Deliberately contaminated diagnostic; never include this in either retrieval benchmark.
            leaking=[r for r in controls["latest"] if r["clip_id"]==q["clip_id"] and r["t_ms"]<=q["cutoff_ms"]]
            cases.append(measure(q,"leaked_tail","leak",leaking))
    return cases


def aggregate(cases):
    rows=[]
    grouped=defaultdict(list)
    for r in cases:
        if not r["eligible"]:
            continue
        grouped[r["scope"],r["method"],r["group"]].append(r)
        grouped[r["scope"],r["method"],"scored"].append(r)
    for (scope,method,status),data in grouped.items():
        row=dict(scope=scope,method=method,group=status,n=len(data))
        for f in data[0]:
            if f.startswith(("hit_","thin_")) or f=="clip_first":
                row[f]=sum(r[f] for r in data)
        pos=[r["rank_1000"] for r in data if r["rank_1000"]!="-"]
        row.update(covered_1s=len(pos),mrr_1s=round(sum(1/k for k in pos)/len(data),6))
        rows.append(row)
    return rows


def baseline(cases):
    results=[]
    for scope in ("all","known_clip"):
        eligible=[r for r in cases if r["eligible"] and r["method"]=="text" and r["scope"]==scope]
        for gap in WINDOW:
            for k in K:
                chance=0.
                for r in eligible:
                    n,h=r["candidates"],r[f"near_{gap}"]
                    draw=min(k,n)
                    chance+=1-comb(n-h,draw)/comb(n,draw)
                results.append(dict(scope=scope,window=gap,k=k,questions=len(eligible),expected_hits=round(chance,6)))
    return results


def compare(cases):
    pairs=[]
    for scope in ("all","known_clip"):
        direct={r["query"]:r for r in cases if r["eligible"] and r["scope"]==scope and r["method"]=="text"}
        for form in ("alternate","english"):
            for metric in ("clip_first","hit_1000_1","hit_1000_3","hit_1000_10","hit_3000_3","thin_1000_3"):
                cells={k:[] for k in ("both","gain","loss","neither")}
                for alt in cases:
                    if not (alt["eligible"] and alt["scope"]==scope and alt["method"]==form):
                        continue
                    x,y=direct[alt["query"]][metric],alt[metric]
                    cells["both" if x and y else "gain" if y else "loss" if x else "neither"].append(alt["query"])
                pairs.append(dict(scope=scope,method=form,metric=metric,**{k:len(v) for k,v in cells.items()},
                                  gains="|".join(cells["gain"]) or "-",losses="|".join(cells["loss"]) or "-"))
    return pairs


def tsv(table):
    keys=list(dict.fromkeys(k for row in table for k in row))
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=keys,restval="-",delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return buf.getvalue().encode()


def report():
    frames,rows=replay()
    qs,shots=annotated()
    cases=evaluate(frames,rows,qs)
    query_by_key={digest(q[m].encode("utf-8")):(q["id"],m) for q in qs for m in FORMS}
    lengths={k:int(n) for b in read(RANK/"batches.json") for k,n in zip(b["keys"],b["token_counts"],strict=True)}
    token_rows=[dict(query=query_by_key[r["key"]][0],method=query_by_key[r["key"]][1],key=r["key"],
                     tokens=lengths[r["key"]],truncated=int(lengths[r["key"]]>64),ties=r["top_ties"]) for r in rows]
    by_key={r["key"]:r for r in frames}
    by_query={r["id"]:r for r in qs}
    top=[]
    for r in rows:
        qid,form=query_by_key[r["key"]]
        q=by_query[qid]
        for position,(key,score) in enumerate(zip(r["order"][:3],r["scores"][:3],strict=True),1):
            f=by_key[key]
            error=temporal_error(f,q)
            top.append(dict(query=qid,method=form,rank=position,cosine=round(score,8),
                            clip=f["clip_id"],frame=f["number"],t_ms=f["t_ms"],
                            delta_ms=error if error is not None else "-",
                            after_cutoff=int(f["t_ms"]>q["cutoff_ms"]) if error is not None else "-",
                            frame_key=key))
    top.sort(key=lambda r:(r["query"],FORMS.index(r["method"]),r["rank"]))
    coverage=[]
    for q in qs:
        if q["status"]=="unknown":
            continue
        matches=[f for f in frames if f["clip_id"]==q["clip_id"]]
        row=dict(query=q["id"],status=q["status"],reference_ms="|".join(map(str,q["targets"])))
        for w in (0,500,*WINDOW):
            row[f"within_{w}"]=sum(temporal_error(f,q)<=w for f in matches)
        coverage.append(row)
    stats=[]
    for clip in sorted({r["clip_id"] for r in frames}):
        data=[r for r in frames if r["clip_id"]==clip]
        by_number={r["number"]:r for r in data}
        common=[r for r in shots.values() if r["clip_id"]==clip and r["number"] in by_number]
        for sample in common:
            require(all(sample[k]==by_number[sample["number"]][k] for k in
                        ("t_ms","pts","time_base","rgb_sha256")),"original sample mismatch")
        stats.append(dict(clip=clip,frames=len(data),rgb_unique=len({x["rgb_sha256"] for x in data}),
                          first_ms=data[0]["t_ms"],last_ms=data[-1]["t_ms"],also_in_samples=len(common),
                          max_offset=max(r["t_ms"]-r["target_ms"] for r in data)))
    require(len(cases)==177 and not any("hit_1000_1" in r for r in cases if not r["eligible"]),"unknown scored")
    files={"cases.tsv":cases,"summary.tsv":aggregate(cases),"paired.tsv":compare(cases),"top3.tsv":top,
           "tokens.tsv":token_rows,"coverage.tsv":coverage,"chance.tsv":baseline(cases),"index.tsv":stats}
    data={name:tsv(table) for name,table in files.items()}
    sources=[MEDIA/"queries.jsonl",MEDIA/"sample_frames.jsonl",MEDIA/"verification.json",MEDIA/"attribution.jsonl",
             RANK/"complete.json",OUT/"complete.json",Path(__file__)]
    meta=dict(sha256={p.relative_to(HERE.parent).as_posix():sha(p) for p in sources},
              files={k:digest(v) for k,v in data.items()},ground_truth="AI development cues, no physical labels")
    return data,meta


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("save","verify"))
    action=cli.parse_args().action
    data,meta=report()
    for file,content in data.items():
        if action=="save":
            fixed(REPORT/file,content)
        require((REPORT/file).read_bytes()==content,"changed "+file)
    if action=="save":
        fixed(REPORT/"manifest.json",meta)
    require(read(REPORT/"manifest.json")==meta,"changed scoring setup")
    print("verified",list(data))
