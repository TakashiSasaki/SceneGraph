"""Observed calls, cleaned graphs and paired R6 changes in sealed 477 and 482 records."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json

from capture import require, sha
from direct import pack, label_issues
from edge_repetition import output
from refine_checkpoint import EGO, KINDS, SOURCES


def invalid_reasons(result):
    reasons = label_issues(result)
    keys = ("blank_label","duplicate_id","unknown_kind")
    return {**{k:int(bool(reasons[k])) for k in keys},
            "unclassified_invalid":int(not any(reasons.values()))}


def observe(row):
    pred = row["prediction"]
    arm, unit = row["task"]["task_id"].split("/")
    require((pred["condition"], pred["id"]) == (arm, unit) and pred["task_id"] == row["task"]["task_id"],
            "prediction identity")
    files = {a["metadata"]["kind"]:json.loads(a["text"]) for a in row["artifacts"]}
    status = pred["outcome"]
    if "request" not in files:
        require(status == "upstream_failed" and not files, "missing request")
        return dict(status=status)
    req = files["request"]
    if req.get("no_candidates"):
        require(status == "ok" and not pred["nodes"] and not pred["edges"] and "raw" not in files,
                "unexpected empty input")
        return dict(status="no_candidates")
    pool = {r["new_id"]:(r["origin"], r["old_id"]) for r in req["trace"] if r["kept"]}
    require(pool and len(pool) == sum(r["kept"] for r in req["trace"]), "bad pool")
    d = {key for key, val in pool.items() if val[0] == "R2-D"}
    nodes = {r["id"] for r in pred["nodes"]}
    edges = {(e["subject_id"],e["predicate"],e["object_id"]) for e in pred["edges"]}
    require(nodes <= pool.keys() and len(nodes) == len(pred["nodes"]), "candidate mismatch")
    require(len(edges) == len(pred["edges"]) and all(s in nodes and t in nodes and s!=t for s,_,t in edges),
            "invalid retained edge")
    require(status == "ok" or not (nodes or edges), "failed row with output")
    model_in = {k:req[k] for k in ("image_sha256","model","prompt","settings","schema")}
    message = files["raw"]["choices"][0]["message"]["content"]
    reasons = invalid_reasons(files["response"]["result"] or {}) if status=="invalid" else {}
    return dict(status=status, inputs=sha(pack(model_in)), content=sha(message.encode()), reasons=reasons,
                pool=pool, d=d, nodes=nodes, edges=edges)


def d_edges(a):
    return {(s,p,t) for s,p,t in a["edges"] if s in a["d"] or t in a["d"]}


def compare(a, b, r6):
    c = Counter(pairs=1, same_reply=int(a["content"] == b["content"]))
    ok1, ok2 = a["status"] == "ok", b["status"] == "ok"
    c.update(both_ok=int(ok1 and ok2), only_left_ok=int(ok1 and not ok2),
             only_right_ok=int(ok2 and not ok1), neither_ok=int(not ok1 and not ok2))
    if r6:
        require(not a["d"] and a["pool"] == {k:v for k,v in b["pool"].items() if k not in b["d"]},
                "R6 non-DINO candidate identity changed")
    if not (ok1 and ok2):
        return c
    for key in ("nodes", "edges"):
        c["left_"+key] = len(a[key])
        c["right_"+key] = len(b[key])
    if r6:
        dn, de = b["nodes"] & b["d"], d_edges(b)
        c.update(D_in=len(b["d"]), D_nodes=len(dn), D_edges=len(de),
                 frames_D_nodes=int(bool(dn)), frames_D_edges=int(bool(de)))
        for key, added in (("nodes",dn),("edges",de)):
            base, other = a[key], b[key]-added
            c["lost_"+key] = len(base-other)
            c["gained_"+key] = len(other-base)
        lost = a["edges"] - b["edges"]
        existing = {e for e in lost if {e[0],e[2]} <= b["nodes"]}
        to_d = {s for s,_,t in de if t in b["d"]}
        c["lost_endpoint"] = len(lost-existing)
        c["lost_kept_endpoints"] = len(existing)
        c["lost_kept_to_D"] = sum(s in to_d for s,_,_ in existing)
        require(c["left_edges"]-len(lost)+c["gained_edges"]+len(de) == c["right_edges"],
                "edge accounting")
    return c


def shared_frames(changes, fields):
    """Use only the same image when comparing two candidate sets and two judges."""
    grouped = defaultdict(dict)
    for row, metrics in changes:
        key = row["clip"], row["id"]
        m = row["model"]
        require(m not in grouped[key], "duplicate R6 input")
        grouped[key][m] = metrics
    counts = defaultdict(Counter)
    for (clip,_), models in grouped.items():
        if set(models) != {"Q","G"}:
            continue
        both = all(v["both_ok"] for v in models.values())
        if both:
            require(models["Q"]["D_in"] == models["G"]["D_in"],"different DINO pool sizes")
        for m,v in models.items():
            for subset in (clip,"TOTAL"):
                c = counts[subset,m]
                c["observed"] += 1
                c["own_pair_ok"] += v["both_ok"]
                if both:
                    c["four_ok"] += 1
                    c.update({k:v[k] for k in fields})
    return [dict(clip=clip,model=m,observed=c["observed"],own_pair_ok=c["own_pair_ok"],four_ok=c["four_ok"],
                 **{k:c[k] if c["four_ok"] else "-" for k in fields})
            for (clip,m),c in sorted(counts.items())]


def table(write=False, source=EGO):
    folder = source.refinement
    prefix = "" if source.number==477 else "box-gap-"
    with (folder/"merged.tsv").open(encoding="utf-8",newline="") as f:
        inputs = list(csv.DictReader(f,delimiter="\t"))
    require(len(inputs)==source.frames and len({r["id"] for r in inputs})==len(inputs), "input coverage")
    total = defaultdict(Counter)
    pairs = defaultdict(Counter)
    changes = []
    invalid = []
    last = Counter()
    for path in sorted(folder.glob("verify?-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            h = json.loads(next(f))
            m = h["model"]
            require(h.get("first",1) == last[m]+1 and h["through"] <= len(inputs), "bad prefix")
            for src in inputs[last[m]:h["through"]]:
                items = {}
                for k in KINDS:
                    arm = k+"-"+m
                    row = json.loads(next(f))
                    require(row["task"]["task_id"] == arm+"/"+src["id"], "wrong frame or arm")
                    a = items[k] = observe(row)
                    c = total[arm]
                    c["frames"] += 1
                    c[a["status"]] += 1
                    name = arm if k == "R4" else k
                    before = src[name+"_nodes"]
                    if "pool" not in a:
                        require(before == ("-" if a["status"] == "upstream_failed" else "0"), "missing model call")
                        continue
                    require(len(a["pool"]) == int(before) and len(a["d"]) == int(src[name+"_from_D"]), "wrong input count")
                    c["calls"] += 1
                    if a["reasons"]:
                        c.update(a["reasons"])
                        invalid.append(dict(arm=arm, frame=src["frame"], clip=src["clip"], id=src["id"],
                                            **a["reasons"], attempt=row["events"]["end"]["attempt_id"],
                                            checkpoint=path.name))
                    if a["status"] == "ok":
                        c.update(input_ok=len(a["pool"]), input_D_ok=len(a["d"]), nodes=len(a["nodes"]),
                                 edges=len(a["edges"]), D_nodes=len(a["d"] & a["nodes"]), D_edges=len(d_edges(a)),
                                 nonempty=int(bool(a["nodes"])), linked=int(bool(a["edges"])))
                for x,y in (KINDS[:2],KINDS[2:]):
                    a,b = items[x],items[y]
                    valid = "pool" in a and "pool" in b
                    eq = str(int(a["inputs"] == b["inputs"])) if valid else "-"
                    name = "same_"+x+"_"+y+("-"+m if x == "R3" else "")
                    require(src[name] == eq, "candidate and actual input equality differ")
                    if valid:
                        metrics = compare(a,b,x=="R6-noD")
                        pairs[m,x,y,eq].update(metrics)
                        if x=="R6-noD":
                            changes.append((dict(model=m,frame=src["frame"],clip=src["clip"],id=src["id"],
                                                 noD=a["status"],withD=b["status"]),metrics))
            require(not f.read(), "extra data")
            last[m] = h["through"]
    keys = ("frames calls upstream_failed no_candidates ok invalid truncated nonempty linked "
            "input_ok input_D_ok nodes edges D_nodes D_edges "
            "blank_label duplicate_id unknown_kind unclassified_invalid").split()
    for v in total.values():
        require(v["ok"]+v["invalid"]+v["truncated"]==v["calls"] and
                v["calls"]+v["upstream_failed"]+v["no_candidates"]==v["frames"], "unclassified outcome")
    # Empty exports keep the schema. Unmatched frames cannot be interpreted as a zero change.
    output(prefix+"refinement-counts.tsv",[dict(arm=k, **{n:v[n] for n in keys})
           for k,v in sorted(total.items())],write,["arm"]+keys)
    require(len(invalid)==sum(v["invalid"] for v in total.values()), "missing invalid record")
    output(prefix+"refinement-invalid.tsv",invalid,write,
           "arm frame clip id blank_label duplicate_id unknown_kind unclassified_invalid attempt checkpoint".split())
    common = ("pairs same_reply both_ok only_left_ok only_right_ok neither_ok "
              "left_nodes right_nodes left_edges right_edges").split()
    r6 = ("D_in D_nodes D_edges frames_D_nodes frames_D_edges lost_nodes gained_nodes lost_edges gained_edges "
          "lost_endpoint lost_kept_endpoints lost_kept_to_D").split()
    output(prefix+"refinement-pairs.tsv",[dict(model=m,left=x,right=y,same_input=eq,
           **{n:v[n] for n in common}, **{n:v[n] if x=="R6-noD" else "-" for n in r6})
           for (m,x,y,eq),v in sorted(pairs.items())],write,"model left right same_input".split()+common+r6)
    output(prefix+"refinement-r6.tsv",[dict(row, **{n:v[n] if v["both_ok"] else "-" for n in common[-4:]+r6})
           for row,v in changes],write,"model frame clip id noD withD".split()+common[-4:]+r6)
    shared = shared_frames(changes, common[-4:]+r6)
    output(prefix+"refinement-common.tsv",shared,write,
           "clip model observed own_pair_ok four_ok".split()+common[-4:]+r6)
    print("paired refinement frames",source.number,dict(last))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--number",type=int,choices=list(SOURCES),default=477)
    args = cli.parse_args()
    table(args.write,SOURCES[args.number])
