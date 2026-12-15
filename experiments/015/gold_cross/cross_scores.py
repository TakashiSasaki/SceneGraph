"""Image-paired contrasts, including re-indexing each image by the displayed ground-truth subject."""
from collections import Counter
import json
from cross_plan import EXPERIMENT,gp,gs,lines,scoring,digest,read,require,wire

CELLS=("normal_object","normal_subject","swap_object","swap_subject")
CONTRASTS=(("normal_object","normal_subject"),("swap_object","swap_subject"),
           ("normal_object","swap_object"),("normal_subject","swap_subject"),
           ("original","normal_object"),("original","normal_subject"),("original","swap_object"))


def replay(folder,cfg,work):
    snap=gp.ec.Snapshot(folder)
    ids=[j["ticket"]["task_id"] for j in work]
    require(snap.config==cfg and read(folder/"manifest.json")["experiment"]==EXPERIMENT
            and list(snap.tasks)==ids and len(ids)==cfg["planned"]==cfg["attempt_cap"],"wrong tasks")
    gp.load_evidence(snap)
    events=list(gp.ec.prefix(folder/"tasks.jsonl"))
    require([e["task_id"] for e in events[:len(ids)] if e["state"]=="planned"]==ids
            and [s["task_id"] for s in snap.starts.values()]==ids
            and all(len(v)==1 for v in snap.history.values())
            and set(snap.starts)=={e["attempt_id"] for v in snap.history.values() for e in v},
            "order, missing trial or retry")
    rows=[]
    for j in work:
        row=gs.inspect(snap,j)
        require(row["attempts"]==1 and row["first_status"]==row["last_status"],"multiple attempts")
        rows.append(scoring.decorate(dict(row,mode="swap",arm="swap_subject"),gp.TARGET_KEYS))
    return rows


def validate(cells):
    r=cells["normal_object"]
    for k,x in cells.items():
        require(all(x[key]==r[key] for key in ("ident","case","split","group","model","target","gold_labels",
                                               "crop_sha256","crop_xyxy","conditions")),"different pair")
        swapped=k.startswith("swap_")
        ref=cells["swap_object"] if swapped else r
        require(x["mode"]==("swap" if swapped else "original")
                and x["order"]==(gp.TARGET_KEYS if k.endswith("_subject") else gp.SOURCE_KEYS)
                and all(x[key]==ref[key] for key in ("first_role","expected_directions","display","candidates")),
                "wrong orientation or order")
        if k.endswith("_subject"):
            require(x["canonical_sha256"]==ref["wire_sha256"],"different payload before key intervention")
    swap=cells["swap_object"]
    require(swap["display"]==dict(A=r["display"]["B"],B=r["display"]["A"])
            and swap["candidates"]==[dict(x,id=k) for x,k in zip(reversed(r["candidates"]),"AB",strict=True)]
            and {swap["first_role"],r["first_role"]}=={"A","B"},"not an exact exchange")


def contrast(cells,a,b):
    left,right=cells[a],cells[b]
    item=wire.pair_report.delta(left,right)
    ok=left["clean"] and right["clean"]
    return dict(item,source=a,target=b,source_task=left["task"],target_task=right["task"],
                source_role=left["first_role"],target_role=right["first_role"],clean=ok,
                clean_gain=ok and item["gain"],clean_loss=ok and item["loss"],
                same_empty=ok and left["normal_empty"] and right["normal_empty"],
                same_text=item["both_valid"] and left["raw_text"]==right["raw_text"],
                same_server=bool(left["server"]) and left["server"]==right["server"],
                first_values=[x["observed"]["first_value"] for x in (left,right)],
                first_subjects=[x["first_subject"] for x in (left,right)])


def paired(cells):
    validate(cells)
    ref=cells["normal_object"]
    hit={k:int(v["hit"]) for k,v in cells.items()}
    dn=hit["normal_subject"]-hit["normal_object"]
    ds=hit["swap_subject"]-hit["swap_object"]
    do=hit["normal_subject"]-hit["original"]
    da,db=(dn,ds) if ref["first_role"]=="A" else (ds,dn)
    return dict(case=ref["case"],model=ref["model"],ident=ref["ident"],group=ref["group"],
                original_subject=ref["first_role"],split=ref["split"],hits=hit,clean=all(cells[k]["clean"] for k in CELLS),
                normal_delta=dn,swap_delta=ds,interaction=ds-dn,interaction_original=ds-do,
                subject_A_delta=da,subject_B_delta=db,role_interaction=da-db,
                outcomes={k:v["outcome"] for k,v in cells.items()},tasks={k:v["task"] for k,v in cells.items()})


