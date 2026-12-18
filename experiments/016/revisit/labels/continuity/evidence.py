"""Score the last recorded observation of a pointed-to item, without claiming current presence."""
from collections import Counter,defaultdict

from build import require


def latest_by_track(tracks,frames,through):
    """Choose the latest observation for each candidate before seeing any reference ID."""
    latest={}
    for uid,tid in tracks.items():
        frame,node=uid.rsplit(".",1)
        time=frames[frame]
        if time<=through:
            if tid in latest:
                require(latest[tid][0]!=time,"collision in the same photo")
            if tid not in latest or time>latest[tid][0]:
                latest[tid]=(time,frame,node)
    return latest


def ancestor_chain(objects,key):
    path=[key]
    relations=[]
    while objects[key]["parent"]!="room":
        g=objects[key]
        key=g["parent"]
        require(key in objects and key not in path,"broken physical route")
        path.append(key)
        relations.append(g["predicate"])
    return path,relations


def routes(edges):
    index=defaultdict(set)
    for e in edges:
        if e["predicate"] in {"inside","part_of","located_in","on"}:
            index[e["subject_id"]].add((e["predicate"],e["object_id"]))
    return dict(index)


def trace(node,index):
    path=[node]
    relations=[]
    while node in index:
        if len(index[node])!=1:
            return path,relations,"ambiguous"
        p,node=next(iter(index[node]))
        if node in path:
            return path,relations,"cycle"
        path.append(node)
        relations.append(p)
    return path,relations,"returned" if relations else "unknown"


def targets(batches):
    """Last picture where each reference identity had pixels. One anchor per physical identity/visit."""
    def visible(pair):
        result={}
        for f in pair:
            for key,g in f["objects"].items():
                if g["pixels"]>0 and g["role"] in ("item","container"):
                    result[key]=f
        return result
    for old,now in zip(batches,batches[1:]):
        keys=visible(old)
        seen=visible(now)
        meta=now[-1]["meta"]
        for key,source in sorted(keys.items()):
            goal=seen.get(key,source)
            oldobj=source["objects"][key]
            if key not in now[-1]["objects"]:
                change="removed"
                require(meta["visit"]=="removed" and key=="focus","missing subject")
            elif key not in seen:
                change="not_visible"
            elif key in meta["changed"]:
                change="moved_same" if oldobj["parent"]==goal["objects"][key]["parent"] else "moved_parent"
            else:
                change="fixed"
            yield source,key,meta["t_ms"],goal,change
    if len(batches)==4:
        previous=visible(batches[1])
        if "focus" in previous:
            old=previous["focus"]
            require("focus" not in batches[-1][0]["objects"] and "replacement" in batches[-1][0]["objects"],
                    "unexpected substitute")
            yield old,"focus",batches[-1][-1]["meta"]["t_ms"],old,"after_replacement"


def classify(source,key,through,goal,change,observed,answer,indices):
    g0=source["objects"][key]
    objs=goal["objects"]
    want=objs[key]
    expected=goal["meta"]
    require(g0["pixels"] and want["pixels"] and source["meta"]["t_ms"]<=expected["t_ms"]<=through,
            "invalid observation time")
    path,predicates=ancestor_chain(objs,key)
    target=[objs[k]["typed_node"] for k in path]
    require(len(path)>1,"item or container directly in background")
    # Direct and full paths are scored on the same photo as the last observation.
    viable=all(objs[k]["pixels"] for k in path)
    head=source["meta"]["frame_id"]+"."+g0["typed_node"] if g0["typed_node"] else None
    record=dict(start=source["meta"]["id"],key=key,role=g0["role"],cut_ms=through,change=change,
                source=head,expected_frame=expected["id"],expected_ms=expected["t_ms"],
                expected_path=path,expected_nodes=target,expected_predicates=predicates,
                observed=observed,matched=answer)
    z=Counter(n=1,visible_first=int(want["pair"]),visible_path=int(viable),
              detected=int(want["typed"]),parent_detected=int(want["both"]),path_detected=int(all(target)))
    if observed is None:
        require(not head,"lost a usable anchor")
        z["no_start"]=1
        state="no_start"
        exact=False
    else:
        ms,fid,node=observed
        require(head and source["meta"]["t_ms"]<=ms<=through,"wrong cutoff")
        diff=ms-expected["t_ms"]
        exact=diff==0 and node==target[0]
        state=("older" if diff<0 else "newer" if diff>0 else "correct" if exact else "wrong_at_time")
        require(not exact or (fid==expected["frame_id"] and answer==key),"bad last sighting")
        z.update(answered=1,absolute_ms=abs(diff),exact_time=int(diff==0),
                 replacement=int(change=="after_replacement" and answer=="replacement"),
                 other_object=int(answer is not None and answer!=key),unassigned=int(answer is None))
        z[state]+=1
    record["state"]=state
    for rule in ("geo","relations"):
        if not observed:
            chain,verbs,status=[],[],"no_start"
        else:
            _,fid,node=observed
            chain,verbs,status=trace(node,indices[rule,fid])
        reported=status=="returned"
        direct=bool(exact and reported and chain[:2]==target[:2] and verbs[:1]==predicates[:1])
        full=bool(direct and chain==target and verbs==predicates)
        require(not full or viable,"matched an invisible chain")
        z[rule+"_reported"]=int(reported)
        z[rule+"_direct"]=int(direct)
        z[rule+"_full"]=int(full)
        z[rule+"_failed"]=int(reported and not full)
        record[rule]=dict(nodes=chain,predicates=verbs,status=status,direct=direct,full=full)
    return record,z


def timeline(frames,sol,indices):
    shots={f["meta"]["frame_id"]:f for f in frames}
    times={k:f["meta"]["t_ms"] for k,f in shots.items()}
    batches=[frames[j:j+2] for j in range(0,len(frames),2)]
    require(all(len(b)==2 and b[0]["meta"]["t_ms"]+700==b[1]["meta"]["t_ms"] for b in batches),
            "wrong grouping")
    log={b[-1]["meta"]["t_ms"]:latest_by_track(sol["tracks"],times,b[-1]["meta"]["t_ms"]) for b in batches[1:]}
    meaning={(fid,g["typed_node"]):k for fid,f in shots.items() for k,g in f["objects"].items() if g["typed_node"]}
    for source,key,through,goal,change in targets(batches):
        node=source["objects"][key]["typed_node"]
        found=None
        answer=None
        if node is not None:
            track=sol["tracks"][source["meta"]["frame_id"]+"."+node]
            found=log[through][track]
            answer=meaning.get(found[1:])
        yield classify(source,key,through,goal,change,found,answer,indices)
