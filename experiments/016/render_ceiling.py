"""Counterfactual inputs only, never added to prediction files. Identify search limitations."""
import argparse
from collections import defaultdict,Counter
from pathlib import Path
from find_history import make_scene,locate,sha,digest,stream_rows
from render_search import reference,assess,require,SETS,QUERIES,HERE,stored,packed

MODES=("classes","codes","links","full","full_256")


def synthesize(clip,ref,mode):
    scenes=[]
    maps={}
    for fid,frame in sorted(ref.items()):
        expose=mode in ("full","full_256","codes")
        parent=mode in ("full","full_256","links")
        nodes=[]
        edges=[]
        ids={k:f"n{j}" for j,k in enumerate(sorted(frame["boxes"])) if frame["pixels"][k]>=
             (256 if mode=="full_256" else 1)}
        for oid,nid in ids.items():
            spec=frame["inv"][oid]
            label=spec["category"]
            text=(spec["code"] or "") if expose else ""
            if label=="shelf" and expose:
                # Shelf number is computed by the inventory author. It is not printed on the shelf.
                text=" ".join(x for x in spec["name"] if x.isdigit())
            box=[x/frame["size"][i%2] for i,x in enumerate(frame["boxes"][oid])]
            nodes.append(dict(id=nid,label=label,text=text,bbox=box))
            if parent and spec["parent"] in ids:
                edges.append(dict(subject_id=nid,object_id=ids[spec["parent"]],predicate=spec["relation"]))
        maps[fid]={v:k for k,v in ids.items()}
        scene=make_scene(dict(clip_id=clip,id=fid,t_ms=frame["time"],frame_id=fid,source_ref=None,
                    condition="ORACLE/"+mode,run_id="oracle",outcome="ok",task_id=fid,
                    sha256=digest(frame),nodes=nodes,edges=edges))
        # These are already known categories, so no alias mapping ambiguity in the records.
        for oid,nid in ids.items():
            scene["nodes"][nid]["category"]=frame["inv"][oid]["category"]
        scenes.append(scene)
    return scenes,maps


def run(scope):
    from render_search import DATA,read
    base=HERE/".local"/("oracle3d-"+scope)
    gts=QUERIES/"script_answers.jsonl"
    truth={r["query_id"]:r for r in stream_rows(gts)}
    prompts=defaultdict(list)
    references={}
    by=defaultdict(Counter)
    detail=[]
    for form in ("queries","paraphrases"):
        for q in stream_rows(QUERIES/(form+".jsonl")):
            prompts[q["segment"]].append((form,q))
    for clip in SETS[scope]:
        ref=reference(clip)
        for fid,frame in ref.items():
            receipt=read(DATA/(fid.replace(":","_")+".receipt.json"))
            frame["pixels"]={r["id"]:r["pixels"] for r in receipt["visible"]}
        references[clip]=digest(ref)
        for mode in MODES:
            scenes,maps=synthesize(clip,ref,mode)
            for form,q in prompts[clip]:
                t=q["at_ms"]
                ans=locate(scenes,q["text"],t,4)
                require(ans==locate([s for s in scenes if s["t_ms"]<=t],q["text"],t,4),"temporal leak")
                item=dict(id=q["query_id"],form=form,clip=clip,condition="ORACLE/"+mode,**ans)
                a=assess(item,truth[q["query_id"]],ref,maps)
                bucket=by[mode+"/"+form+"/"+a["task"]]
                bucket["n"]+=1
                bucket[a["state"]]+=1
                if "item_1" in a:
                    for k in ("item_1","when_1","exact_1","exact_3"):
                        bucket[k]+=int(a[k])
                if "set_top1" in a:
                    for k in ("set_top1","set_any"):
                        bucket[k]+=int(a[k])
                if "endpoint_both" in a:
                    bucket["both_visible_endpoints"]+=int(a["endpoint_both"])
                detail.append(dict(**a,parsed=item["parsed"]))
    require(len(detail)==len(SETS[scope])*20*len(MODES),"missing trials")
    stored(base/"rows.jsonl",b"".join(packed(r)+b"\n" for r in detail))
    report=dict(note="Uses simulated labels and object IDs. No predicted detection, OCR or tracking.",
         inputs={f.name:sha(f) for f in [Path(__file__),gts,HERE/"render_search.py",HERE/"find_history.py",
                 QUERIES/"queries.jsonl",QUERIES/"paraphrases.jsonl"]},scope=scope,frames=references,
         rows=len(detail),details=sha(base/"rows.jsonl"),scores=by)
    stored(HERE/"measurements"/(base.name+".json"),packed(report)+b"\n")
    print("Rows",len(detail))
    for mode in MODES:
        for form in ("queries","paraphrases"):
            agg=Counter()
            for k,stats in by.items():
                if k.startswith(mode+"/"+form+"/"):
                    agg.update(stats)
            print(mode,form,*(agg[q] for q in ("item_1","when_1","exact_1","set_top1","set_any","both_visible_endpoints")))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("scope",choices=SETS)
    run(p.parse_args().scope)
