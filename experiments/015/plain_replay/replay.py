"""Read only X01/plain responses and apply fixed key aliases, without any new inference."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import evaluate_core as core
import graphs
import vision
from sg_log import digest, read, sha, packed, ROOT
from core_tables import check

RUN = EXP/"runs/dev40-v1"
LOCK = EXP/"core_checkpoint/reports/dev40-v1-prefix.json"
MODES = ("strict", "nodes", "edges", "both")


def alias(data, mode):
    # Preserve all original fields. Never reverse or fill in a value.
    if not isinstance(data, dict):
        return data
    data = dict(data)
    if mode in ("nodes", "both") and isinstance(data.get("nodes"), list):
        data["nodes"] = [dict(n, label=n["type"]) if isinstance(n,dict) and "type" in n and "label" not in n
                         else n for n in data["nodes"]]
    if mode in ("edges", "both") and isinstance(data.get("edges"), list):
        data["edges"] = [dict(e, subject_id=e["from"], object_id=e["to"])
            if isinstance(e,dict) and {"from","to"} <= set(e) and not {"subject_id","object_id"}.intersection(e)
            else e for e in data["edges"]]
    return data


def parse(m, text, mode, outcome):
    if outcome not in ("ok", "invalid"):
        return dict(status=outcome, nodes=[], edges=[], issues=[])
    try:
        data = alias(json.loads(text), mode)
        nodes = [dict(n,uid="J"+m+"/"+n["id"]) for n in vision.normalize(m, data, True)]
        links = graphs.decode(dict(data=data), dict(display={n["id"]:n["uid"] for n in nodes}))
        return dict(status="ok", nodes=nodes, **links)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        return dict(status="invalid", nodes=[], edges=[], issues=[], reason=str(e).split(":")[0][:80])


def evidence(m):
    stamp = read(LOCK)
    check(stamp["manifest"] == sha(RUN/"manifest.json"), "manifest changed")
    manifest = read(RUN/"manifest.json")
    cfg, fp = manifest["config"], manifest["config_sha256"]
    check(digest(cfg) == fp and cfg["phase"] == "dev40" and sha(EXP/"vision.py")==cfg["code"]["vision.py"]
          and sha(EXP/"graphs.py") == sha(RUN/"recipe/assemble/graphs.py"), "baseline mismatch")
    tag = "solo"+m
    end = next((x for x in core.prefix(RUN/"checks.jsonl") if x["stage"]==tag and x["event"]=="end"), None)
    check(end is not None, "model still running")
    pictures = {x["id"]:x for x in cfg["sources"]}
    wanted = {f"solo/{m}/{i}/X01/plain/0":i for i in pictures}
    tasks = {x["task_id"]:x for x in core.prefix(RUN/"tasks.jsonl") if x["task_id"] in wanted}
    check(wanted.keys() == tasks.keys() and len(wanted)==40, "incomplete set")
    attempts = {k:[] for k in wanted}
    for a in core.prefix(RUN/"attempts.jsonl"):
        if a["event"]=="end" and a["task_id"] in wanted:
            attempts[a["task_id"]].append(a)
    files = {a["artifact_id"]:a for a in core.prefix(RUN/"artifacts.jsonl") if a["task_id"] in wanted}
    prompt, _ = vision.detection(m, True)
    rows = []
    for key, ident in wanted.items():
        t, seq, src = tasks[key], attempts[key], pictures[ident]
        check(t["config_sha256"]==fp and t["state"]=="finished" and t["unit_id"]==ident
              and t["stage"]=="plain" and seq and t["selected_attempt_id"]==seq[-1]["attempt_id"]
              and t["outcome"]==seq[-1]["outcome"], "task reference changed")
        raw = (ROOT/src["path"]).read_bytes()
        check(digest(raw)==src["sha256"], "image changed")
        spec = dict(vision.request(m,prompt,raw),source_scope=["single-model",m,ident])
        for pos, a in enumerate(seq, 1):
            folder = RUN/a["log_ref"]
            check(a["attempt_no"]==pos and folder.resolve().is_relative_to(RUN.resolve()) and
                  folder.name==a["attempt_id"], "attempt ID")
            paths = set()
            for k in a["output_artifact_ids"]:
                art = files[k]
                path = RUN/art["path"]
                check(path.parent==folder and art["attempt_id"]==a["attempt_id"] and
                      art["task_id"]==key and sha(path)==art["sha256"], "artifact")
                paths.add(path.name)
            source = read(folder/"input.json")
            output = read(folder/"output.json")
            check({"input.json","output.json"} <= paths and source==spec and output["outcome"]==a["outcome"]
                  and t["request_sha256"]==a["request_sha256"]==output["request_sha256"]==digest([fp,source]),
                  "input or response changed")
            result = output.get("result") or {}
            if result.get("text") is not None:
                check("response.bin" in paths and sha(folder/"response.bin")==result["response_sha256"]
                      and read(folder/"response.bin")["choices"][0]["message"]["content"]==result["text"],
                      "missing raw text")
            variants = {k:parse(m,result.get("text"),k,a["outcome"]) for k in MODES}
            check(variants["strict"]["status"] == a["outcome"], "different strict outcome")
            rows.append(dict(id=ident, key=key, attempt=a["attempt_id"], no=pos, selected=pos==len(seq),
                             source=src["sha256"], path=a["log_ref"], variants=variants))
    return rows


def tally(rows, gt):
    totals, problems = {k:Counter() for k in MODES}, Counter()
    check(len(rows)==len(gt)==len({r["id"] for r in rows})==40, "non-paired inputs")
    for r in rows:
        for k, variant in r["variants"].items():
            nodes = variant["nodes"]
            edges = variant["edges"]
            target = gt[r["id"]]
            det = core.detect(target,nodes)
            hits, rev, _, _ = core.match(target,det,edges)
            stats = dict(valid=int(variant["status"]=="ok"), empty=int(not nodes and variant["status"]=="ok"),
                         boxes=len(nodes), edges=len(edges), issues=len(variant["issues"]),
                         both=int(det["both"]), hits=int(bool(hits)), reverse=int(bool(rev)))
            totals[k].update(stats)
            variant["score"] = stats
            if k=="strict" and variant["status"]!="ok":
                problems[variant.get("reason",variant["status"])] += 1
    return dict(totals=totals, strict_errors=problems)


def main(model, save):
    rows = evidence(model)
    path = EXP/"dataset/evaluation/dev40-annotations.jsonl"
    base = read(LOCK.parent/"dev40-v1.json")
    check(sha(path)==base["annotation_sha256"] and sha(core.ALIASES)==base["aliases_sha256"], "scoring inputs")
    gt = {x["id"]:x for x in core.prefix(path)}
    first = tally([x for x in rows if x["no"]==1], gt)
    last = tally([x for x in rows if x["selected"]], gt)
    normal = base["first"]["rows"]["C-J"+model]
    ref = dict(valid=sum(b["state"]=="ok" for b in normal), both=sum(b["both"] for b in normal),
               hits=sum(b["hit"] for b in normal), reverse=sum(b["reverse"] for b in normal), edges=sum(b["e"] for b in normal))
    body = b"".join(packed(r)+b"\n" for r in rows)
    summary = dict(first=first, selected=last, attempts=len(rows), schema=ref, model=model,
                   code=sha(Path(__file__)), rules=sha(HERE/"PROTOCOL.md"), responses=digest(body))
    for name, data in [("summary.json",packed(summary)+b"\n"),("cases.jsonl",body)]:
        out = HERE/model/name
        if save and not out.exists():
            out.parent.mkdir(exist_ok=True)
            with out.open("xb") as f:
                f.write(data)
        check(out.read_bytes()==data,"replay differs "+name)
    print(model, first, "schema", ref, digest(summary))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=["Q","G"])
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    main(args.model,args.save)
