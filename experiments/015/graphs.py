"""Build the 36 planned graphs from source, full-image and unordered pair calls."""
from collections import Counter
from itertools import combinations
from sg_log import ROOT, digest, packed, write
from catalog import FIXED
import vision as v
from detector import iou


def source_ids(name, ident):
    return ["D00/"+ident if x=="D" else
            x[1]+("/objects/" if x[0]=="O" else "/joint/")+ident for x in name.split("+")]


def pools(j,ident):
    out={}
    for name in ("OQ","OG","JQ","JG","D"):
        data=j.result(source_ids(name,ident)[0])
        out[name]=None if data is None else [
            {**n,"uid":name+"/"+n["id"],"origin":name} for n in data["nodes"]]
    for name in ("OQ","OG","JQ","JG"):
        out[name+"+D"]=None
        if out[name] is None or out["D"] is None:
            continue
        out[name+"+D"]=merge(out[name],out["D"])[0]
    return out


def merge(nodes, additions, threshold=.8):
    chosen=list(nodes)
    trace=[]
    for rank,n in enumerate(additions,1):
        matches=[(iou(n["bbox"],k["bbox"]),k["uid"]) for k in chosen if k["label"]==n["label"]]
        overlap,match=max(matches,default=(0,None))
        trace.append(dict(uid=n["uid"],rank=rank,best_match=match,iou=overlap,kept=overlap<threshold))
        if overlap<threshold:
            chosen.append(n)
    return chosen,trace


def order(ident,n):
    return digest([ident,n["label"],n["bbox"]]),n["uid"]


def make_request(m,ident,raw,nodes,method,description=None):
    ns=sorted(nodes,key=lambda n:order(ident,n))
    meta={"original_sha256":digest(raw)}
    if method=="P":
        if len(ns)!=2:
            raise ValueError("P needs two nodes")
        image,rect,boxes=v.crop(raw,ns)
        meta.update(crop_xyxy=rect,quality=95,subsampling=0,margin=.05)
        ids=["A","B"]
        prompt=("Consider only the two supplied object candidates. Their boxes are normalized xyxy relative "
                "to this crop. Report all visible directed relations between them, considering both directions. ")
    else:
        image=raw
        boxes=[n["bbox"] for n in ns]
        ids=[f"n{i+1}" for i in range(len(ns))]
        prompt=("Identify all visible directed relationships between the supplied object candidates in this image. "
                "Boxes are normalized xyxy relative to the original image. ")
        if method=="text":
            image=None
            prompt=("Extract only directed relationships explicitly supported by the description. "
                    "Quote the shortest exact substring supporting each edge in quote. "
                    "Omit ambiguous object identities. ")
            meta["description"]=description
    meta["display"]={i:n["uid"] for i,n in zip(ids,ns)}
    displayed=[dict(id=i,label=n["label"],bbox=b) for i,n,b in zip(ids,ns,boxes)]
    prompt+=("Use only different candidate IDs. Predicates are on, holding, wearing, riding. "
             "Return an empty edges array when unsupported. Do not guess. Candidates: "
             +packed(displayed).decode())
    if method=="text":
        prompt+="\nDescription: "+description
    spec=v.request(m,prompt,image,v.obj(edges=v.edges(ids,method=="text")))
    return spec,image,meta


def decode(result,meta):
    edges,issues=[],[]
    seen=set()
    if result is None:
        return {"edges":[],"issues":[{"reason":"missing"}]}
    ids=meta["display"]
    for pos,e in enumerate(result["data"]["edges"]):
        reason=None
        if not isinstance(e,dict) or not all(isinstance(e.get(k),str) for k in ("subject_id","predicate","object_id")):
            reason="malformed"
        elif e["subject_id"] not in ids or e["object_id"] not in ids:
            reason="unknown"
        elif e["subject_id"]==e["object_id"]:
            reason="self"
        elif e["predicate"] not in v.PREDS:
            reason="predicate"
        else:
            key=ids[e["subject_id"]],e["predicate"],ids[e["object_id"]]
            if key in seen:
                reason="duplicate"
            else:
                edge=dict(subject_id=key[0],predicate=key[1],object_id=key[2])
                if "description" in meta:
                    quote=e.get("quote")
                    start=meta["description"].find(quote) if isinstance(quote,str) and quote.strip() else -1
                    if start<0:
                        reason="unsupported_quote"
                    else:
                        edge.update(quote=quote,span=[start,start+len(quote)])
                if not reason:
                    seen.add(key)
                    edges.append(edge)
        if reason:
            issues.append(dict(position=pos,reason=reason))
    return {"edges":edges,"issues":issues}


