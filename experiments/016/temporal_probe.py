"""Time sampling and within-clip association diagnostics from immutable detector outputs."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import re
from bridge import convert,answer
from complement import CLIP,INDEX,frozen
from frames import select,lines,load
from history import index_frames
from recognition import HERE,ROOT,sha,digest,write,read,packed

METHODS=["R2-D","R2-low"]
ORIGINAL="box-k2-v1"
GAP="box-gap-v1"


def load_run(name,method,refs):
    base=HERE/"runs"/name
    manifest=load(base/"manifest.json")
    if digest(manifest["config"])!=manifest["config_sha256"]:
        raise ValueError("corrupt manifest")
    src={r["frame_id"]:r for r in manifest["config"]["sources"]}
    arts={r["path"]:r for r in lines(base/"artifacts.jsonl")}
    out={}
    for p in lines(base/"predictions.jsonl"):
        if p["condition"]!=method:
            continue
        k=p["frame_id"]
        item=src[k]
        if (k in out or k not in refs or item["clip_id"]!=CLIP or item["t_ms"]!=refs[k]["t_ms"]
            or sha(ROOT/item["path"])!=item["sha256"] or p["outcome"]!="ok" or p["t_ms"]!=item["t_ms"]):
            raise ValueError("wrong inputs")
        path=base/p["source_ref"]
        result=read(path)["result"]
        if sha(path)!=arts[p["source_ref"]]["sha256"] or any(result[field]!=p[field] for field in ("nodes","edges")):
            raise ValueError("wrong predictions")
        out[k]=dict(p,source_ref=name+"/"+p["source_ref"])
    if set(out)!=set(src):
        raise ValueError("incomplete predictions")
    return out


def groups(events):
    by=defaultdict(list)
    for e in events:
        by[e["entity_id"]].append(e)
    return by


def assigned(events):
    # Every directly adjacent pair of observations that the given pass has joined.
    return {tuple(sorted([a["event_id"],b["event_id"]])) for group in groups(events).values()
            for a,b in zip(group,group[1:])}


def agree(events,links):
    # Remove disputed links while preserving every observation and its original time.
    out=[]
    for group in groups(events).values():
        key=None
        prev=None
        for item in group:
            if prev is None or tuple(sorted([item["event_id"],prev])) not in links:
                key="track."+item["event_id"]
            out.append(dict(item,entity_id=key))
            prev=item["event_id"]
    return sorted(out,key=lambda e:e["event_id"])


def passes(samples,outputs):
    forwards,a,issues=convert(samples,outputs,"features")
    if issues or any(e.get("parent_id") for e in forwards):
        raise ValueError("detector-only nodes required")
    reverse_samples=[dict(r,t_ms=samples[-1]["t_ms"]-r["t_ms"]) for r in samples]
    backwards,b,issues=convert(reverse_samples,outputs,"features")
    # Reverse the time axis only for association. Copy all observation fields from
    # the chronological pass, especially the validity end on the original clock.
    original={r["event_id"]:r for r in forwards}
    backwards=[dict(original[r["event_id"]],entity_id=r["entity_id"]) for r in backwards]
    if issues or sorted(e["event_id"] for e in forwards)!=sorted(e["event_id"] for e in backwards):
        raise ValueError("different observations")
    fwd,rev=assigned(forwards),assigned(backwards)
    both=fwd&rev
    together=agree(forwards,both)
    if assigned(together)!=both:
        raise ValueError("bad chain intersection")
    result=dict(forward_edges=len(fwd),backward_edges=len(rev),joint=len(both),
                only_forward=sorted(fwd-rev),only_backward=sorted(rev-fwd))
    return dict(forward=forwards,backward=backwards,mutual=together),dict(forward=a,backward=b),result


def triggers(source,events):
    table=defaultdict(list)
    for batch in groups(events).values():
        if len(batch)==1:
            e=batch[0]
            table[e["frame_id"]].append(dict(event=e["event_id"],reason="singleton",name=e["features"]["name"]))
    # DINO label-only observations have no read IDs or text to trigger an OCR conflict.
    return dict(table)


def query_stats(rows,events,qs,sampling):
    chosen=groups(events)
    freq=Counter(len(v) for v in chosen.values())
    index=index_frames(rows,events,condition=sampling)
    vals=[answer(index,q,4) for q in qs]
    matches=[a for a in vals if a["ranked"]]
    unique_boxes=[g for g in chosen.values() if g[0]["features"]["name"]=="箱"]
    clock={f["frame_id"]:f["t_ms"] for f in rows}
    obs=[e for g in unique_boxes for e in g]
    result=dict(frames=len(rows),events=len(events),tracks=len(chosen),singleton=freq[1],
               box_tracks=len(unique_boxes),box_frames=len({e["frame_id"] for e in obs}),box_events=len(obs),
               last_box_ms=max((clock[e["frame_id"]] for e in obs),default=None),
               n=len(vals),returned=len(matches),states=Counter(a["state"] for a in vals),
               returned_ids=[a["query_id"] for a in matches],index_id=index["index_id"])
    return result,vals


def preserve(path,data):
    if path.exists():
        if read(path)!=data:
            raise ValueError("changed report "+str(path))
    else:
        write(path,data)


def main(stem,full):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",stem):
        raise ValueError("name")
    dest=HERE/".local/temporal"/stem
    dest.mkdir(exist_ok=True,parents=True)
    clip,rows=frozen()
    refs={r["frame_id"]:r for r in rows}
    qs=[q for q in lines(HERE/"queries/ego.jsonl") if q["segment"]==CLIP]
    if len(qs)!=10 or any(q["at_ms"]!=rows[-1]["t_ms"] for q in qs):
        raise ValueError("only retrospective last-frame queries")
    meta=dict(scope="Structural diagnostics. No physical identification, quantity or location scoring.",
        method="Bind observations one-to-one at overlap 0.5, within 1500ms. Reverse is retrospective only.",
        sha256={p.name:sha(p) for p in [Path(__file__),INDEX,HERE/"queries/ego.jsonl",
            *(HERE/(f+".py") for f in ["history","bridge","frames","complement"])]},
        clip=CLIP,full=full,conditions={},triggers={},details={})
    for mode in METHODS:
        pred=load_run(ORIGINAL,mode,refs)
        if set(pred)!={r["frame_id"] for r in rows if "K2" in r["selected"]}:
            raise ValueError("expected K2")
        k2=[f for f in rows if f["frame_id"] in pred]
        trig=triggers(k2,convert(k2,pred,"features")[0])
        copy=[dict(r) for r in rows]
        select(copy,clip,trig)
        extra=[r["frame_id"] for r in copy if "K2_extra" in r["selected"]]
        meta["triggers"][mode]=dict(singleton_frames=len(trig),extra=len(extra),
            text_checks="unsupported",unique_events=sum(len(t) for t in trig.values()))
        preserve(dest/(mode+"-triggers.json"),dict(triggers=trig,extra=extra))
        if full:
            supplement=load_run(GAP,mode,refs)
            if set(pred)&set(supplement) or set(pred)|set(supplement)!=set(refs):
                raise ValueError("unmatched frame partition")
            pred.update(supplement)
        for sampling in ["K0","K1","K2","K4"]+(["K1_equal","K2_plus","K3"] if full else []):
            if sampling=="K2_plus":
                samples=[dict(r,selected=r["selected"]+[sampling]) for r in copy
                         if set(r["selected"])&{"K2","K2_extra"}]
            else:
                samples=[f for f in rows if sampling in f["selected"]]
            sub={r["frame_id"]:pred[r["frame_id"]] for r in samples}
            if any(r["clip_id"]!=CLIP for r in samples):
                raise ValueError("mixed clips")
            if sampling=="K4":
                # Feed each shuffled frame independently so convert cannot use a neighbor.
                shuffle=sorted(samples,key=lambda r:r["k4_order"])
                events=[e for r in shuffle for e in convert([r],sub,"independent")[0]]
                variants=dict(independent=events)
                pairs,changes={},{}
            else:
                variants,pairs,changes=passes(samples,sub)
            label=mode+"-"+sampling
            packet=dict(links=pairs,comparisons=changes,frames=[r["frame_id"] for r in samples],
                        answers={},events=variants)
            detail={}
            for direction,events in variants.items():
                counts=Counter(e["entity_id"] for e in events)
                for min_obs in ([1] if sampling=="K4" else [1,2]):
                    keep=[e for e in events if counts[e["entity_id"]]>=min_obs]
                    name=direction+str(min_obs)
                    detail[name],packet["answers"][name]=query_stats(samples,keep,qs,sampling)
            meta["conditions"][label]=dict(variants=detail,links={k:v for k,v in changes.items() if isinstance(v,int)})
            path=dest/(label+".json")
            preserve(path,packet)
            meta["details"][label]=sha(path)
            print(label,[(k,v["tracks"],v["singleton"],v["box_tracks"],v["returned"])
                         for k,v in detail.items() if k not in ("backward1","backward2","mutual2")])
    preserve(HERE/"measurements"/(stem+".json"),meta)
    print(meta["triggers"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--full",action="store_true")
    args=p.parse_args()
    main(args.run,args.full)
