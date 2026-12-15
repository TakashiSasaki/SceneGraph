"""Isolated 015 negative controls and development-only locked-object probes.

    python -B experiments/015/run_controls.py blank-v1 blank
    python -B experiments/015/run_controls.py gold-dev40-v1 gold

These runs never use the normal runs/ tree, prior predictions or training.
For locked objects the producer receives only two unordered labels and boxes.
"""
from __future__ import annotations

import argparse
from collections import Counter
import importlib.metadata
import io
import json
import math
import re
import sys

import numpy as np
from PIL import Image

import detector
import evaluate_core as ec
import graphs
import run_core
import run_detector
import sg_log as log
import vision


OUT = log.HERE/"diagnostics"
GOLD = log.HERE/"dataset/evaluation/dev40-annotations.jsonl"
WHITE = log.HERE.parent/"001/images/synthetic/synthetic_11.png"
OLD = log.HERE.parent/"002/dino-blank-probe/result.json"
WHITE_HASH = "218755e63c2b85827e3ba1afea36e93f5c0f76d2d707f3b6f8b8932ef0510c56"
LEVELS = {"synthetic_11":255, "gray_128":128, "black_000":0}
OLD_PROMPTS = ("a red rectangle. a blue rectangle. a red circle. a blue circle.",
               "a red rectangle.", "a blue circle.")
OLD_THRESHOLDS = (.25,.4,.5,.6)
THRESHOLDS = (.20,.30,.40,.50)
FILES = ("run_controls.py","vision.py","graphs.py","sg_log.py","run_core.py",
         "run_detector.py","detector.py","evaluate_core.py")


def destination(name, kind):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",name) or kind not in ("blank","gold"):
        raise ValueError("invalid diagnostic run ID or kind")
    target = (OUT/kind/name).resolve()
    if target.parent.parent != OUT.resolve() or target.parent.name != kind or target.name != name:
        raise ValueError("unexpected diagnostic path")
    if target.is_relative_to((log.HERE/"runs").resolve()):
        raise ValueError("normal runs cannot contain diagnostic outputs")
    return target


def blank_inputs():
    """The detector uses the original white PNG. The VLM client declares JPEG."""
    sources,files = [],{}
    for ident,level in LEVELS.items():
        image = Image.new("RGB",(960,640),(level,)*3)
        row = dict(id=ident,width=image.width,height=image.height,level=level)
        for ext,fmt in (("png","PNG"),("jpg","JPEG")):
            name = f"inputs/{ident}.{ext}"
            if ident=="synthetic_11" and ext=="png":
                data = WHITE.read_bytes()
                if log.digest(data)!=WHITE_HASH:
                    raise ValueError("original synthetic_11 changed")
            else:
                stream = io.BytesIO()
                image.save(stream,fmt,quality=95,subsampling=0)
                data = stream.getvalue()
            with Image.open(io.BytesIO(data)) as check:
                if (check.format!=fmt or check.size!=image.size or check.mode!="RGB"
                        or check.getextrema()!=((level,level),)*3):
                    raise ValueError("nonuniform control")
            row[ext] = dict(path=name,sha256=log.digest(data))
            files[name] = data
        sources.append(row)
    return sources,files


def locked_nodes(target):
    """Discard annotated roles, original IDs, predicate, metadata and group."""
    ident = target["id"]
    by_id = {}
    for role in ("subject","object"):
        label,box = target[role]["label"],target[role]["bbox"]
        if (label not in vision.CLASSES or len(box)!=4 or not all(type(x) in (int,float)
                and math.isfinite(x) and 0<=x<=1 for x in box) or detector._area(box)<=0):
            raise ValueError("invalid locked object " + ident)
        key = log.digest([ident,label,box])
        by_id[key] = dict(uid="L/"+key[:16],label=label,bbox=list(box))
    if len({n["uid"] for n in by_id.values()})!=2:
        raise ValueError("cannot distinguish locked candidates " + ident)
    return [dict(by_id[k],id=f"n{i}") for i,k in enumerate(sorted(by_id),1)]


def gold_inputs(phase):
    if phase not in ("dev8","dev40"):
        raise ValueError("gold probes are restricted to development images")
    targets = list(log.stream_rows(GOLD))
    lookup = {t["id"]:t for t in targets}
    if len(lookup)!=len(targets):
        raise ValueError("duplicate target")
    sources = []
    for r in run_core.select(phase):
        sources.append(dict(id=r["id"],path=r["path"],sha256=r["sha256"],
                            nodes=locked_nodes(lookup[r["id"]])))
    return sources


