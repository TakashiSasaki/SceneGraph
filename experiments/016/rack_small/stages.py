"""Scoring begins here, after candidate construction. All published boxes compete in official assignments."""
from pool import (np,Counter,defaultdict,require,MODES,CUTS,PLAN,EXP,sha,read,category,answer,rack,t,w,windows)
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

EPS = 1e-12
KEYS = ["raw","above","nonempty","registered","right_type","after_nms","after_merge","matched"]


def small(doc):
    return [r for r in doc["objects"] if min(r["xywh"][2:])<32]


def overlaps(points,bb):
    g = np.array(bb)
    inter = np.maximum(0,np.minimum(points[:,2:],g[2:])-np.maximum(points[:,:2],g[:2])).prod(axis=1)
    union = np.prod(points[:,2:]-points[:,:2],axis=1)+np.prod(g[2:]-g[:2])-inter
    return np.divide(inter,union,out=np.zeros_like(inter),where=union>0.)


def joint(refs,nodes):
    gt = sorted(refs,key=lambda g:g["id"])
    preds = sorted(nodes,key=lambda r:r["id"])
    xy = np.array([n["bbox"] for n in preds]).reshape(-1,4)
    overlap = np.array([overlaps(xy,g["bbox"]) for g in gt]).reshape(len(gt),len(preds))
    masks = {"geometry":np.ones(overlap.shape,dtype=bool)}
    for mode in MODES[1:]:
        cats = [category(n,mode) for n in preds]
        masks[mode] = np.array([[g["category"]==name for name in cats] for g in gt],dtype=bool).reshape(overlap.shape)
    return gt,preds,overlap,masks


def solve(data,mode,threshold):
    refs,nodes,matrix,masks = data
    allowed = (matrix>=threshold-EPS)&masks[mode]
    weights = np.where(allowed,min(matrix.shape)+1+matrix,0.)
    l,r = linear_sum_assignment(weights,maximize=True)
    return {refs[i]["id"]:nodes[j]["id"] for i,j in zip(l,r) if allowed[i,j]}


def project_ref(g,window,doc):
    src = window["src"]
    W,H = doc["width"],doc["height"]
    x,y,a,b = g["xywh"]
    l,t0,r,d = src.get("rect",[0,0,W,H])
    mw,mh = window["model_wh"]
    wx,wy = max(0,min(x+a,r)-max(x,l)),max(0,min(y+b,d)-max(y,t0))
    fraction = wx*wy/(a*b)
    bw,bh = wx*mw/(r-l),wy*mh/(d-t0)
    local = None if not fraction else [(max(x,l)-l)*mw/(r-l),(max(y,t0)-t0)*mh/(d-t0),bw,bh]
    return dict(photo=doc["id"],frame_id=doc["frame_id"],target=g["id"],category=g["category"],
                short_px=min(a,b),source=src["id"],factor=src.get("factor",1),input_wh=[mw,mh],
                coverage=fraction,projected_xywh=local,projected_short=min(bw,bh))


def edge(window,k,overlap,group):
    q,i = divmod(k,900)
    return dict(record=window["src"]["id"],factor=window["src"].get("factor",1),query=q,index=i,
                iou=float(overlap),score=float(window["score"][k]),decoded=window["decoded"].get(k),
                label=window["names"].get(k),word=rack.WORDS[q] if group=="single" else None)


def inspect_raw(bank,docs,groups):
    projections,lookup,closest = [],defaultdict(list),{}
    for group in groups:
        for doc in docs.values():
            for window in windows(bank,group,doc["id"],"all"):
                src = window["src"]
                for g in small(doc):
                    xy = project_ref(g,window,doc)
                    if group==groups[0]:
                        projections.append(xy)
                    else:
                        require(window["model_wh"]==bank[groups[0],src["id"]]["model_wh"],"input projection drift")
                    if xy["coverage"]==0:
                        continue
                    ious = overlaps(window["boxes"],g["bbox"])
                    require(ious.max()<=xy["coverage"]+EPS,"IoU above feasible fraction")
                    key = group,doc["id"],g["id"]
                    k = int(np.argmax(ious))
                    where = key+(xy["factor"],)
                    if where not in closest or closest[where]["iou"]<ious[k]:
                        closest[where] = edge(window,k,ious[k],group)
                    for k in np.flatnonzero(ious>=.30-EPS).tolist():
                        lookup[key].append(edge(window,k,ious[k],group))
    require(len(projections)==58*21 and len(closest)==58*3*len(groups),"lost scope")
    return projections,lookup,closest


