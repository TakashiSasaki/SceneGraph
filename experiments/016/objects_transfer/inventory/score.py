"""Audit image-only calls, verify successful and failed responses, and replay the same assignments."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
from unittest.mock import patch

import infer as n
from infer import require,read,packed,sha,digest,trial,rec
import matching as m
import replay as original
import order_probe
from isolation.replay import check_server

OUT=n.HERE/"reports"
PARENT=n.HERE.parent/"reports/all"


class Images(trial.Archive):
    """Use actual photograph fields instead of a video's timestamps."""
    def row(self,tid):
        row=self.pred[tid]
        task=self.tasks[tid]
        ref=self.sources[row["id"]]
        require(all(row[k]==v for k,v in ref.items()) and row["outcome"]==task["outcome"],"source mismatch "+tid)
        _,obj,path,_=self.evidence(tid)
        expected=obj if row["outcome"]=="ok" else {}
        require(row["source_ref"]==path and all(row[k]==expected.get(k,[]) for k in ("nodes","edges")),
                "unverified graph "+tid)
        return row


def verify(server_dir,raw,model,obj):
    folder=(server_dir/obj["server"]).resolve()
    require(folder.parent==server_dir and obj["http_status"]==200, "server or request failure")
    check_server(model,folder.name,read(folder/"start.json")["cmd"],read(folder/"props.json"),raw["model"])


