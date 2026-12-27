"""Account for calls and test prefix flags on 016 recognition evidence. No inference, no early exits."""
import argparse
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
from statistics import median
import sys

import reply_evidence as ev
from reply_evidence import COST,ROOT,audit
from tum_lookup import check,unique,tsv,write_or_verify

sys.path.insert(0,str(ROOT/"experiments/016/scope_grid/prefix"))
import signals

FLOORS=(0,1024,2048,3072,4096,6144,8192)
RULES={"graph":("length_only","early","main","strict","words_or_edge"),
       "caption":("length_only","four10","four20")}
PRIMARY={"graph":"main","caption":"four10"}
MODELS={"Q":"Qwen3VL-4B-Instruct-Q4_K_M.gguf","G":"gemma-4-E4B-it-Q4_K_M.gguf"}


def get_data(decode=False):
    tasks,raw,names=ev.existing(decode)
    a,b=ev.block(COST,decode)
    names.update({ev.pair(t):"supplement"for t in a})
    tasks=sorted(tasks+a,key=ev.pair)
    allraw=unique(raw+b,"run","task")
    with (COST/"sources.tsv").open(encoding="utf8",newline="")as f:
        idx=unique(csv.DictReader(f,delimiter="\t"),"run")
    check(len(idx)==len(ev.PACKAGES) and len(unique(tasks,"run","task"))==3504 and len(allraw)==2705,"source extent")
    for key,pkg in ev.PACKAGES.items():
        row=idx[key,]
        sub=[r for r in tasks if r["run"]==key]
        check(row["package"]==pkg and len(sub)==int(row["selected"])==int(row["registered"])-int(row["remaining"])
              and sum(names[ev.pair(t)]=="supplement"for t in sub)==int(row["supplement"])==len(sub)-int(row["prior"])
              and sum(t["kind"]=="reply"for t in sub)==int(row["replies"]),"wrong source "+key)
    return tasks,allraw,names


def caption_hits(text):
    # Detect only completed ASCII words. An unfinished word is not a fourth term yet.
    counts=Counter()
    window=()
    flags={}
    for m in signals.WORDS.finditer(text):
        if m.end()==len(text):
            break
        window=(*window[-3:],m[0].lower())
        if len(window)<4:
            continue
        counts[window]+=1
        n=counts[window]
        if n in (10,20):
            flags.setdefault("four"+str(n),m.end()+1)
        if n==20:
            break
    return flags


def first_hit(text,kind,validate=False):
    fn=caption_hits if kind=="caption"else signals.detect
    hits=fn(text)
    measured={k:hits.get(k)for k in RULES[kind] if k!="length_only"}
    if validate:
        for at in {v for v in measured.values()if v is not None}:
            up=fn(text[:at])
            before=fn(text[:at-1])
            for k,v in measured.items():
                if v==at:
                    check(k not in before and up[k]==at,"not first prefix "+k)
    return dict(length_only=1,**measured)


def category(t):
    c=t["condition"]
    if t["kind"]!="reply":
        return t["kind"]
    if t["outcome"]!="ok":
        return t["outcome"]
    if c.startswith("R0-"):
        return "description"
    return "empty"if t["nodes"]==0 else "edges"if t["edges"]else "nodes"


def micros(sec):
    return round(sec*1000000)


def finish_limit(finish,outcome,tokens,maximum,prompt,context=None):
    """Verify a recorded length stop at the output cap or the end of a known context."""
    check(0<tokens<=maximum and prompt>=0 and (context is None or prompt+tokens<=context),"token bounds")
    output=tokens==maximum
    full=context is not None and prompt+tokens==context
    check(finish in ("length","stop")and (finish=="length")==(outcome=="truncated")and
          (finish=="length")==bool(output or full),"finish mismatch")
    if finish=="stop":
        return "stop"
    return "both"if output and full else "output"if output else "context"


