"""Verify selected and failed attempts before opening the official storage labels."""
from collections import Counter, defaultdict
import argparse
import base64
import gzip
import io
import json
from pathlib import Path
import numpy as np

import record as r
from record import sha, read, stream_rows, digest, packed, HERE, FOLDER, MEDIA

TRUTH = MEDIA/"evaluation.jsonl"


def validate_array(path,result,req):
    if sha(path)!=result["raw_sha256"] or req["query"]!=result["query"]:
        raise ValueError("wrong detector output")
    with np.load(path,allow_pickle=False) as z:
        if (str(z["query"])!=req["query"] or str(z["image_sha256"])!=req["image_sha256"]
                or list(z["image_size_wh"])!=[result["width"],result["height"]]
                or z["input_ids"].tolist()!=result["input_ids"] or z["offset_mapping"].tolist()!=result["offset_mapping"]):
            raise ValueError("prediction origin")
        logits, boxes = z["logits"],z["pred_boxes"]
        scores = 1./(1.+np.exp(-logits.max(axis=1).astype(float)))
        if not np.isfinite(scores).all() or not np.isfinite(boxes).all():
            raise ValueError("non-finite raw output")
        ids = [x["index"] for x in result["rows"]]
        # CPU recomputation and the GPU float32 sigmoid can round differently at the cut.
        if not set(np.flatnonzero(scores>.200001))<=set(ids)<=set(np.flatnonzero(scores>.199999)):
            raise ValueError("unexplained detector row")
        if sorted(set(ids))!=ids:
            raise ValueError("duplicate or unsorted predictions")
        for row in result["rows"]:
            i = row["index"]
            cx,cy,w,h = boxes[i].astype(float)
            expected = [
                (cx-.5*w)*result["width"],(cy-.5*h)*result["height"],
                (cx+.5*w)*result["width"],(cy+.5*h)*result["height"]]
            if abs(scores[i]-row["score"])>1e-6 or not np.allclose(expected,row["xyxy"],atol=.0005,rtol=1e-6):
                raise ValueError("raw prediction disagreement")


