"""Reconstruct recorded group merges and candidate-only policies, without consulting annotations."""
from collections import Counter, defaultdict

from register import op, s, stages, require
from context_error import rejection

PARENTS={"inside","on","part_of","located_in"}


def inspect(nodes,scope):
    known={n["id"] for n in scope}
    grouped=defaultdict(list)
    blocked=set()
    for node in nodes:
        k=node["id"]
        grouped[k].append(node)
        if k not in known or node.get("kind") not in s.base.KINDS or not str(node.get("label","")).strip():
            blocked.add(k)
    repeated={k for k,values in grouped.items() if len(values)>1}
    same={k for k in repeated if all(n==grouped[k][0] for n in grouped[k])}
    info=dict(emitted=len(nodes),identical=sorted(same),contradictory=sorted(repeated-same),
              blocked=sorted(blocked),pure=bool(repeated and repeated==same and not blocked))
    return {p:[values[0] for k,values in grouped.items()
               if k not in blocked and (k not in repeated or (p=="collapse" and k in same))]
            for p in ("drop","collapse")},info


def reform(model,scope,data):
    nodes,info=inspect(data["nodes"],scope)
    graphs={}
    for name,part in nodes.items():
        clean=s.base.decode(model,dict(nodes=part,edges=data["edges"]),scope)
        graphs[name]=clean
        info[name+"_nodes"]=len(clean["nodes"])
        info[name+"_edges"]=len(clean["edges"])
    return graphs,info


def unambiguous(graph):
    parents=defaultdict(set)
    for e in graph["edges"]:
        if e["predicate"] in PARENTS:
            parents[e["subject_id"]].add((e["predicate"],e["object_id"]))
    links=[e for e in graph["edges"] if e["predicate"] not in PARENTS or len(parents[e["subject_id"]])<=1]
    return s.accepted_graph(graph["nodes"],links)


def recreate(t,events,row,pool,stage,used):
    """Only terminal calls contribute nodes. Keep all accepted edges until every group is merged."""
    mode,photo=row["mode"],row["image"]
    prefix=mode+"/"+stage
    byid={n["id"]:n for n in pool}
    require(len(byid)==len(pool),"duplicate input")
    alternatives={}
    checks=[]
    visited=[]

    def load(path,main,extra):
        tid=f"{prefix}/{path}/{photo}"
        e=events[tid]
        require(e["id"]==photo and e["stage"]==stage and tid not in used,"repeated request")
        used.add(tid)
        visited.append(tid)
        out,limited=op.load_call(t,e,main,extra)
        if e["outcome"]=="invalid":
            bad=op.response(t,e)
            require(bad["error"]=="duplicate id or malformed label","unknown graph error")
            scope=[byid[x] for x in main+extra]
            fixed,flags=reform(t.model,scope,bad["data"])
            require(flags["blocked"] or flags["contradictory"] or flags["identical"],"unexplained invalid")
            checks.append(dict(task=tid,file=e["source_ref"],attempt=e["attempt"],primary=main,extra=extra,**flags))
            alternatives[tid]=fixed
        elif e["outcome"]=="http_error":
            rejection(t,e)
            require(out is None and not limited,"rejected request must have no graph")
            alternatives[tid]=dict(drop=None,collapse=None)
        else:
            require(e["outcome"] in ("ok","truncated"),"unknown outcome "+tid)
            alternatives[tid]=dict(drop=out,collapse=out)
        return tid,out,limited

    _,leaves,base=op.trace_groups(pool,s.choose_groups(pool,12),t.max_depth,load)
    merged=op.response(t,events[f"{prefix}-merged/{photo}"])
    require(all(merged[k]==v for k,v in base.items()),"different graph "+prefix)
    bytask={v["task"]:v for v in leaves.values()}
    require(all(r["task"] in bytask for r in checks),"nonterminal rejection")
    policies={"partial":base}
    for key in ("drop","collapse"):
        nodes=[]
        edges=[]
        for tid in visited:
            if tid not in bytask:
                continue
            out=alternatives[tid][key]
            if not out:
                continue
            primary=set(bytask[tid]["primary"])
            nodes.extend(n for n in out["nodes"] if n["id"] in primary)
            edges.extend(e for e in out["edges"] if e["subject_id"] in primary)
        graph=s.accepted_graph(nodes,edges)
        require(len(nodes)==len({n["id"] for n in nodes}),"duplicate primary")
        if not checks:
            require(all(graph[k]==base[k] for k in ("nodes","edges")),"unaffected output changed")
        policies[key]=graph
    policies["unique"]=unambiguous(policies["collapse"])
    return policies,checks,len(visited)


def observations(t,cfg):
    rows,seal=op.verified(t,cfg)
    require(cfg["batch"]==12,"different grouping")
    folder=op.score.REPORTS/t.name
    index=op.decode((folder/"events.jsonl.gz").read_bytes())
    events={x["task"]:x for x in index}
    require(len(events)==len(index)==s.read(folder/"receipt.json")["tasks"],"unexpected events")
    outputs=[]
    audits=[]
    used=set()
    for row in rows:
        mode,image=row["mode"],row["image"]
        pool=op.response(t,events[row["pool_task"]])
        earlier=list(pool["incomplete"])
        known=set()
        decision=op.response(t,events[row["decision_task"]])
        for stage in stages(mode):
            final=stage==stages(mode)[-1]
            policies,checks,calls=recreate(t,events,row,pool["nodes"],stage,used)
            for r in checks:
                if r["pure"]:
                    known.add(r["task"])
                audits.append(dict(run=t.name,image=image,mode=mode,stage=stage,**r))
            partial=policies["partial"]
            earlier.extend(partial["incomplete"])
            if final:
                require(all(decision[k]==partial[k] for k in ("nodes","edges")) and
                        Counter(x["task"] for x in earlier)==Counter(x["task"] for x in decision["incomplete"]) and
                        (row["status"]=="ok")==bool(not earlier),"changed decision")
                policies={"registered":partial if not earlier else dict(nodes=[],edges=[]),**policies}
            outputs.append(dict(cond=mode,photo=image,stage=stage,final=final,graphs=policies,reference=row,
                                calls=calls,invalid=len(checks),pure=sum(x["pure"] for x in checks),
                                same=sum(len(x["identical"]) for x in checks),
                                conflict=sum(len(x["contradictory"]) for x in checks),
                                blocked=sum(len(x["blocked"]) for x in checks),
                                only_repeat=bool(earlier and all(x["task"] in known for x in earlier))))
    require(used=={k for k,e in events.items() if e["stage"] in ("relationships","review")},"lost calls")
    return seal,outputs,audits
