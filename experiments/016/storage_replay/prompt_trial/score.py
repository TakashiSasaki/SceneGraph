"""Read-only adjudication of 40 fixed chronological prompts, after all model calls are frozen."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import re
import sys
import unicodedata

import execute
from execute import HERE,ROOT,log,require,qa
sys.path.insert(0,str(HERE.parent))
import observations
import citations
sys.path.insert(0,str(HERE.parent))
from run import tsv

FIELDS=("last_cited","pair_cited","chain_covered","last_is_latest_citation")
TRANSITIONS={"u01":("parent",4,8),"u02":("parent",11,17),"u03":("parent",22,25),
             "u04":("removal",36,37),"u05":("removal",42,45)}


def payload_hash(spec,pixels):
    """Rebuild the exact wire payload, including ordered image and prompt parts."""
    url="data:image/jpeg;base64,"+base64.b64encode(pixels).decode()
    parts=[dict(type="image_url",image_url=dict(url=url)),dict(type="text",text=spec["prompt"])]
    return log.digest(dict(model="local",messages=[dict(role="user",content=parts)],
                           response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"])),
                           **spec["settings"]))


def format_checks(data,codes):
    selected=data["evidence_frames"]
    mentioned=set(re.findall(r"F[0-9]+",unicodedata.normalize("NFKC",data["answer"]).upper()))
    times=[codes[k]["head_relative_ns"] for k in selected]
    return dict(ids=selected,n_ids=len(selected),mentioned=sorted(mentioned),
                absent_ids=sorted(mentioned-set(codes)),not_mentioned=sorted(set(selected)-mentioned),
                unlisted=sorted(mentioned-set(selected)),ordered=times==sorted(times),
                nontrivial_ordered=len(times)>=2 and times==sorted(times),
                inline_agreement=bool(selected) and mentioned==set(selected),
                unknown_with_place=data["category"]=="unknown" and bool(data["position"].strip()))


def decode(blob,folder,codes):
    result=blob["result"] or {}
    state=blob["outcome"]
    require(state==result.get("_outcome","ok") or (state=="interrupted" and not result),"terminal outcome")
    if state in ("transport_error","interrupted"):
        return None
    require(log.sha(folder/"response.bin")==result["response_sha256"],"response bytes")
    if state=="http_error":
        require(result["http_status"]>=400,"HTTP status")
        return None
    require(result["http_status"]==200,"wrong HTTP status")
    try:
        c=log.read(folder/"response.bin")["choices"][0]
        text=c["message"]["content"]
        finish=c["finish_reason"]
    except (KeyError,TypeError,IndexError,ValueError):
        require(state=="invalid","unparsable response")
        return None
    require(text==result["text"] and finish==result["finish_reason"],"server content drift")
    if finish!="stop":
        require(state=="truncated","truncation")
        return None
    try:
        obj=json.loads(text)
        qa.validate(obj,codes)
    except (ValueError,TypeError):
        require(state=="invalid","invalid response")
        return None
    require(state=="ok" and result["data"]==obj,"unexpected success")
    return obj


def extract(folder,cfg,jobs):
    fp=log.digest(cfg)
    require(log.digest(log.read(folder/"config.json"))==fp,"config")
    names=("tasks","artifacts","attempts")
    pins={k:log.sha(folder/(k+".jsonl")) for k in names}
    def stream(name):
        for row in log.stream_rows(folder/(name+".jsonl")):
            require(row["run_id"]==folder.name,"unexpected run")
            yield row
    tasks={}
    for i,t in enumerate(stream("tasks"),1):
        require(t["event_seq"]==i and t["config_sha256"]==fp,"task sequence")
        tasks[t["task_id"]]=t
    start,end={},{}
    for a in stream("attempts"):
        require(a["event"] in ("start","end"),"unexpected attempt event")
        dest=start if a["event"]=="start" else end
        require(a["attempt_id"] not in dest and a["attempt_no"]==1 and not a["retry_of"],"attempt cap")
        dest[a["attempt_id"]]=a
    art=observations.replay.indexed(stream("artifacts"),"artifact_id")
    require(tasks.keys()==jobs.keys() and len(tasks)==len(start) and start.keys()==end.keys(),"incomplete")
    used=set()
    rows=[]
    for tid,(spec,pixels,meta) in jobs.items():
        t=tasks[tid]
        require(t["state"]=="finished" and not t["parent_task_ids"] and t["meta"]==meta,"unfinished or wrong task")
        aid=t["selected_attempt_id"]
        sub=folder/"raw"/aid[:2]/aid
        a=end[aid]
        req=log.digest([fp,spec])
        require(start[aid]["task_id"]==a["task_id"]==tid and not a["parent_attempt_ids"]
                and start[aid]["request_sha256"]==a["request_sha256"]==t["request_sha256"]==req
                and a["output_artifact_ids"]==t["output_artifact_ids"]
                and t["response_artifact_id"]==a["response_artifact_id"],"broken attempt")
        files={}
        for k in a["output_artifact_ids"]:
            x=art[k]
            p=(folder/x["path"]).resolve()
            require(k not in used and p.parent==sub.resolve() and log.digest([aid,x["path"]])==k and
                    x["task_id"]==tid and x["attempt_id"]==aid and log.sha(p)==x["sha256"],"wrong evidence")
            used.add(k)
            files[p.name]=x["sha256"]
        require({"input.json","output.json"}<=files.keys() and log.read(sub/"input.json")==spec and
                (folder/art[a["response_artifact_id"]]["path"]).resolve()==(sub/"output.json").resolve(),"bad path")
        blob=log.read(sub/"output.json")
        state=blob["outcome"]
        require(state==t["outcome"]==a["outcome"] and req==blob["request_sha256"] and
                blob["duration_s"]==a["duration_s"],"terminal record mismatch")
        if state not in ("transport_error","interrupted"):
            require(files["panel.jpg"]==log.digest(pixels) and files["response.bin"],"panel mismatch")
            require(blob["result"]["payload_sha256"]==payload_hash(spec,pixels),"wire payload mismatch")
        codes=meta["codes"]
        data=decode(blob,sub,codes)
        _,model,mode=t["condition_id"].split("-")
        require(tid==f"ORDER-{model}-{mode}/"+t["unit_id"],"wrong task")
        rows.append(dict(task=tid,model=model,mode=mode,q=t["unit_id"],stage="ORDER",state=t["state"],
                         attempt=aid,known_ns=meta["at_ms"]*10**6,panel=meta["panel_sha256"],request=req,
                         files=files,duration_s=blob["duration_s"],outcome=state,
                         presented=sorted(v["frame_id"] for v in codes.values()),
                         cited=[codes[k]["frame_id"] for k in data["evidence_frames"]] if data else [],
                         category=data["category"] if data else None,data=data,
                         format=format_checks(data,codes) if data else None))
    require(used==art.keys() and pins=={k:log.sha(folder/(k+".jsonl")) for k in names},"journal changed")
    return rows,pins


def compare(new,baseline):
    outcome=[]
    for trial in new:
        for stage in ("SEQ","CHECK"):
            k=trial["q"],trial["model"],trial["mode"],stage
            prior=baseline[k]
            require(all(trial[x]==prior[x] for x in ("panel","presented","known_ns","last","required","candidate")),
                    "not matched")
            valid=trial["outcome"]==prior["outcome"]=="ok"
            entry=dict(task=trial["task"],baseline=stage,source=prior["task"],valid=valid,
                       before=prior["category"],after=trial["category"])
            for field in FIELDS:
                entry[field]="invalid" if not valid else {
                    (True,True):"both",(True,False):"loss",(False,True):"gain",(False,False):"neither"
                }[prior[field],trial[field]]
            outcome.append(entry)
    return outcome


def summarize(scored):
    valid=[r for r in scored if r["outcome"]=="ok"]
    d=citations.group(scored)
    d["outcomes"]=Counter(r["outcome"] for r in scored)
    d["available_seconds"]=sum(r["duration_s"] or 0 for r in scored)
    d["missing_duration"]=sum(r["duration_s"] is None for r in scored)
    d["multiple_ids"]=sum(r["format"]["n_ids"]>=2 for r in valid)
    for k in ("nontrivial_ordered","inline_agreement","absent_ids","unknown_with_place"):
        d[k]=sum(bool(r["format"][k]) for r in valid)
    d["ordered_pair"]=sum(r["pair_cited"] and r["format"]["nontrivial_ordered"] for r in valid)
    d["ordered_chain"]=sum(r["chain_covered"] and r["format"]["nontrivial_ordered"] for r in valid)
    d["unknown_on_inferred"]=sum(r["candidate"]=="inferred" and r["category"]=="unknown" for r in valid)
    d["category_by_candidate"]={v:Counter(r["category"] for r in valid if r["candidate"]==v)
                                for v in ("unknown","inferred")}
    return d


def transitions(rows,events):
    index={e["event_id"]:e for e in events}
    table=[]
    for r in rows:
        clip=r["q"][:3]
        kind,i,j=TRANSITIONS[clip]
        a,b=[index[f"test-{k:02d}"] for k in (i,j)]
        require(a["clip"]==b["clip"]==clip and a["known_ns"]<b["known_ns"]<=r["known_ns"]
                and a["observation"]==b["observation"]=="direct" and a["action"]=="contents"
                and (b["entity"]=="p" if kind=="parent" else
                     b["action"]=="removed" and b["entity"]==a["entity"]),"bad role pair")
        first,second=a["evidence"][-1],b["evidence"][-1]
        pool=set(r["presented"])
        if r["outcome"]!="ok":
            status="invalid"
        else:
            status={(True,True):"both",(False,True):"second_only",(True,False):"first_only",
                    (False,False):"neither"}[first in r["cited"],second in r["cited"]]
        table.append(dict(task=r["task"],stage=r["stage"],kind=kind,first=first,second=second,
                          first_input=first in pool,second_input=second in pool,
                          available={first,second}<=pool,status=status))
    counts={}
    for stage in ("SEQ","CHECK","ORDER"):
        counts[stage]={}
        for kind in ("parent","removal"):
            group=[r for r in table if r["stage"]==stage and r["kind"]==kind]
            counts[stage][kind]=dict(n=len(group),available=sum(r["available"] for r in group),
                                     status=Counter(r["status"] for r in group))
    return table,counts


def evaluate():
    cfg,work=execute.registered()
    observed,pins=extract(ROOT,cfg,work)
    frozen=log.digest(observed)
    registry=log.read(HERE/"registration.json")
    for rel,expected in registry["files"].items():
        require(log.sha(HERE/rel)==expected,"registered file drift "+rel)
    frames,prompts=observations.replay.load()
    events,snapshots,refs=observations.load_fixtures(frames,prompts)
    anchor=citations.checkpoints(events,snapshots)
    baseline={(r["q"],r["model"],r["mode"],r["stage"]):r
              for r in log.stream_rows(HERE.parent/"reports/answers.jsonl") if r["q"] in execute.QUESTIONS}
    scored=[citations.compare(frames,x,anchor[x["q"]],refs[x["q"]]) for x in observed]
    require(log.digest(observed)==frozen and len(baseline)==80 and len(scored)==40,"cohort drift")
    pairs=compare(scored,baseline)
    roles,counts=transitions(scored+list(baseline.values()),events)
    by_group={}
    for label in ("all","Q/head","Q/both","G/head","G/both"):
        subset=[x for x in scored if label in ("all",x["model"]+"/"+x["mode"])]
        comparisons={}
        for stage in ("SEQ","CHECK"):
            items=[x for x in pairs if x["baseline"]==stage and x["task"] in {y["task"] for y in subset}]
            comparisons[stage]={f:Counter(r[f] for r in items) for f in FIELDS}
        by_group[label]=dict(results=summarize(subset),paired=comparisons)
    files={"ordered.jsonl":observations.lines(scored),"paired.tsv":tsv(pairs),"transitions.tsv":tsv(roles)}
    summary=dict(scope="post-hoc AI endpoints only; no human or physical truth",
                 registered=log.sha(HERE/"registration.json"),frozen=frozen,pins=pins,groups=by_group,
                 transitions=counts,
                 files={k:log.digest(v) for k,v in files.items()})
    files["summary.json"]=(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    return summary,files


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    summary,files=evaluate()
    for k,v in files.items():
        f=HERE/"reports"/k
        if args.save and not f.exists():
            f.parent.mkdir(exist_ok=True)
            with f.open("xb") as stream:
                stream.write(v)
        require(f.is_file() and f.read_bytes()==v,"missing or changed "+k)
    print(summary["groups"]["all"])
