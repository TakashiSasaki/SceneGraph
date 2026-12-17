"""Existing 3D and TUM scoring procedures exposed at intermediate points of the same chain."""
from collections import Counter,defaultdict
from tempfile import TemporaryDirectory
from pathlib import Path
import gzip
from replay import HERE,EXP,require,lines,digest,render,variants,sha,read,stream_rows,render_names,run_name
from observations import BASELINE,SINGLE,contrasts
import bridge
import measure


def compressed(rows):
    return gzip.compress(lines(rows),mtime=0)


def paired_sets(a,b):
    return dict(both=len(a&b),gained=sorted(b-a),lost=sorted(a-b))


def state_summary(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["condition"]].append(r)
    result = {}
    for c,g in groups.items():
        require(len(g)==6 and len({r["id"] for r in g})==6,"missing photo "+c)
        result[c] = dict(method=g[0]["method"],level=g[0]["level"],outcomes=Counter(r["outcome"] for r in g),
            empty_ok=sum(not r["nodes"] and r["outcome"]=="ok" for r in g),
            excluded_partial=sum(r.get("partial_nodes",0) for r in g),
            nodes=sum(len(r["nodes"]) for r in g),edges=sum(len(r["edges"]) for r in g),
            with_text=sum(bool(n.get("text","").strip()) for r in g for n in r["nodes"]),
            partial_text=sum(bool(n.get("partial")) for r in g for n in r["nodes"]))
    return result


def render_score(rows,proof):
    frames,specs = render.catalog()
    units = {i:render.sample(frames[i],specs[i]) for i in sorted({r["id"] for r in rows})}
    require(len(units)==6,"r22 frame count")
    original = {}
    variant_proof = {}
    if any(r["run_id"] in (run_name("render","Q"),run_name("render","G")) for r in rows):
        with render_names() as names:
            baseline,original = variants.evaluate("staged",names)
        require(len(baseline["selected"])==72 and all(not z["pending"] for z in baseline["status"].values()),
                "incomplete staged variant report")
        variant_proof = {k:baseline[k] for k in ("runs","config","selected","recipe","receipts")}
        original = {r["task_id"]:r for g in original.values() for r in g}
    text,graphs = defaultdict(Counter),defaultdict(list)
    details = []
    for row in rows:
        c = row["condition"]
        unit = units[row["id"]]
        require(all(row[k]==v for k,v in unit["source"].items() if k!="path"),"render source mismatch")
        if row["level"]=="reading":
            counts,regions = variants.readings(unit,row)
            text[c].update(counts)
            result = dict(outcome=row["outcome"],regions=regions)
            if original:
                require(original[row["task_id"]]["text_regions"]==regions,"reading drift")
        elif original and row["level"]=="final":
            result = original[row["task_id"]]
            require(result["outcome"]==row["outcome"] and result["source_ref"]==row["source_ref"]
                    and result["run"]==row["run_id"],"different final prediction")
        else:
            result = variants.score(unit,row)
        # The final staged graphs come from the independent variant scorer, not the branch above.
        if row["level"]!="reading":
            graphs[c].append(result)
        result.update(meta=unit["meta"],condition=c,run=row["run_id"],source_ref=row["source_ref"],task=row["task_id"])
        details.append(result)
    summary = {k:render.summarize(v) for k,v in graphs.items()}
    if original:
        require(set(baseline["results"])=={r["condition"] for r in rows if r["level"]=="final"}
                and all(v==summary.get(k) for k,v in baseline["results"].items())
                and baseline["reading"]==text,"different final summary")
    evidence = {}
    for name,methods in (("pilot-q-g-d-v1",BASELINE),("extended-r22-v1",[SINGLE])):
        path = EXP/"render3d_eval/reports"/name/"summary.json"
        old = read(path)
        for c in methods:
            require(summary[c]==old["results"][c],"prior render score drift "+c)
            for frame in graphs[c]:
                tid = frame["task"]
                require(proof[tid]==old["selected"][tid],"changed pilot artifact "+tid)
        evidence[name] = sha(path)
    changes = {}
    for left,right in contrasts("render"):
        if not {left,right}<=set(graphs):
            continue
        target = render.paired({left:graphs[left],right:graphs[right]})[left+"/"+right]
        for metric in ("prediction","name_correct","code_correct","edge_correct"):
            sets = []
            for before,after in ((left,right),(right,left)):
                ids = {f["meta"]["id"]+"/"+item["truth_id"] for f,g in zip(graphs[before],graphs[after],strict=True)
                       if f["ready"] and g["ready"] for item in f["details"] if item.get(metric)}
                sets.append(ids)
            target[metric+"_ids"] = paired_sets(*sets)
        changes[left+" -> "+right] = target
    results = {}
    for c,v in summary.items():
        # The generic renderer assumes every non-R2 record emits edges. Pools have no such capability.
        g = next(r for r in rows if r["condition"]==c)
        if g["level"]=="before_check":
            v["capabilities"]["direct_relationship"] = False
            if g["method"]=="vlm_dino":
                v["capabilities"]["linked_code"] = False
        results[c] = v
    return dict(groups=results,readings=text,comparisons=changes,baselines=evidence,variants=variant_proof,
                references={k:dict(image=v["source"]["sha256"],receipt=v["receipt_sha256"],
                                   mask=v["mask_sha256"]) for k,v in units.items()}),{"visible.jsonl.gz":compressed(details)}