def prepare(kind, phase=None):
    if kind=="blank" and phase is None:
        sources,files = blank_inputs()
        metadata = dict(phase="synthetic",thresholds=list(THRESHOLDS),old_sha256=log.sha(OLD),
                        old_prompts=list(OLD_PROMPTS),old_thresholds=list(OLD_THRESHOLDS))
    elif kind=="gold":
        phase = phase or "dev40"
        sources,files = gold_inputs(phase),{}
        metadata = dict(phase=phase,annotation_sha256=log.sha(GOLD))
    else:
        raise ValueError("the synthetic control does not use a dataset phase")
    config = dict(kind=kind,protocol="diagnostic-only",training=False,normal_condition=False,
                  response_cache=False,sources=sources,settings=vision.SETTINGS,
                  code={name:log.sha(log.HERE/name) for name in FILES},
                  versions={m:importlib.metadata.version(m) for m in
                            ("torch","transformers","numpy","pillow","requests")},**metadata)
    return config,files


def requests_for(kind, row, model, files):
    ident = row["id"]
    if kind=="gold":
        raw = run_detector._read(row)
        for mode in ("F","P"):
            spec,data,meta = graphs.make_request(model,ident,raw,row["nodes"],mode)
            spec["source_scope"] = ["locked-dev-only",ident]
            yield f"GOLD-{model}-{mode}",mode,spec,data,meta
        return
    info = row["png" if model=="D" else "jpg"]
    raw = files[info["path"]]
    if log.digest(raw)!=info["sha256"]:
        raise ValueError("control image changed")
    if model=="D":
        for i,q in enumerate(detector.QUERIES):
            yield "BLANK-D00-"+str(i),"dino_query",None,raw,{"query":q}
        if ident=="synthetic_11":
            for i,q in enumerate(OLD_PROMPTS):
                yield "REPLAY-002-"+str(i),"dino_query",None,raw,{"query":q}
        return
    for stage in ("objects","joint"):
        prompt,schema = vision.detection(model,stage=="joint")
        spec = vision.request(model,prompt,raw,schema)
        spec["source_scope"] = ["synthetic-only",ident]
        yield f"BLANK-{model}-{stage}",stage,spec,raw,{}


def requests(config, files, model):
    for row in config["sources"]:
        for code,stage,spec,data,meta in requests_for(config["kind"],row,model,files):
            yield code+"/"+row["id"],code,stage,row["id"],spec,data,meta


def models(config):
    return "QGD" if config["kind"]=="blank" else "QG"


class Journal(log.Journal):
    def execute(self,tid,request,function,cacheable=False):
        if self.tasks[tid]["state"]!="planned" or request.get("settings",{}).get("cache_prompt"):
            raise ValueError("reuse forbidden in diagnostics")
        return super().execute(tid,request,function,cacheable=False)


def infer(j, config, files):
    # Enumerate all forwards, including the anchored 002 prompts, before startup.
    for m in models(config):
        for tid,code,stage,ident,_,data,meta in requests(config,files,m):
            j.plan(tid,code,stage,ident,meta=meta,inputs=[log.digest(data)])
    j.snapshot()
    for m in models(config):
        with run_core.monitor(j,m):
            if m=="D":
                detector_model = detector.Detector()
                j.append("detector_environment",**detector_model.environment)
                for tid,_,_,_,_,raw,meta in requests(config,files,m):
                    run_detector._query(j,lambda:detector_model,tid,raw,meta["query"])
            else:
                with vision.Server(m,j.folder).running() as server:
                    for tid,_,stage,_,spec,data,_ in requests(config,files,m):
                        def call(folder):
                            if stage=="P":
                                log.write(folder/"crop.jpg",data)
                            return server.call(folder,spec,data,stage)
                        j.execute(tid,spec,call)
        print("Controls",m,j.snapshot()["outcomes"],flush=True)


