"""Evidence from 288 synthetic frames. Default operation needs Git and the standard library only."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
import sys
from pathlib import Path
from unittest.mock import patch

from tum_lookup import EX, check, fingerprint, read_rows, sha, tsv, unique, write_or_verify

ROOT = EX.parents[1]
DEST = ROOT / "reproduce/inventory/diagram-series"
RUN = "synthetic-all-v1"
METHODS = ("R2-D","R2-geo","R2-low","R2-cap12")
SCENES = dict(zip(("s%02d"%n for n in range(1,9)),
                  ("棚","多物体の箱","部屋","机","本棚","倉庫ラック","複数箱","多段収納"),strict=True))
SHA_PRED = "45b8bebbc17bc1d3b461257861364b4d0cfb3427815670044ba82e9472a5ffd6"
SHA_RAW = "1559f3a74c7c78ec54753396fcb62db9ca02055d515c4e25c8c8f6a4430e0cf6"
SHA_REG = "13f217dcf3cbeee9a0756c83a58b710ff02ffca238734aab1c2771aebd633349"


def lines(path):
    return [json.loads(s) for s in path.read_bytes().splitlines()]


def raw_analysis():
    """Select the frozen detector stage only. Never read a live recognition folder."""
    import checkpoints as cp
    sys.path[:0]=[str(EX/k) for k in ("synthetic_eval","synthetic_ablation","pruning","")]
    import snapshot
    import diagnose
    import ablate
    import evaluate_pairs
    import pruning
    frozen=cp.FROZEN/RUN
    check(frozen.resolve()==frozen and sha((frozen/"manifest.json").read_bytes())==SHA_REG,"registration")
    cp.audit(frozen,True)
    frames,sources=snapshot.catalog()
    check(cp.FROZEN.name=="runs","expected frozen run root")
    with patch.object(snapshot,"EXP",cp.FROZEN.parent):
        content,meta,selected,predictions=snapshot.snapshot(RUN,sources)
    check(sha(content)==SHA_PRED and meta["raw_sha256"]==SHA_RAW and meta["raw_unique"]==1152
          and len(selected)==288 and meta["selection"]=="all","wrong detector stage")
    check({k:len(v) for k,v in predictions.items()if v}=={k:288 for k in METHODS},"condition set")
    import recognition
    for method in ("R2-D","R2-low"):
        for sample in predictions[method].values():
            check(parent_nodes(sample["nodes"])==recognition.geometry(sample["nodes"]),"different parent rule")
    truth,questions,answers=snapshot.read_reference(frames)
    b=snapshot.blob
    def pack(rows):
        return b"".join(b(x)+b"\n" for x in rows)
    main,ranked,matches=diagnose.analyze(frames,selected,predictions,truth,questions,answers)
    ab,changes,results,edits=ablate.analyze(frames,selected,predictions,truth,questions,answers)
    props,detail=pruning.evaluate(frames,selected,predictions,evaluate_pairs.annotations(frames))
    source=snapshot.DATA
    files={
        "predictions.jsonl.gz":content,
        "units.jsonl.gz":(source/"evaluation/detection.jsonl").read_bytes(),
        "references.jsonl.gz":(source/"scripted_events.jsonl").read_bytes(),
        "answers.jsonl.gz":(source/"evaluation/answers.jsonl").read_bytes(),
        "diagnosis.json.gz":b(main)+b"\n",
        "matches.jsonl.gz":pack(matches),
        "queries.jsonl.gz":pack(dict(method=k,**r) for k,items in sorted(ranked.items())for r in items),
        "repairs.jsonl.gz":pack(results),"edits.jsonl.gz":pack(edits),"frames.jsonl.gz":pack(changes),
        "proposals.jsonl.gz":pack(dict(condition=k,**r)for k,r in detail),
    }
    files.update({"repair-"+s:v for s,v in ablate.tables(ab,results).items()})
    files.update({"pairs-"+s:v for s,v in {**pruning.tables(props),**pruning.projections(detail)}.items()})
    files["inputs.json"]=b(dict(run=RUN,stage="D",manifest_sha256=SHA_REG,
        predictions_sha256=SHA_PRED,raw_sha256=SHA_RAW,pictures=len(selected),predictions=meta["records"],
        fixture=snapshot.file_hashes(),versions={"numpy":diagnose.numpy.__version__,
        "scipy":diagnose.scipy.__version__},unpacked={k:sha(v)for k,v in files.items()}))+b"\n"
    return files


def stored(root=DEST):
    meta=json.loads((root/"inputs.json").read_bytes())
    check((meta["run"],meta["stage"],meta["predictions"],meta["pictures"])==(RUN,"D",1152,288)
          and meta["raw_sha256"]==SHA_RAW and meta["manifest_sha256"]==SHA_REG
          and meta["predictions_sha256"]==meta["unpacked"]["predictions.jsonl.gz"]==SHA_PRED,
          "unexpected source version")
    expected={"predictions.jsonl.gz","units.jsonl.gz","references.jsonl.gz","answers.jsonl.gz",
              "diagnosis.json.gz","matches.jsonl.gz","queries.jsonl.gz","repairs.jsonl.gz","edits.jsonl.gz",
              "frames.jsonl.gz","proposals.jsonl.gz","repair-status.tsv","repair-comparisons.tsv",
              "repair-families.tsv","repair-cases.tsv","pairs-counts.tsv","pairs-edges.tsv",
              "pairs-zones.tsv","pairs-examples.tsv","pairs-records.tsv"}
    check(set(meta["unpacked"])==expected,"incomplete or unexpected evidence")
    for filename,digest in meta["unpacked"].items():
        data=(root/filename).read_bytes()
        data=gzip.decompress(data)if filename.endswith(".gz")else data.replace(b"\r\n",b"\n")
        check(sha(data)==digest,"evidence changed "+filename)
    for key in ("inputs/synthetic.jsonl","inputs/synthetic_frames.jsonl","queries/synthetic.jsonl"):
        check(sha((EX/key).read_bytes().replace(b"\r\n",b"\n"))==meta["fixture"]["experiments/016/"+key],"fixture "+key)
    for filename,entry in [("units","evaluation/detection"),("references","scripted_events"),("answers","evaluation/answers")]:
        check(meta["fixture"]["experiments/016/.local/demo-v2/"+entry+".jsonl"]==
              meta["unpacked"][filename+".jsonl.gz"],"fixture source "+filename)
    return meta


def inputs(root=DEST):
    stored(root)
    fs=lines(EX/"inputs/synthetic_frames.jsonl")
    shots=lines(EX/"inputs/synthetic.jsonl")
    fm=unique(fs,"frame_id")
    sm=unique(shots,"frame_id")
    check(len(fm)==288 and set(fm)==set(sm),"frame universe")
    for (fid,),r in fm.items():
        other=sm[fid,]
        check(r["photo_sha256"]==other["sha256"] and r["t_ms"]==other["t_ms"]
              and r["clip_id"]==other["clip_id"]==fid.split(":")[0] and
              r["scene_id"] in SCENES and r["size"]==[1280,840],"mixed frames")
    pred=read_rows(root,"predictions")
    pm=unique(pred,"condition","frame_id")
    check(set(pm)=={(m,k)for m in METHODS for k, in fm},"missing frame")
    for (m,k),row in pm.items():
        check(row["outcome"]=="ok" and row["sha256"]==sm[k,]["sha256"] and row["run_id"]==RUN
              and row["task_id"]==m+"/"+sm[k,]["id"] and row["t_ms"]==fm[k,]["t_ms"],"bad source")
    refs=read_rows(root,"references")
    gold=unique(refs,"frame_id","entity_id")
    objects=read_rows(root,"units")
    check(len(gold)==6048 and len(unique(objects,"unit_id"))==606,"reference size")
    labels=set()
    for unit in objects:
        clip,token=unit["unit_id"].split(".")
        obj=clip.split("_")[0]+"."+token
        check(bool(unit["boxes"])==unit["observable"],"visibility")
        for fid,bbox in unit["boxes"].items():
            key=fid,obj
            check(fid.split(":")[0]==clip and key not in labels and (fid,)in fm,"frame identity")
            if token=="flash":
                check(key not in gold,"unexpected flash")
                gold[key]=dict(frame_id=fid,entity_id=obj,kind="flash",parent_id=None,
                               features={"name":unit["name"]},relation=None,bbox=bbox)
            check(gold[key]["bbox"]==bbox and gold[key]["features"]["name"]==unit["name"],"reference changed")
            labels.add(key)
    check(labels=={k for k,g in gold.items() if g["kind"]in ("item","flash")} and len(gold)==6072,"object coverage")
    matches=read_rows(root,"matches")
    mm=unique(matches,"condition","frame_id","reference")
    check(set(mm)=={(m,*key)for m in METHODS for key in gold},"missing assignments")
    seen=set()
    for (m,fid,obj),r in mm.items():
        key=m,r["event_id"]
        check(r["kind"]==gold[fid,obj]["kind"],"different category")
        if r["event_id"] is not None:
            check(key not in seen and r["event_id"].startswith(fid+".") and .5<=r["iou"]<=1.00000001,
                  "wrong assignment")
            seen.add(key)
        if r.get("both"):
            p=gold[fid,obj]["parent_id"]
            check(p and mm[m,fid,p]["event_id"] and r["event_id"],"missing parent")
    return fs,sm,pm,gold,objects,mm

def parent_nodes(nodes):
    """Mirror recognition.geometry for the Git-only audit and verify all stored R2-geo edges."""
    def area(n):
        a,b,c,d=n["bbox"]
        return (c-a)*(d-b)
    out=[]
    for n in nodes:
        a,b,c,d=n["bbox"]
        x,y=(a+c)/2,(b+d)/2
        pool=[v for v in nodes if v["kind"]=="container" and area(v)>area(n)
              and v["bbox"][0]<x<v["bbox"][2] and v["bbox"][1]<y<v["bbox"][3]]
        if pool:
            out.append(dict(subject_id=n["id"],object_id=min(pool,key=area)["id"],
                            predicate="inside",basis="geometry_only"))
    return out


def geometry_tables(frames,pm,gold,mm):
    results=[]
    examples=[]
    seen=defaultdict(dict)
    for (m,fid,ident),r in mm.items():
        if r["event_id"] is not None:
            seen[m,fid][r["event_id"].removeprefix(fid+".")]=ident
    for method in ("R2-D","R2-low"):
        counts=Counter()
        for frame in frames:
            fid=frame["frame_id"]
            pred=pm[method,fid]
            nodes=pred["nodes"]
            check(not pred["edges"],"detector unexpectedly includes edges")
            nmap={k:v for (k,),v in unique(nodes,"id").items()}
            ref=seen[method,fid]
            check(ref.keys()<=nmap.keys(),"unknown predicted object")
            reverse={v:k for k,v in ref.items()}
            edges=parent_nodes(nodes)
            if method=="R2-D":
                previous=pm["R2-geo",fid]
                check(previous["nodes"]==nodes==pm["R2-cap12",fid]["nodes"] and
                      previous["edges"]==edges and ref==seen["R2-geo",fid],"R2 control changed")
            out={e["subject_id"]:e["object_id"]for e in edges}
            counts.update(frames=1,edges=len(out))
            for child,parent in out.items():
                if child in ref and parent in ref:
                    counts["two_assigned"]+=1
                    g=gold[fid,ref[child]]
                    if g["parent_id"]==ref[parent]:
                        counts["parent"]+=1
                        counts["predicate"]+=g["relation"]=="inside"
                        counts["item_parent"]+=g["kind"]=="item"
            for child,ident in sorted(ref.items()):
                g=gold[fid,ident]
                pid=g["parent_id"]
                if not pid or pid not in reverse:
                    continue
                counts["available"]+=1
                if g["kind"]!="item":
                    continue
                p=reverse[pid]
                target=nmap[p]
                counts["item_available"]+=1
                counts["eligible_type"]+=target["kind"]=="container"
                # Per-pair diagnostic. Change only this matched parent's type, not its position.
                changed=parent_nodes([dict(n,kind="container")if n["id"]==p else n for n in nodes])
                result=next((e["object_id"] for e in changed if e["subject_id"]==child),"-")
                examples.append(dict(condition=method,frame=fid,time_ms=frame["t_ms"],item=ident,
                    name=g["features"]["name"],label=nmap[child]["label"],parent=pid,
                    parent_name=gold[fid,pid]["features"]["name"],parent_label=target["label"],
                    parent_kind=target["kind"],relation=g["relation"],item_box=child,parent_box=p,
                    chosen=out.get(child,"-"),diagnostic_chosen=result,
                    diagnostic_parent=int(result==p),diagnostic_edge=int(result==p and g["relation"]=="inside")))
        results.append(dict(condition=method,source="R2-geo" if method=="R2-D" else "posthoc",
            **{k:counts[k]for k in ("frames","edges","two_assigned","parent","predicate",
                                   "available","item_available","eligible_type","item_parent")}))
    return results,examples


def encode_intervals(objects,frames,mm):
    """Never count a second observation of the same object in a clip as another target."""
    times={r["frame_id"]:r["t_ms"] for r in frames}
    for u in sorted(objects,key=lambda x:x["unit_id"]):
        clip,key=u["unit_id"].split(".")
        scene,stage=clip.split("_")
        obj=scene+"."+key
        group="tag" if key=="flash" else ("visible" if u["observable"] else "hidden")
        refs=sorted(u["boxes"],key=times.__getitem__)
        check((len(refs),stage) in ({"tag":{(1,s)for s in ("t0","t1","t2")},
              "visible":{(12,"t0"),(12,"t2")},"hidden":{(0,"t1")}}[group]),"changed exposure")
        for method in METHODS:
            match=[mm[method,k,obj] for k in refs]
            seen=[r for r in match if r["event_id"] is not None]
            # Unobservable objects are deliberately left unscored.
            yield dict(condition=method,scene=scene,title=SCENES[scene],stage=stage,clip=clip,unit=u["unit_id"],
                       object=obj,name=u["name"],group=group,visible_frames=len(refs),matched_frames=len(seen),
                       found=int(bool(seen)) if refs else "-",
                       first_ms=times[seen[0]["frame_id"]]if seen else "-",
                       last_ms=times[seen[-1]["frame_id"]]if seen else "-",
                       named=int(any(v["named"]for v in seen))if refs else "-",
                       both=int(any(v["both"]for v in seen))if group=="visible"else "-",
                       edge=int(any(v["edge"]for v in seen))if group=="visible"else "-",
                       tracks=len({v["track"]for v in seen})if refs else "-",
                       frame_ids=" ".join(v["frame_id"] for v in seen)or "-")


def sum_intervals(rows):
    visible=[r for r in rows if r["group"]=="visible"]
    tags=[r for r in rows if r["group"]=="tag"]
    hidden=[r for r in rows if r["group"]=="hidden"]
    n=sum(r["found"]for r in visible)
    tag=sum(r["found"]for r in tags)
    check(all(r["found"]=="-" for r in hidden) and len(hidden)+len(visible)+len(tags)==len(rows),"hidden object")
    return dict(hidden=len(hidden),visible=len(visible),tags=len(tags),observable=len(visible)+len(tags),
                position=n,tag_position=tag,position_with_tags=n+tag,
                visible_frames=sum(r["visible_frames"]for r in visible),
                matched_frames=sum(r["matched_frames"]for r in visible),
                one_frame=sum(r["matched_frames"]==1 for r in visible),
                every_frame=sum(r["matched_frames"]==r["visible_frames"] for r in visible),
                fragmented=sum(r["tracks"]>1 for r in visible),named=sum(r["named"]for r in visible),
                both=sum(r["both"]for r in visible),edge=sum(r["edge"]for r in visible))


def pair_changes(units):
    labels=("both","only_base","only_low","neither")
    index=unique(units,"condition","unit")
    for scene in ("all",*SCENES):
        groups=Counter()
        for a in units:
            if a["condition"]!="R2-D" or (scene!="all" and a["scene"]!=scene) or a["group"]!="visible":
                continue
            b=index["R2-low",a["unit"]]
            check(b["group"]==a["group"] and b["name"]==a["name"],"changed target")
            groups[labels[(1-a["found"])*2+(1-b["found"])]]+=1
        yield dict(scene=scene,title=SCENES.get(scene,"全体"),visible=sum(groups.values()),
                   **{k:groups[k]for k in labels})


def sample_tables(fs,objects,mm):
    """Use the frozen frame selections as masks on the same frame-local detections."""
    universe={r["frame_id"]for r in fs}
    chosen={s:{r["frame_id"]for r in fs if s in r["selected"]}for s in ("K0","K1","K1_equal","K2","K3","K4")}
    chosen={"single900":{r["frame_id"]for r in fs if r["t_ms"]%10000==900},**chosen}
    check(len(chosen["single900"])==24 and chosen["K3"]==universe and chosen["K2"]==chosen["K4"],"frame masks")
    for method in METHODS:
        for pick,keep in chosen.items():
            counts=Counter()
            for unit in objects:
                if not unit["observable"]:
                    continue
                clip,token=unit["unit_id"].split(".")
                obj=clip.split("_")[0]+"."+token
                kind="tags"if token=="flash"else "items"
                selected=set(unit["boxes"]) & keep
                hits={k for k in unit["boxes"] if mm[method,k,obj]["event_id"] is not None}
                counts[kind]+=1
                counts[kind+"_selected"]+=int(bool(selected))
                counts[kind+"_detected"]+=int(bool(hits & selected))
                counts[kind+"_lost"]+=int(bool(hits) and not hits & selected)
                counts[kind+"_names"]+=int(any(mm[method,k,obj].get("named")for k in hits & selected))
                counts[kind+"_both"]+=int(any(mm[method,k,obj].get("both")for k in hits & selected))
            yield dict(condition=method,sample=pick,frames=len(keep),mask_sha256=fingerprint(sorted(keep)),**counts)


def score_tables(root=DEST):
    fs,sm,pm,gt,objects,mm=inputs(root)
    units=list(encode_intervals(objects,fs,mm))
    summary=json.loads(gzip.decompress((root/"diagnosis.json.gz").read_bytes()))
    method_rows=[]
    details=[]
    for method in METHODS:
        for scene in ("all",*SCENES):
            part=[r for r in units if r["condition"]==method and (scene=="all" or r["scene"]==scene)]
            stats=sum_intervals(part)
            scope=[r["frame_id"]for r in fs if scene in ("all",r["scene_id"])]
            row=dict(condition=method,scene=scene,title=SCENES.get(scene,"全体"),frames=len(scope),
                     nodes=sum(len(pm[method,fid]["nodes"])for fid in scope),
                     edges=sum(len(pm[method,fid]["edges"])for fid in scope),**stats)
            if scene=="all":
                o=summary["diagnostics"][method]["observation"]
                check([o[k] for k in ("frames_ready","candidates","item_visible","item_matched","flash_visible",
                      "flash_matched")]==[288,row["nodes"],stats["visible_frames"],stats["matched_frames"],
                      stats["tags"],stats["tag_position"]],"mismatched observation totals")
                check((stats["visible"],stats["hidden"],stats["tags"])==(388,194,24),"different units")
                method_rows.append(row)
            else:
                details.append(row)
    pairs=list(pair_changes(units))
    check(pairs[0]["both"]+pairs[0]["only_base"]==method_rows[0]["position"]
          and pairs[0]["both"]+pairs[0]["only_low"]==method_rows[2]["position"],"paired totals")
    rules,examples=geometry_tables(fs,pm,gt,mm)
    scores,byq=search_tables(root,summary)
    controls,cases=control_tables(root,summary)
    labels,mix=label_tables(pm,gt,mm)
    for r in method_rows:
        check(r["matched_frames"]==sum(v["frames"] for v in labels if v["condition"]==r["condition"]),"label count")
    return {"sampling.tsv":tsv(list(sample_tables(fs,objects,mm))),"intervals.tsv.gz":tsv(units),"methods.tsv":tsv(method_rows),
            "scenes.tsv":tsv(details),"changes.tsv":tsv(pairs),"search.tsv":tsv(scores),
            "labels.tsv":tsv(labels),"label-pairs.tsv":tsv(mix),
            "controls.tsv":tsv(controls),"locations.tsv":tsv(cases),
            "questions.tsv":tsv(byq),"geometry.tsv":tsv(rules),"parent-boxes.tsv":tsv(examples)}


def label_tables(pm,gold,mm):
    """Report label collapse only among spatially assigned ordinary items."""
    rows=[]
    mix=[]
    for method in METHODS:
        units=defaultdict(set)
        grouped=defaultdict(list)
        for (m,fid,key),r in mm.items():
            if m!=method or r["kind"]!="item" or r["event_id"] is None:
                continue
            obj=gold[fid,key]
            item_id=r["event_id"].removeprefix(fid+".")
            node,=[n for n in pm[m,fid]["nodes"]if n["id"]==item_id]
            check((node["kind"]==obj["kind"])==r["kind_match"],"coarse type")
            unit=(key,fid.split(":")[0])
            raw=node["label"]
            name=obj["features"]["name"]
            units[unit].add(raw)
            grouped[raw,r["predicted_name"]].append((unit,name,r))
        for (raw,label),cases in sorted(grouped.items()):
            ids={k for k,_,_ in cases}
            rows.append(dict(condition=method,raw=raw,normalized=label,frames=len(cases),units=len(ids),
                        exclusive=sum(units[k]=={raw}for k in ids),coarse=sum(r["kind_match"]for _,_,r in cases),
                        exact=sum(r["named"]for _,_,r in cases)))
            for name in sorted({v for _,v,_ in cases}):
                hits=[(k,r)for k,v,r in cases if v==name]
                mix.append(dict(condition=method,raw=raw,normalized=label,reference=name,frames=len(hits),
                                units=len({k for k,_ in hits}),exact=sum(r["named"]for _,r in hits)))
    return rows,mix


def control_tables(root,details):
    """Keep diagnosis with gold inputs separate. The top result may be an old observation."""
    methods={m+"/"+name for m in METHODS for name in
             ("features","independent","iou","oracle_id","oracle_name","oracle_relation")}
    methods.update(("script/visible","script/inventory"))
    tests=unique(lines(EX/"queries/synthetic.jsonl"),"query_id")
    selected=defaultdict(list)
    allrows=read_rows(root,"queries")
    check(len(unique(allrows,"method","query_id"))==7040 and
          Counter(q["gate"]for q in allrows)=={"ready":2080,"pending":4960},"changed query snapshot")
    for q in allrows:
        check((q["query_id"],)in tests and (q["gate"]=="ready")== (q["method"]in methods),"query gate")
        if q["gate"]=="ready":
            selected[q["method"]].append(q)
    check(set(selected)==methods,"control set")
    fields=("identity","unmixed","time","attributes","path_ids","path_names","relations","evidence","no_issue","strict")
    scores=[]
    cases=[]
    for method,rows in sorted(selected.items()):
        basis="script" if method.startswith("script/")else "oracle"if "/oracle_"in method else "detector"
        check(len(rows)==80,"missing questions")
        part=[]
        for r in sorted(rows,key=lambda r:r["query_id"]):
            if "top" not in r:
                continue
            top=r["top"][0] if r["top"] else None
            check(bool(r["ok"])==bool(top and top["strict"]) and
                  r["top3"]==any(v["strict"]for v in r["top"][:3]),"different location score")
            part.append(dict(method=method,basis=basis,query=r["query_id"],family=r["family"],
                at_ms=r["at_ms"],matched=int(r["target_matched"]),ranked=int(bool(top)),
                last_ms=top["last_seen_ms"] if top else "-",**{k:int(top[k])if top else "-" for k in fields},
                top3=int(r["top3"]),reason=r["diagnosis"] or "-"))
        loc=details["summary"][method]["locations"]
        totals={k:sum(q[k] for q in part if q[k]!="-")for k in ("matched","ranked",*fields,"top3")}
        check(len(part)==loc["n"]==48 and totals["strict"]==loc["top1"] and
              all(totals[k]==loc[k] for k in ("ranked","matched","top3")),"control totals")
        scores.append(dict(method=method,basis=basis,questions=len(rows),passed=sum(r["ok"] for r in rows),
                           locations=len(part),**totals))
        cases.extend(part)
    return scores,cases


def search_tables(root,details):
    tests=lines(EX/"queries/synthetic.jsonl")
    queries=unique(tests,"query_id")
    answers=unique(read_rows(root,"answers"),"query_id")
    grouped=defaultdict(list)
    for row in read_rows(root,"queries"):
        if row["method"] in [m+"/features"for m in METHODS]+["script/visible","script/inventory"]:
            grouped[row["method"]].append(row)
    check(len(queries)==80 and set(queries)==set(answers) and len(grouped)==6,"question set")
    scores,questions=[],[]
    for method,rows in sorted(grouped.items()):
        check(set(unique(rows,"query_id"))==set(queries) and all(r["gate"]=="ready"for r in rows),"missing trial")
        score=details["summary"][method]
        loc=[q for q in rows if "top" in q]
        actual=score["locations"]
        test=(len(loc),sum(q["ok"]for q in loc),sum(q["top3"]for q in loc),sum(bool(q["top"])for q in loc))
        check(test==tuple(actual[k]for k in ("n","top1","top3","ranked")) and test[0]==48,"location subset")
        check(score["strict"]==sum(q["ok"]for q in rows),"query disagreement")
        total=dict(method=method,basis="script" if method.startswith("script/")else "detector",
                   questions=len(rows),strict=score["strict"],unknown=sum(r["state"]=="unknown" for r in rows),
                   locations=len(loc),target=actual["matched"],ranked=test[3],top1=test[1],top3=test[2])
        for kind in ("contents","recursive"):
            subset=[r for r in rows if r.get("list_type")==kind]
            n=score[kind]
            check(len(subset)==n["n"]==8 and sum(r["count_error"] for r in subset)==8*n["count_mae"]
                  and all(sum(r[k]for r in subset)==n[k]for k in ("tp","fp","fn")),"contents")
            for k in ("complete","tp","fp","fn","exact","micro_f1","count_mae"):
                total[kind+"_"+k]=n[k] if n[k] is not None else "-"
        scores.append(total)
        for q in sorted(rows,key=lambda r:r["query_id"]):
            key=q["query_id"]
            question=queries[key,]
            check(answers[key,]["at_ms"]==q["at_ms"]==question["at_ms"]
                  and answers[key,]["state"]==q["expected"],"unpaired question")
            questions.append(dict(method=method,query=key,scene=q["scene"],family=q["family"],ms=q["at_ms"],
                 text=question["text"],expected=q["expected"],state=q["state"],ok=int(q["ok"]),
                 diagnosis=q["diagnosis"] or "-",limitation=q.get("limitation") or "-",
                 candidates=q["candidates"],target=int(q["target_matched"])if "target_matched"in q else "-",
                 top3=int(q["top3"])if "top3"in q else "-",scope=q.get("scope_id")or "-",
                 expected_count=len(q["expected_members"]) if "expected_members"in q else "-",
                 count=q.get("actual","-"),count_error=q.get("count_error","-")))
    return scores,questions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",action="store_true",help="replay 3 evaluators from frozen inputs and detector outputs")
    p.add_argument("--save",action="store_true",help="create only absent outputs and check existing files")
    a=p.parse_args()
    if a.raw:
        write_or_verify(DEST,raw_analysis(),a.save)
    write_or_verify(DEST,score_tables(),a.save)


if __name__=="__main__":
    main()
