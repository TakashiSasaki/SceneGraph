"""Trace a fixed cross-model comparison to the specific blocking tasks in each raw archive."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import re

from limits import HERE, RECORDS, process, read, require, trace
from box_paths import PARENTS
from stage_index import limit_reason
from stage_pairs import inputs, paired

# Keep the snapshot stable as the model jobs continue. Batch labels are part of the data.
SNAPSHOT={
    "tum":dict(Q=(938,"sg018-stage-tum-20261230-a1"),G=(944,"sg021-tum-g-20270101-f1")),
    "ego":dict(Q=(1070,"sg018-stage-ego-20261230-a2"),G=(1076,"sg018-stage-ego-20261230-a2"))}
ISSUES=HERE/"matched-issues.tsv"
FRAMES=HERE/"matched-limits.tsv"


def render(items):
    stream=io.StringIO()
    w=csv.DictWriter(stream,fieldnames=list(items[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    return stream.getvalue().encode()


def read_rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode()),delimiter="\t"))


def classify(rows):
    stages={r["task"].split("/")[0] for r in rows}
    require(stages<={"objects","r1-global","r1-local","zones"},"unclassified blocking task")
    shared=bool(stages & {"objects","zones"})
    branch=bool(stages & {"r1-global","r1-local"})
    return "both" if shared and branch else "shared" if shared else "branch" if branch else "none"


def summarize(incidents,plans=SNAPSHOT):
    per_frame=defaultdict(list)
    seen=set()
    for event in incidents:
        key=event["run"],int(event["job"]),event["frame"]
        token=key,event["task"],event["reason"]
        require(token not in seen,"duplicate incident")
        seen.add(token)
        per_frame[key].append(event)
    results=[]
    for ds,models in plans.items():
        pairs={m:inputs(RECORDS/rid,n,m) for m,(n,rid) in models.items()}
        for r in paired(pairs):
            m,f=r["model"],r["frame"]
            n,rid=models[m]
            g,c=pairs[m][f]
            require(len(c)==len({x["attempt"] for x in c}),"duplicate trial")
            by_id={x["attempt"]:x for x in c}
            context=read(RECORDS/rid/f"context-{n:04d}.json")
            affected={x["condition"] for x in g.values() if x["outcome"]!="ok"}
            sizes={}
            for scope,graph in g.items():
                require(graph["outcome"] in {"ok","incomplete"} and
                        (graph["outcome"]=="ok" or not (graph["nodes"] or graph["edges"])),"open graph")
                sizes[scope+"_nodes"]=len(graph["nodes"])
                sizes[scope+"_edges"]=len(graph["edges"])
                sizes[scope+"_parents"]=sum(e["predicate"] in PARENTS for e in graph["edges"])
            issues=per_frame.pop((rid,n,f),[])
            require({a for x in issues for a in x["arms"].split(",")}==affected,"incorrect affected graphs")
            tags=Counter()
            for x in issues:
                call=by_id[x["attempt"]]
                arms=x["arms"].split(",")
                key=x["task"].split("/")[0]
                require(call["task"]==x["task"] and call["outcome"]==x["outcome"]
                        and (call["generated_tokens"] or "-")==x["tokens"]
                        and re.fullmatch("[0-9a-f]{64}",x["output_sha256"])
                        and call["frame"]==f and len(arms)==len(set(arms)),"mismatched selected attempt")
                if key in ("zones","objects"):
                    require(len(arms)==2,"missing shared incident")
                else:
                    require(arms==["R1-"+m+"-staged-"+key.removeprefix("r1-")],"wrong graph branch")
                cause=limit_reason(call,context)
                tags["shared"]+=len(arms)==2
                tags["at_depth"]+=x["reason"]=="limit_at_max_depth"
                tags["at_24"]+=x["reason"]=="limit_at_max_depth" and x["items"]=="24" and x["outcome"]=="ok"
                tags["at_cap"]+=key=="objects" and cause=="max_tokens"
                tags["periodic"]+=key=="objects" and cause=="max_tokens" and int(call["repeat_period_at_limit"])>0
                tags["context"]+=cause=="context_limit"
                tags["graph_invalid"]+=x["reason"]=="invalid_graph"
            results.append(dict(dataset=ds,number=n,run=rid,model=m,frame=f,image_sha256=r["sha256"],
                                global_status=g["global"]["outcome"],local_status=g["local"]["outcome"],
                                **sizes,failure_stage=classify(issues),incidents=len(issues),shared=tags["shared"],
                                at_depth=tags["at_depth"],at_24=tags["at_24"],object_token_limit=tags["at_cap"],
                                periodic_object_limit=tags["periodic"],context_limit=tags["context"],
                                graph_invalid=tags["graph_invalid"],all_calls=r["calls"],all_at_cap=r["limit_calls"]))
    require(not per_frame,"unmatched incidents")
    return results


def extract(offline):
    incidents=[]
    for models in SNAPSHOT.values():
        frames={m:set(inputs(RECORDS/rid,n,m)) for m,(n,rid) in models.items()}
        matched=frames["Q"] & frames["G"]
        require(matched,"no common frames")
        for n,rid in models.values():
            z=process(rid,n,offline=offline)
            incidents.extend(r for r in trace(z,rid,n,set(),include_attempt=True) if r["frame"] in matched)
    return render(incidents)


def verify(issues,write=False):
    rows=summarize(read_rows(issues))
    data=render(rows)
    if write:
        for p,b in ((ISSUES,issues),(FRAMES,data)):
            if not p.exists():
                with p.open("xb") as f:f.write(b)
    require(ISSUES.read_bytes()==issues and FRAMES.read_bytes()==data,"changed matched limits")
    return rows


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline",action="store_true",help="use local archive files")
    cli.add_argument("--git",action="store_true",help="recount the frozen Git evidence without retrieving raw ZIPs")
    cli.add_argument("--write",action="store_true",help="record previously absent tables from archives")
    a=cli.parse_args()
    require(not a.git or not (a.write or a.offline),"choose Git or archive mode")
    results=verify(ISSUES.read_bytes() if a.git else extract(a.offline),a.write)
    for ds in SNAPSHOT:
        for m in "QG":
            items=[x for x in results if x["dataset"]==ds and x["model"]==m]
            print(ds,m,len(items),dict(Counter(x["failure_stage"] for x in items)),
                  "object token limits",sum(x["object_token_limit"] for x in items),
                  "frames",sum(bool(x["object_token_limit"]) for x in items))
