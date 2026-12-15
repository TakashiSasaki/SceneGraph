"""Replay label/coordinate filters for one image, without access to inventory records."""
from collections import Counter
from unittest.mock import patch
from run_dense import ARMS,LABELS,QUERIES,record,d,boundary,require


def reduce_photo(row,results,states):
    ident = row["id"]
    views,trace = {},[]
    for mode,words in QUERIES.items():
        tasks = [record.tid(mode,ident,i) for i in range(len(words))]
        require(set(tasks)<=states.keys(),"missing detector results")
        failed = {tid:states[tid] for tid in tasks if states[tid]!="ok"}
        if failed:
            for method,arm in ARMS.items():
                if mode==arm["mode"]:
                    views[method] = dict(status="upstream_failed",failed=failed,nodes=[])
            continue
        predictions = [results[t] for t in tasks]
        for q,p in zip(words,predictions,strict=True):
            require((p["query"],p["image_sha256"],p["width"],p["height"],p["min_box_threshold"])==
                    (q,row["sha256"],row["width"],row["height"],.2),"foreign detector output")
        labels = LABELS if mode=="single" else (None,)
        filters,corrected = {},{}
        for method,arm in ARMS.items():
            if arm["mode"]!=mode:
                continue
            key = arm["threshold"],arm["nms"]
            if key not in filters:
                with patch.object(d,"CLASSES",LABELS):
                    value = d.select(predictions,labels,box=key[0],text=.25,nms=key[1],cap=None)
                filters[key] = value
                trace.append(dict(id=ident,mode=mode,threshold=key[0],nms=key[1],tasks=tasks,
                                  proposals=value["trace"]))
            raw = filters[key]
            boundary_key = key+(arm["boundary"],)
            if boundary_key not in corrected:
                changes = []
                sequence = boundary.clean(raw,mode,(row["width"],row["height"]),
                                          arm["boundary"],ident,changes)
                corrected[boundary_key] = sequence,changes
            seq,changes = corrected[boundary_key]
            out = boundary.rescore(seq,arm["cap"])
            if arm["boundary"]=="original" and arm["cap"] is None:
                boundary.check_original(out,raw)
            rank = {x["id"]:x["source"] for x in seq["trace"] if "id" in x}
            nodes = [dict(n,source=rank[n["id"]]) for n in out["nodes"]]
            reasons = Counter(x["state"] for x in raw["trace"])
            views[method] = dict(out,nodes=nodes,changes=changes,
                removed_by_cap=max(0,out["before_cap"]-arm["cap"]) if arm["cap"] is not None else 0,
                ambiguous=reasons["ambiguous_or_unknown"],suppressed=reasons["nms"])
    require(views.keys()==ARMS.keys(),"incomplete reduction")
    return views,trace