def tum_score(rows):
    records = [r for r in rows if r["level"]!="reading"]
    tmp = HERE/".local"
    tmp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tmp) as folder:
        root = Path(folder)
        p,idx,out = root/"predictions.jsonl",root/"idx",root/"search"
        p.write_bytes(lines(records))
        bridge.build(p,idx,"features","K2")
        bridge.ask(idx,out)
        raw = measure.boxes(idx,out,root/"measurement")
        indexed = read(idx/"indexes.json")["groups"]
        retrieve = read(out/"retrieval.json")["by_partition"]
        details = []
        by_query = defaultdict(dict)
        for batch in retrieve:
            c,level = batch["condition"],batch["level"]
            for value in stream_rows(out/batch["path"]):
                require(value["query_id"] not in by_query[c,level] and
                        all(e["t_ms"]<=value["at_ms"] for h in value["ranked"] for e in h["links"]),
                        "duplicate or future evidence")
                by_query[c,level][value["query_id"]] = value
                details.append(dict(value,condition=c,clip_id=batch["segment"]))
        groups = {}
        for key,val in raw.items():
            dataset,c = key.split("/")
            parts = [r for r in indexed if r["condition"]==c]
            require(dataset=="tum" and len(parts)==6 and
                    all(len(by_query[c,i])==60 for i in range(1,5)),"missing TUM questions")
            groups[c] = dict(expected=6,received=val["requested_frames"],valid=val["valid_frames"],
                             events=val["events"],tracks=sum(r["tracks"] for r in parts),search=val["search"],
                             outcomes=sum((Counter(r["outcomes"]) for r in parts),Counter()))
        old = EXP/"measurements/tum-pilot-v1-full.json"
        ref = read(old)
        for c in BASELINE:
            require(groups[c]==ref["summary"][c],"prior TUM score drift "+c)
        changes = {}
        for a,b in contrasts("tum"):
            if not {a,b}<=set(groups):
                continue
            comparison = {}
            shared = set.intersection(*({r["clip_id"] for r in records if r["condition"]==c and r["outcome"]=="ok"}
                                        for c in (a,b)))
            for level in range(1,5):
                select = [by_query[c,level] for c in (a,b)]
                require(select[0].keys()==select[1].keys(),"query pairing drift")
                keep = {d["query_id"] for d in details if d["clip_id"] in shared and d["condition"]==a}
                one = {}
                for metric in ("candidate","parent_path"):
                    sets = [{k for k,v in chosen.items() if v["ranked"] and
                             (metric=="candidate" or v["ranked"][0].get("path"))} for chosen in select]
                    one[metric] = dict(all_queries=paired_sets(*sets),
                                       common_success=paired_sets(*(s&keep for s in sets)))
                comparison["I"+str(level)] = one
            changes[a+" -> "+b] = dict(shared_clips=sorted(shared),changes=comparison)
        return dict(groups=groups,comparisons=changes,baseline=sha(old),
                    questions=sha(EXP/"queries/tum.jsonl"),note="Candidate availability only. No location truth."),{
                    "answers.jsonl.gz":compressed(details),"partitions.jsonl":lines(indexed)}
