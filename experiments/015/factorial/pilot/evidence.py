"""Read-only development graphs and CPU derivations from the same candidate IDs and frames."""
import csv
from io import BytesIO
from itertools import combinations
from pathlib import Path
import sys
from PIL import Image

HERE = Path(__file__).resolve().parent
FACTORIAL = HERE.parent
sys.path.insert(0, str(FACTORIAL))
from design import CORE, EXP, ec, ee, require
from reuse import inspect_run, pair_options, verify_view
import combinations as combo
import graphs
from sg_log import ROOT, digest, packed, read, sha

DEV = {"dev8-v1":8, "dev40-v1":40}
ISOLATION = EXP/"isolation/reports/dev8-v1-18354"


def tab(path):
    with path.open("r", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def inputs(name):
    require(name in DEV, "development only")
    folder = inspect_run(name)
    s = ee.Snapshot(folder)
    gts, ann = ec.targets(s)
    require(len(gts) == DEV[name], "development size")
    s.by_id = {r["id"]:r for r in s.config["sources"]}
    for art in ec.prefix(folder/"artifacts.jsonl"):
        if s.tasks.get(art["task_id"],{}).get("stage") == "P" and art["kind"] in ("request","response"):
            s.artifacts[art["artifact_id"]] = art
    s.expected = {}
    s.proofs = {}
    source = {"manifest":sha(folder/"manifest.json"),"annotation":ann,"config":s.fp}
    if name == "dev8-v1":
        prior = EXP/"measurements/dev8-v1.json"
        report = read(prior)
        audit = read(ISOLATION/"summary.json")
        require(s.fp == audit["fingerprint"] == report["config_sha256"] and report["complete"]
                and s.run_id == report["run_id"] == audit["run"] == name
                and ann == report["annotation_sha256"] and sha(ec.ALIASES) == report["aliases_sha256"]
                and audit["graphs_code_sha256"] == sha(EXP/"graphs.py")
                and audit["events"] == report["event_seq"] == 18354 <= s.seq,
                "old comparison or graph audit changed")
        for code in CORE:
            for row in report["first"]["rows"][code]:
                s.expected[code,row["id"]] = row
        for row in tab(ISOLATION/"conditions.tsv"):
            require(row["state"] == "matched", "unverified core graph")
            s.proofs[row["condition"],row["image"]] = row["graph_sha256"]
        require(len(s.expected) == len(s.proofs) == 288, "incomplete development references")
        source.update(first_report=sha(prior), isolation=sha(ISOLATION/"conditions.tsv"),
                      isolation_summary=sha(ISOLATION/"summary.json"))
    graph_ids = [f"graph/{code}/{gt['id']}" for gt in gts for code in CORE]
    pending = [tid for tid in graph_ids if s.status(tid,False) in ec.PENDING]
    require(not pending, "wait for the core graphs, still pending "+str(len(pending)))
    source["last_core_event"] = max(s.tasks[tid]["event_seq"] for tid in graph_ids)
    source["core_tasks"] = digest([s.tasks[tid] for tid in graph_ids])
    return s,gts,source


def result(code, method, parents, value=None, *, state="ok", **detail):
    require((state == "ok") == (value is not None), "missing or invalid graph "+code)
    proof = dict(origin=method, parents=parents, state=state, detail=detail)
    if value is not None:
        proof["graph_sha256"] = digest(value)
        require(not value.get("failed"), "failed output presented as complete")
    return dict(code=code, graph=value, proof=proof)


def core_graphs(s, gt):
    """Never replace a failed first response with one from a later attempt."""
    ident = gt["id"]
    pools, details = ec.pools(s, gt, True)
    store = {}
    for code, recipe in CORE.items():
        tid = f"graph/{code}/{ident}"
        name = recipe["nodes"]
        check = ec.score(s, gt, recipe, True, pools[name], details[name])
        graph = s.result(tid, True)
        if s.expected:
            require(packed(check) == packed(s.expected[code,ident]) and
                    digest(graph) == s.proofs[code,ident], "changed first core result "+tid)
        closure = sorted(s.closure([tid]))
        missing = [k for k in closure if s.status(k,True) != "ok"]
        ready = graph is not None and not missing and check["state"] == "ok" and not check["missing"]
        store[code] = result(code, "saved_core", [tid], graph if ready else None,
            state="ok" if ready else "failed_first", missing=missing,
            response=s.tasks[tid].get("response_artifact_id"),
            closure_sha256=digest([s.tasks[k] for k in closure]),
            reused=sum(s.tasks[k]["state"] == "reused" for k in closure),
            original_hit=check["hit"], reasons=check["reasons"])
    return store,pools


def parents(store, codes):
    return [store[code]["graph"] for code in codes]


def consensus(store, ident, model, with_d):
    pool = "O"+model+("D" if with_d else "")
    prefix = "T03-"+model+"-"
    names = [f"A-{pool}-{method}{other}" for method in "FP" for other in "QG"]
    if with_d:
        for method, pair in (("F",names[:2]), ("P",names[2:])):
            code = prefix+method+"-agree"
            inputs = parents(store, pair)
            if None in inputs:
                store[code] = result(code, "cpu_intersection", pair, state="missing_parent")
                continue
            left,right = inputs
            combo._check_same_pool(inputs)
            agreement = combo._agreement(left,right)
            value = dict(nodes=left["nodes"], edges=agreement["intersection"],
                         issues=left["issues"]+right["issues"], failed=agreement["failed"])
            store[code] = result(code, "cpu_intersection", pair, value,
                                 q_only=len(agreement["q_only"]),g_only=len(agreement["g_only"]))
    code = prefix+("withD" if with_d else "noD")
    inputs = parents(store,names)
    if None in inputs:
        store[code] = result(code, "cpu_T03", names, state="missing_parent")
        return
    value = combo._resolve_disagreements(*inputs, ident)
    require(not value["failed"] and len(value["checked"]) == 2*len(value["disputed"]),
            "missing verification")
    store[code] = result(code, "cpu_T03", names, value, checked=value["checked"],
                         disputed=value["disputed"], added=value["added"],
                         initial_agreement=len(value["full"]["intersection"]))


def verify_jm(store, ident, m):
    names = [f"C-F{m}", f"B-J{m}-P{m}"]
    code = "candidate-J"+m+"-verify"
    inputs = parents(store,names)
    if None in inputs:
        store[code] = result(code, "cpu_verify", names, state="missing_parent")
        return
    full, pairs = inputs
    edges = verify_view(full,pairs)
    nodes = {n["uid"]:n for n in full["nodes"]}
    checked = sorted({graphs.link_id(m,"P",ident,"",[nodes[x] for x in (e["subject_id"],e["object_id"])])
                      for e in full["edges"]})
    issues = full["issues"] + [x for x in pairs["issues"] if x["task_id"] in checked]
    value = dict(nodes=full["nodes"],edges=edges,issues=issues,failed=[])
    store[code] = result(code,"cpu_verify",names,value,checked=checked,dropped=len(full["edges"])-len(edges))


def recrop_plan(s, ident, raw, m, original, adjusted, code, cache):
    """Match the actual P input, not just a pair of UIDs. No request is sent here."""
    before = {n["uid"]:n for n in original}
    jobs = []
    for a,b in combinations(adjusted,2):
        group = [a,b]
        fields = ("uid","label","bbox","origin")
        unchanged = all(before[n["uid"]][k] == n[k] for n in group for k in fields)
        tid = graphs.link_id(m,"P",ident,"",group)
        task = s.tasks[tid]
        require(s.status(tid,True) == "ok" and task["stage"] == "P" and task["unit_id"] == ident
                and set(task["meta"]["display"].values()) == {a["uid"],b["uid"]}, "invalid base P "+tid)
        key = digest([m,ident,[[n[k] for k in fields] for n in group]])
        if key not in cache:
            if unchanged:
                want = task["request_sha256"]
            else:
                spec, image, meta = graphs.scoped_request(m,ident,raw,group,"P",None)
                require(digest(image) == spec["image_sha256"], "crop digest")
                want = digest([s.fp,spec])
                require(want != task["request_sha256"] or meta == task["meta"], "different display")
            cache[key] = want
        want = cache[key]
        jobs.append(dict(image=ident, condition=code, task=tid, model=m, required=want,
                         existing=task["request_sha256"], available=want == task["request_sha256"],
                         box_changed=not unchanged))
    return jobs


def h05(s, store, ident, pools, raw, m, missing):
    base = f"A-O{m}-P{m}"
    original = store[base]["graph"]
    om, d = pools["O"+m], pools["D"]
    cache = {}
    for how in ("D","mean"):
        code = f"H05-{m}-{how}-"
        names = [base, "D00/"+ident]
        if original is None or om is None or d is None:
            for suffix in ("static","recrop"):
                store[code+suffix] = result(code+suffix,"H05",names,state="missing_parent")
            continue
        require(om == original["nodes"], "changed H05 source")
        mapping = {a["uid"]:b for a,b in combo.match(om,d)}
        nodes = combo._rebox(om,mapping,how)
        value = dict(original,nodes=nodes)
        static = code+"static"
        store[static] = result(static,"cpu_fixed_edges",names,value,
                               matched=len(mapping),changed=sum(a["bbox"] != b["bbox"]
                               for a,b in zip(om,nodes,strict=True)))
        recrop = code+"recrop"
        tid = f"graph/{recrop}/{ident}"
        if s.run_id == "dev40-v1" and s.status(tid,False) not in ec.PENDING:
            bad = [k for k in sorted(s.closure([tid])) if s.status(k,True) != "ok"]
            graph = s.result(tid,True)
            if graph is None or bad or graph["failed"]:
                store[recrop] = result(recrop,"saved_H05",[tid],state="failed_first",missing=bad)
                continue
            require(graph["nodes"] == nodes, "recrop alignment mismatch")
            ee.check_counts(s,tid,graph)
            store[recrop] = result(recrop,"saved_H05",[tid],graph,response=s.tasks[tid]["response_artifact_id"])
            continue
        requests = recrop_plan(s,ident,raw,m,om,nodes,recrop,cache)
        pending = [r for r in requests if not r["available"]]
        missing.extend(pending)
        store[recrop] = result(recrop,"cpu_same_P_inputs",names,None if pending else value,
                               state="await_recrop" if pending else "ok",
                               pairs=len(requests), needed=len(pending), requests_sha256=digest(requests))


def candidate_recipes(plans):
    recipes = {}
    for row in plans:
        if row["action"] != "subset_pairs":
            continue
        if row["base"].startswith("H03-"):
            recipes[row["base"]] = (row["base"],)
        changes = (row["change1"],row["change2"])
        for change in changes:
            recipes[change] = (change,)
        require(recipes.setdefault(row["both"],changes) == changes, "inconsistent shared recipe")
    require(len(recipes) == 80, "expected 20 single changes and 60 composed changes")
    return recipes


def alias_proof(task, meta, group, saved):
    """Confirm exact duplicates hidden by the content-addressed combination request."""
    before, after = task["meta"], meta
    require({k:v for k,v in before.items() if k!="display"} ==
            {k:v for k,v in after.items() if k!="display"}, "different pair crop")
    original, current = before["display"], after["display"]
    require(set(original)==set(current)=={"A","B"} and len(set(original.values()))==2
            and len(set(current.values()))==2 and saved is not None, "invalid alias display")
    require(any(r["task_id"]==task["task_id"] and r["display"]==original
                for r in saved.get("requests",[])), "unbound original pair")
    stored={n["uid"]:n for n in saved["nodes"]}
    target={n["uid"]:n for n in group}
    require(len(stored)==len(saved["nodes"]) and len(target)==len(group)==2 and
            set(target)==set(current.values()) and set(original.values())<=stored.keys(), "alias candidate mismatch")
    identities={}
    for key in ("A","B"):
        a,b=stored[original[key]],target[current[key]]
        fields=("origin","label","bbox")
        require(all(a[field]==b[field] for field in fields),"different source, name or box")
        identities[key]=digest([a[field] for field in fields])
    return dict(display=original,remap=current,identities=identities)


def existing_pair(s, ident, raw, m, group, bank):
    """Require the identical scoped prompt, candidate fingerprint, display, crop and first result."""
    spec, image, meta = graphs.scoped_request(m,ident,raw,group,"P",None)
    fingerprint = digest([s.fp,spec])
    link = graphs.link_id(m,"P",ident,"",group)
    extra = f"combo/{m}/{ident}/relation/{digest(['P',spec])}"
    tid = link if link in s.tasks else extra
    status = s.status(tid,True)
    if s.run_id == "dev8-v1" and tid != link:
        # This replay is frozen at the original core, before any future mixer calls.
        status = "unplanned"
    ref = dict(task=tid,image=ident,model=m,pair=list(graphs.pair_key(group)),request_sha256=fingerprint,
               display_sha256=digest(meta),crop_sha256=digest(image),status=status)
    if status == "ok":
        task = s.tasks[tid]
        require(task["request_sha256"] == fingerprint
                and task["stage"] == "P" and task["unit_id"] == ident
                and s.load(tid,request=True) == spec, "pair binding mismatch "+tid)
        if task["meta"] != meta:
            require(tid == extra and s.run_id == "dev40-v1" and task["task_id"]==tid,
                    "unexpected non-combination remap "+tid)
            owner = "graph/"+task["condition_id"]+"/"+ident
            require(s.status(owner, True)=="ok", "no first-pass evidence for "+owner)
            ref["alias"] = dict(owner=owner,**alias_proof(task,meta,group,s.result(owner,True)))
        response = s.result(tid,True)
        require(response is not None, "first response unavailable "+tid)
        bank[tid] = response
        ref.update(response=task["response_artifact_id"],producer=task.get("reused_from",tid))
    return ref,meta


def candidate_subsets(s, store, ident, raw, pools, recipes):
    with Image.open(BytesIO(raw)) as img:
        size = img.size
    values = {tid:s.result(tid,True) or {} for tid in ("D03/"+ident,"D07/"+ident)}
    cache,bank,missing = {},{},{}
    for code, changes in recipes.items():
        m = changes[0].split("-")[1]
        source = next((c for c in changes if c.startswith("H10-")),"")
        tid = ("D03/" if source.endswith("low") else "D07/" if source else "D00/")+ident
        parent_ids = [m+"/objects/"+ident,tid]
        nodes,pairs = pair_options(ident,pools,values,m,changes,size)
        if pairs is None:
            state = "await_source" if any(s.status(t,True) in ec.PENDING for t in parent_ids) else "missing_parent"
            store[code] = result(code,"cpu_pair_subset",parent_ids,state=state)
            continue
        refs,jobs,bad = [],[],[]
        for pair in pairs:
            key = digest([m,sorted(pair,key=lambda n:n["uid"])])
            if key not in cache:
                cache[key] = existing_pair(s,ident,raw,m,list(pair),bank)
            ref,meta = cache[key]
            refs.append(ref)
            if ref["status"] == "ok":
                jobs.append((ref["task"],meta))
            else:
                bad.append(ref)
                missing.setdefault(key,dict(ref,conditions=[]))["conditions"].append(code)
        state = ("failed_first" if any(r["status"] not in ec.PENDING for r in bad)
                 else "await_pair" if bad else "ok")
        graph = combo._decode(None,jobs,nodes,bank) if not bad else None
        aliases=[dict(task=t["task"],**t["alias"]) for t in refs if "alias" in t]
        store[code] = result(code,"cpu_pair_subset",parent_ids,graph,state=state,changes=list(changes),
                             node_sha256=digest(nodes),nodes=len(nodes),pairs=len(pairs),missing=len(bad),
                             evidence_sha256=digest(refs),checked=[t for t,_ in jobs],
                             **({"aliases":aliases} if aliases else {}))
        if graph and code == f"H03-{m}-iou80":
            baseline = store[f"A-O{m}D-P{m}"]["graph"]
            if baseline:
                require(baseline["nodes"] == nodes and set(map(graphs.edge_key,baseline["edges"])) ==
                        set(map(graphs.edge_key,graph["edges"])), "H03 iou80 control drift")
    return list(missing.values())


def build(s, gt, recipes):
    store,pools = core_graphs(s,gt)
    ident = gt["id"]
    raw = (ROOT/s.by_id[ident]["path"]).read_bytes()
    require(digest(raw) == s.by_id[ident]["sha256"], "changed image")
    missing = []
    for m in "QG":
        consensus(store,ident,m,True)
        consensus(store,ident,m,False)
        verify_jm(store,ident,m)
        h05(s,store,ident,pools,raw,m,missing)
    for rec in store.values():
        for tid in rec["proof"]["detail"].get("checked",[]):
            require(s.status(tid,True) == "ok", "missing checked P "+tid)
    require(len(store) == 54, "missing conditions")
    gaps = candidate_subsets(s,store,ident,raw,pools,recipes)
    return store,missing,gaps
