"""Counterfactual repairs on actual proposals. Freeze the original identities by geometry alone."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import copy
import re
import render_search as s
from render_search import HERE,QUERIES,read,stream_rows,stored,sha,digest,packed,require
from find_history import locate

MODES=("base","coordinates","class","print","links","class+print","class+links","print+links",
       "class+print+links","class+print+links+prune")


def repair(original,refs,correspondence,mode):
    require(mode in MODES,"unknown repair")
    replaced=copy.deepcopy(original)
    flags=mode.split("+")
    for scene in replaced:
        fid=scene["frame_id"]
        frame=refs[fid]
        match=correspondence[fid]
        rev={v:k for k,v in match.items()}
        require(len(match)==len(rev) and set(match)<=set(scene["nodes"]) and set(rev)<=set(frame["boxes"]),
                "non-injective or invisible alignment")
        for nid,oid in match.items():
            node=scene["nodes"][nid]
            physical=frame["inv"][oid]
            if "coordinates" in flags:
                node["bbox"]=[x/frame["size"][i%2] for i,x in enumerate(frame["boxes"][oid])]
            if "class" in flags:
                node.update(label=physical["category"],category=physical["category"])
            if "print" in flags:
                node["text"]=physical["code"] or ""
                if physical["category"]=="shelf":
                    node["text"]=" ".join(c for c in physical["name"] if c.isdigit())
            if "links" in flags:
                parent=physical["parent"]
                scene["links"][nid]=([[physical["relation"],rev[parent]]] if parent in rev else [])
        if "prune" in flags:
            scene["nodes"]={k:v for k,v in scene["nodes"].items() if k in match}
            scene["links"]={k:v for k,v in scene["links"].items() if k in match}
        require(not (set(scene["nodes"])-set(next(t for t in original if t["frame_id"]==fid)["nodes"])),
                "unexpected new node")
    return replaced


def measurable(result):
    return {k:result[k] for k in ("item_1","item_3","when_1","when_3","exact_1","exact_3","set_top1",
            "set_any","endpoint_both","state","proposed") if k in result}


def check(root,method):
    plan=read(root/"plan.json")
    require(method in plan["conditions"] and plan==s.spec(plan["conditions"],plan["scope"]),"different baseline")
    sealed=read(root/"complete.json")
    reference=read(HERE/"measurements"/(root.name+".json"))
    require(sealed["plan"]==sha(root/"plan.json") and reference["seal"]==sha(root/"complete.json") and
            reference["details"]==sha(root/"assessments.jsonl") and
            reference["truth"]==sha(QUERIES/"script_answers.jsonl"),"changed assessment")
    baseline={(x["id"],x["form"]):x for x in stream_rows(root/"assessments.jsonl")
              if x["condition"]==method and x["level"]==4}
    truth={q["query_id"]:q for q in stream_rows(QUERIES/"script_answers.jsonl")}
    for clip,cond,prompts in s.batches(plan):
        if cond!=method:
            continue
        path=root/(clip+"_"+method+".jsonl")
        require(sha(path)==sealed["files"][path.name],"changed ranking")
        refs=s.reference(clip)
        require(digest(refs)==reference["frames"][clip],"changed reference")
        scenes=s.graph(clip,cond)
        fingerprint=digest(scenes)
        mapping={r["frame_id"]:s.correspondence(r,refs[r["frame_id"]]) for r in scenes}
        for mode in MODES:
            variant=repair(scenes,refs,mapping,mode)
            for form,q in prompts:
                task=q["query_id"]
                gt=truth[task]
                answer=locate(variant,q["text"],q["at_ms"],4)
                require(all(h["time"]<=q["at_ms"] for h in answer["ranked"]),"late result")
                item=dict(id=task,form=form,clip=clip,condition=cond,**answer)
                score=s.assess(item,gt,refs,mapping)
                if mode=="base":
                    require(score==baseline.pop((task,form)),"baseline failed replay")
                yield dict(id=task,form=form,mode=mode,method=method,group=gt["task"],clip=clip,
                        **measurable(score),matches=digest(mapping),graph=fingerprint)
        require(digest(scenes)==fingerprint,"changed predictions in place")
    require(not baseline,"missing queries")


def run(name,methods):
    require(re.fullmatch("search3d-[A-Za-z0-9-]+",name) and methods and len(set(methods))==len(methods),
            "invalid inputs")
    base=HERE/".local"/name
    dest="repair-"+name+"-"+digest(methods)[:8]
    output=HERE/".local"/dest/"comparisons.jsonl"
    total=defaultdict(Counter)
    rows=[]
    for method in methods:
        for r in check(base,method):
            rows.append(r)
            bucket=total["/".join([method,r["form"],r["mode"]])]
            for k in ("item_1","exact_1","exact_3","set_top1","endpoint_both"):
                if k in r:
                    bucket[k]+=int(r[k])
                    bucket["n_"+k]+=1
    stored(output,b"".join(packed(r)+b"\n" for r in rows))
    report=dict(scope="Synthetic 3D development, answers only in diagnostic stage. Last pixel time is simulated.",
          methods=methods,baseline=sha(HERE/"measurements"/(base.name+".json")),
          program=sha(Path(__file__)),rows=len(rows),details=sha(output),summary=total)
    stored(HERE/"measurements"/(dest+".json"),packed(report)+b"\n")
    for name,c in total.items():
        if "/queries/" in name:
            print(name,*[c[k] for k in ("item_1","exact_1","exact_3","set_top1","endpoint_both")])
    print(dest,len(rows))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("method",nargs="+")
    a=p.parse_args()
    run(a.source,a.method)