def call(t,rec,block,validate=False,*,context=None):
    wire=json.loads(rec["raw"])
    model=audit.model_of(t["condition"])
    check(Path(wire["model"].replace("\\","/")).name==MODELS[model] and wire["system_fingerprint"]=="b13056-d7e1e799b",
          "wrong model version")
    usage=wire["usage"]
    timing=wire["timings"]
    choice,=wire["choices"]
    text=choice["message"]["content"]
    kind="caption" if t["condition"].startswith("R0-")else "graph"
    cap=rec["request"]["settings"]["max_tokens"]
    tokens=usage["completion_tokens"]
    prompt=usage["prompt_tokens"]
    check(tokens==timing["predicted_n"]==int(t["tokens"]) and prompt==timing["prompt_n"] and timing["cache_n"]==0
          and prompt+tokens==usage["total_tokens"] and cap==int(t["limit"])==4096 and 0<tokens<=cap,"token accounting")
    check(t["finish"]==choice["finish_reason"],"finish mismatch")
    finish_limit(t["finish"],t["outcome"],tokens,cap,prompt,context)
    check((rec["request"]["schema"]is None)==(kind=="caption") and
          all(t[k]==v for k,v in audit.features(text,kind=="graph").items()),"content classification")
    first=first_hit(text,kind,validate)
    spent=micros(t["seconds"])
    read=round(timing["prompt_ms"]*1000)
    write=round(timing["predicted_ms"]*1000)
    check(spent>=read+write and min(read,write)>=0,"wrong elapsed units")
    return dict(run=t["run"],task=t["task"],condition=t["condition"],model=model,
                mode="direct"if t["condition"]in audit.DIRECT else "repeat"if t["condition"]in audit.REPEATS else "verify",
                output=kind,group=block,source=rec["request"]["image_sha256"],attempt=t["attempt"],server=t["server"],
                response=t["response"],outcome=t["outcome"],status=category(t),chars=len(text),
                prompt_tokens=prompt,tokens=tokens,finish=t["finish"],call_us=spent,
                prompt_us=read,generate_us=write,other_us=spent-read-write,
                nodes=t["nodes"],edges=t["edges"],issues=t["issues"],complete_edges=t["complete_edges"],
                top4=t["top4"],self_edges=t["self_edges"],top_edge=t["top_edge"],
                **{k:first.get(k) or "-"for k in ("early","main","strict","words_or_edge","four10","four20")})


def paired(calls,expected=424):
    base=[r for r in calls if r["mode"]=="direct"]
    by=unique(base,"run","task")
    ids=sorted({(k,task.split("/",1)[1])for k,task in by})
    check(len(ids)==expected and len(by)==4*len(ids),"direct set")
    out=[]
    photos=set()
    for name,uid in ids:
        group={m:by[name,m+"/"+uid]for m in audit.DIRECT}
        image=group["R0-Q"]["source"]
        check(all(r["source"]==image for r in group.values()) and image not in photos,"unpaired or repeated image")
        photos.add(image)
        row=dict(run=name,unit=uid,source=image)
        for m in sorted(group):
            r=group[m]
            stem=m.replace("-","_")+"_"
            for k in ("status","tokens","call_us","nodes","edges"):
                row[stem+k]=r[k] if r[k]!="" else "-"
        out.append(row)
    return out


def elapsed(group):
    return round(sum(v["call_us"]for v in group)/1e6,6)


def summary(tasks,by):
    calls=[by[ev.pair(t)]for t in tasks if t["kind"]=="reply"]
    counts=Counter(category(t)for t in tasks)
    labels=("upstream_failed","no_candidates","truncated","invalid","description","empty","nodes","edges")
    check(sum(counts[k]for k in labels)==len(tasks) and len(calls)+counts["upstream_failed"]+counts["no_candidates"]==len(tasks),
          "unclassified task")
    totals={k:sum(r[k+"_us"]for r in calls)for k in ("call","prompt","generate","other")}
    check(totals["call"]==totals["prompt"]+totals["generate"]+totals["other"],"clock mismatch")
    loads=list(audit.servers(tasks))
    chopped=[r for r in calls if r["status"]=="truncated"]
    return dict(tasks=len(tasks),calls=len(calls),images=len({r["source"]for r in calls}),
                **{k:counts[k]for k in labels},
                **{k+"_s":round(v/1e6,6)for k,v in totals.items()},
                truncated_s=elapsed(chopped),invalid_s=elapsed(r for r in calls if r["status"]=="invalid"),
                empty_s=elapsed(r for r in calls if r["status"]=="empty"),
                truncated_pct=round(100*sum(r["call_us"]for r in chopped)/totals["call"],4)if totals["call"]else "-",
                prompt_tokens=sum(r["prompt_tokens"]for r in calls),tokens=sum(r["tokens"]for r in calls),
                servers=len(loads),ready_s=round(sum(r["ready_s"]for r in loads),6))


def partition(tasks,by,keys):
    groups=defaultdict(list)
    for t in tasks:
        groups[tuple(t[k]for k in keys)].append(t)
    for vals,block in sorted(groups.items()):
        yield dict(zip(keys,vals,strict=True))|summary(block,by)


def mark(row,rule,floor):
    at=1 if rule=="length_only"else row[rule]
    return max(at,floor)if at!="-" and max(at,floor)<=row["chars"]else None


