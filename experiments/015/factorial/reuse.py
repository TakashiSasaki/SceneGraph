"""Read-only evidence and missing-request audit over existing development runs."""
from collections import Counter
from copy import copy
from PIL import Image
from design import CORE, EXP, require, registry, contrasts, prospective
from sg_log import digest, read, ROOT
import combinations as combo
from run_core import select
from isolation.replay import Trial, Replay
import graphs as graph

PHASES = {"smoke-v1":"smoke", "dev8-v1":"dev8", "dev40-v1":"dev40"}


def inspect_run(name):
    require(name in PHASES, "only listed development runs")
    folder = EXP/"runs"/name
    require(folder.resolve() == folder, "redirected run")
    meta = read(folder/"manifest.json")
    phase = PHASES[name]
    require(meta["run_id"] == name and meta["config"]["phase"] == phase, "not expected development phase")
    frames = select(phase)
    require(meta["config"]["sources"] == frames, "source id, ordering, bytes or hashes changed")
    dev = {x["id"]:x["sha256"] for x in select("dev40")}
    require(all(dev.get(x["id"]) == x["sha256"] for x in frames), "outside dev40")
    return folder


def checked_replay(folder):
    trial = Trial(folder)
    # Replay's orphan check expects a core-only graph namespace. Keep all source
    # and link tasks, filter only the unrelated extra graph assembly tasks.
    core = copy(trial)
    core.tasks = {k:v for k,v in trial.tasks.items()
                  if not k.startswith("graph/") or k.split("/")[1] in CORE}
    replay = Replay(core)
    replay.run()
    return trial, replay


def verify_view(full, pairs):
    """Recheck F edges only. Require a matching successful P request for each used pair."""
    require(full["nodes"] == pairs["nodes"], "different nodes in F/P")
    require(not full["failed"], "failed F input")
    present = {graph.edge_key(e) for e in pairs["edges"]}
    return [e for e in full["edges"] if graph.edge_key(e) in present]


def needs(trial, replay):
    jobs, views = [], []
    for rec in trial.cfg["sources"]:
        ident = rec["id"]
        pools = graph.pools(replay, ident)
        for m in "QG":
            name = "J"+m
            base = f"graph/C-F{m}/{ident}"
            pair = f"graph/B-J{m}-P{m}/{ident}"
            full, pairs = replay.result(base), replay.result(pair)
            text = replay.result(m+"/description/"+ident)
            nodes = pools[name]
            item = dict(image=ident, source_sha256=rec["sha256"], model=m,
                        opportunity="candidate-J"+m+"-verify", full=base, pairs=pair)
            state, requests, retained, identity = "await_graphs", set(), None, ""
            if full is not None and pairs is not None:
                require(full["nodes"] == nodes == pairs["nodes"], "candidate mismatch " + base)
                lookup = {n["uid"]:n for n in nodes}
                for edge in full["edges"]:
                    ns = [lookup[edge[k]] for k in ("subject_id","object_id")]
                    requests.add(graph.link_id(m, "P", ident, name, ns))
                if full["failed"] or any(replay.result(k) is None for k in requests):
                    state = "missing_link_output"
                elif any(trial.ends[trial.first[trial.tasks[k].get("reused_from",k)]]["outcome"] != "ok"
                         for k in (requests | {base, pair} | {e["task_id"] for e in full["edges"]})):
                    state = "needs_first_attempt_review"
                else:
                    kept = verify_view(full,pairs)
                    state = "cpu_intersection_possible"
                    retained, identity = len(kept), digest([graph.edge_key(e) for e in kept])
            views.append(dict(**item, full_edges=None if full is None else len(full["edges"]),
                              required_pairs=len(requests) if full is not None else None,
                              required_requests=sorted(requests), retained_edges=retained,
                              kept_keys_sha256=identity, status=state))
            job = dict(image=ident, source_sha256=rec["sha256"], model=m,
                       opportunity="candidate-J"+m+"-text", parents=[f"{m}/joint/{ident}",f"{m}/description/{ident}"])
            if nodes is None or text is None:
                jobs.append(dict(**job,status="await_sources"))
            elif len(nodes) < 2:
                jobs.append(dict(**job,status="no_pair"))
            else:
                # Do not send a prompt. Bind the prospective input to the source and displayed candidates.
                raw = (graph.ROOT / rec["path"]).read_bytes()
                spec, _, display = graph.scoped_request(m, ident, raw, nodes, "text", text["text"])
                tid = graph.link_id(m,"text",ident,name,nodes)
                prior = graph.link_id(m,"text",ident,"O"+m,nodes)
                request_hash = digest([trial.fp,spec])
                old = trial.tasks.get(prior,{}).get("request_sha256")
                require(old != request_hash, "candidate source was not isolated")
                jobs.append(dict(**job, planned_link=tid, spec_sha256=digest(spec),
                                 display_sha256=digest(display), old_link=prior, old_request_sha256=old,
                                 requested_with_existing_config_sha256=request_hash,
                                 status="new_text_request_required"))
    return views, jobs


