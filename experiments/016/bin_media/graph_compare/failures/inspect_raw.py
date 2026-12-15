"""Inspect the selected C and R1 calls without opening the writable graph journal."""
from collections import Counter, defaultdict
from itertools import groupby
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
GRAPH = HERE.parent
EXP = GRAPH.parent.parent
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.path[:0] = [str(GRAPH), str(EXP/"schema_order")]
import trial as t
from trial import digest, lines, need, read, sha
from trace_graph import validate_call
from counts import derive
import order_probe
import order_transport

CODES = ("C-Q", "C-G", "R1-Q", "R1-G")
PRIOR = {
    "schema_order/reports": ("audit.json", "results", 24),
    "schema_order/remaining": ("seal.json", "data", 126),
    "photo_order/reports": ("audit.json", "observed", 84),
}


def node_facts(model, nodes):
    """Inspect each *complete* item independently. Nothing is repaired or submitted for scoring."""
    seen, boxes, info = set(), set(), []
    for pos, node in enumerate(nodes, 1):
        ident = node["id"]
        raw = node["bbox"]
        issues = []
        if ident in seen:
            issues.append("duplicate_id")
        if not node["label"].strip():
            issues.append("blank_label")
        if node["kind"] not in t.r.KINDS:
            issues.append("kind")
        if ident not in t.r.NAMES:
            issues.append("id")
        if len(raw) != 4 or not all(type(x) is int and 0 <= x <= 1000 for x in raw):
            issues.append("bbox_values")
        else:
            x, y, r, b = raw if model == "Q" else (raw[1],raw[0],raw[3],raw[2])
            if x >= r or y >= b:
                issues.append("degenerate")
        info.append(dict(pos=pos,id=ident,raw_box=raw,issues=issues,
                         same_box=tuple(raw) in boxes,ordered=ident == "n"+str(pos)))
        seen.add(ident)
        boxes.add(tuple(raw))
    return info


def edge_facts(edges):
    triples = [(e["subject_id"], e["predicate"], e["object_id"]) for e in edges]
    names = t.r.NAMES
    chain = [(s,o) for s,_,o in triples[:len(names)]]
    state = "other"
    if chain == list(zip(names,names)):
        state = "self"
    elif chain == list(zip(names[1:]+names[-1:],names)):
        state = "chain"
    tail = 0
    for triple in reversed(triples):
        if triple != (names[-1], "on", names[-1]):
            break
        tail += 1
    return dict(pattern=state,tail96=tail,
                longest_run=max((len(list(group)) for _,group in groupby(triples)),default=0),
                predicates=Counter(p for s,p,o in triples),
                first_edge=triples[0] if triples else None,last_edge=triples[-1] if triples else None)


def inspect_graph(model, text, schema, outcome, arm, error=None):
    keys, arrays = order_probe.prefix(text)
    nodes = arrays.get("nodes", [])
    edges = arrays.get("edges", []) + arrays.get("relations", [])
    stats = order_probe.probe(text, model, schema)
    info = node_facts(model, nodes)
    ids = {n["id"] for n in nodes}
    non_local = sum(not {e["object_id"],e["subject_id"]} <= ids for e in edges)
    flags = Counter(k for n in info for k in n["issues"])
    need(flags["duplicate_id"] == stats["duplicate_ids"] and
         sum(bool(set(n["issues"])-{"duplicate_id"}) for n in info) == stats["invalid_nodes"],
         "node diagnosis disagrees with recognition.decode")
    # Missing targets in a cut-off JSON cannot be distinguished from not-yet-written objects.
    status = dict(raw=stats,detail=info,flags=flags,sequence_set=ids == set(t.r.NAMES[:len(nodes)]),
                  sequence_order=all(n["ordered"] for n in info),same_box=sum(n["same_box"] for n in info),
                  missing_edges=non_local if outcome!="truncated" else None,
                  first_bad=next((n["pos"] for n in info if n["issues"]),None),
                  **edge_facts(edges))
    need(outcome in ("ok","invalid","truncated"), "unexpected completion")
    if outcome == "truncated":
        return status
    # Verify both the success path and the actual exception of a completed response.
    parsed = json.loads(text)
    need(keys == list(parsed) and arrays == parsed,"prefix does not reproduce full JSON")
    try:
        decoded = order_transport.normalized(model,parsed,arm)
    except (ValueError,KeyError,IndexError,AttributeError,TypeError) as exc:
        need(outcome == "invalid" and str(exc) == error and bool(flags),
             "different reason for malformed graph")
    else:
        need(outcome == "ok" and not flags and not error,"invalid graph unexpectedly accepted")
        status["decoded"] = decoded
    return status


