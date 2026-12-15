"""Rebuild first-attempt comparisons. Do not feed these answers to a production graph."""
from collections import Counter
import json
import re

from pair_wire import (MODES, read, digest, sha, lines, prepare, require, ec, first, verify_files,
                       classify, load_evidence, pair_report, raw_order, TARGET_KEYS, SOURCE_KEYS)


def prefix(text,expected):
    """Inspect raw content, never the alphabetically re-serialized output.json."""
    text = text if isinstance(text,str) else ""
    keys,arrays = raw_order.prefix(text)
    edges = arrays.get("edges",[])
    head = edges[0] if edges and isinstance(edges[0],dict) else {}
    # Keep the first complete property name even if the response ended inside the first edge.
    match = re.match(r'^\s*\{\s*"edges"\s*:\s*\[\s*\{\s*"([^"]+)"\s*:',text)
    first_key = next(iter(head),match.group(1) if match else None)
    orders = Counter(tuple(item) for item in edges if isinstance(item,dict))
    return dict(root=keys,first_key=first_key,first_value=head.get(first_key),first_edge=head or None,
                first_matches=(first_key==expected[0] if first_key else None),
                complete_edges=len(edges),complete_first_keys=list(head),
                ordered=sum(n for order,n in orders.items() if list(order)==expected),
                edge_orders=[dict(keys=list(order),n=n) for order,n in orders.items()])


def inputs(job):
    return [job["ticket"]["crop_sha256"],job["base"]["artifact"]]


def validate_attempt(s,job,end):
    tid = job["ticket"]["task_id"]
    files,res = verify_files(s,s.tasks[tid],end,job["req"])
    data = job["unit"]["data"]
    complete = end["outcome"] not in ("failed","interrupted")
    before,after,info = prepare(job["spec"],data)
    require(info==job["req"]["transport"],"transport differs from plan")
    if complete or "crop.jpg" in files:
        require(files["crop.jpg"].read_bytes()==data,"different input crop")
    if complete or "wire.bin" in files:
        require(files["wire.bin"].read_bytes()==after,"sent bytes mismatch")
    receipt = dict(info,prepared_body_sha256=digest(after))
    if complete or "wire.json" in files:
        require("wire.bin" in files and read(files["wire.json"])==receipt,"sent receipt mismatch")
    if complete:
        require(res["transport"]==receipt and res["payload_sha256"]==digest(before)
                and res["response_sha256"]==sha(files["response.bin"])
                and res.get("_outcome","ok")==end["outcome"],"missing transport evidence")
        if res.get("http_status")==200 and "text" in res:
            item = read(files["response.bin"])["choices"][0]
            require(res["text"]==item["message"]["content"] and res["finish_reason"]==item["finish_reason"]
                    and (end["outcome"]=="truncated")== (item["finish_reason"]!="stop"),
                    "different response")
        elif res.get("http_status")==200:
            require(end["outcome"]=="invalid","missing raw reply text")
    return dict(attempt=end["attempt_id"],number=end["attempt_no"],outcome=end["outcome"],
                receipt="wire.json" in files,body="wire.bin" in files,
                response_sha256=sha(files["response.bin"]) if "response.bin" in files else None)


def inspect(s,j):
    t = j["ticket"]
    tid = t["task_id"]
    task = s.tasks[tid]
    require(task["state"]=="finished" and not task["cacheable"] and "reused_from" not in task
            and task["condition_id"]==t["condition"] and task["unit_id"]==t["ident"]
            and task["input_artifact_ids"]==inputs(j) and not task["parent_task_ids"], "wrong task "+tid)
    proof,answer = first(s,tid,j["req"],j["unit"]["data"],j["meta"])
    attempts = [validate_attempt(s,j,e) for e in s.history[tid]]
    require(proof["wire_sha256"]==t["reference"]["wire_sha256"]==t["transport"]["canonical_sha256"],
            "canonical reference mismatch")
    proof["canonical_sha256"] = proof.pop("wire_sha256")
    proof["planned_wire_sha256"] = t["transport"]["wire_sha256"]
    proof["wire_sha256"] = proof["planned_wire_sha256"] if attempts[0]["receipt"] else None
    row = dict(proof,**classify(j["unit"],j["spec"],j["meta"],answer),
               mode=t["mode"],case=t["case"],conditions=j["unit"]["conditions"],evidence=attempts)
    return row


def replay(folder,cfg,work):
    s = ec.Snapshot(folder)
    require(s.config==cfg and read(folder/"manifest.json")["experiment"]=="015-dev8-pair-schema"
            and set(s.tasks)=={j["ticket"]["task_id"] for j in work}, "configuration or task coverage")
    load_evidence(s)
    require(set(s.starts)=={e["attempt_id"] for group in s.history.values() for e in group},
            "incomplete attempts")
    return [inspect(s,j) for j in work]