def count(rows):
    return dict(scoring.counts(rows),
                first_values=Counter(x["observed"]["first_value"] or "unobserved" for x in rows),
                first_subjects=Counter(x["first_subject"] or "unobserved" for x in rows),
                subject_role=Counter(x["first_role"] for x in rows))


def aggregate(rows):
    items=[r["pair"] for r in rows]
    totals={k:count([r["cells"][k] for r in rows]) for k in (*CELLS,"original")}
    hits={k:v["correct"] for k,v in totals.items()}
    comparisons={}
    for a,b in CONTRASTS:
        key=a+"__"+b
        deltas=[r["changes"][key] for r in rows]
        comparisons[key]=dict(n=len(rows),net=hits[b]-hits[a],
                             transitions=Counter(d["from_outcome"]+"->"+d["to_outcome"] for d in deltas),
                             **{k:sum(d[k] for d in deltas) for k in ("gain","loss","both_valid","clean",
                                "clean_gain","clean_loss","same_empty","same_edges","pure_reversal",
                                "same_text","same_server")})
    by_role={}
    for role in "AB":
        # Each image contributes exactly once at each role, regardless of the 25/15 split.
        scope=[r["cells"] for r in rows]
        by_role[role]={}
        for order in ("object","subject"):
            selected=[c[("normal_" if c["normal_object"]["first_role"]==role else "swap_")+order] for c in scope]
            require(all(x["first_role"]==role for x in selected),"role regrouping")
            by_role[role][order]=sum(x["hit"] for x in selected)
        values=[r["subject_"+role+"_delta"] for r in items]
        by_role[role].update(n=len(values),net=sum(values),gain=values.count(1),loss=values.count(-1))
    clean=[r for r in items if r["clean"]]
    sums={k:sum(r[k] for r in items) for k in ("normal_delta","swap_delta","interaction",
                                              "interaction_original","role_interaction")}
    return dict(n=len(items),hits=hits,scores=totals,contrasts=comparisons,by_subject=by_role,**sums,
                interaction_hist=Counter(r["interaction"] for r in items),
                role_delta_pairs=Counter(str(r["subject_A_delta"])+","+str(r["subject_B_delta"]) for r in items),
                clean_only=dict(n=len(clean),interaction=sum(r["interaction"] for r in clean),
                                role_interaction=sum(r["role_interaction"] for r in clean)))


def tables(cfg,work,trial):
    rows=[]
    for j,x in zip(work,trial,strict=True):
        t=j["ticket"]
        require(x["task"]==t["task_id"] and x["case"]==t["case"] and x["ordinal"]==t["ordinal"]
                and x["arm"]=="swap_subject","wrong trial assignment")
        cells=dict(j["old"],swap_subject=x)
        item=paired(cells)
        rows.append(dict(cells=cells,pair=item,changes={a+"__"+b:contrast(cells,a,b) for a,b in CONTRASTS}))
    require(len(rows)==len({x["pair"]["case"] for x in rows})==cfg["planned"],"missing case")
    groups={}
    for model in "QG":
        these=[r for r in rows if r["pair"]["model"]==model]
        if not these:
            continue
        groups[model+"/all"]=aggregate(these)
        for key in ("original_subject","split","group"):
            for value in sorted({r["pair"][key] for r in these}):
                groups[model+"/"+key+"/"+value]=aggregate([r for r in these if r["pair"][key]==value])
    files={"responses.jsonl":lines(dict(x,cell=k) for r in rows for k,x in r["cells"].items()),
           "pairs.jsonl":lines(r["pair"] for r in rows),
           "changes.jsonl":lines(d for r in rows for d in r["changes"].values())}
    summary=dict(config_sha256=digest(cfg),trial=cfg["run"],independent=False,normal_score=False,
                 images=len({x["pair"]["ident"] for x in rows}),new_attempts=len(trial),
                 files={k:digest(v) for k,v in files.items()},groups=groups)
    files["summary.json"]=(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    return files,groups
