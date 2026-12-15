"""Local CPU replay for 016 storage. With no --save, verify without writing."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

import observations as source
from observations import HERE,HISTORY,MEDIA,require,log,lines
import citations
import lookup


def tsv(rows):
    buf=io.StringIO(newline="")
    fields=list(dict.fromkeys(k for row in rows for k in row))
    writer=csv.DictWriter(buf,fieldnames=fields,delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:" ".join(row[k]) if isinstance(row.get(k),list)
                         else "-" if row.get(k) is None else row[k] for k in fields})
    return buf.getvalue().encode("utf-8-sig")


def results():
    frames,prompts,observed,raw=source.load_models()
    frozen=log.digest(observed)
    events,snapshots,refs=source.load_fixtures(frames,prompts)
    anchor=citations.checkpoints(events,snapshots)
    scored=[citations.compare(frames,row,anchor[row["q"]],refs[row["q"]]) for row in observed]
    require(log.digest(observed)==frozen,"modified model record")
    pools=citations.pooled(scored)
    by_view=citations.compare_pairs(scored,"mode")
    by_stage=citations.compare_pairs(scored,"stage")
    evidence=[]
    profiles=[]
    for q,info in anchor.items():
        cohort=[s for s in scored if s["q"]==q]
        prompt=prompts[q]
        snap=snapshots[q]
        state=lookup.lookup(events,prompt["segment"],snap["scenario_target"],prompt["at_ms"]*source.NS)
        require(state["last_direct"]["id"]==info["last_id"],"different history")
        profiles.append(dict(query=q,role=snap["scenario_target"],label=snap["label"],
                             cutoff_ms=prompt["at_ms"],candidate=refs[q]["provisional_status"],
                             role_last_ns=state["last_direct"]["ns"],role_frame=info["last"],
                             last_inside_ns=(state["last_inside"] or {}).get("ns"),
                             last_parent_ns=(state["last_parent_seen"] or {}).get("ns"),
                             parent_update_ns=(state["possible_parent_based_update"] or {}).get("ns"),
                             checkpoints=info["required"],focus=info["focus"]))
        for stage in ("SEQ","CHECK"):
            these=[s for s in cohort if s["stage"]==stage]
            for fid in info["required"]:
                good=[s for s in these if s["outcome"]=="ok"]
                available=[s for s in good if fid in s["presented"]]
                cited=[s for s in available if fid in s["cited"]]
                evidence.append(dict(query=q,stage=stage,frame=fid,direct_end=fid==info["last"],
                                     at_ns=frames[fid]["head_relative_ns"],valid=len(good),available=len(available),
                                     cited=len(cited),gallery="../storage_media/gallery.html#"+fid.replace(":","_")))
    grid=lookup.history_grid(frames,events)
    by_clip=[dict(clip=clip,**lookup.summarize([v for v in grid if v["clip"]==clip]))
             for clip in sorted({v["clip"] for v in grid})]
    paired={}
    for axis,records in (("stage",by_stage),("view",by_view)):
        eligible=[x for x in records if x["valid"] and (axis=="stage" or not x["same_panel"])]
        paired[axis]=dict(rows=len(records),compared=len(eligible),invalid=sum(not x["valid"] for x in records),
                          same_input=sum(x["same_panel"] for x in records),
                          **{k:Counter(r[k] for r in eligible) for k in ("last_available","last_cited",
                                                                      "chain_available","chain_covered")})
    files={"answers.jsonl":lines(scored),"totals.tsv":tsv(pools),"paired_stage.tsv":tsv(by_stage),
           "paired_view.tsv":tsv(by_view),"frames.tsv":tsv(evidence),"questions.tsv":tsv(profiles),
           "fixture.jsonl":lines(grid),"fixture_counts.tsv":tsv(by_clip)}
    inputs=[Path(x.__file__) for x in (source,lookup,citations,source.replay)]+[
        Path(__file__),HERE/"checkpoints.tsv",HISTORY/"reports/checks.json",HISTORY/"annotations.tsv",
        HISTORY/"scenario.py",MEDIA/"sample_frames.jsonl",MEDIA/"queries.jsonl",MEDIA/"cases.jsonl",
        MEDIA/"observations.jsonl",MEDIA/"sequence_compare.py",MEDIA/"sequence_qa.py",MEDIA/"sequence_followup.py"]
    summary=dict(scope="Development only. AI checkpoint coverage; no physical ground truth or human review.",
                 model_only_hash=frozen,full_original_traces=raw,paired=paired,
                 checks=lookup.boundaries(events),fixture=lookup.summarize(grid),
                 results=[row for row in pools if row["scope"] in ("multiple","all")],
                 inputs={p.relative_to(HERE.parent).as_posix():log.sha(p) for p in inputs},
                 files={k:log.digest(v) for k,v in files.items()})
    files["summary.json"]=(json.dumps(summary,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2)+"\n").encode()
    return files,summary


def query(clip,role,at_ns):
    frames,prompts=source.replay.load()
    events,_,_=source.load_fixtures(frames,prompts)
    require(at_ns>=0 and (clip,role) in {(e["clip"],e["entity"]) for e in events if e["entity"]!="p"},
            "choose a recorded clip/role combination and a nonnegative timestamp")
    return lookup.lookup(events,clip,role,at_ns)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--query",nargs=3,metavar=("CLIP","ROLE","NS"))
    args=p.parse_args()
    if args.query:
        c,e,t=args.query
        print(json.dumps(query(c,e,int(t)),ensure_ascii=False,indent=2))
    else:
        tables,report=results()
        for name,buf in tables.items():
            path=HERE/"reports"/name
            if args.save and not path.exists():
                path.parent.mkdir(exist_ok=True)
                with path.open("xb") as f:
                    f.write(buf)
            require(path.is_file() and path.read_bytes()==buf,"changed or missing "+name)
        for row in report["results"]:
            print(row["stage"],row["scope"],row["last_cited"],row["chain_covered"],row["valid"])
        print(report["fixture"],report["checks"])