def assessment(selected,rule,floor):
    counts=Counter()
    remaining=[]
    for r in selected:
        at=mark(r,rule,floor)
        if at is None:
            continue
        counts[r["outcome"]]+=1
        counts["nonempty"]+=int(r["status"]in ("nodes","edges"))
        if r["outcome"]=="truncated":
            remaining.append((r["chars"]-at)/r["chars"])
    base=Counter(r["outcome"]for r in selected)
    return dict(rule=rule,floor=floor,calls=len(selected),truncated=base["truncated"],flagged=counts["truncated"],
                missed=base["truncated"]-counts["truncated"],valid=base["ok"],valid_flagged=counts["ok"],
                nonempty_flagged=counts["nonempty"],invalid=base["invalid"],invalid_flagged=counts["invalid"],
                median_remaining_pct=round(100*median(remaining),3)if remaining else "-")


def sweep(calls):
    groups=defaultdict(list)
    for row in calls:
        groups[row["mode"],row["output"],row["model"]].append(row)
    for (mode,output,model),subset in sorted(groups.items()):
        for rule in RULES[output]:
            for floor in FLOORS:
                yield dict(mode=mode,output=output,model=model,**assessment(subset,rule,floor))

def decisions(calls):
    rows=[]
    for r in calls:
        rule=PRIMARY[r["output"]]
        at=mark(r,rule,3072)
        result="hit" if at is not None and r["outcome"]=="truncated"else "miss"if r["outcome"]=="truncated"else (
               "valid_alarm"if r["outcome"]=="ok"else "invalid_alarm")if at is not None else "not_flagged"
        rows.append(dict(run=r["run"],task=r["task"],mode=r["mode"],condition=r["condition"],model=r["model"],
                        output=r["output"],status=r["status"],rule=rule,floor=3072,chars=r["chars"],first=at or "-",
                        remaining=r["chars"]-at if at else "-",result=result,group=r["group"],attempt=r["attempt"]))
    return rows


def compare_settings(calls):
    """Compare only the targeted repeats, using the image hash and the same task type."""
    direct=unique((r for r in calls if r["mode"]=="direct"),"source","condition")
    groups=defaultdict(dict)
    for row in calls:
        if row["mode"]=="repeat":
            base,alter=row["condition"].rsplit("-",1)
            old=direct[row["source"],base]
            k=base,row["source"]
            check(alter in ("brief","penalty") and alter not in groups[k] and old["model"]==row["model"],"repeat mismatch")
            groups[k].update(base=old)
            groups[k][alter]=row
    check(len(groups)==60 and len({k[1]for k in groups})==15,"repeat control")
    for (condition,source),g in sorted(groups.items()):
        check(set(g)=={"base","brief","penalty"},"incomplete pair")
        seed=g["base"]
        diag=dict(condition=condition,source=source,run=seed["run"],task=seed["task"],repeat=g["brief"]["run"])
        for mode in ("base","brief","penalty"):
            for key in ("status","nodes","edges","tokens","call_us"):
                diag[mode+"_"+key]=g[mode][key]
        yield diag


def analyze(tasks,raw,blocks,validate=False):
    check(len(unique(tasks,"run","task"))==len(tasks),"task overlap")
    check(set(raw)=={ev.pair(t)for t in tasks if t["kind"]=="reply"},"extra raw responses")
    calls=[call(t,raw[ev.pair(t)],blocks[ev.pair(t)],validate)for t in tasks if t["kind"]=="reply"]
    by=unique(calls,"run","task")
    check(len(unique(calls,"attempt"))==len(calls),"attempt reused")
    result={"calls.tsv.gz":tsv(calls),"total.tsv":tsv([summary(tasks,by)]),
            "methods.tsv":tsv(list(partition(tasks,by,("condition",)))),
            "runs.tsv":tsv(list(partition(tasks,by,("run",)))),
            "conditions.tsv":tsv(list(partition(tasks,by,("run","condition")))),
            "prefix.tsv":tsv(list(sweep(calls))),"flags.tsv.gz":tsv(decisions(calls))}
    return result,calls


def tables(decode=False,validate=False):
    tasks,raw,blocks=get_data(decode)
    result,calls=analyze(tasks,raw,blocks,validate)
    result.update({"paired.tsv":tsv(paired(calls)),"repeats.tsv":tsv(list(compare_settings(calls)))})
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decode",action="store_true",help="reparse the archived replies with the experiment decoder")
    parser.add_argument("--prefix",action="store_true",help="confirm every prefix trigger immediately before and after")
    parser.add_argument("--save",action="store_true")
    opts=parser.parse_args()
    write_or_verify(COST,tables(opts.decode,opts.prefix),opts.save)
