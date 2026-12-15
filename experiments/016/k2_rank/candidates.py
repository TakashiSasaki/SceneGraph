"""Build a strictly prefix-limited event view and one candidate pool for all four methods."""
from collections import Counter,defaultdict
from sources import bridge,history,digest,require,enc

LEX=bridge.LEXICON


def exposure(row):
    if row["outcome"]!="ok":
        return row["outcome"]
    return "usable" if row["nodes"] else "empty"


def candidates(record,source,index,clip):
    feature=record["features"]
    ident=source["id"]
    t=record["t_ms"]
    key=record["entity_id"]
    track=index["entities"][key]
    older=[e for e in track if e["t_ms"]<t and e.get("status","observed")=="observed"]
    prev=older[-1] if older else None
    path=history.route(index["entities"],key,t)
    require(all(r["t_ms"]<=t for r in path["links"]) and
            all(e["knowledge_ms"]<=index["through_ms"] for e in track),"future route")
    attached=[n for n in source["nodes"] if source["frame_id"]+"."+str(n["id"])==record["event_id"]]
    raw,=attached
    words=list(dict.fromkeys(raw.get("names",[raw["label"]])))
    simple=" ".join(words+[feature[k] for k in sorted(feature.keys()-{"name","aliases"})])
    extended=simple
    if path["path"]:
        extended+=". Parent path: "+" / ".join(path["path"])
    if path["issues"]:
        extended+=". Unverified: "+", ".join(path["issues"])
    if prev:
        previous=prev["features"]
        extended+=". Previous observation: "+" ".join([previous["name"]]+[previous[k] for k in
                                                   sorted(previous.keys()-{"name","aliases"})])
    return dict(id=ident,clip=clip,entity=key,frame_id=record["frame_id"],event_id=record["event_id"],
                t_ms=t,bbox=record["bbox"],task_id=source["task_id"],source_run=source["source_run"],
                I2=simple,I4=extended,features=feature,labels=words,previous=prev["event_id"] if prev else None,
                previous_ms=prev["t_ms"] if prev else None,route=path,
                conflict=len({bridge.canonical(x) for x in words})>1)


def partition(frames,outputs,questions,expected):
    clip,={r["segment"] for r in questions}
    limit,={r["at_ms"] for r in questions}
    condition,={r["condition"] for r in outputs}
    require(all(f["clip_id"]==clip and "K2" in f["selected"] for f in frames),"mixed clips or selection")
    eligible=[dict(f,through_ms=limit) for f in frames if f["t_ms"]<=limit]
    permitted={f["frame_id"] for f in eligible}
    batch={r["frame_id"]:r for r in outputs if r["frame_id"] in permitted}
    require(len(batch)==len(permitted)==len(eligible),"missing input or duplicate frame")
    events,assoc,problems=bridge.convert(eligible,batch,"features")
    # Both R6 decoders can supply a name; add the alternate to the searchable lexical fields.
    alternate={r["frame_id"]+"."+str(n["id"]):n["names"] for r in batch.values() for n in r["nodes"]
               if n.get("names")}
    for e in events:
        if e["event_id"] in alternate:
            terms=e["features"]["aliases"]
            for raw in alternate[e["event_id"]]:
                name=bridge.canonical(raw)
                terms.extend([name,raw,*LEX.get(name,[])])
            e["features"]["aliases"]=list(dict.fromkeys(terms))
    if eligible:
        index=history.index_frames(eligible,events,"K2")
    else:
        index=dict(index_id=digest(["empty",clip,condition,limit]),through_ms=limit,entities={},aliases={})
    pool=[]
    for key,track in sorted(index["entities"].items()):
        visible=[r for r in track if r.get("status","observed")=="observed"]
        if visible:
            r=visible[-1]
            pool.append(candidates(r,batch[r["frame_id"]],index,clip))
    require(all(r["t_ms"]<=limit and r["frame_id"] in permitted for r in pool),"late candidate")
    status=Counter(exposure(r) for r in batch.values())
    note=("before_first_frame" if not eligible else "all_failed" if not (status["usable"]+status["empty"])
          else "all_empty" if not status["usable"] else "no_eligible_entities" if not pool else "candidates")
    materials=dict(condition=condition,clip=clip,at_ms=limit,expected_k2=expected,
                   source_frames=len(frames),offered=len(eligible),statuses=dict(status),events=len(events),
                   visible_tracks=len(pool),problems=problems,note=note,question_count=len(questions),
                   index_id=index["index_id"],pool_sha256=digest(pool),retained_frames=sorted(permitted))
    qrows=[]
    positions={r["entity"]:k for k,r in enumerate(pool)}
    for q in questions:
        target=history.parsed(q)["target"]
        native2=bridge.answer(index,q,2)
        require(native2["state"]=="unsupported" and not native2["ranked"],"changed I2 last-seen support")
        for level,result in (("I2",bridge.answer(index,dict(q,mode="find"),2)),("I4",bridge.answer(index,q,4))):
            lexical=[positions[h["entity_id"]] for h in result["ranked"]]
            require(len(set(lexical))==len(lexical) and
                    all(pool[i]["t_ms"]==h["last_seen_ms"] for i,h in zip(lexical,result["ranked"],strict=True)),
                    "lexical candidate mismatch")
            qrows.append(dict(id=q["query_id"],query=q["text"],target=target,level=level,
                              native_state=native2["state"] if level=="I2" else result["state"],
                              lexical_state=result["state"],lexical=lexical,
                              lexical_scores={str(i):r["score"] for i,r in zip(lexical,result["ranked"],strict=True)}))
    stamped=[r for k in sorted(index["entities"]) for r in index["entities"][k]]
    return dict(info=materials,regions=pool,queries=qrows,tracking=assoc,events=stamped)


