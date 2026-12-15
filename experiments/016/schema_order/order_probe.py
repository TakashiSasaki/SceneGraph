"""Inspect raw JSON order, including complete elements in a truncated array."""
from collections import Counter
import json
import sys

from order_transport import (ARMS, EXP, PARENT, RUN, digest, lines, normalized, packed, read,
                             rec, require, serialized, sha, original)


def prefix(text):
    """Decode complete array elements in order. Never complete or repair a partial JSON document."""
    decoder = json.JSONDecoder()
    keys, arrays = [], {}
    def space(i):
        while i < len(text) and text[i].isspace():
            i += 1
        return i
    def at(i, symbol):
        return i < len(text) and text[i] == symbol
    i = space(0)
    if not at(i, "{"):
        return keys,arrays
    try:
        i = space(i+1)
        while not at(i,"}"):
            key,i = decoder.raw_decode(text,i)
            i = space(i)
            if not isinstance(key,str) or not at(i,":"):
                break
            keys.append(key)
            i = space(i+1)
            if at(i,"["):
                values = arrays.setdefault(key,[])
                i = space(i+1)
                while not at(i,"]"):
                    item,i = decoder.raw_decode(text,i)
                    values.append(item)
                    i = space(i)
                    if not at(i,","):
                        break
                    i = space(i+1)
                if not at(i,"]"):
                    break
                i = space(i+1)
            else:
                _,i = decoder.raw_decode(text,i)
                i = space(i)
            if not at(i,","):
                break
            i = space(i+1)
    except json.JSONDecodeError:
        pass
    return keys,arrays


def probe(text, model, schema):
    keys, arrays = prefix(text)
    nodes = arrays.get("nodes",[])
    edges = arrays.get("edges",[]) + arrays.get("relations",[])
    triples,ids,valid,boxes = [],[],[],[]
    for e in edges:
        if isinstance(e,dict):
            triple = tuple(e.get(k) for k in original.EDGE)
            if all(isinstance(v,str) for v in triple):
                triples.append(triple)
    for n in nodes:
        if isinstance(n,dict) and isinstance(n.get("id"),str):
            ids.append(n["id"])
        try:
            decoded = rec.decode(model,dict(nodes=[n],edges=[]))["nodes"][0]
        except (TypeError,IndexError,ValueError,KeyError,AttributeError):
            continue
        valid.append(decoded["id"])
        boxes.append(tuple(decoded["bbox"]))
    ordered = {}
    for key,items in arrays.items():
        orders = Counter(tuple(o) for o in items if isinstance(o,dict))
        ordered[key] = [dict(fields=list(order),count=n,expected=list(order)==schema["fields"].get(key))
                        for order,n in orders.items()]
    peak = lambda xs:max(Counter(xs).values(),default=0)
    self_edges = [e for e in triples if e[0]==e[2]]
    return dict(characters=len(text), root=keys, first=keys[0] if keys else None,
                first_matches=(keys[0]==schema["root"][0] if keys else None),
                root_matches=(keys==schema["root"] if len(keys)==len(schema["root"]) else None),
                fields=ordered, complete_nodes=len(nodes), complete_edges=len(edges), triples=len(triples),
                self_count=len(self_edges), peak_edge=peak(triples), peak_self_edge=peak(self_edges),
                repeated_edges=len(triples)-len(set(triples)), peak_node_id=peak(ids),
                duplicate_ids=len(ids)-len(set(ids)), invalid_nodes=len(nodes)-len(valid),
                valid_raw_nodes=len(valid), distinct_valid_ids=len(set(valid)), peak_box=peak(boxes),
                repeated_boxes=len(boxes)-len(set(boxes)))