def raw_body(path, out, outcome):
    body = read(path)
    choice, usage = body["choices"][0], body["usage"]
    need(out["http_status"] == 200 and usage == out["usage"] and choice["message"]["content"] == out["text"]
         and choice["finish_reason"] == out["finish_reason"] and
         (outcome == "truncated") == (choice["finish_reason"] != "stop") and
         out.get("_outcome","ok") == outcome, "raw completion metadata")
    return usage


def projection(arc, wanted):
    """Pin only this slice. Verification tasks may be appended independently."""
    attempts = defaultdict(list)
    for event in arc.rows("attempts"):
        if event["task_id"] in wanted:
            attempts[event["task_id"]].append(event)
    pinned = {}
    for tid in sorted(wanted):
        task = arc.tasks[tid]
        need(task["state"] == "finished" and tid in arc.pred and task["cacheable"] is False
             and "reused_from" not in task,"both C and R1 exports must be complete: "+tid)
        logs = attempts[tid]
        need(logs and len(logs)%2 == 0 and logs[-1]["attempt_id"] == task["selected_attempt_id"],
             "missing selected attempt")
        for start, end in zip(logs[::2],logs[1::2],strict=True):
            need(start["event"] == "start" and end["event"] == "end"
                 and start["attempt_id"] == end["attempt_id"]
                 and start["request_sha256"] == end["request_sha256"] == task["request_sha256"],
                 "unpaired attempts")
        pinned[tid] = dict(task=task,events=logs,artifacts=[arc.art[k] for k in task["output_artifact_ids"]],
                           prediction=arc.pred[tid])
    return digest(pinned)


def current():
    cfg = read(GRAPH/"plan.json")
    arc = t.Archive(t.DEST)
    need(arc.cfg == cfg and arc.name == cfg["run"] == t.RUN and cfg["split"] == "development"
         and cfg["planned"] == sha(GRAPH/"tasks.jsonl") and len(arc.sources) == 30, "plan mismatch")
    for path, checksum in cfg["code"].items():
        need(sha(t.ROOT/path)==checksum,"source changed "+path)
    tickets = {p["task_id"]:p for p in map(json.loads,(GRAPH/"tasks.jsonl").read_bytes().splitlines())
               if p["condition_id"] in CODES}
    need(set(tickets) == {c+"/"+i for c in CODES for i in arc.sources}, "task coverage")
    pin = projection(arc,tickets)
    rows = []
    for ident in sorted(arc.sources):
        raw = arc.raw(ident)
        for c in CODES:
            tid = c+"/"+ident
            ticket, task = tickets[tid], arc.tasks[tid]
            row = arc.row(tid)
            req,out,ref,seconds = arc.evidence(tid)
            status = row["outcome"]
            need(not row["imported"] and not row["text"] and ticket["action"]=="query"
                 and all(task[k]==v for k,v in t.task(arc.sources[ident],c,None).items())
                 and req == t.make(c,raw,{})[0] and digest(req)==ticket["request"],"source mismatch "+tid)
            details = validate_call(arc,row,raw,req,out,ref,c[-1])
            path = arc.folder/ref
            usage = raw_body(path.with_name("response.bin"),out,status)
            need(details["payload_sha256"]==ticket["canonical"],"unplanned payload")
            info = dict(id=ident,condition=c,outcome=status,task_id=tid,source_ref=ref,
                        image=arc.sources[ident]["sha256"],output=sha(path),request=task["request_sha256"],
                        sent=out["payload_sha256"],response=out["response_sha256"],
                        selected=task["selected_attempt_id"],utc=task["utc"],seconds=seconds,
                        error=out.get("error"),finish=out["finish_reason"],usage=usage,counts=derive(row))
            if c.startswith("C-"):
                need(status=="ok" and not row["nodes"] and not row["edges"] and
                     row["direct_count"] == out["count"] == t.number(out["data"]),"direct answer")
            else:
                wire = order_probe.original.canonical_payload(req,raw)
                schema = order_transport.layout(wire)
                need(digest(wire)==out["payload_sha256"] and schema["root"]==["edges","nodes"]
                     and row["direct_count"] is None, "baseline payload layout")
                diag = inspect_graph(c[-1],out["text"],schema,status,"baseline",out.get("error"))
                decoded = diag.pop("decoded",{})
                need(all(out[k]==v for k,v in decoded.items()) and
                     (status=="ok" or not row["nodes"] and not row["edges"]), "unverified graph export")
                info.update(diag=diag,kept_nodes=len(row["nodes"]),kept_edges=len(row["edges"]),
                            rejected_edges=len(decoded.get("issues",[])),accepted_edges=row["edges"],
                            accepted_labels={n["id"]:n["label"] for n in row["nodes"]})
            rows.append(info)
    repeat = t.Archive(t.DEST)
    need(repeat.cfg == cfg and projection(repeat,tickets)==pin, "selected slice changed during read")
    need(len(rows)==120 and len({r["selected"] for r in rows})==120,"missing or reused call")
    return rows,dict(run=arc.name,config=arc.fp,projection=pin,rows=digest(lines(rows)),
                     first=min(r["utc"] for r in rows),last=max(r["utc"] for r in rows))