def limited(edges,factors,level):
    return [e for e in edges if e["factor"] in factors and e["iou"]>=level-EPS]


def upper(eligible):
    """Maximum number of distinct short targets reachable without reusing any query slot."""
    keys = {}
    hits = []
    for i,row in enumerate(eligible):
        for e in row:
            ident = e["record"],e["query"],e["index"]
            hits.append((i,keys.setdefault(ident,len(keys))))
    if not hits:
        return 0
    a,b = zip(*hits)
    mat = csr_matrix((np.ones(len(hits)),(a,b)),shape=(len(eligible),len(keys)))
    return int(np.count_nonzero(maximum_bipartite_matching(mat,perm_type="column")>=0))


def upper_rows(lookup,docs,groups,forced):
    rows = []
    labels = list(MODES) if forced else ["geometry"]
    for group in groups:
        for source,factors in t.SOURCES.items():
            if forced and source not in PLAN["sources"]:
                continue
            for level in PLAN["scoring"]:
                pool = [(g,limited(lookup[group,doc["id"],g["id"]],factors,level))
                        for doc in docs.values() for g in small(doc)]
                for mode in labels:
                    filtered = [[e for e in edges if mode=="geometry" or
                                category({"label":e["word"]},mode)==g["category"]] for g,edges in pool]
                    for cut in CUTS:
                        passing = [[e for e in edges if cut==0. or e["score"]>cut] for edges in filtered]
                        values = [e["score"] for edges in passing for e in edges]
                        rows.append(dict(group=group,source=source,iou=level,profile=mode,cut=cut,
                                         overlapping_pairs=len(values),independent=sum(map(bool,passing)),
                                         one_to_one_upper=upper(passing),best_score=max(values,default=None)))
    return rows


def candidate_info(e,bank,group,code,merged,forced,cut):
    window = bank[group,e["record"]]
    ndx = e["query"]*900+e["index"]
    local = window["post"][code][1].get(ndx) if e["score"]>cut else None
    name = e["word"] if forced else e["label"]
    kept = local and local["kept"]
    src = local["new_id"] if kept else None
    effect,link = merged[e["record"],src] if kept else (None,None)
    return dict(e,used_label=name,pass_local=bool(kept),local_id=src,
                suppressed_by=local["match"] if local and not kept else None,
                merge=effect,merged_id=link if effect=="kept" else None,
                overlap_id=link if effect=="duplicate" else None)


def stage(g,edges,mode,cut,assigned,forced):
    """Nested eligibility sets. Class is never read in the geometry-only profile."""
    above = [e for e in edges if e["score"]>cut]
    nonempty = above if forced else [e for e in above if e["decoded"]]
    named = [e for e in nonempty if e["used_label"]]
    legal = [e for e in named if mode=="geometry" or category(dict(label=e["used_label"]),mode)==g["category"]]
    nms = [e for e in legal if e["pass_local"]]
    joined = [e for e in nms if e["merge"]=="kept"]
    target = assigned.get(g["id"])
    require(target is None or target in {e["merged_id"] for e in joined},"unexplained assignment")
    rivals = {cand:obj for obj,cand in assigned.items() if cand in {e["merged_id"] for e in joined}
              and obj!=g["id"]}
    pools = [edges,above,nonempty,named,legal,nms,joined]
    values = [len(b) for b in pools]+[int(target is not None)]
    reasons = ["no_overlap","score","empty_label","not_in_query","wrong_type","within_nms","merge","competing"]
    reason = next((s for s,v in zip(reasons,values,strict=True) if not v),"hit")
    if reason=="merge":
        causes = sorted(set(e["merge"] for e in nms))
        reason = "+".join(causes)
    if reason=="competing":
        require(len(rivals)==len(joined),"free candidate lost")
    return dict(counts=values,reason=reason,candidate=target,rivals=rivals)


def qa(doc,obs,mode):
    result = obs["answers"][mode]
    wanted = [r for r in doc["objects"] if r["id"] in doc["left"]]
    left_ids = set(result["left"])
    left = [r for r in obs["nodes"] if r["id"] in left_ids]
    matches = solve(joint(wanted,left),mode,.50)
    chosen = result["pallet"]
    bottom = next(g for g in doc["objects"] if g["id"]==doc["lowest"])
    n = next((r for r in obs["nodes"] if r["id"]==chosen),None)
    exact = n is not None and t.iou(n["bbox"],bottom["bbox"])>=.50-EPS
    count = result["count"]
    return dict(left_true=len(wanted),left_pred=count,left_supported=len(matches),left_error=abs(count-len(wanted)),
                left_exact=int(count==len(wanted)),left_complete=int(len(matches)==count==len(wanted)),
                lowest=int(exact))