def checked_snapshot(folder):
    """CPU-only replay verifies journal bindings and every persisted raw artifact."""
    s = ec.Snapshot(folder)
    c = s.config
    if (log.read(s.folder/"manifest.json")["experiment"]!="015-controls"
            or c["protocol"]!="diagnostic-only" or c["training"] or c["normal_condition"]
            or c["response_cache"]):
        raise ValueError("not an isolated diagnostic")
    if c["kind"]=="gold":
        if c["annotation_sha256"]!=log.sha(GOLD) or gold_inputs(c["phase"])!=c["sources"]:
            raise ValueError("locked inputs changed")
        files = {}
    elif c["kind"]=="blank" and c["old_sha256"]==log.sha(OLD):
        rows,files = blank_inputs()
        if rows!=c["sources"] or any((s.folder/key).read_bytes()!=value for key,value in files.items()):
            raise ValueError("synthetic inputs changed")
    else:
        raise ValueError("unrecognized control set or changed historical reference")
    for a in ec.prefix(s.folder/"artifacts.jsonl"):
        file = (s.folder/a["path"]).resolve()
        if not file.is_relative_to(s.folder) or log.sha(file)!=a["sha256"]:
            raise ValueError("changed raw artifact")
        s.artifacts[a["artifact_id"]] = a
    expected = set()
    for m in models(c):
        for tid,code,stage,ident,spec,data,meta in requests(c,files,m):
            expected.add(tid)
            t = s.tasks[tid]
            if (t["state"]!="finished" or t.get("cacheable") or "reused_from" in t
                    or t["parent_task_ids"] or t["unit_id"]!=ident or t["stage"]!=stage
                    or t["meta"]!=meta or t["condition_id"]!=code
                    or t["input_artifact_ids"]!=[log.digest(data)]):
                raise ValueError("unexpected diagnostic provenance " + tid)
            request = s.load(tid,request=True)
            if spec is not None:
                if request!=spec:
                    raise ValueError("VLM request drift " + tid)
            elif request["image_sha256"]!=log.digest(data) or request["query"]!=meta["query"]:
                raise ValueError("detector request drift " + tid)
    if expected!=set(s.tasks):
        raise ValueError("unexpected requests in diagnostic")
    return s


def negative_row(ident, state, nodes=None, edges=None, issues=()):
    valid = nodes is not None
    counts = Counter(x["label"] for x in nodes or [])
    return dict(id=ident,state=state,boxes=len(nodes) if valid else None,
                false_classes=len(counts) if valid else None,counts=counts,
                scores={name:max(n["score"] for n in nodes if n["label"]==name)
                        for name in counts if nodes and "score" in nodes[0]},
                edges=None if edges is None else len(edges),
                issues=Counter(i["reason"] for i in issues),normal_empty=valid and not nodes and not issues)


def negative_summary(rows):
    valid = [r for r in rows if r["state"]=="ok"]
    number = sum(r["false_classes"] for r in valid)
    expected = len(rows)*len(detector.CLASSES)
    observed = len(valid)*len(detector.CLASSES)
    maxima = {name:max(r["scores"][name] for r in valid if name in r["scores"])
              for name in detector.CLASSES if any(name in r["scores"] for r in valid)}
    return dict(images=len(rows),states=Counter(r["state"] for r in rows),
                complete_images=len(valid),normal_empty=sum(r["normal_empty"] for r in valid),
                images_with_boxes=sum(bool(r["boxes"]) for r in valid),
                scheduled_image_classes=expected,measured_image_classes=observed,
                missing_image_classes=expected-observed,false_image_classes=number,
                false_image_class_rate=ec.ratio(number,observed),boxes=sum(r["boxes"] for r in valid),
                classes=ec.total(valid,"counts"),issues=ec.total(valid,"issues"),
                max_score=max(maxima.values(),default=None),max_by_class=maxima,
                edges=sum(r["edges"] for r in valid) if valid and valid[0]["edges"] is not None else None,
                rows=rows)