def inspect(src, tid, info, model, frame, expected_req):
    row = src.row(tid)
    req,out,ref,seconds = src.evidence(tid)
    task = src.tasks[tid]
    require(req == expected_req and src.sources[row["id"]] == frame and not task["parent_task_ids"]
            and task["input_artifact_ids"] == [frame["sha256"]]
            and row["id"] == frame["id"] and row["sha256"] == frame["sha256"], "trial scope "+tid)
    parent = (src.folder/ref).parent
    require(out.get("payload_sha256") == info["canonical_sha256"] and out.get("response_sha256")
            and sha(parent/"response.bin") == out["response_sha256"], "missing transport evidence "+tid)
    if info["arm"] != "baseline":
        require(task["state"]=="finished" and task.get("cacheable") is False, "unexpected reuse "+tid)
        raw = src.raw(row["id"])
        expected = serialized(original.canonical_payload(req,raw),info["arm"])
        actual = (parent/"wire.bin").read_bytes()
        require(actual==expected and digest(actual)==info["wire_sha256"] and
                digest(json.loads(actual))==info["canonical_sha256"] and
                out["wire"] == read(parent/"wire.json") == dict(info,prepared_body_sha256=digest(actual)),
                "sent payload mismatch "+tid)
    text,finish,tokens = "",None,None
    if out["http_status"]==200:
        body = read(parent/"response.bin")
        choice = body["choices"][0]
        text,finish = choice["message"]["content"],choice["finish_reason"]
        tokens = (body.get("usage") or {}).get("completion_tokens")
        require(out["text"] == text and finish == out["finish_reason"] and out.get("usage") == body.get("usage"),
                "response metadata changed "+tid)
        require((finish!="stop") == (row["outcome"]=="truncated"), "termination mismatch "+tid)
    if row["outcome"]=="ok":
        require(finish=="stop" and out["data"] == json.loads(text), "unconfirmed data "+tid)
        dec = normalized(model,out["data"],info["arm"])
        require(all(dec[k] == out[k] for k in dec), "decode drift "+tid)
    else:
        require(not row["nodes"] and not row["edges"], "failure leaked into geometry "+tid)
    return dict(condition="R1-"+model+"-"+info["arm"], model=model, arm=info["arm"],
                run=src.name, task_id=tid, source_ref=ref, id=row["id"], sha256=row["sha256"],
                outcome=row["outcome"], tokens=tokens, finish_reason=finish, seconds=seconds,
                request_sha256=task["request_sha256"], response_sha256=out["response_sha256"],
                output_sha256=sha(src.folder/ref), transport=info, probe=probe(text,model,info["layout"]),
                nodes=row["nodes"], edges=row["edges"], issues=len(out.get("issues",[])))


def audit(config, plans, src, tickets, trial):
    require(trial.fp==digest(config) and set(trial.pred)==set(trial.tasks)=={p["task_id"] for p in plans},
            "need all 18 completed trials")
    frames = {r["id"]:r for r in config["sources"]}
    results = []
    for ticket in tickets:
        tid = ticket["task_id"]
        m = tid.split("/")[0][-1]
        f = frames[tid.split("/")[1]]
        spec = rec.graph_request(m,src.raw(f["id"]))
        results.append(inspect(src,tid,ticket["transport"],m,f,spec))
    for p in plans:
        spec = p["request"]
        results.append(inspect(trial,p["task_id"],spec["transport"],spec["model"],frames[p["id"]],spec))
    require(len(results)==len({(r["id"],r["model"],r["arm"]) for r in results})==24, "missing cells")
    src.check_pin()
    trial.check_pin()
    payload = lines(results)
    seal = dict(parent=PARENT, run=RUN, parent_tasks=digest(tickets), config=digest(config),
                trial_files=trial.pin, results=digest(payload), count=len(results))
    return results,{"responses.jsonl":payload, "audit.json":packed(seal)+b"\n"}