def make_partitions(source,midpoint=False):
    frames=defaultdict(list)
    per_arm=defaultdict(list)
    for f in source["metadata"].values():
        frames[f["clip_id"]].append(f)
    for r in source["observed"]:
        clip=source["metadata"][r["frame_id"]]["clip_id"]
        per_arm[r["condition"],clip].append(r)
    queries=defaultdict(list)
    for row in source["questions"]:
        q=dict(row)
        if midpoint:
            q.update(query_id=q["query_id"]+"-prefix",at_ms=q["at_ms"]//2)
        queries[q["segment"],q["at_ms"]].append(q)
    parts=[]
    for (clip,t),qs in sorted(queries.items()):
        for c in source["conditions"]:
            parts.append(partition(frames[clip],per_arm[c,clip],qs,source["expected"][clip]))
    return parts


def encoder_input(source,parts):
    targets=sorted({q["target"] for group in parts for q in group["queries"]})
    # Do not include any crop later than the actual observation selected for a given entity.
    photos={}
    texts=set()
    def crop(ident,box):
        image=dict(id=ident,image_sha256=source["frames"][ident]["sha256"],bbox=box)
        key=digest(image)
        photos[key]=image
        return key
    positions={}
    for group in parts:
        local={e["event_id"]:e for e in group["events"]}
        ids={v["frame_id"]:v["id"] for v in source["frames"].values()}
        for r in group["regions"]:
            texts.update([r["I2"],r["I4"]])
            current=crop(r["id"],r["bbox"])
            earlier=current
            if r["previous"] is not None:
                prev=local[r["previous"]]
                require(prev["t_ms"]<r["t_ms"] and prev["entity_id"]==r["entity"],"bad prior")
                earlier=crop(ids[prev["frame_id"]],prev["bbox"])
            positions[digest(r)]=[current,earlier]
    photo_ids={k:n for n,k in enumerate(sorted(photos))}
    captions=["a photo of a "+LEX[t][0]+"." for t in targets]
    documents=sorted(texts)
    inputs=dict(e5=["query: "+t for t in targets]+["passage: "+d for d in documents],
                captions=captions,images=[photos[k] for k in sorted(photos)])
    return dict(inputs=inputs,queries={k:i for i,k in enumerate(targets)},
                docs={k:i+len(targets) for i,k in enumerate(documents)},
                refs={k:[photo_ids[a],photo_ids[b]] for k,(a,b) in positions.items()})


def ranked(group,plan,vectors):
    info=group["info"]
    pool=group["regions"]
    require(digest(pool)==info["pool_sha256"],"different common pool")
    ids=list(range(len(pool)))
    refs=[plan["refs"][digest(r)] for r in pool]
    for q in group["queries"]:
        qi=plan["queries"][q["target"]]
        tx,im=[],[]
        for r,(a,b) in zip(pool,refs,strict=True):
            level=q["level"]
            t=vectors["e5"][plan["docs"][r[level]]]
            tx.append(float(t@vectors["e5"][qi]))
            img=vectors["images"]
            v=img[a] if level=="I2" else (img[a]+img[b])/2.
            im.append(float(v@vectors["captions"][qi]))
        order=dict(lexical=q["lexical"],e5=enc.ranks(ids,tx),siglip=enc.ranks(ids,im))
        order["fusion"],fusion=enc.rrf(ids,order.values())
        ff=[float(fusion[i]) for i in ids]
        stats={}
        for method,items in order.items():
            if method=="lexical":
                sc=[q["lexical_scores"].get(str(i)) for i in ids]
            else:
                require(sorted(items)==ids,"ranker changed pool")
                sc={"e5":tx,"siglip":im,"fusion":ff}[method]
            best=items[0] if items else None
            tied=sum(sc[i]==sc[best] for i in items) if items else 0
            detail=dict(top=best,returned=len(items),tied=tied,
                        lexical_top=bool(items and best in q["lexical"]),
                        literal_in_three=any(i in q["lexical"] for i in items[:3]))
            if items:
                row=pool[best]
                detail.update(event=row["event_id"],frame=row["frame_id"],t_ms=row["t_ms"],
                              has_parent=bool(row["route"]["path"]) if q["level"]=="I4" else None,
                              issues=row["route"]["issues"] if q["level"]=="I4" else None)
            stats[method]=detail
        yield dict(condition=info["condition"],clip=info["clip"],at_ms=info["at_ms"],pool=info["pool_sha256"],
                   **q,method=stats,orders=order,e5=tx,siglip=im,fusion=ff)
