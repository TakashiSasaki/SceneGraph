"""CPU replay of the detector inputs, saved arrays and 11 postprocessing variants on 38 photos."""
import argparse
from collections import defaultdict
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image
from still38 import CONDITIONS, DATA, EX, ROOT, SOURCES, check, photos, read, rows, sha, tsv, unique, write_or_verify
import extended
import recognition as base
from isolation.replay import check_query
from run_detector import d

OUT=DATA/"detectors"


class Run:
    def __init__(self, folder, run, decode, offline):
        self.folder=folder
        self.run=run
        m=read(folder/"manifest.json")
        cfg=m["config"]
        check(m["run_id"]==run and cfg["selection"]=="all" and cfg["dataset"]=="public"
              and base.digest(cfg)==m["config_sha256"],"registration "+run)
        self.decoded=[]
        self.tok=None
        if decode:
            import recognition_chain as chain
            import torch
            torch.set_num_threads(1)
            chain.valid_scoring.tokenizer_file(d,cfg["assets" if run=="public-v1" else "weights"],offline)
            self.tok=chain.reconstruct.native_tokenizer(d)
        self.fingerprint=m["config_sha256"]
        self.tasks={r["task_id"]:r for r in rows(folder/"tasks.jsonl")}
        self.files=unique(rows(folder/"artifacts.jsonl"),"artifact_id")
        self.ends=unique((r for r in rows(folder/"attempts.jsonl")if r["event"]=="end"),"attempt_id")
        self.seen=set()

    def load(self,tid,spec,names):
        t=self.tasks[tid]
        aid=t["selected_attempt_id"]
        check(aid and re.fullmatch("[a-f0-9]{32}",aid) and tid not in self.seen and
              self.fingerprint==t["config_sha256"] and t["run_id"]==self.run and
              t["state"]=="finished" and t["outcome"]=="ok", "selected task "+tid)
        self.seen.add(tid)
        prev=self.ends[aid,]
        check(prev["task_id"]==tid and prev["outcome"]=="ok","late response")
        directory="raw/"+aid[:2]+"/"+aid+"/"
        by_file={}
        for key in t["output_artifact_ids"]:
            r=self.files[key,]
            name=r["path"].removeprefix(directory)
            check(name in names and r["path"]==directory+name and r["task_id"]==tid and
                  r["attempt_id"]==aid and name not in by_file,"artifact identity "+tid)
            path=self.folder/r["path"]
            check(path.stat().st_size==r["size"] and base.sha(path)==r["sha256"],"changed file "+str(path))
            by_file[name]=path
        check(set(by_file)==names and
              self.files[t["response_artifact_id"],]["path"]==directory+"output.json","missing response")
        out=read(by_file["output.json"])
        check(read(by_file["input.json"])==spec and out["outcome"]=="ok" and
              out["request_sha256"]==t["request_sha256"]==base.digest([self.fingerprint,spec]),"request "+tid)
        return t,by_file,out["result"],prev["duration_s"]

    def detector(self,ident,seq,region,pixels,query):
        tid=("D/" if self.run=="public-v1"else "d/")+ident+"/"+str(seq)
        spec=dict(model="Grounding DINO Tiny",query=query,image_sha256=sha(pixels),
                  weights_manifest_sha256=base.sha(d.ASSETS),detector_format=1)
        names={"input.json","output.json","raw.npz"}
        if region:
            names.add("crop.jpg")
        task,files,out,elapsed=self.load(tid,spec,names)
        check(task["unit_id"]==ident and task["meta"]["query"]==query
              and task["meta"].get("region",0)==region, "wrong detector region")
        if region:
            check(files["crop.jpg"].read_bytes()==pixels,"different JPEG "+tid)
        raw=files["raw.npz"]
        check(base.sha(raw)==out["raw_sha256"] and raw.stat().st_size==out["raw_bytes"]
              and out["min_box_threshold"]==.20,"different detector file")
        with Image.open(BytesIO(pixels))as image:
            check_query(tid,spec,out,raw,image.size)
        pin=dict(run=self.run,image=ident,source=SOURCES[self.run],task=tid,region=region,
                 query=query,attempt=task["selected_attempt_id"],request=base.digest(spec),
                 image_sha256=spec["image_sha256"],array_sha256=out["raw_sha256"],seconds=f"{elapsed:.6f}")
        if self.tok is not None:
            from recognition_chain import reconstruct
            replayed,stats=reconstruct.from_npz(raw,out,spec,self.tok,base.sha)
            check(all(out[k]==v for k,v in replayed.items()),"replay mismatch "+tid)
            self.decoded.append(dict(run=self.run,task=tid,**stats))
            return pin,replayed
        return pin,out