def summarize(batch, geometry):
    probes = [r["probe"] for r in batch]
    fields = [v for x in probes for rows in x["fields"].values() for v in rows]
    return dict(outcomes=dict(Counter(r["outcome"] for r in batch)),
                first=dict(Counter(x["first"] or "other" for x in probes)),
                first_matches=sum(x["first_matches"] is True for x in probes),
                first_unavailable=sum(x["first_matches"] is None for x in probes),
                field_disagreements=sum(v["count"] for v in fields if not v["expected"]),
                self_count=sum(x["self_count"] for x in probes),peak_edge=max(x["peak_edge"] for x in probes),
                repeated_edges=sum(x["repeated_edges"] for x in probes),
                valid_raw_nodes=sum(x["valid_raw_nodes"] for x in probes),
                valid_nodes=sum(len(r["nodes"]) for r in batch), edges=sum(len(r["edges"]) for r in batch),
                empty_success=sum(r["outcome"]=="ok" and not r["nodes"] for r in batch),
                tokens=sum(r["tokens"] or 0 for r in batch),
                missing_tokens=sum(r["tokens"] is None for r in batch), geometry=geometry)


def paired(cells, detail):
    """Compare within frame, keeping failures in the visible-object denominator."""
    index = {(r["model"],r["arm"],r["frame"]):r for r in cells}
    hits = {}
    for d in detail:
        key = d["condition"],d["frame_id"].replace(":","_")
        if d["status"] == "matched":
            hits.setdefault(key,set()).add(d["object_id"])
    rows = []
    for (model,arm,frame),trial in index.items():
        if arm == "baseline":
            continue
        base = index[model,"baseline",frame]
        before, after = [hits.get((f"R1-{model}-{a}",frame),set()) for a in ("baseline",arm)]
        require(len(before)==base["matched"] and len(after)==trial["matched"]
                and base["visible"]==trial["visible"],"paired counts")
        rows.append(dict(model=model,frame=frame,arm=arm,baseline=base["outcome"],trial=trial["outcome"],
                         both_ok=base["outcome"]==trial["outcome"]=="ok",visible=trial["visible"],
                         first_before=base["first"],first_after=trial["first"],
                         delta={k:trial[k]-base[k] for k in ("self_edges","repeated_edges","valid_nodes",
                                                           "matched","kind_hit","unassigned")},
                         gained=sorted(after-before),lost=sorted(before-after)))
    require(len(rows)==18, "unpaired trials")
    return rows


def score(results, seal):
    # Load independent masks only after the audit file and all 24 records have been verified.
    require(digest(lines(results))==seal["results"] and seal["count"]==len(results)==24, "wrong sealed rows")
    sys.path.insert(0,str(EXP/"household_eval"))
    from survey_reference import load,TRUTH
    import survey_score as grading
    samples,_ = load()
    refs = {x["id"]:x for x in samples}
    totals,detail,cells = {},[],[]
    for m in "QG":
        for arm in ("baseline",*ARMS):
            batch = [r for r in results if r["model"]==m and r["arm"]==arm]
            require(len(batch)==len({r["id"] for r in batch})==3, "wrong batch")
            group = []
            for r in batch:
                sample = refs[r["id"]]
                require(r["sha256"] == sample["sha256"], "wrong RGB")
                items = grading.score(sample,r,[])
                group.extend(items)
                g = grading.summarize(items)
                p = r["probe"]
                cells.append(dict(model=m, frame=r["id"], arm=arm, outcome=r["outcome"],
                                  sent=r["transport"]["layout"]["root"][0], first=p["first"],
                                  tokens=r["tokens"], complete_edges=p["complete_edges"], self_edges=p["self_count"],
                                  peak_edge=p["peak_edge"], repeated_edges=p["repeated_edges"],
                                  valid_raw_nodes=p["valid_raw_nodes"], valid_nodes=len(r["nodes"]),
                                  edges=len(r["edges"]), visible=g["visible"], eligible=g["eligible"],
                                  matched=g["matched"], kind_hit=g["kind_hit"], unassigned=g["unassigned"]))
            detail.extend(group)
            totals[m+"/"+arm] = summarize(batch,grading.summarize(group))
    header = list(cells[0])
    text = ["\t".join(header)] + ["\t".join(str(c[k]) if c[k] is not None else "-" for k in header) for c in cells]
    return {"summary.json":packed(dict(audit=digest(seal),truth=sha(TRUTH),totals=totals,
                                      paired=paired(cells,detail)))+b"\n",
            "cases.tsv":("\n".join(text)+"\n").encode(), "objects.jsonl":lines(detail)}
