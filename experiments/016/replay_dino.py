"""Reprocess already frozen Grounding DINO logits on CPU only, never loading model weights."""
from collections import Counter
from pathlib import Path
import os
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "015"))
from sg_log import ROOT, Journal, digest, lock, packed, read, sha, stream_rows, utc, write
from recognition import detector_nodes


def freeze(file, data):
    if not isinstance(data,bytes):
        data=packed(data)+b"\n"
    if file.exists():
        if sha(file)!=digest(data):
            raise ValueError("Conflicting recorded data: "+str(file))
    else:
        write(file,data)


def refs(parent,plan):
    manifest=read(parent/"manifest.json")
    orig=manifest["config"]
    if (digest(orig)!=manifest["config_sha256"] or orig["selection"]!=plan["selection"] or
            orig["dataset"]!=plan["dataset"] or len(orig["sources"])!=38 or len(orig["queries"])!=5):
        raise ValueError("Source configuration mismatch")
    # No Journal instance on the upstream directory, including during its unrelated active stages.
    by_id={a["artifact_id"]:a for a in stream_rows(parent/"artifacts.jsonl")}
    tasks={t["task_id"]:t for t in stream_rows(parent/"tasks.jsonl") if t["state"] in ("finished","reused")}
    def resolve(tid,kind):
        t=tasks[tid]
        if t["outcome"]!="ok" or t["config_sha256"]!=manifest["config_sha256"]:
            raise ValueError("Missing valid upstream output: "+tid)
        artifact,=[by_id[key] for key in t["output_artifact_ids"] if by_id[key]["kind"]==kind]
        if not (parent/artifact["path"]).resolve().is_relative_to(parent.resolve()):
            raise ValueError("Unexpected artifact path")
        return {k:artifact[k] for k in ("run_id","task_id","artifact_id","path","sha256")}
    frozen={}
    for r in orig["sources"]:
        i=r["id"]
        raw=[dict(raw=resolve(f"D/{i}/{q}","raw"),original=resolve(f"D/{i}/{q}","response"))
             for q in range(len(orig["queries"]))]
        checks={c:resolve(c+"/"+i,"response") for c in ("R2-D","R2-low")}
        frozen[i]=dict(raw=raw,checks=checks)
    return orig,frozen


def verified_path(parent,ref):
    path=parent/ref["path"]
    if sha(path)!=ref["sha256"]:
        raise ValueError("Input changed: "+str(path))
    return path


def decode_image(processor,parent,inputs,queries,source,texts):
    import numpy as np
    import torch
    products=[]
    max_px=max_prob=0.
    for pair,query in zip(inputs,queries,strict=True):
        dry=read(verified_path(parent,pair["original"]))["result"]
        with np.load(verified_path(parent,pair["raw"]),allow_pickle=False) as a:
            if not (str(a["query"])==query==dry["query"] and
                    str(a["image_sha256"])==source["sha256"]==dry["image_sha256"] and
                    pair["raw"]["sha256"]==dry["raw_sha256"] and
                    a["input_ids"].tolist()==dry["input_ids"] and
                    a["offset_mapping"].tolist()==dry["offset_mapping"] and
                    a["image_size_wh"].tolist()==[dry["width"],dry["height"]] and
                    dry["min_box_threshold"]==.20):
                raise ValueError("Image, token or query mismatch")
            ids=torch.from_numpy(a["input_ids"]).unsqueeze(0)
            output=SimpleNamespace(logits=torch.from_numpy(a["logits"]).unsqueeze(0),
                                   pred_boxes=torch.from_numpy(a["pred_boxes"]).unsqueeze(0))
        scores=output.logits[0].sigmoid().amax(-1)
        indices=(scores>.20).nonzero(as_tuple=True)[0].tolist()
        gpu=dry["rows"]
        if indices!=[r["index"] for r in gpu] or (scores>.30).nonzero(as_tuple=True)[0].tolist()!=[
                r["index"] for r in gpu if r["score"]>.30]:
            raise ValueError("CPU/GPU threshold membership mismatch")
        decoded={}
        for t in texts:
            native=processor.post_process_grounded_object_detection(
                output,ids,threshold=.20,text_threshold=t,
                target_sizes=[(dry["height"],dry["width"])])[0]
            decoded[str(t)]=native["text_labels"]
            if t in (.15,.25) and decoded[str(t)]!=[r["decoded"][str(t)] for r in gpu]:
                raise ValueError("CPU/GPU text mismatch")
        rows=[]
        for k,(row,score,box) in enumerate(zip(gpu,native["scores"].tolist(),native["boxes"].tolist(),strict=True)):
            max_prob=max(max_prob,abs(row["score"]-score))
            max_px=max(max_px,max(abs(x-y) for x,y in zip(row["xyxy"],box,strict=True)))
            rows.append(dict(row,decoded={key:words[k] for key,words in decoded.items()}))
        products.append(dict(query=query,width=dry["width"],height=dry["height"],rows=rows))
    if max_prob>1e-6 or max_px>2e-4:
        raise ValueError("CPU/GPU difference too large")
    return dict(products=products,max_abs_score=max_prob,max_abs_pixel=max_px)