def edge_key(e):
    return e["subject_id"],e["predicate"],e["object_id"]


def pair_key(ns):
    return tuple(sorted(n["uid"] for n in ns))


def link_id(m,method,ident,name,ns):
    suffix="+".join(x.replace("/","-") for x in pair_key(ns)) if method=="P" else name
    return f"link/{m}/{method}/{ident}/{suffix}"


def jobs(c,ident,ns):
    m,method,name=c["relation_model"],c["method"],c["nodes"]
    if not ns or len(ns)<2 or method not in ("F","P","text"):
        return
    for group in (combinations(ns,2) if method=="P" else [ns]):
        yield link_id(m,method,ident,name,group),list(group)


def prerequisites(j,ident):
    for t in [f"{m}/{s}/{ident}" for m in "QG" for s in ("objects","joint","description")]+["D00/"+ident]:
        if t not in j.tasks or j.tasks[t]["state"] in ("planned","running"):
            raise ValueError("complete sources first: "+t)


def scoped_request(m,ident,raw,group,method,description):
    spec,image,meta=make_request(m,ident,raw,group,method,description)
    # Cache scope is a local provenance restriction, never part of the prompt.
    spec["source_scope"]=sorted(set(n["origin"] for n in group))
    return spec,image,meta


def expand(j,r,m):
    ident=r["id"]
    prerequisites(j,ident)
    candidates=pools(j,ident)
    raw=(ROOT/r["path"]).read_bytes()
    unique={}
    for c in sorted(FIXED,key=lambda x:len(x["models"])):
        if c["relation_model"]!=m:
            continue
        name,method=c["nodes"],c["method"]
        for tid,group in jobs(c,ident,candidates[name]):
            if tid in unique:
                continue
            origins=sorted(set(n["origin"] for n in group))
            parents=source_ids("+".join(origins) if method=="P" else name,ident)
            description=None
            if method=="text":
                parents.append(m+"/description/"+ident)
                answer=j.result(parents[-1])
                if answer is None:
                    j.plan(tid,c["condition_id"],method,ident,parents,[r["sha256"]])
                    j.skip(tid,"description unavailable")
                    continue
                description=answer["text"]
            spec,image,meta=scoped_request(m,ident,raw,group,method,description)
            j.plan(tid,c["condition_id"],method,ident,parents,[r["sha256"]],meta)
            unique[tid]=(spec,group,method,description)
    return unique,raw


def infer(j,sources,m):
    # Expand every actual request before dispatch, also for an interrupted phase.
    for r in sources:
        expand(j,r,m)
    j.snapshot()
    if not any(t["task_id"].startswith("link/"+m+"/") and t["state"] in ("planned","running")
               for t in j.tasks.values()):
        return
    with v.Server(m,j.folder).running() as server:
        for r in sources:
            planned,raw=expand(j,r,m)
            for tid,(spec,group,method,description) in planned.items():
                if j.tasks[tid]["state"] not in ("planned","running"):
                    continue
                def call(folder):
                    image=raw
                    if method=="P":
                        image=v.crop(raw,sorted(group,key=lambda n:order(r["id"],n)))[0]
                        write(folder/"crop.jpg",image)
                    if method=="text":
                        image=None
                    return server.call(folder,spec,image,method)
                j.execute(tid,spec,call)
            print("links"+m,r["id"],len(planned),j.snapshot()["outcomes"],flush=True)