def validate_vlm(path, result, spec, raw, model):
    url = "data:image/jpeg;base64,"+base64.b64encode(raw).decode()
    message = [dict(type="image_url",image_url=dict(url=url)),dict(type="text",text=spec["prompt"])]
    payload = dict(model="local",messages=[dict(role="user",content=message)],**spec["settings"],
                   response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"])))
    if digest(payload)!=result["payload_sha256"] or sha(path)!=result["response_sha256"]:
        raise ValueError("VLM input or response mismatch")
    if "_outcome" not in result:
        choice = read(path)["choices"][0]
        content = choice["message"]["content"]
        if choice["finish_reason"]!="stop" or content!=result["text"] or json.loads(content)!=result["data"]:
            raise ValueError("wrong generated data")
        decoded = r.r.decode(model,result["data"])
        if any(decoded[k]!=result[k] for k in decoded):
            raise ValueError("VLM replay disagrees")


def expected(job, raw):
    if job["stage"]=="D":
        return dict(model="Grounding DINO Tiny",query=job["query"],image_sha256=job["image"],
                    weights_manifest_sha256=sha(r.d.ASSETS),detector_format=1)
    return r.r.graph_request(job["stage"],raw)


def audit(folder,cfg,jobs,full):
    fp = digest(cfg)
    manifest = read(folder/"manifest.json")
    if manifest["config_sha256"]!=fp or manifest["config"]!=cfg or manifest["run_id"]!=folder.name:
        raise ValueError("wrong run")
    tasks, artifacts, history = {}, {}, defaultdict(list)
    for n,t in enumerate(stream_rows(folder/"tasks.jsonl"),1):
        if t["config_sha256"]!=fp or t["event_seq"]!=n or t["run_id"]!=folder.name:
            raise ValueError("task drift")
        tasks[t["task_id"]]=t
    for a in stream_rows(folder/"artifacts.jsonl"):
        if a["artifact_id"] in artifacts:
            raise ValueError("duplicate artifact")
        artifacts[a["artifact_id"]]=a
    for a in stream_rows(folder/"attempts.jsonl"):
        history[a["task_id"]].append(a)
    if tasks.keys()!={t["task_id"] for t in jobs} or set(history)-tasks.keys():
        raise ValueError("wrong plan")
    results, states, receipts = {}, {}, []
    src = {x["id"]:x for x in cfg["sources"]}
    previous = None
    for job in jobs:
        stage = job["stage"]
        if not full and stage!="D":
            continue
        tid = job["task_id"]
        t = tasks[tid]
        if (t["unit_id"]!=job["unit"] or t["condition_id"]!=job["condition"] or t["stage"]!=stage
                or t["state"]!="finished" or t["input_artifact_ids"]!=[job["image"]] or t["parent_task_ids"]):
            raise ValueError("missing or mixed source "+tid)
        if previous!=job["unit"]:
            previous=job["unit"]
            raw=r.frame_bytes(src[previous])
        spec = expected(job,raw)
        key=digest([fp,spec])
        log=history[tid]
        if not log or len(log)%2 or t["request_sha256"]!=key:
            raise ValueError("unfinished or changed request")
        for n in range(0,len(log),2):
            a,b=log[n:n+2]
            if (a["event"]!="start" or b["event"]!="end" or a["attempt_id"]!=b["attempt_id"]
                    or a["attempt_no"]!=n//2+1 or a["request_sha256"]!=key or b["request_sha256"]!=key):
                raise ValueError("unpaired attempt")
            files = {}
            for aid in b["output_artifact_ids"]:
                ar=artifacts[aid]
                path=(folder/ar["path"]).resolve()
                if (not path.is_relative_to(folder.resolve()) or ar["task_id"]!=tid or
                        ar["attempt_id"]!=a["attempt_id"] or sha(path)!=ar["sha256"] or path.name in files):
                    raise ValueError("artifact mismatch")
                files[path.name]=path
            answer=read(files["output.json"])
            if (read(files["input.json"])!=spec or answer["request_sha256"]!=key
                    or answer["outcome"]!=b["outcome"] or answer["duration_s"]!=b["duration_s"]
                    or files["output.json"]!=(folder/artifacts[b["response_artifact_id"]]["path"]).resolve()):
                raise ValueError("request verification failed")
            receipts.append(dict(stage=stage,task=tid,attempt=a["attempt_id"],ordinal=a["attempt_no"],
                                 request=key,path=artifacts[b["response_artifact_id"]]["path"],
                                 sha256=artifacts[b["response_artifact_id"]]["sha256"],
                                 selected=b["attempt_id"]==t["selected_attempt_id"],
                                 outcome=b["outcome"],seconds=b["duration_s"]))
        if (t["selected_attempt_id"]!=b["attempt_id"] or t["output_artifact_ids"]!=b["output_artifact_ids"]
                or t["response_artifact_id"]!=b["response_artifact_id"] or t["outcome"]!=b["outcome"]):
            raise ValueError("selected attempt changed")
        result=answer["result"]
        if result is not None and stage!="D":
            validate_vlm(files["response.bin"],result,spec,raw,stage)
        if t["outcome"]=="ok":
            if stage=="D":
                validate_array(files["raw.npz"],result,spec)
            results[tid]=result
        states[tid]=t["outcome"]
    return results,states,receipts


def compress(items):
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode="wb",mtime=0,compresslevel=4) as writer:
        for item in items:
            writer.write(packed(item)+b"\n")
    return b.getvalue()


def replay(full):
    import matching
    cfg=r.manifest()
    jobs=r.registration(cfg,False)
    results,states,receipts=audit(FOLDER,cfg,jobs,full)
    predictions={row["id"]:r.all_conditions(row,results,states,full) for row in cfg["sources"]}
    refs=list(stream_rows(TRUTH))
    gold={x["id"]:x for x in refs}
    if len(gold)!=len(refs) or gold.keys()!=predictions.keys():
        raise ValueError("wrong reference cohort")
    tables=matching.tables(predictions,gold)
    files={"attempts.jsonl.gz":compress(receipts),
           "records.jsonl.gz":compress(dict(id=i,method=m,**result) for i,parts in predictions.items()
                                             for m,result in parts.items()), **tables}
    costs={}
    for stage in (("D","Q","G") if full else ("D",)):
        rows=[z for z in receipts if z["stage"]==stage]
        costs[stage]=dict(attempts=len(rows),seconds=sum(z["seconds"] or 0 for z in rows),
                          outcomes=Counter(z["outcome"] for z in rows if z["selected"]))
    files["receipt.json"]=packed(dict(job=digest(cfg),scoring=sha(Path(__file__)),alignment=sha(Path(matching.__file__)),
                                      truth=sha(TRUTH),costs=costs,files={k:digest(v) for k,v in files.items()}))+b"\n"
    print(len(predictions),costs,digest(files["receipt.json"]))
    return files


def store(files,folder,save):
    if save:
        folder.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        if Path(name).name!=name:
            raise ValueError("unexpected filename")
        p=folder/name
        if save and not p.exists():
            with p.open("xb") as f:
                f.write(data)
        if p.read_bytes()!=data:
            raise ValueError("changed file "+name)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope",choices=["detector","all"])
    parser.add_argument("--save",action="store_true")
    a=parser.parse_args()
    store(replay(a.scope=="all"), HERE/"reports"/a.scope, a.save)