def pair_options(ident, pools, values, m, changes, size):
    """Rebuild a two-factor merge before choosing pairs. No ground truth."""
    om, extra = pools["O"+m], pools["D"]
    threshold, cap, policy = .8, None, "all"
    for change in changes:
        family, model, variant = change.split("-")
        require(model == m, "mixed candidate producer")
        if family == "H03" and variant.startswith("plus"):
            cap = int(variant[4:])
        elif family == "H03" and variant.startswith("iou"):
            threshold = int(variant[3:])/100
        elif family == "H12" and variant in ("nearest","random"):
            policy = variant
        elif family == "H10":
            branch = {"low":"D03-020","tiles":"D07-full-tiles"}[variant]
            saved = values.get(branch[:3]+"/"+ident,{}).get(branch)
            if not saved or saved["status"] != "ok":
                return None,None
            extra = [dict(n,origin=branch,uid=branch+"/"+n["id"]) for n in saved["nodes"]]
        else:
            raise ValueError("unknown merge change " + change)
    if om is None or extra is None:
        return None,None
    nodes,_ = combo.merge(om,extra,threshold,cap)
    pairs = combo._paired(nodes)
    if policy != "all":
        close = combo.nearest(ident,nodes,size)
        pairs = close if policy=="nearest" else combo._rank_pairs(ident,nodes)[:len(close)]
    return nodes,pairs


def pair_evidence(tr,replay):
    arms = registry()
    plans = [x for x in prospective(contrasts(arms),arms) if x["action"]=="subset_pairs"]
    for rec in tr.cfg["sources"]:
        ident = rec["id"]
        raw = (ROOT/rec["path"]).read_bytes()
        with Image.open(ROOT/rec["path"]) as im:
            size = im.size
        pools = graph.pools(replay,ident)
        cache = {}
        for option in plans:
            changes = [option["change1"],option["change2"]]
            m = changes[0].split("-")[1]
            nodes,pairs = pair_options(ident,pools,tr.values,m,changes,size)
            row = dict(image=ident,source_sha256=rec["sha256"],base=option["base"],changes=changes,
                       opportunity=option["both"])
            if pairs is None:
                yield dict(**row,status="await_sources")
                continue
            used,missing = [],[]
            for pair in pairs:
                key = (m,digest(sorted(pair,key=lambda n:n["uid"])))
                if key not in cache:
                    tid = graph.link_id(m,"P",ident,"",pair)
                    if replay.result(tid) is None:
                        spec,_,meta = graph.scoped_request(m,ident,raw,pair,"P",None)
                        tid = f"combo/{m}/{ident}/relation/{digest(['P',spec])}"
                        task = tr.tasks.get(tid,{})
                        if task.get("outcome")=="ok":
                            require(task["request_sha256"]==digest([tr.fp,spec]) and
                                    task["meta"]==meta, "mismatched combination " + tid)
                        else:
                            tid = ""
                    if tid and tr.ends[tr.first[tr.tasks[tid].get("reused_from",tid)]]["outcome"] != "ok":
                        tid = ""
                    cache[key] = tid
                tid = cache[key]
                if tid:
                    used.append(tid)
                else:
                    missing.append(graph.pair_key(pair))
            yield dict(**row,candidates=len(nodes),pool_sha256=digest(nodes),pairs=len(pairs),
                       checked=len(used),checked_ids_sha256=digest(used),unavailable_pairs=missing,
                       status="missing_links" if missing else "possible" if pairs else "no_pair")


def probe(folder):
    tr, replay = checked_replay(folder)
    views, jobs = needs(tr, replay)
    calls = {}
    for key, t in tr.tasks.items():
        if key.startswith("link/"):
            calls[key] = dict(task_id=key, request_sha256=t.get("request_sha256"),
                              response=t.get("response_artifact_id"), outcome=t.get("outcome",t["state"]),
                              checked=key in replay.checked, physical=t.get("reused_from",key))
    report = dict(run_id=tr.path.name, event_seq=tr.seq, config_sha256=tr.fp,
                  image_count=len(tr.cfg["sources"]), graph_states=Counter(r["state"] for r in replay.rows),
                  logical_links=len(calls), checked_links=sum(v["checked"] for v in calls.values()),
                  link_outcomes=Counter(v["outcome"] for v in calls.values()),
                  physical_link_responses=len({v["physical"] for v in calls.values() if v["checked"]}),
                  checked_evidence_sha256=digest(replay.checked), link_map_sha256=digest(calls),
                  verification=Counter(v["status"] for v in views),
                  text=Counter(j["status"] for j in jobs), scope="prospective audit only")
    pairs = list(pair_evidence(tr,replay))
    report["merge_options"] = Counter(row["status"] for row in pairs)
    distinct = {}
    for row in pairs:
        key = row["image"],row["opportunity"]
        body = {k:v for k,v in row.items() if k not in ("base","changes")}
        require(distinct.setdefault(key,body)==body,"inconsistent reuse for "+str(key))
    report["distinct_merge_options"] = Counter(row["status"] for row in distinct.values())
    report["distinct_unavailable_pairs"] = len({(row["image"],row["changes"][0].split("-")[1],tuple(ids))
                                               for row in pairs for ids in row.get("unavailable_pairs",[])})
    return report, replay.rows, views, jobs, pairs