def dependency(j,t):
    row=j.tasks[t]
    return dict(task_id=t,response_artifact_id=row.get("response_artifact_id"),
                outcome=row.get("outcome",row["state"]))


def summarize(j,c,ident,ps):
    m,method,name=c["relation_model"],c["method"],c["nodes"]
    ns=ps[name]
    parents=source_ids(name,ident)
    if method=="text":
        parents.append(m+"/description/"+ident)
    if ns is None or any(j.tasks[p].get("outcome")!="ok" for p in parents):
        return parents,None
    edges,issues,failed,verification=[],[],[],[]
    seen=set()
    def collect(t,meta):
        result=j.result(t)
        decoded=decode(result,meta)
        if result is None:
            failed.append(t)
        for e in decoded["edges"]:
            if edge_key(e) not in seen:
                edges.append({**e,"task_id":t})
                seen.add(edge_key(e))
        issues.extend({**i,"task_id":t} for i in decoded["issues"])
    if method=="joint":
        collect(parents[0],{"display":{n["id"]:n["uid"] for n in ns}})
    elif method=="verify":
        base=f"graph/A-O{m}-F{m}/{ident}"
        parents.append(base)
        first=j.result(base)
        if first is None:
            return parents,None
        failed.extend(first["failed"])
        issues.extend(first["issues"])
        lookup={n["uid"]:n for n in ns}
        cache={}
        for edge in first["edges"]:
            pair=[lookup[edge[k]] for k in ("subject_id","object_id")]
            t=link_id(m,"P",ident,name,pair)
            if t not in cache:
                parents.append(t)
                result=j.result(t)
                decoded=decode(result,j.tasks[t]["meta"])
                if result is None:
                    failed.append(t)
                issues.extend({**i,"task_id":t} for i in decoded["issues"])
                cache[t]={edge_key(e) for e in decoded["edges"]}
            keep=edge_key(edge) in cache[t]
            verification.append(dict(original=edge,task_id=t,decision="missing" if t in failed else
                                     "keep" if keep else "remove"))
            if keep:
                edges.append({**edge,"verification_task_id":t})
    else:
        for t,_ in jobs(c,ident,ns):
            parents.append(t)
            collect(t,j.tasks[t]["meta"])
    trace=merge(ps[name.split("+")[0]],ps["D"])[1] if "+" in name else []
    counts=dict(n=len(ns),p=len(ns)*(len(ns)-1)//2,e=len(edges),missing=len(failed),
                issues=dict(Counter(x["reason"] for x in issues)))
    return parents,dict(nodes=ns,edges=edges,issues=issues,counts=counts,
                        failed=failed,verification=verification,merge=trace)


def assemble(j,sources):
    for r in sources:
        ident=r["id"]
        prerequisites(j,ident)
        ps=pools(j,ident)
        for c in sorted(FIXED,key=lambda x:x["method"]=="verify"):
            tid="graph/"+c["condition_id"]+"/"+ident
            parents,output=summarize(j,c,ident,ps)
            refs=[dependency(j,p) for p in parents]
            if any(x["outcome"] in ("planned","running") for x in refs):
                raise ValueError("complete link stages before assembly: "+tid)
            if output is None:
                j.skip(tid,refs)
                continue
            if len(c["models"])==1:
                m=c["models"]
                if not all(n["origin"] in ("O"+m,"J"+m) for n in output["nodes"]):
                    raise ValueError("mixed provenance: "+tid)
                for p in parents:
                    for target in (p,j.tasks[p].get("reused_from",p)):
                        if not target.startswith((m+"/","graph/A-O"+m+"-F"+m+"/","link/"+m+"/")):
                            raise ValueError("mixed inference: "+target)
                        if any(not x.startswith(m+"/") for x in j.tasks[target]["parent_task_ids"]):
                            raise ValueError("mixed inference parents: "+target)
            j.execute(tid,dict(condition=c,dependencies=refs),lambda folder:output,cacheable=False)
        print("assembled",ident,j.snapshot()["states"],flush=True)
