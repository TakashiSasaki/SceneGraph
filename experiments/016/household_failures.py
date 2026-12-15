"""Inspect 24 R0/R1 raw responses per model without repairing or promoting partial JSON."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import household_repeat as diagnostic
import household_run as h
from recognition import HERE,ROOT,read,sha,packed,digest
from render_search import require,stored
sys.path.insert(0,str(HERE/"local_compare"))
from records import Archive


def inspect(arc,src,kind,m):
    condition=kind+"-"+m
    tid=condition+"/"+src["id"]
    row=arc.row(tid)
    req,out,ref,elapsed=arc.evidence(tid)
    image=arc.raw(src["id"])
    baseline=(h.r.v.request(m,h.r.DESCRIBE,image) if kind=="R0" else h.r.graph_request(m,image))
    require(req==baseline and not arc.tasks[tid]["parent_task_ids"],"not standalone")
    observed=dict(frame=src["frame_id"],clip=src["clip_id"],task=tid,kind=kind,model=m,
                  status=row["outcome"],source=ref,selected=arc.tasks[tid]["selected_attempt_id"],
                  duration_s=elapsed,raw=out.get("response_sha256"),request=digest(req))
    if not observed["raw"] or out.get("http_status")!=200:
        require(row["outcome"]!="ok","success without an answer")
        return observed
    body=read((arc.folder/ref).parent/"response.bin")
    choice=body["choices"][0]
    text=choice["message"]["content"]
    require(out["text"]==text and out["finish_reason"]==choice["finish_reason"] and
            out["usage"]==body["usage"],"wrong content")
    details=diagnostic.probe(text)
    if kind=="R1":
        first=re.match(r'^\s*\{\s*"([^"]+)"\s*:',text)
        details["first_key"]=first.group(1) if first else None
        if row["outcome"]=="ok":
            parsed=h.r.decode(m,json.loads(text))
            require(all(parsed[k]==out[k] for k in parsed),"parse mismatch")
            details["discarded"]=len(parsed["issues"])
    require(row["outcome"]=="ok" or not (row["nodes"] or row["edges"]),"failed graph reused")
    if kind=="R0":
        require(row["text"]==(text if row["outcome"]=="ok" else ""),"description drift")
    return dict(observed,tokens=body["usage"]["completion_tokens"],finish=choice["finish_reason"],
                nodes=len(row["nodes"]),edges=len(row["edges"]),**details)


def summarize(rows):
    total=Counter()
    for r in rows:
        total["cases"]+=1
        total[r["status"]]+=1
        if "tokens" not in r:
            continue
        total["max_tokens"]+=int(r["tokens"]==4096)
        if r["kind"]=="R1":
            total["edges_first"]+=int(r["first_key"]=="edges")
            total["nodes_first"]+=int(r["first_key"]=="nodes")
            total["self_only"]+=int(0<r["triples"]==r["self_count"])
            total["truncated_self_only"]+=int(r["status"]=="truncated" and 0<r["triples"]==r["self_count"])
            if r["status"]=="ok":
                total["ok_empty"]+=int(r["nodes"]==0)
                total["with_boxes"]+=int(r["nodes"]>0)
                total["with_links"]+=int(r["edges"]>0)
                total["nodes"]+=r["nodes"]
                total["edges"]+=r["edges"]
        else:
            total["truncated_repeat"]+=int(r["status"]=="truncated" and r["peak_segment"]>=2)
            total["complete_repeat"]+=int(r["status"]=="ok" and r["peak_segment"]>=2)
    return total


def inspect_model(m):
    source,settings=h.plan("common")
    a=Archive(HERE/"runs"/h.name("common"))
    require(a.cfg["sources"]==source and a.cfg["selection"]=="fixed_"+digest(settings)[:20],"wrong cohort")
    rows=[inspect(a,s,k,m) for s in source for k in ("R0","R1")]
    a.check_pin()
    require(len(rows)==len({r["task"] for r in rows})==48,"missing task")
    metrics={}
    for clip in ["all",*sorted({r["clip"] for r in rows})]:
        for k in ("R0","R1"):
            metrics[clip+"/"+k]=summarize([r for r in rows if r["kind"]==k and (clip=="all" or clip==r["clip"])])
    report=dict(scope="YCB-V development frames. Unfinished prefixes are only string diagnostics, never recovered graphs.",
                program=sha(Path(__file__)),diagnostic=sha(Path(diagnostic.__file__)),rows=rows,metrics=metrics,config=a.fp)
    stored(HERE/"measurements"/f"household-failures-{m}-v1.json",packed(report)+b"\n")
    print(m,metrics["all/R0"],metrics["all/R1"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("model",choices=["Q","G","both"])
    a=p.parse_args()
    for name in ("QG" if a.model=="both" else a.model):
        inspect_model(name)