def decorate(r,order):
    x = prefix(r.get("raw_text"),order)
    return dict(r,order=order,observed=x,
                clean=r["first_status"]=="ok" and not r["issues"],
                first_subject=(x["first_edge"] or {}).get("subject_id"))


def pair(a,b):
    require(all(a[k]==b[k] for k in ("case","ident","mode","model","target","crop_sha256","candidates",
                                      "first_role","expected_directions","display","conditions")),
            "unmatched source and intervention")
    left,right = a["observed"],b["observed"]
    equal = lambda k:left[k]==right[k]
    comparable = a["clean"] and b["clean"]
    d = pair_report.delta(a,b)
    return dict(d,mode=a["mode"],source="object_id",target="subject_id",first_role=a["first_role"],
                source_task=a["task"],trial_task=b["task"],source_first=left["first_key"],
                trial_first=right["first_key"],source_first_value=left["first_value"],
                trial_first_value=right["first_value"],first_key_changed=(
                    not equal("first_key") if left["first_key"] and right["first_key"] else None),
                same_first_value=(equal("first_value") if left["first_value"] and right["first_value"] else None),
                source_status=a["first_status"],trial_status=b["first_status"],
                issues=[a["issues"],b["issues"]],comparable=comparable,
                clean_gain=comparable and d["gain"],clean_loss=comparable and d["loss"],
                gain_reverse=b["reverse"] and not a["reverse"],loss_reverse=a["reverse"] and not b["reverse"],
                reversed_to_hit=a["reverse"] and not a["hit"] and b["hit"],
                hit_to_reversed=a["hit"] and b["reverse"] and not b["hit"])


def counts(rows):
    return dict(**pair_report.totals(rows),statuses=Counter(x["first_status"] for x in rows),
                clean=sum(r["clean"] for r in rows),first_key=Counter(x["observed"]["first_key"] or "unobserved"
                                                                  for x in rows),
                first_matches=sum(x["observed"]["first_matches"] is True for x in rows),
                complete_raw_edges=sum(r["observed"]["complete_edges"] for r in rows),
                ordered_raw_edges=sum(r["observed"]["ordered"] for r in rows),
                issue_reasons=Counter(i["reason"] for x in rows for i in x["issues"]))


def aggregate(pairs):
    before,after,changes = zip(*pairs)
    keys = ["gain","loss","gain_reverse","loss_reverse","same_edges","pure_reversal","both_valid","comparable",
            "clean_gain","clean_loss","first_key_changed","same_first_value","reversed_to_hit","hit_to_reversed"]
    return dict(n=len(pairs),baseline=counts(before),subject_first=counts(after),
                paired={k:sum(r[k] is True for r in changes) for k in keys},
                first_observed_both=sum(r["first_key_changed"] is not None for r in changes),
                transitions=Counter(r["from_outcome"]+"->"+r["to_outcome"] for r in changes))


def tables(cfg,work,trial):
    rows = []
    for job,r in zip(work,trial,strict=True):
        old = decorate(job["base"],SOURCE_KEYS)
        new = decorate(r,TARGET_KEYS)
        rows.append((old,new,pair(old,new)))
    require(len(rows)==cfg["planned"]==len({(a["case"],a["mode"]) for a,b,d in rows}),"missing paired rows")
    groups = {}
    for model in "QG":
        for mode in ("all",*MODES):
            subset = [p for p in rows if p[0]["model"]==model and (mode=="all" or p[0]["mode"]==mode)]
            groups[model+"/"+mode] = aggregate(subset)
    data = {"responses.jsonl":lines([x for a,b,d in rows for x in (a,b)]),
            "changes.jsonl":lines([d for a,b,d in rows])}
    summary = dict(oracle_selected=True,normal_score=False,config_sha256=digest(cfg),groups=groups,
                   files={k:digest(v) for k,v in data.items()})
    data["summary.json"] = (json.dumps(summary,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
    return data,groups


def fix(folder,files,verify):
    require(folder.resolve()==folder,"unexpected destination")
    if not folder.exists() and not verify:
        folder.mkdir(parents=True,exist_ok=False)
        for name,data in files.items():
            with (folder/name).open("xb") as f:
                f.write(data)
    require(folder.exists() and set(files)=={x.name for x in folder.iterdir()} and
            all((folder/k).resolve()==folder/k and (folder/k).read_bytes()==v for k,v in files.items()),
            "saved files missing or different "+str(folder))