def reduce_image(parent,data,c,ref):
    # detector_nodes reads a fixed name. The original label and all alternatives stay in the decode artifact.
    rows=[]
    rejects=Counter()
    counts=Counter()
    for p in data["products"]:
        vocab={x.strip() for x in p["query"].split(".") if x.strip()}
        candidates=[]
        for r in p["rows"]:
            if r["score"]<=c["box"]:
                continue
            counts["score_pass"]+=1
            label=r["decoded"][str(c["text"])]
            normalized=label.lower().strip().strip(".")
            if not normalized:
                counts["blank"]+=1
            elif normalized not in vocab:
                counts["out_of_vocab"]+=1
                rejects[normalized]+=1
            candidates.append(dict(r,decoded={"0.25":label}))
        rows.append(dict(p,rows=candidates))
    nodes,trace=detector_nodes(rows,c["box"])
    result=dict(nodes=nodes,trace=trace,edges=[])
    if ref and result!=read(verified_path(parent,ref))["result"]:
        raise ValueError("Baseline replay mismatch")
    counts["pre_nms"]=len(trace)
    counts["bad_box"]=counts["score_pass"]-counts["blank"]-counts["out_of_vocab"]-len(trace)
    counts["retained"]=len(nodes)
    return dict(result,counts=counts,rejects=rejects,exact_reference=bool(ref))