def prior():
    """Reprobe original responses behind the published order experiments; no pooling into bin estimates."""
    seals,rows = {},[]
    for folder,(filename,key,size) in PRIOR.items():
        src = EXP/folder
        blob = (src/"responses.jsonl").read_bytes()
        records = list(map(json.loads,blob.splitlines()))
        need(digest(blob)==read(src/filename)[key] and len(records)==size,"invalid order seal")
        seals[folder] = digest(blob)
        for row in records:
            # Exclude the renamed-key experiment on just three images.
            if row["arm"]=="relations":
                continue
            model,arm,run = row["model"],row["arm"],row["run"]
            need(arm in ("baseline","root","root_and_fields"),"unknown order")
            place = EXP/"runs" if arm=="baseline" else src.parent/".local"
            base = (place/run).resolve()
            file = (base/row["source_ref"]).resolve()
            need(base.parent==place and file.is_relative_to(base/"raw") and file.name=="output.json"
                 and sha(file)==row["output_sha256"] and sha(file.with_name("response.bin"))==row["response_sha256"],
                 "raw order evidence changed")
            reply = read(file)
            out = reply["result"]
            usage = raw_body(file.with_name("response.bin"),out,row["outcome"])
            need(reply["request_sha256"]==row["request_sha256"] and
                 usage["completion_tokens"]==row["tokens"],"different order completion")
            diag = inspect_graph(model,out["text"],row["transport"]["layout"],row["outcome"],arm,out.get("error"))
            decoded = diag.pop("decoded",{})
            need(diag["raw"] == row["probe"] and decoded.get("nodes",[]) == row["nodes"]
                 and decoded.get("edges",[]) == row["edges"],"previous probe failed to reproduce")
            rows.append(dict(source=row.get("group","household"),model=model,arm=arm,id=row["id"],
                             outcome=row["outcome"],diag=diag,kept_nodes=len(row["nodes"]),
                             kept_edges=len(row["edges"]),usage=usage))
    check_prior(rows)
    return rows,seals


def check_prior(rows):
    pairs = defaultdict(set)
    for r in rows:
        pairs[r["source"],r["model"],r["arm"]].add(r["id"])
    need(len(rows)==228 and len(pairs)==18,"missing order conditions")
    for k,size in (("book",8),("rack",6),("household",24)):
        base = pairs[k,"Q","baseline"]
        need(len(base)==size and all(pairs[k,m,a]==base for m in "QG" for a in
             ("baseline","root","root_and_fields")),"different order images")