def validate_original(key,fid,score,mode,assigned,meta,questions):
    expected = {x["target"]:x["candidate"] for x in score["box_scores"][mode]["matches"]}
    require(assigned==expected,"primary one-to-one IDs differ "+key+"/"+fid+"/"+mode)
    if mode!="geometry":
        old = w.qa(score,mode)
        require(all(questions[k]==old[v] for k,v in [("left_true","expected"),("left_pred","predicted"),
                ("left_supported","correct"),("left_exact","exact"),("left_complete","complete"),
                ("lowest","lowest_ok")]),"derived question drift")


def evaluate(bank,cases,docs,lookup,base_scores,meta):
    details,table,photo_rows,recovered = [],[],[],{}
    for tag,cfg in cases.items():
        group,source,code,cut = [cfg[k] for k in ["group","source","code","cut"]]
        counter = defaultdict(Counter)
        forced = cfg["forced"]
        for fid,doc in docs.items():
            obs = cfg["photos"][fid]
            nodes = obs["nodes"]
            matrix = joint(doc["objects"],nodes)
            lookup_merge = {(key,n):(reason,link) for key,n,reason,link in obs["trace"]}
            require(len(lookup_merge)==len(obs["trace"]),"duplicate merge source")
            cuts = {g["id"]:[candidate_info(e,bank,group,code,lookup_merge,forced,cut)
                            for e in limited(lookup[group,fid,g["id"]],t.SOURCES[source],.3)]
                    for g in small(doc)}
            for mode in MODES:
                questions = qa(doc,obs,mode) if mode!="geometry" else {}
                for level in PLAN["scoring"]:
                    hits = solve(matrix,mode,level)
                    if not forced and level==.5:
                        validate_original(tag,fid,base_scores[tag,fid],mode,hits,meta,questions)
                    scores = counter[mode,level]
                    scores.update(candidates=len(nodes),total_matches=len(hits),unassigned=len(nodes)-len(hits))
                    if level==.5:
                        scores.update(questions)
                        photo_rows.append(dict(condition=tag,profile=mode,photo=fid,n=len(nodes),
                                               matched=len(hits),unassigned=len(nodes)-len(hits),
                                               small=sum(g["id"] in hits for g in small(doc)),
                                               **{k:questions.get(k) for k in ("left_true","left_pred","left_supported",
                                                  "left_error","left_exact","left_complete","lowest")}))
                    recovered[tag,mode,level,fid] = set(hits)
                    for g in small(doc):
                        eligible = [e for e in cuts[g["id"]] if e["iou"]>=level-EPS]
                        result = stage(g,eligible,mode,cut,hits,forced)
                        scores.update({name:int(v>0) for name,v in zip(KEYS,result["counts"],strict=True)})
                        scores["miss_"+result["reason"]] += 1
                        details.append(dict(condition=tag,photo=fid,target=g["id"],iou=level,profile=mode,**result,
                            above=[e for e in eligible if e["score"]>cut] if mode=="geometry" else None))
        for (mode,level),s in counter.items():
            require(sum(v for k,v in s.items() if k.startswith("miss_"))==58,"incorrect denominator")
            if not forced and level==.5:
                old = meta["groups"][tag]["localization"][mode]
                require(s["matched"]==old["size"]["short_lt32px"]["matched"] and
                        s["total_matches"]==old["matched"] and s["unassigned"]==old["unmatched_candidates"],
                        "parent summary changed")
            lost = lambda field:s["miss_"+field]
            table.append(dict(condition=tag,forced=forced,profile=mode,iou=level,cut=cut,
                        **{k:s[k] for k in KEYS},no_overlap=lost("no_overlap"),score_loss=lost("score"),
                        empty=lost("empty_label"),not_in_query=lost("not_in_query"),wrong_type=lost("wrong_type"),
                        suppressed=lost("within_nms"),border=lost("border"),duplicate=lost("duplicate"),
                        mixed=lost("border+duplicate"),competing=lost("competing"),
                        candidates=s["candidates"],total_matches=s["total_matches"],unassigned=s["unassigned"],
                        **{k:s[k] if level==.5 and mode!="geometry" else None for k in
                           ("left_true","left_pred","left_supported","left_exact","left_complete","lowest")},
                        left_mae=round(s["left_error"]/6,5) if level==.5 and mode!="geometry" else None))
    return details,table,photo_rows,recovered