def historical(s, first):
    old = log.read(OLD)
    if old["image_sha256"]!=WHITE_HASH:
        raise ValueError("wrong historical control")
    prior = {(r["prompt"],r["box_threshold"]):r["outputs"] for r in old["runs"] if r["text_threshold"]==.25}
    rows = []
    for i,query in enumerate(OLD_PROMPTS):
        tid = f"REPLAY-002-{i}/synthetic_11"
        value = s.result(tid,first)
        for threshold in OLD_THRESHOLDS:
            before = prior[query,threshold]
            kept = [r for r in value["rows"] if r["score"]>float(np.float32(threshold))] if value else []
            same = (len(kept)==len(before["scores"])
                    and [r["decoded"]["0.25"] for r in kept]==before["text_labels"]
                    and np.allclose([r["score"] for r in kept],before["scores"],rtol=0,atol=1e-5)
                    and np.allclose([r["xyxy"] for r in kept],before["boxes"],rtol=0,atol=.01))
            rows.append(dict(prompt=query,threshold=threshold,state=s.status(tid,first),
                             old_count=len(before["scores"]),old_max=max(before["scores"],default=None),
                             count=len(kept) if value else None,max_score=max((r["score"] for r in kept),default=None),
                             matches_reference=bool(same) if value else None))
    return rows


def blank_view(s, first):
    summaries = {}
    for m in "QG":
        for stage in ("objects","joint"):
            code = f"BLANK-{m}-{stage}"
            rows = []
            for ident in LEVELS:
                tid = code+"/"+ident
                result = s.result(tid,first)
                if result is None:
                    rows.append(negative_row(ident,s.status(tid,first)))
                    continue
                nodes = result["nodes"]
                decoded = {}
                if stage=="joint":
                    decoded = graphs.decode(result,{"display":{n["id"]:n["id"] for n in nodes}})
                rows.append(negative_row(ident,"ok",nodes,**decoded))
            summaries[code] = negative_summary(rows)
    for box in THRESHOLDS:
        rows = []
        for ident in LEVELS:
            tids = [f"BLANK-D00-{i}/{ident}" for i in range(len(detector.QUERIES))]
            bad = [s.status(t,first) for t in tids if s.status(t,first)!="ok"]
            if bad:
                rows.append(dict(negative_row(ident,"missing_query"),missing_queries=Counter(bad)))
                continue
            predictions = [s.result(t,first) for t in tids]
            result = detector.select(predictions,detector.CLASSES,box=box)
            ok = result["status"]=="ok"
            row = negative_row(ident,result["status"],result["nodes"] if ok else None)
            rows.append(dict(row,before_cap=result["before_cap"],invalid=result["invalid"],
                             trace=result["trace"]))
        summaries[f"BLANK-D00-{box:.2f}"] = negative_summary(rows)
    return dict(conditions=summaries,replay_002=historical(s,first))


def gold_row(s,gt,source,code,first):
    tid = code+"/"+gt["id"]
    result = s.result(tid,first)
    edges,issues = [],[]
    if result is not None:
        decoded = graphs.decode(result,s.tasks[tid]["meta"])
        edges,issues = decoded["edges"],decoded["issues"]
    # The two original candidates must each match exactly one supplied object.
    d = ec.detect(gt,source["nodes"])
    if not d["both"] or any(len(d[key]["matches"])!=1 for key in ("subject","object")):
        raise ValueError("non-unique target in locked pair " + gt["id"])
    hits,rev,other,different = ec.match(gt,d,edges)
    if different:
        raise ValueError("edge escaped the supplied pair")
    return dict(id=gt["id"],group=gt["group"],state=s.status(tid,first),both=d["both"],
                e=len(edges),hit=bool(hits),reverse=bool(rev),other_predicate=other,
                strict_hit=bool(hits and not issues),
                accept_riding=bool(ec.match(gt,d,edges,riding=True)[0]),
                direction="both" if hits and rev else "forward" if hits else "reverse" if rev else "neither",
                normal_empty=result is not None and not edges and not issues,
                edges=edges,issues=Counter(i["reason"] for i in issues))


def gold_summary(rows):
    n = len(rows)
    hits = sum(r["hit"] for r in rows)
    return dict(images=n,states=Counter(r["state"] for r in rows),
                hits=hits,rate=ec.ratio(hits,n),strict_hits=sum(r["strict_hit"] for r in rows),
                accept_riding_hits=sum(r["accept_riding"] for r in rows),
                edges=sum(r["e"] for r in rows),reverse=sum(r["reverse"] for r in rows),
                other_predicate=sum(r["other_predicate"] for r in rows),
                direction=Counter(r["direction"] for r in rows),
                normal_empty=sum(r["normal_empty"] for r in rows),issues=ec.total(rows,"issues"))


