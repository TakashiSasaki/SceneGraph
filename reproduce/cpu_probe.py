"""Fresh one-image CPU diagnostic. This does not update the original GPU benchmarks."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import os
import socket
import subprocess
import sys
import time
import uuid

os.environ.update(CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
from models import setup, models, ROOT, EX, CPU_RUNTIME
sys.path.insert(0,str(EX/"015"))
from sg_log import digest, read, write, stream_rows
import detector as d
import vision as v
import graphs as g


def detect(raw, directory, threads):
    """D00: one CPU pass per prompt, followed by the unchanged ten-class selector."""
    from cpu_dino import CpuDetector
    model = CpuDetector(threads)
    records = []
    directory.mkdir(parents=True, exist_ok=False)
    for i,query in enumerate(d.QUERIES):
        record = model.predict(raw,query,directory/f"{i}.npz")
        records.append(record)
        write(directory/f"{i}.json",record)
    result = d.baseline(records)
    write(directory/"D00.json",result)
    print("DINO CPU",len(records),"queries",len(result["nodes"]),"objects",flush=True)
    return result["nodes"]


@contextmanager
def server(model, directory, threads, factory=v.Server):
    instance = factory(model,directory)
    # The original GPU transport timeout can be too short for CPU image encoding.
    post = instance.client.post
    instance.client.post = lambda *args, **kw: post(*args, **{**kw,"timeout":3600})
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    instance.url = f"http://127.0.0.1:{port}"
    paths = [str(path) for m,path,_ in models() if m==model]
    cmd = [str(CPU_RUNTIME/"llama-server.exe"),"-m",paths[0],"--mmproj",paths[1],
           "-ngl","0","--no-mmproj-offload","--reasoning","off",
           "-t",str(threads),"-tb",str(threads),"-c","8192","-np","1",
           "--host","127.0.0.1","--port",str(port),"--no-webui"]
    started = time.monotonic()
    with (instance.folder/"server.log").open("xb") as log:
        proc = subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            write(instance.folder/"start.json",dict(cmd=cmd,device="cpu",pid=proc.pid,utc=v.utc()))
            for _ in range(360):
                if proc.poll() is not None:
                    raise RuntimeError(f"startup failed: {instance.folder}/server.log")
                try:
                    res = instance.client.get(instance.url+"/health",timeout=2)
                    if res.ok:
                        break
                except v.requests.RequestException:
                    pass
                time.sleep(.5)
            else:
                raise TimeoutError("server startup")
            props = instance.client.get(instance.url+"/props",timeout=10).json()
            write(instance.folder/"props.json",props)
            if props["default_generation_settings"]["n_ctx"]!=8192 or props["total_slots"]!=1:
                raise ValueError("slot settings")
            write(instance.folder/"ready.json",dict(seconds=time.monotonic()-started,utc=v.utc()))
            yield instance
        finally:
            instance.client.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            write(instance.folder/"stop.json",dict(exit=proc.returncode,utc=v.utc()))


def call(service,dest,spec,raw,stage):
    dest.mkdir(parents=True,exist_ok=False)
    write(dest/"request.json",spec)
    result = service.call(dest,spec,raw,stage)
    write(dest/"result.json",result)
    print(service.m,stage,result.get("_outcome","ok"),result.get("seconds"),flush=True)
    return result


def identify(source,nodes):
    return [{**n,"uid":source+"/"+n["id"],"origin":source} for n in nodes]


def compare(folder,sample,found):
    """Score only after prediction. No labels or historical answers enter the prompts."""
    import evaluate_core as e
    import check
    key = sample["id"]
    gt = next(r for r in stream_rows(EX/"015/dataset/evaluation/dev40-annotations.jsonl") if r["id"]==key)
    original = next(r for r in check.records(check.predictions("dev40-v1")) if r["id"]==key)
    if original["sha256"]!=sample["sha256"]:
        raise ValueError("different image")
    def measure(nodes,edges):
        detection = e.detect(gt,nodes)
        a,b,_,_ = e.match(gt,detection,edges)
        return dict(nodes=len(nodes),edges=len(edges),endpoints=detection["endpoints"],
                    both=detection["both"],hit=bool(a),reverse=bool(b))
    rows = {}
    for source,method in {"Q":"C-JQ","G":"C-JG","D-Q":"A-D-FQ","D-G":"A-D-FG"}.items():
        if source not in found:
            continue
        observed = found[source]
        saved = original["graphs"][method]
        before = original["pools"][saved["pool"]] or []
        after = observed.get("nodes",[])
        rows[source] = dict(condition=method,archived_status=saved["status"],
                            new_status=observed.get("failure","ok"),
                            archived=measure(before,saved["edges"]),
                            new=measure(after,observed.get("edges",[])),
                            labels_in_same_order=[n["label"] for n in before]==[n["label"] for n in after])
    result = dict(image=key,sha256=sample["sha256"],reference="dev40-v1",conditions=rows)
    if "D" in found:
        result["detector"] = {}
        for kind,nodes in (("archived",original["pools"]["D"] or []),("new",found["D"])):
            result["detector"][kind] = dict(nodes=len(nodes),endpoints=e.detect(gt,nodes)["endpoints"])
    write(folder/"comparison.json",result)
    print("comparison",folder/"comparison.json",flush=True)


def run(a):
    selected = set(a.models)
    setup(selected | ({"cpu"} if selected.intersection("QG") else set()),offline=True)
    sources = list(stream_rows(EX/"003/images.jsonl"))
    sample = next(x for x in sources if x["id"]==(a.image or sources[0]["id"]))
    raw = (EX/"003"/sample["path"]).read_bytes()
    if digest(raw)!=sample["sha256"]:
        raise ValueError("wrong original image")
    folder = ROOT/".local"/"cpu-probe"/uuid.uuid4().hex
    folder.mkdir(parents=True)
    write(folder/"run.json",dict(device="cpu",image=sample,models=sorted(selected),threads=a.threads,
                                source=digest(Path(__file__).read_bytes()),
                                detector_source=digest(Path(__file__).with_name("cpu_dino.py").read_bytes()),
                                started=v.utc()))
    print("trial",folder,flush=True)
    found = {}
    if "D" in selected:
        found["D"] = identify("D",detect(raw,folder/"D",a.threads))
    for model in ("Q","G"):
        if model not in selected:
            continue
        with server(model,folder,a.threads) as service:
            prompt,schema = v.detection(model,True)
            result = call(service,folder/model/"joint",v.request(model,prompt,raw,schema),raw,"joint")
            if "_outcome" not in result:
                nodes = identify("J"+model,result["nodes"])
                meta = {"display":{x["id"]:x["uid"] for x in nodes}}
                found[model] = dict(nodes=nodes,**g.decode(result,meta))
            else:
                found[model] = dict(failure=result["_outcome"])
            if len(found.get("D",[]))>=2:
                spec,frame,meta = g.make_request(model,sample["id"],raw,found["D"],"F")
                reply = call(service,folder/model/"D-F",spec,frame,"F")
                found["D-"+model] = (dict(nodes=found["D"],**g.decode(reply,meta)) if "_outcome" not in reply
                                     else dict(failure=reply["_outcome"]))
    write(folder/"predictions.json",found)
    compare(folder,sample,found)
    print("predictions",folder/"predictions.json")
    for name,data in found.items():
        if name!="D":
            print(name,data.get("failure","ok"),len(data.get("nodes",[])),"nodes",len(data.get("edges",[])),"edges")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models",nargs="+",choices=["D","Q","G"])
    p.add_argument("--image",help="One ID in experiments/003/images.jsonl")
    p.add_argument("--threads",type=int,default=4)
    args = p.parse_args()
    if args.threads<1:
        p.error("need at least one thread")
    run(args)
