"""Score a content set at the frame of the first ranked hit, irrespective of dict iteration order.
Keep the archived time-ordered metric under a separate name for replay.
"""
from collections import Counter,defaultdict
from pathlib import Path
import gzip
import json
import render_search as s
import render_repair as repair
import render_ceiling as ceiling
from render_search import HERE,QUERIES,read,packed,stored,stream_rows,sha,digest,require
from find_history import locate


def ranked_set(row,old):
    require(all(row[k]==old[k] for k in ("form","condition","id","level","clip")),"different question")
    require(old["proposed"]==len(row["ranked"]),"changed ranking")
    by_frame={p["frame"]:p["exact"] for p in old["per_frame"]}
    require(len(by_frame)==len(old["per_frame"]) and set(by_frame)==set(row.get("counts",{}))
            =={h["frame"] for h in row["ranked"]},"set evidence")
    require(old["set_any"]==any(by_frame.values()) and
            old["set_top1"]==bool(old["per_frame"] and old["per_frame"][0]["exact"]),"old metric drift")
    frame=row["ranked"][0]["frame"] if row["ranked"] else None
    return dict(first_frame=frame,legacy_frame=next(iter(by_frame),None),
                first_exact=bool(frame and by_frame[frame]),legacy_exact=old["set_top1"],
                any_exact=old["set_any"])


def assess(row,truth,refs,mapping):
    """Drop-in scorer for new runs. Legacy reports stay byte-identical."""
    data=s.assess(row,truth,refs,mapping)
    if "set_top1" in data:
        check=ranked_set(row,data)
        data.update(set_first_frame=check["first_frame"],set_top1=check["first_exact"],
                    set_chronological=check["legacy_exact"])
    return data


def identity(r):
    return tuple(r[k] for k in ("id","form","condition","level"))


def compare(label,row,data):
    return dict(suite=label,id=row["id"],condition=row["condition"],level=row["level"],
                form=row["form"],**ranked_set(row,data))


def fixed(stem):
    base=HERE/".local"/stem
    report=read(HERE/"measurements"/(stem+".json"))
    require(sha(base/"complete.json")==report["seal"] and sha(base/"assessments.jsonl")==report["details"],
            "wrong archive")
    data={identity(r):r for r in stream_rows(base/"assessments.jsonl") if "set_top1" in r}
    for f,h in read(base/"complete.json")["files"].items():
        require(sha(base/f)==h,"different ranks")
        for r in stream_rows(base/f):
            key=identity(r)
            if key in data:
                yield compare(stem,r,data.pop(key))
    require(not data,"missing scores")


def lexical():
    p=HERE/"render_tracks/reports/lexical-v1"
    require(sha(p/"ranks.json.gz")==read(p/"frozen.json")["files"]["ranks.json.gz"] and
            sha(p/"search.json.gz")==read(p/"summary.json")["artifacts"]["search.json.gz"],"lexical data")
    def rows(name):
        return json.loads(gzip.decompress((p/(name+".json.gz")).read_bytes()))
    for r,a in zip(rows("ranks"),rows("search"),strict=True):
        if "set_top1" in a:
            yield compare("lexical",r,a)


def oracle(scope):
    name="oracle3d-"+scope
    archive=HERE/".local"/name/"rows.jsonl"
    meta=read(HERE/"measurements"/(name+".json"))
    require(sha(archive)==meta["details"],"oracle changed")
    prompts={(f,q["query_id"]):q for f in ("queries","paraphrases") for q in stream_rows(QUERIES/(f+".jsonl"))}
    cached={}
    for r in stream_rows(archive):
        if "set_top1" not in r:
            continue
        clip=r["clip"]
        mode=r["condition"].split("/")[-1]
        if (clip,mode) not in cached:
            refs=s.reference(clip)
            for fid,frame in refs.items():
                rec=read(s.DATA/(fid.replace(":","_")+".receipt.json"))
                frame["pixels"]={v["id"]:v["pixels"] for v in rec["visible"]}
            require(digest(refs)==meta["frames"][clip],"different visibility")
            cached[clip,mode]=ceiling.synthesize(clip,refs,mode)[0]
        q=prompts[r["form"],r["id"]]
        ans=locate(cached[clip,mode],q["text"],q["at_ms"],4)
        row=dict(id=r["id"],clip=clip,form=r["form"],condition=r["condition"],**ans)
        yield compare(name,row,r)


def repaired(stem):
    base=HERE/".local"/stem
    report=read(HERE/"measurements"/(stem+".json"))
    require(sha(base/"comparisons.jsonl")==report["details"],"changed repair")
    data={(a["id"],a["method"],a["form"],a["mode"]):a for a in stream_rows(base/"comparisons.jsonl")
          if "set_top1" in a}
    truth={x["query_id"]:x for x in stream_rows(QUERIES/"script_answers.jsonl")}
    plan=s.spec(report["methods"],"all" if "all" in stem else "pilot")
    for clip,cond,qs in s.batches(plan):
        refs=s.reference(clip)
        scenes=s.graph(clip,cond)
        maps={r["frame_id"]:s.correspondence(r,refs[r["frame_id"]]) for r in scenes}
        graph=digest(scenes)
        mapping=digest(maps)
        for mode in repair.MODES:
            fixed=repair.repair(scenes,refs,maps,mode)
            for form,q in qs:
                key=q["query_id"],cond,form,mode
                if key not in data:
                    continue
                prior=data.pop(key)
                row=dict(id=q["query_id"],form=form,clip=clip,condition=cond,
                         **locate(fixed,q["text"],q["at_ms"],4))
                old=s.assess(row,truth[row["id"]],refs,maps)
                require(prior["graph"]==graph and prior["matches"]==mapping and
                        all(prior[k]==v for k,v in repair.measurable(old).items()),"different result")
                yield compare(stem+"/"+mode,row,old)
    require(not data,"missing repair cases")


def main():
    cases=[]
    for stem in ["search3d-base-v1","search3d-d-v1","search3d-all-d-v1"]:
        cases.extend(fixed(stem))
    cases.extend(lexical())
    for scope in ["pilot","all"]:
        cases.extend(oracle(scope))
    for stem in ["repair-search3d-d-v1-b84d3678","repair-search3d-all-d-v1-8e96613f"]:
        cases.extend(repaired(stem))
    require(len(cases)==len({tuple(r[k] for k in ("suite","id","condition","form","level")) for r in cases}),
            "duplicate data")
    totals=defaultdict(Counter)
    for r in cases:
        c=totals["/".join([r["suite"],r["condition"],r["form"],str(r["level"])])]
        c.update(n=1,ranked=int(r["first_exact"]),legacy=int(r["legacy_exact"]),
                 order=int(r["legacy_frame"]!=r["first_frame"]),changed=int(r["legacy_exact"]!=r["first_exact"]))
    packed_rows=b"".join(packed(r)+b"\n" for r in cases)
    stored(HERE/".local/set-order-v1/cases.jsonl",packed_rows)
    result=dict(counts=totals,rows=len(cases),details=digest(packed_rows),
            changed=[r for r in cases if r["legacy_exact"]!=r["first_exact"]],
            code={p.name:sha(p) for p in (Path(__file__),HERE/"render_search.py",HERE/"render_repair.py",
                  HERE/"render_ceiling.py",HERE/"find_history.py")})
    stored(HERE/"measurements/set-order-v1.json",packed(result)+b"\n")
    print(len(cases),len(result["changed"]))
    for k,c in totals.items():
        if c["changed"] and "/queries/" in k:
            print(k,c)


if __name__=="__main__":
    main()