def run():
    plan_file=HERE/"measurements/public-text-v1-plan.json"
    plan=read(plan_file)
    parent=HERE/"runs"/plan["source_run"]
    folder=HERE/"runs"/plan["id"]
    conditions=plan["conditions"]
    texts=sorted({c["text"] for c in conditions})
    orig,refs_by_frame=refs(parent,plan)
    sources=orig["sources"]
    weights=ROOT/".local/weights/grounding-dino-tiny"
    from importlib.metadata import version
    config=dict(plan,plan_sha256=sha(plan_file),sources=sources,queries=orig["queries"],
                upstream_manifest=sha(parent/"manifest.json"),input_map=digest(refs_by_frame),
                scripts={x.name:sha(x) for x in [Path(__file__),HERE/"recognition.py",
                    HERE.parent/"015/detector.py",HERE.parent/"015/sg_log.py"]},
                libraries={x:version(x) for x in ("torch","numpy","transformers","tokenizers")},
                tokenizer={p.name:sha(p) for p in sorted(weights.iterdir()) if p.suffix in (".json",".txt")})
    with lock(folder/"writer.lock"):
        freeze(folder/"conditions.jsonl",b"".join(packed(c)+b"\n" for c in conditions))
        freeze(folder/"input_map.json",refs_by_frame)
        if not (folder/"manifest.json").exists():
            write(folder/"manifest.json",dict(config=config,config_sha256=digest(config),registered_at=utc()))
        if read(folder/"manifest.json")["config"]!=config:
            raise ValueError("Changed run configuration")
        j=Journal(folder,digest(config))
        for r in sources:
            i=r["id"]
            inputs=refs_by_frame[i]
            j.plan("decode/"+i,"all","cpu_decode",i,inputs=[v["artifact_id"] for pair in inputs["raw"]
                  for v in pair.values()])
            for c in conditions:
                ref=inputs["checks"].get(c.get("reference"))
                j.plan(c["name"]+"/"+i,c["name"],"record",i,parents=["decode/"+i],
                       inputs=[ref["artifact_id"]] if ref else [],meta=c)
        print("Registered",j.snapshot(),flush=True)
        import torch
        from transformers import AutoProcessor
        torch.set_num_threads(1)
        processor=AutoProcessor.from_pretrained(weights,local_files_only=True)
        stats={c["name"]:dict(counts=Counter(),rejected=Counter(),retained_labels=Counter(),
                             frames={},exact_reference_frames=0) for c in conditions}
        max_score=max_pixel=0.
        export=[]
        for r in sources:
            i=r["id"]
            inputs=refs_by_frame[i]
            tid="decode/"+i
            data=j.execute(tid,dict(inputs=inputs["raw"],texts=texts),lambda _:
                decode_image(processor,parent,inputs["raw"],orig["queries"],r,texts),cacheable=False)
            if data is None:
                raise RuntimeError("See attempt for "+tid)
            max_score=max(max_score,data["max_abs_score"])
            max_pixel=max(max_pixel,data["max_abs_pixel"])
            for c in conditions:
                name=c["name"]
                ref=inputs["checks"].get(c.get("reference"))
                dst=name+"/"+i
                request=dict(condition=c,raw=j.tasks[tid]["response_artifact_id"],reference=ref)
                result=j.execute(dst,request,lambda _:reduce_image(parent,data,c,ref),cacheable=False)
                if result is None:
                    raise RuntimeError("See attempt for "+dst)
                s=stats[name]
                s["counts"].update(result["counts"])
                s["rejected"].update(result["rejects"])
                s["retained_labels"].update(n["label"] for n in result["nodes"])
                s["frames"][i]=len(result["nodes"])
                s["exact_reference_frames"]+=int(result["exact_reference"])
                source=j.artifacts[j.tasks[dst]["response_artifact_id"]]["path"]
                export.append({**j.base,**{k:r[k] for k in ("id","clip_id","frame_id","time_s","t_ms","sha256")},
                    "condition":name,"task_id":dst,"source_ref":source,"outcome":"ok",
                    "nodes":result["nodes"],"edges":[],"text":""})
        for c in conditions:
            s=stats[c["name"]]
            ref=next(stats[t["name"]] for t in conditions if t["box"]==c["box"] and "reference" in t)
            s["frame_delta_vs_t25"]=Counter(
                "up" if n>ref["frames"][i] else "down" if n<ref["frames"][i] else "same"
                for i,n in s["frames"].items())
            print(c["name"],s["counts"],s["frame_delta_vs_t25"],s["exact_reference_frames"])
        freeze(folder/"predictions.jsonl",b"".join(packed(row)+b"\n" for row in export))
        summary=dict(run=plan["id"],plan_sha256=sha(plan_file),input_map_sha256=digest(refs_by_frame),
                     config_sha256=digest(config),max_score_difference=max_score,max_pixel_difference=max_pixel,
                     raw_files=sum(len(x["raw"]) for x in refs_by_frame.values()),conditions=stats)
        freeze(folder/"diagnostics.json",summary)
        freeze(HERE/"measurements"/(plan["id"]+"-diagnostics.json"),summary)
        print(j.snapshot())


if __name__=="__main__":
    os.environ["CUDA_VISIBLE_DEVICES"]="-1"
    os.environ["HF_HUB_OFFLINE"]="1"
    run()
