"""All recording IDs and their top evidence, with exact catalog lookup on fixed recheck boxes."""
from collections import Counter
from pathlib import Path
from household_vote import BASE, STEM, MEAS, search, read, packed, sha, require, preserve

def run():
    seal=read(BASE/"complete.json")
    truth=search.INPUT.with_name("truth.jsonl")
    metrics=read(MEAS/(STEM+".json"))
    require(metrics["seal"]==seal and metrics["answers"]==sha(truth)
            and sha(BASE/"rankings.jsonl")==seal["rankings"], "changed rank or reference")
    frames={r["frame_id"]:r for r in search.stream_rows(truth)}
    scenes={f["clip_id"] for f in frames.values()}
    totals={m:Counter() for m in seal["conditions"]}
    details=[]
    seen=set()
    for r in search.stream_rows(BASE/"rankings.jsonl"):
        if r["mode"]!="product":
            continue
        m,q=r["condition"],r["query"]
        require((m,q) not in seen and q in range(1,22),"bad question")
        seen.add((m,q))
        found={}
        positives=0
        for clip in sorted(scenes):
            gt={fid:[o["bbox"] for o in f["objects"] if o["pixels"] and o["obj_id"]==q]
                for fid,f in frames.items() if f["clip_id"]==clip}
            visible=[k for k,v in gt.items() if v]
            hits=[h for h in r["hits"] if h["clip"]==clip]
            require(all(h["specific"] and h["label"]==search.PRODUCTS[q-1] and
                        h["time"]==frames[h["frame"]]["t_ms"] for h in hits),"uncertain evidence")
            def match(h):
                return any(search.overlap(h["box"],b)>=.5 for b in gt[h["frame"]])
            first=hits[0] if hits else None
            last=max(hits,key=lambda h:h["time"],default=None)
            target=max((frames[k]["t_ms"] for k in visible),default=None)
            top=bool(first and match(first))
            correct_last=bool(last and match(last) and last["time"]==target)
            if visible:
                positives+=1
            a=totals[m]
            a["top"]+=int(top)
            a["last"]+=int(correct_last)
            a["outside"]+=int(not visible and bool(hits))
            a["proposals"]+=len(hits)
            found[clip]=dict(first=first,last=last,annotated=bool(visible),target=target,
                             top=top,correct_last=correct_last)
        if positives:
            a["queries"]+=1
            a["clips"]+=positives
            exact=all(bool(v["first"])==v["annotated"] for v in found.values())
            a["exact_set"]+=int(exact)
            a["exact_top"]+=int(exact and all(v["top"]==v["annotated"] for v in found.values()))
            a["exact_last"]+=int(exact and all(v["correct_last"]==v["annotated"] for v in found.values()))
        details.append(dict(method=m,q=q,clips=found))
    require(len(seen)==294 and len(scenes)==3,"incomplete test")
    for m,a in totals.items():
        ref=metrics["scores"]["oneproduct/"+m+"/product"]
        require(a["last"]==ref["last"] and a["clips"]==15 and a["queries"]==10,"prior scoring mismatch")
        print(m,*[a[k] for k in ("proposals","outside","top","last","exact_set","exact_top","exact_last")])
    preserve(BASE/"all_clips.jsonl",b"".join(packed(r)+b"\n" for r in details))
    preserve(MEAS/(STEM+"-clips.json"),packed(dict(answers=sha(truth),rankings=seal["rankings"],
        details=sha(BASE/"all_clips.jsonl"),program=sha(Path(__file__)),totals=totals))+b"\n")

if __name__=="__main__":
    run()