def recipe(name, image, raw):
    if name=="public-tile-v1":
        chunks=list(extended.regions(raw))
        check(len(chunks)==5 and chunks[0][2]==raw and [k for k,r,p in chunks]==list(range(5)),"tiling "+image)
        return [r for k,r,p in chunks], [(k,p,q)for k,r,p in chunks for q in base.VOCAB]
    if name=="public-single-v1":
        return [],[(0,raw,w+".")for w in extended.VOCAB]
    check(name=="public-v1","run")
    return [],[(0,raw,q)for q in base.VOCAB]


def post(run,condition,preds,rects,params):
    if run=="public-v1":
        opts=dict(threshold=.20 if condition=="R2-low" else .30,
                  cap=12 if condition=="R2-cap12"else None)
        nodes,trace=base.detector_nodes(preds[0],**opts)
        params.update(opts)
        return dict(nodes=nodes,trace=trace,edges=base.geometry(nodes) if condition=="R2-geo" else [])
    if run=="public-single-v1":
        return extended.single_output(preds[0],.20 if condition.endswith("low") else .30,"fixed" in condition)
    return extended.tile_output(preds,condition,rects)


def replay(name,exports,decoded,offline):
    folder=EX/"runs"/name
    run=Run(folder,name,decoded is not None,offline)
    cs=CONDITIONS[name]
    sources=unique(rows(folder/"sources.jsonl"),"clip_id")
    frames=photos()
    media=unique(rows(EX/"inputs/public.jsonl"),"clip_id")
    check(set(sources)=={(c,)for c in frames},"photo coverage")
    records=unique((r for r in rows(folder/"predictions.jsonl") if r["condition"] in cs),"condition","clip_id")
    for c in sorted(frames):
        s=sources[c,]
        image=s["id"]
        path=media[c,]["path"]
        check(re.fullmatch(r"\.local/data/scene016/[A-Za-z0-9_-]+\.jpg",path),"unexpected image "+path)
        check(s["path"]==path and c==frames[c]["clip_id"] and image==c+"_00000000","source "+image)
        raw=(ROOT/path).read_bytes()
        check(sha(raw)==s["sha256"]==frames[c]["photo_sha256"],"changed photo")
        rects,plan=recipe(name,image,raw)
        preds=defaultdict(list)
        ids=[]
        for i,(k,pixels,query) in enumerate(plan):
            ref,result=run.detector(image,i,k,pixels,query)
            preds[k].append(result)
            ids.append(ref["task"])
            yield ref
        for cond in cs:
            key=(cond,c)
            t=cond+"/"+image
            params=dict(condition=cond,inputs=[run.tasks[tid]["response_artifact_id"]for tid in ids])
            rebuilt=post(name,cond,preds,rects,params)
            task,files,result,_=run.load(t,params,{"input.json","output.json"})
            r=records[key]
            check(task["parent_task_ids"]==ids and rebuilt==result and
                  r==exports[key] and r["nodes"]==result["nodes"] and r["edges"]==result["edges"] and
                  r["source_ref"]==files["output.json"].relative_to(folder).as_posix(),"postprocess "+t)
    check(len(run.seen)==38*(len(plan)+len(cs)),"scope")


    if decoded is not None:
        decoded.extend(run.decoded)


def prove(save,decode=False,offline=False):
    decoded=[] if decode else None
    exports=unique(rows(OUT/"predictions.jsonl.gz"),"condition","clip_id")
    logs=[]
    for name,n in zip(CONDITIONS,(190,1900,950),strict=True):
        batch=list(replay(name,exports,decoded,offline))
        check(len(batch)==n,"request count")
        print(name,len(batch),"arrays",len(CONDITIONS[name])*38,"rebuilt outputs",flush=True)
        logs.extend(batch)
    original=unique((r for r in logs if r["run"]=="public-v1"),"request")
    repeated=[]
    for r in logs:
        if r["run"]=="public-tile-v1" and r["region"]==0:
            other=original[r["request"],]
            check(r["image"]==other["image"] and r["query"]==other["query"], "different image")
            repeated.append(dict(image=r["image"],request=r["request"],initial=other["task"],tile=r["task"],
                same_arrays=int(other["array_sha256"]==r["array_sha256"]),
                initial_s=other["seconds"],tile_s=r["seconds"]))
    check(len(unique(repeated,"request"))==190,"missing repeated query")
    print("full-image requests repeated",len(repeated),"file match",sum(r["same_arrays"] for r in repeated))
    write_or_verify(OUT,{"calls.tsv.gz":tsv(logs),"repeated.tsv":tsv(repeated)},save)
    if decode:
        check(len(decoded)==3040,"decoded array count")
        print("decoded",len(decoded),"arrays",sum(v["rows"]for v in decoded),"rows, maximum score difference",
              max(v["maximum_score_difference"] for v in decoded))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--decode",action="store_true",help="recompute DINO names and score cuts from logits on CPU")
    p.add_argument("--offline",action="store_true",help="require the cached tokenizer for --decode")
    a=p.parse_args()
    prove(a.save,a.decode,a.offline)