def gold_view(s, first):
    gts,checksum = ec.targets(s)
    if checksum!=s.config["annotation_sha256"]:
        raise ValueError("annotation hash changed")
    weights = ec.bootstrap_weights(gts)
    rows,conditions = {},{}
    for m in "QG":
        for mode in "FP":
            code = f"GOLD-{m}-{mode}"
            data = [gold_row(s,gt,r,code,first) for gt,r in zip(gts,s.config["sources"],strict=True)]
            rows[code] = data
            groups = {k:gold_summary(group) for k,group in ec.grouped(data).items()}
            conditions[code] = dict(**gold_summary(data),groups=groups)
    contrasts = [(f"GOLD-{m}-F",f"GOLD-{m}-P") for m in "QG"]
    contrasts += [(f"GOLD-Q-{mode}",f"GOLD-G-{mode}") for mode in "FP"]
    comparisons = [dict(base=a,other=b,**ec.compare(rows[a],rows[b],weights)) for a,b in contrasts]
    return dict(conditions=conditions,rows=rows,comparisons=comparisons,
                bootstrap=dict(seed=ec.SEED,repetitions=ec.REPS,unit="image within group"))


def evaluate(folder):
    s = checked_snapshot(folder)
    blank = s.config["kind"]=="blank"
    view = blank_view if blank else gold_view
    return dict(schema_version=1,run_id=s.run_id,config_sha256=s.fp,event_seq=s.seq,
                kind=s.config["kind"],phase=s.config["phase"],diagnostic_only=True,
                normal_condition=False,training=False,scheduled_requests=len(s.tasks),
                cost=s.cost(s.tasks),first=view(s,True),selected=view(s,False),
                caveat=("Uniform synthetic images only. Do not extrapolate to real-image false positives."
                        if blank else "Known objects on development images only. No detection, precision, "
                        "model selection, training or independent-test performance."))


def run(folder, config, files):
    folder.mkdir(parents=True,exist_ok=False)
    with log.lock(folder/"writer.lock"):
        fp = log.digest(config)
        log.write(folder/"manifest.json",dict(schema_version=1,experiment="015-controls",
                  run_id=folder.name,config=config,config_sha256=fp,created=log.utc(),argv=sys.argv))
        for path,data in files.items():
            log.write(folder/path,data)
        for name,expected in config["code"].items():
            raw = (log.HERE/name).read_bytes()
            if log.digest(raw)!=expected:
                raise ValueError("changed implementation " + name)
            log.write(folder/"recipe"/name,raw)
        j = Journal(folder,fp)
        j.append("checks",event="start",mode=config["kind"])
        try:
            infer(j,config,files)
            report = evaluate(folder)
            log.write(folder/"report.json",report)
            j.append("checks",event="end",report_sha256=log.sha(folder/"report.json"))
            return report
        except BaseException as err:
            j.append("checks",event="error",message=str(err))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("kind",choices=("blank","gold"))
    parser.add_argument("--phase",choices=("dev8","dev40"),help="only for gold, default dev40")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan-only",action="store_true",help="no GPU, no writes")
    mode.add_argument("--report-only",action="store_true",help="verify and replay saved results on CPU")
    args = parser.parse_args()
    folder = destination(args.run_id,args.kind)
    if args.report_only:
        report = evaluate(folder)
        if report["kind"]!=args.kind or (args.phase and report["phase"]!=args.phase):
            raise ValueError("wrong diagnostic scope")
        if report!=log.read(folder/"report.json"):
            raise ValueError("saved report differs")
    else:
        if folder.exists():
            raise FileExistsError("choose a new diagnostic ID")
        config,files = prepare(args.kind,args.phase)
        if args.plan_only:
            calls = {m:sum(1 for _ in requests(config,files,m)) for m in models(config)}
            print(json.dumps(dict(kind=args.kind,phase=config["phase"],images=len(config["sources"]),
                                  requests=calls,scheduled_requests=sum(calls.values())),indent=2))
            return
        with log.lock(log.ROOT/".local/scenegraph.gpu.lock"):
            config["weights"] = run_core.check_model_files()
            report = run(folder,config,files)
    summary = {key:{k:v for k,v in item.items() if k not in ("rows","groups")}
               for key,item in report["first"]["conditions"].items()}
    print(json.dumps(dict(kind=report["kind"],phase=report["phase"],first=summary,
                          report=str(folder/"report.json")),indent=2))


if __name__=="__main__":
    main()