def validate(model,state,obj):
    require(state==obj.get("_outcome","ok"),"different status")
    if obj["finish_reason"]!="stop":
        require(state=="truncated" and "data" not in obj,"truncated result used")
        return
    try:
        data=json.loads(obj["text"])
        require(data==obj.get("data"),"wire JSON differs")
        decoded=rec.decode(model,data)
    except (ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
        require(state=="invalid" and str(e)==obj["error"],"unexplained failure")
        return
    require(state=="ok" and all(obj[k]==v for k,v in decoded.items()),"different decoded predictions")


def audit_child(cfg,plans,folder):
    source=Images(folder)
    expected={p["task_id"] for p in plans}
    starts=Counter(x["task_id"] for x in source.rows("attempts") if x["event"]=="start")
    require(source.cfg==cfg and len(source.ends)==len(plans)==len(expected) and
            source.tasks.keys()==source.pred.keys()==expected and starts==Counter(expected) and
            digest(read(folder/"assets.json"))==cfg["assets"],"scope, settings, or retries")
    rows=[]
    for p in plans:
        tid,req=p["task_id"],p["request"]
        task=source.tasks[tid]
        model=req["model"]
        require(task["meta"]==trial.metadata(p) and task["condition_id"]==p["condition"] and
                task["unit_id"]==p["id"] and task["stage"]=="schema_order","mixed job")
        row=order_probe.inspect(source,tid,req["transport"],model,source.sources[p["id"]],req)
        _,obj,ref,_=source.evidence(tid)
        raw=read((folder/ref).with_name("response.bin"))
        verify(folder/"servers",raw,model,obj)
        validate(model,row["outcome"],obj)
        if row["outcome"]=="ok" and p["arm"]=="enum":
            require(all(x["label"] in n.LABELS for x in row["nodes"]),"enum was ignored")
        row.update(arm=p["arm"],condition=p["condition"],attempt=task["selected_attempt_id"],slot=p["slot"],
                   first_key=first_key(obj["text"]),error=obj.get("error",""))
        rows.append(row)
    source.check_pin()
    return rows


def first_key(text):
    prefix=text.lstrip()
    if not prefix.startswith("{"):
        return "?"
    try:
        name,_=json.JSONDecoder().raw_decode(prefix[1:].lstrip())
    except ValueError:
        return "?"
    return name if name in ("nodes","edges") else "?"


def records(data):
    return [json.loads(x) for x in gzip.decompress(data).splitlines()]


def prior(cfg,plans):
    require(original.r is n.parent,"wrong replay code")
    src=original.replay(True)
    original.store(src,PARENT,False)
    receipt=original.read(PARENT/"receipt.json")
    require(receipt["job"]==cfg["parent"],"source registration")
    base={(x["id"],x["method"]):x for x in records(src["records.jsonl.gz"])}
    parents={p["parent"]:p["request"]["transport"]["baseline_sha256"] for p in plans}
    rows=[]
    for rec0 in records(src["attempts.jsonl.gz"]):
        k=rec0["task"]
        if not rec0["selected"] or k not in parents:
            continue
        model,ident=k.split("/")
        path=n.parent.FOLDER/rec0["path"]
        obj=read(path)["result"]
        state=rec0["outcome"]
        require(sha(path)==rec0["sha256"] and obj["payload_sha256"]==parents[k] and
                base[ident,model]["status"]==state,"parent response changed")
        verify(n.parent.FOLDER/"servers",read(path.with_name("response.bin")),model,obj)
        validate(model,state,obj)
        rows.append(dict(id=ident,model=model,arm="original",slot=-1,condition=model+"-original",
                         task_id=k,run=n.parent.FOLDER.name,source_ref=rec0["path"],outcome=state,
                         tokens=obj["usage"]["completion_tokens"],finish_reason=obj["finish_reason"],
                         attempt=rec0["attempt"],seconds=rec0["seconds"],response_sha256=obj["response_sha256"],
                         nodes=obj.get("nodes",[]),edges=obj.get("edges",[]),issues=len(obj.get("issues",[])),
                         error=obj.get("error",""),first_key=first_key(obj["text"])))
    require(len(rows)==len(parents)==112,"missing parent")
    return src,base,rows


def assemble(rows,base):
    inputs=defaultdict(dict)
    traces=[]
    for row in rows:
        k=row["condition"]
        i=row["id"]
        raw=row["nodes"]
        nodes=[dict(x,label=n.parent.canonical(x["label"])) for x in raw if n.parent.canonical(x["label"])]
        current=dict(status=row["outcome"],nodes=nodes)
        det=base[i,n.DINO]
        require(det["status"]=="ok" and k not in inputs[i],"unusable control")
        if row["arm"]=="original":
            require(nodes==base[i,row["model"]]["nodes"],"parent node drift")
        inputs[i][n.DINO]=det
        inputs[i][k]=current
        inputs[i][k+".strict"]=n.parent.add(current,det)
        inputs[i][k+".fallback"]=inputs[i][k+".strict"] if row["outcome"]=="ok" else det
        traces.append(dict(id=i,model=row["model"],condition=k,arm=row["arm"],slot=row["slot"],
                           outcome=row["outcome"],first_key=row["first_key"],attempt=row["attempt"],
                           reason=row["error"] or row["finish_reason"],tokens=row["tokens"],seconds=row["seconds"],
                           raw_objects=len(raw),typed_objects=len(nodes),edges=len(row["edges"]),issues=row["issues"]))
    return inputs,traces


def contrasts(arms):
    for model in "QG":
        prev=model+"-original"
        for kind in ("original",*n.ARMS):
            k=model+"-"+kind
            require(k in arms and k+".strict" in arms and k+".fallback" in arms and n.DINO in arms,"missing method")
            if kind!="original":
                yield "single_change",prev,k
                yield "from_original",model+"-original",k
            yield "add_detector",k,k+".strict"
            yield "fallback",k+".strict",k+".fallback"
            yield "add_vlm",n.DINO,k+".fallback"
            prev=k


def positions(rows,refs):
    for x in rows:
        boxes=[dict(b,label="_") for b in refs[x["id"]]["boxes"]]
        nodes=[dict(v,label="_") for v in x["nodes"]]
        matches,_=m.matches(boxes,nodes)
        for t,pairs in matches.items():
            yield dict(condition=x["condition"],id=x["id"],iou=t,boxes=len(boxes),predictions=len(nodes),
                       matched=len(pairs),complete=int(bool(boxes) and len(boxes)==len(pairs)),
                       links=m.join(str(i+1)+"="+nodes[j]["id"] for i,(j,_) in sorted(pairs.items())))


def health(log,pos):
    for method in sorted({x["condition"] for x in log}):
        cases=[x for x in log if x["condition"]==method]
        old=Counter(x["outcome"] for x in cases)
        require(len(cases)==56 and set(old)<={"ok","invalid","truncated"},"invalid cohort")
        yield dict(condition=method,ok=old["ok"],invalid=old["invalid"],truncated=old["truncated"],
                   empty=sum(x["outcome"]=="ok" and not x["raw_objects"] for x in cases),
                   emitted=sum(bool(x["raw_objects"]) for x in cases),typed=sum(bool(x["typed_objects"]) for x in cases),
                   nodes_first=sum(x["first_key"]=="nodes" for x in cases),
                   **{k:sum(x[k] for x in cases) for k in ("tokens","seconds","raw_objects","typed_objects","edges","issues")},
                   **{"position"+str(round(t*100)):sum(x["matched"] for x in pos if x["condition"]==method and
                      x["iou"]==t) for t in m.THRESHOLDS})


def subset(data,names):
    text=data.decode("utf8")
    for row in csv.DictReader(io.StringIO(text),delimiter="\t"):
        if row["condition"] in names:
            key=names[row.pop("condition")]
            yield (key,row["iou"],row.get("scope",""),row.get("id","")),row


def full(save):
    cfg,plans=n.materialize()
    child=audit_child(cfg,plans,n.FOLDER)
    src,base,parents=prior(cfg,plans)
    rows=parents+child
    predictions,log=assemble(rows,base)
    require(len(rows)==448 and len(predictions)==56 and all(len(v)==25 for v in predictions.values()),
            "incomplete replay")
    refs={x["id"]:x for x in original.stream_rows(original.TRUTH)}
    with patch.object(m,"comparisons",contrasts):
        files=m.tables(predictions,refs)
    control={n.DINO:n.DINO,"Q-original":"Q","G-original":"G",
             "Q-original.strict":"Q+"+n.DINO,"G-original.strict":"G+"+n.DINO}
    for name in ("summary.tsv","images.tsv"):
        old=dict(subset(src[name],{k:k for k in control.values()}))
        new=dict(subset(files[name],control))
        require(old==new and len(old)==5*3*(3 if name=="summary.tsv" else 56),"changed control "+name)
    pos=list(positions(rows,refs))
    files.update({"responses.jsonl.gz":original.compress(rows),"status.tsv":m.encode(log),
                  "positions.tsv":m.encode(pos),"health.tsv":m.encode(list(health(log,pos)))})
    files["receipt.json"]=packed(dict(config=digest(cfg),parent=digest(src["receipt.json"]),code=sha(Path(__file__)),
                                      matching=sha(Path(m.__file__)),replay=sha(Path(original.__file__)),
                                      probe=sha(Path(order_probe.__file__)),new=len(child),existing=len(parents),
                                      graphs=56*25,files={k:digest(v) for k,v in files.items()}))+b"\n"
    original.store(files,OUT,save)
    print("inventory",digest(files["receipt.json"]))


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    full(ap.parse_args().save)
