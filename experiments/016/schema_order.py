"""A paired test of JSON property order. Keep prompts, image, model and grammar semantics fixed."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import re
import recognition as rec
from recognition import HERE,ROOT,sha,read,write,stream_rows,digest,packed,v,Journal,lock,utc,monitor

BASE=("render-pilot-v1","tum-pilot-v1")
ARMS=("root","root_and_fields","fields")
NODE=("id","label","kind","color","text","bbox")
EDGE=("subject_id","predicate","object_id")


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def wire(canonical,arm):
    """Only reorder object member presentation. Never change required order, words or arrays."""
    obj=json.loads(canonical)
    require(packed(obj)==canonical,"noncanonical source")
    schema=obj["response_format"]["json_schema"]["schema"]
    props=schema["properties"]
    require(tuple(props)==("edges","nodes"),"unexpected parent order")
    if arm in ("root","root_and_fields"):
        schema["properties"]={k:props[k] for k in ("nodes","edges")}
    if arm in ("fields","root_and_fields"):
        for kind,keys in (("nodes",NODE),("edges",EDGE)):
            part=props[kind]["items"]
            require(set(part["properties"])==set(keys),"different property names")
            part["properties"]={k:part["properties"][k] for k in keys}
    out=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
    require(packed(json.loads(out))==canonical and len(out)==len(canonical),"changed payload")
    require((out==canonical)==(arm=="baseline"),"no intended change")
    return out


def canonical_payload(req,raw):
    msg=[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(raw).decode()}},
         {"type":"text","text":req["prompt"]}]
    return packed(dict(model="local",messages=[dict(role="user",content=msg)],**req["settings"],
                response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=req["schema"]))))


def baseline(name,rows,model):
    folder=HERE/"runs"/name
    manifest=read(folder/"manifest.json")
    cfg=manifest["config"]
    require(digest(cfg)==manifest["config_sha256"] and cfg["sources"]==rows,"source snapshot")
    condition="R1-"+model
    tasks={r["task_id"]:r for r in stream_rows(folder/"tasks.jsonl") if r["condition_id"]==condition}
    arts={r["artifact_id"]:r for r in stream_rows(folder/"artifacts.jsonl")}
    for r in rows:
        image=(ROOT/r["path"]).read_bytes()
        require(digest(image)==r["sha256"],"changed image")
        req=rec.graph_request(model,image)
        t=tasks[condition+"/"+r["id"]]
        a=arts[t["response_artifact_id"]]
        path=folder/a["path"]
        require(path.resolve().is_relative_to(folder) and sha(path)==a["sha256"],"response integrity")
        res=read(path)["result"]
        raw=path.with_name("response.bin")
        payload=canonical_payload(req,image)
        require(res["payload_sha256"]==digest(payload) and res["response_sha256"]==sha(raw)
                and digest([manifest["config_sha256"],req])==t["request_sha256"],"parent mismatch")
        yield r,req,dict(source=name,task=t["task_id"],state=t["outcome"],request=t["request_sha256"],
                         output=a["path"],output_sha256=a["sha256"],wire=digest(payload),binary=sha(raw))


def configuration():
    models={}
    for m in "QG":
        base=[]
        for name in BASE:
            rows=read(HERE/"runs"/name/"manifest.json")["config"]["sources"]
            base.extend(dict(frame=r,origin=old) for r,req,old in baseline(name,rows,m))
        require(len(base)==12,"parent size")
        models[m]=base
    code=[Path(__file__),HERE/"recognition.py",HERE.parent/"015/sg_log.py",HERE.parent/"015/vision.py",
          HERE.parent/"015/run_core.py"]
    return dict(code={f.name:sha(f) for f in code},arms=list(ARMS),node=list(NODE),edge=list(EDGE),
                parents=models,assets=rec.check_model_files(),purpose="exploratory order effects only")


def specs(cfg,m):
    for k,item in enumerate(cfg["parents"][m]):
        src=item["frame"]
        raw=(ROOT/src["path"]).read_bytes()
        require(digest(raw)==src["sha256"],"changed source")
        spec=rec.graph_request(m,raw)
        origin=canonical_payload(spec,raw)
        require(digest(wire(origin,"baseline"))==item["origin"]["wire"],"baseline mismatch")
        for arm in ARMS[k%3:]+ARMS[:k%3]:
            order=wire(origin,arm)
            req=dict(**spec,order=arm,wire_sha256=digest(order),origin=item["origin"])
            yield m+"/"+src["id"]+"/"+arm,arm,src,raw,req


def send(server,out,req,raw,arm):
    prior=server.client.post
    actual=[]
    def post(url,**opts):
        payload=opts["data"]
        require(digest(payload)==req["origin"]["wire"],"parent wire differs")
        opts["data"]=wire(payload,arm)
        require(digest(opts["data"])==req["wire_sha256"],"wrong actual transport")
        schema=json.loads(opts["data"])["response_format"]["json_schema"]["schema"]["properties"]
        actual.append(dict(sha256=digest(opts["data"]),root=list(schema),
                      fields={n:list(s["items"]["properties"]) for n,s in schema.items()}))
        write(out/"wire.json",actual[-1])
        return prior(url,**opts)
    server.client.post=post
    try:
        result=rec.visual(server,out,req,raw,"graph")
    finally:
        server.client.post=prior
    require(len(actual)==1,"unexpected request count")
    return dict(result,wire=actual[0])


def run(folder,cfg,prep):
    with lock(folder/"writer.lock"):
        fp=digest(cfg)
        if not (folder/"manifest.json").exists():
            write(folder/"manifest.json",dict(config=cfg,config_sha256=fp,created=utc(),
                 experiment="016-order",run_id=folder.name))
        require(read(folder/"manifest.json")["config"]==cfg,"different plan")
        j=Journal(folder,fp)
        for m in "QG":
            for tid,arm,r,raw,req in specs(cfg,m):
                j.plan(tid,m+"-"+arm,"order",r["id"],inputs=[r["sha256"]],
                       meta=dict(order=arm,wire=req["wire_sha256"],parent=req["origin"]["request"]))
        print(j.snapshot(),flush=True)
        if prep:
            return
        with lock(ROOT/".local/scenegraph.gpu.lock"):
            for m in "QG":
                with monitor(j,m),v.Server(m,folder).running() as srv:
                    for tid,arm,r,raw,req in specs(cfg,m):
                        j.execute(tid,req,lambda out:send(srv,out,req,raw,arm),cacheable=False)
                        print(tid,j.snapshot()["outcomes"],flush=True)


def classify(path,source,state):
    response=read(path)["result"]
    raw=path.with_name("response.bin")
    require(sha(raw)==response["response_sha256"],"different raw response")
    binary=read(raw)
    content=binary["choices"][0]["message"]["content"]
    first=re.search(r'"(edges|nodes)"\s*:',content)
    data=response.get("data",{})
    nodes=data.get("nodes",[])
    ids=[n.get("id") for n in nodes]
    return dict(state=state,first=first[1] if first else None,tokens=binary.get("usage",{}).get("completion_tokens"),
                parsed=len(nodes),empty_label=sum(not n.get("label","").strip() for n in nodes),
                duplicate_ids=len(ids)-len(set(ids)),nodes=len(response.get("nodes",[])) if state=="ok" else 0,
                edges=len(response.get("edges",[])) if state=="ok" else 0,
                source=source,ref=path.relative_to(HERE).as_posix(),binary=sha(raw),sha256=sha(path))


def score(folder,cfg):
    fp=digest(cfg)
    require(read(folder/"manifest.json")["config"]==cfg,"changed configuration")
    tasks={t["task_id"]:t for t in stream_rows(folder/"tasks.jsonl")}
    artifacts={a["artifact_id"]:a for a in stream_rows(folder/"artifacts.jsonl")}
    records=[]
    for m in "QG":
        for tid,arm,r,raw,req in specs(cfg,m):
            t=tasks.pop(tid)
            a=artifacts[t["response_artifact_id"]]
            path=folder/a["path"]
            require(path.resolve().is_relative_to(folder) and sha(path)==a["sha256"] and
                    t["request_sha256"]==digest([fp,req]),"trial integrity")
            item=read(path)
            require(item["request_sha256"]==t["request_sha256"] and item["outcome"]==t["outcome"]
                    and item["result"]["wire"]==read(path.with_name("wire.json"))
                    and item["result"]["wire"]["sha256"]==req["wire_sha256"],"response integrity")
            origin=req["origin"]
            parent=HERE/"runs"/origin["source"]/origin["output"]
            records.append(dict(tid=tid,model=m,arm=arm,segment=r["clip_id"],
                original=classify(parent,origin["source"],origin["state"]),
                trial=classify(path,folder.name,t["outcome"])))
    require(not tasks and len(records)==72,"unfinished run")
    report=dict(config=fp,records=records,summary={})
    for m in "QG":
        for source in BASE:
            for arm in ("baseline",*ARMS):
                batch=[r["original" if arm=="baseline" else "trial"] for r in records if r["model"]==m
                       and r["original"]["source"]==source and r["arm"]==("root" if arm=="baseline" else arm)]
                require(len(batch)==6,"size")
                name="/".join([m,source,arm])
                result=dict(outcomes=dict(Counter(x["state"] for x in batch)),first=dict(Counter(
                    x["first"] or "other" for x in batch)),nodes=sum(x["nodes"] for x in batch),
                    nonempty=sum(x["nodes"]>0 for x in batch),edges=sum(x["edges"] for x in batch),
                    empty_label=sum(x["empty_label"]>0 for x in batch),
                    duplicate=sum(x["duplicate_ids"]>0 for x in batch))
                report["summary"][name]=result
                print(name,result,flush=True)
    dest=HERE/"measurements"/(folder.name+".json")
    if not dest.exists():
        write(dest,report)
    require(read(dest)==report,"different report")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("stage",choices=["prepare","execute","score"])
    a=p.parse_args()
    require(re.fullmatch("order-[a-zA-Z0-9-]+",a.run),"unsafe ID")
    folder=HERE/"runs"/a.run
    folder.mkdir(exist_ok=True,parents=True)
    cfg=configuration()
    if a.stage!="score":
        run(folder,cfg,a.stage=="prepare")
    if a.stage!="prepare":
        score(folder,cfg)
