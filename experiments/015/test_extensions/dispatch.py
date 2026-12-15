"""Run scoped 015 comparisons. No ground truth is loaded by these stages."""
from __future__ import annotations
import contextlib
import io
import math
from PIL import Image

from selection import require
import sg_log as log
import detector as d
import detector_extras as dx
import run_detector as rd
import combinations as c
import graphs
import solo_extras as solo
import vision


def query_groups(views):
    """D01/D02 require only the text or synonym chosen for confirmation."""
    groups={}
    for v in views:
        if v.startswith("D01-"):
            groups[v]=[v]
        elif v.startswith("D02-text"):
            groups[v]=["D01-forward"]
        elif v=="D02-no-article":
            groups[v]=[f"D02-bare-{i}" for i in range(10)]
        elif v.startswith("D02-"):
            groups[v]=[v]
    return groups


def detector_one(j,record,job,views,get_model):
    ident=record["id"]
    root="D00/"+ident
    base=j.result(root)
    if base is None:
        for f in job["detectors"]:
            j.plan(f"{f}/{ident}",f,"dino_postprocess",ident,parents=[root])
            j.skip(f"{f}/{ident}","D00 unavailable")
        return
    raw=c._read(record)
    nodes=base["nodes"]
    predictions=[j.result(t) for t in j.tasks[root]["parent_task_ids"]]
    require(len(predictions)==10,"Incomplete D00")
    for entry,query in zip(predictions,d.QUERIES,strict=True):
        dx._checked_prediction(entry,raw,query)
    groups=query_groups(views)
    allowed={q for keys in groups.values() for q in keys}
    full={"D07","V03"}&set(job["detectors"])
    requests={}
    if full or allowed:
        for key,pixels,query,meta in rd._jobs(ident,raw,nodes):
            group,suffix=key.split("-",1)
            if group not in full and key not in allowed:
                continue
            tid=f"{group}/{ident}/{suffix}"
            j.plan(tid,group,"dino_query",ident,parents=[root],
                   meta=dict(meta,query=query,image_sha256=log.digest(pixels)))
            requests[key]=(tid,pixels,query,"rect" in meta)
        for tid,pixels,query,crop in requests.values():
            rd._query(j,get_model,tid,pixels,query,crop=crop)

    def lookup(key,pixels,query):
        return dx._checked_prediction(j.result(requests[key][0]),pixels,query)

    def compute(f,wanted):
        if f=="V03":
            def fetch(key,pixels,query):
                return lookup(key,pixels,query),rd._raw_path(j,requests[key][0])
            return dx.v03(ident,raw,nodes,fetch)
        if f=="D07":
            tiles=dx.tile_variants(raw,predictions,lookup)
            return {v:tiles[v] for v in [*wanted,"D07-sources"]}
        if f in ("D03","D04","D05","D06"):
            # All use exactly the D00 pre-threshold arrays. Persist only frozen views.
            variants=dx.sweeps(predictions)
            return {v:variants[v] for v in wanted}
        selected={}
        for name in wanted:
            data=[j.result(requests[key][0]) for key in groups[name]]
            if name.startswith(("D01-","D02-text")):
                threshold={"D02-text015":.15,"D02-text035":.35}.get(name,.25)
                selected[name]=d.select(data,[None],text=threshold)
            elif name=="D02-no-article":
                selected[name]=d.select(data,d.CLASSES)
            else:
                values=predictions.copy()
                label={"D02-bike":"bicycle","D02-mug":"cup"}[name]
                values[d.CLASSES.index(label)]=data[0]
                selected[name]=d.select(values,d.CLASSES)
        return selected

    for f in job["detectors"]:
        wanted=[v for v in views if v.startswith(f+"-")]
        extra={key for v in wanted for key in groups.get(v,[])}
        parents=[root,*[v[0] for key,v in requests.items() if key in extra or f in full and key[:3]==f]]
        rd._reduce(j,f,ident,parents,lambda:compute(f,wanted),
                   dict(expected_queries=len(parents)-1,views=wanted))


def detector_stage(j,sources,plan):
    model=None
    def load():
        nonlocal model
        if model is None:
            model=d.Detector()
            j.append("detector_environment",**model.environment)
        return model
    for record,job in zip(sources,plan["records"],strict=True):
        require(record["id"]==job["id"],"Wrong detector source")
        if job["detectors"]:
            detector_one(j,record,job,plan["detector_views"],load)
        if job["h09"]:
            # Share this detector's process, not a second CUDA copy.
            ident=job["id"]
            pools=graphs.pools(j,ident)
            raw=c._read(record)
            tasks=[]
            for m in "QG":
                om,dinos=pools["O"+m],pools["D"]
                if om is None or dinos is None:
                    continue
                for node in c._unmatched(om,dinos):
                    crop,rect,_=vision.crop(raw,[node],.20)
                    tid=c._dkey(ident,m,node)
                    question=f"a {node['label']}."
                    j.plan(tid,f"H09-{m}-D","dino_query",ident,parents=c._sources(m,ident),
                           meta=dict(rect=rect,uid=node["uid"],query=question,image_sha256=log.digest(crop)))
                    tasks.append((tid,crop,question))
            for tid,crop,question in tasks:
                rd._query(j,load,tid,crop,question,crop=True)
        j.snapshot()


def ask(j,server,m,ident,raw,om,dinos,codes):
    wanted={k[:3] for k in codes}&{"H06","H07","H08","H09"}
    if not wanted or om is None or dinos is None:
        return {}
    rows=[r for r in c._questions(ident,m,raw,om,dinos) if r[0][:3] in wanted]
    keys={}
    for key,spec,image,stage,meta in rows:
        tid=keys[key]=f"combo/{m}/{ident}/{key}"
        j.plan(tid,key[:3],stage,ident,parents=c._sources(m,ident),
               meta=dict(meta,image_sha256=spec["image_sha256"]))
    for key,spec,image,stage,meta in rows:
        def execute(folder):
            if meta.get("rect"):
                log.write(folder/"crop.jpg",image)
            return server().call(folder,spec,image,stage)
        j.execute(keys[key],spec,execute)
    return keys


def make_sets(j,ident,m,pools,answers,size,codes):
    """Use the development rules on the selected branches and their matched controls only."""
    specs={}
    om,dinos,union=(pools[k] for k in ("O"+m,"D","O"+m+"+D"))
    base=c._sources(m,ident)
    # A no-D T02 call shared with a budget condition must not inherit D00 as
    # its first registered dependency. Graph-level dependencies remain distinct.
    for code in sorted(codes,key=lambda k:not (k.startswith("T02-") and not k.endswith("D"))):
        family,model,v=code.split("-",2)
        require(model==m,"Foreign judge")
        a=dict(nodes=None,parents=base,log=[],mode="P",pairs=None,static=None)
        specs[code]=a
        if family=="T02":
            first,second=v[:2]
            left,right=pools["O"+first],pools["O"+second]
            parents=[f"{k}/objects/{ident}" for k in (first,second)]
            if v.endswith("D"):
                parents.append("D00/"+ident)
            a["parents"]=parents
            if left is not None and right is not None:
                nodes,trace=c.merge(left,right)
                if v.endswith("D"):
                    if dinos is None:
                        continue
                    nodes,extra=c.merge(nodes,dinos)
                    trace+=extra
                a.update(nodes=nodes,log=trace)
            continue
        if om is None or dinos is None or union is None:
            continue
        if family=="BUD1":
            k=min(6,len(om),len(dinos))
            left,right={"OM":(om,[]),"D":(dinos,[]),"OM-first":(om,dinos),"D-first":(dinos,om)}[v]
            nodes,trace=c.alternate(left,right,k)
            a.update(nodes=nodes,log=dict(k=k,excluded=trace,shortage=k-len(nodes)),mode="PF")
        elif family=="BUD2":
            b=min(15,*(math.comb(len(xs),2) for xs in (om,dinos,union)))
            nodes={"OM":om,"D":dinos,"union":union}[v]
            a.update(nodes=nodes,log=dict(b=b),pairs=c._rank_pairs(ident,nodes)[:b])
        elif family=="H03":
            nodes,trace=c.merge(om,dinos,count=int(v[4:])) if v.startswith("plus") else (
                c.merge(om,dinos,int(v[3:])/100))
            a.update(nodes=nodes,log=trace)
        elif family in ("H04","H05"):
            aligned=c.match(om,dinos)
            mapping={l["uid"]:r for l,r in aligned}
            other={r["uid"] for _,r in aligned}
            a["log"]=[dict(left=l["uid"],right=r["uid"],iou=d.iou(l["bbox"],r["bbox"])) for l,r in aligned]
            if family=="H04":
                side,ids=(om,mapping) if v=="keepM" else (dinos,other)
                a["nodes"]=[n for n in side if n["uid"] in ids]
            else:
                a["nodes"]=c._rebox(om,mapping,v.split("-")[0])
                if v.endswith("-static"):
                    ref=f"graph/A-O{m}-P{m}/{ident}"
                    a.update(static=ref,parents=[*base,ref])
        elif family=="H06":
            conflicts={p["uid"]:q for p,q in c.match(om,dinos,conflict=True)}
            choices={}
            parents=base.copy()
            for node in om:
                if node["uid"] not in conflicts:
                    continue
                if v.startswith("prefer"):
                    choice=v[-1]
                else:
                    tid=answers[f"H06/{v}/{node['id']}"]
                    parents.append(tid)
                    value=j.result(tid)
                    if value is None:
                        continue
                    choice=value["data"]["choice"]
                    if choice in ("A","B"):
                        choice=("MD" if v=="select" else "DM")["AB".index(choice)]
                choices[node["uid"]]=choice
            a["parents"]=parents
            if len(choices)==len(conflicts):
                a["nodes"],a["log"]=c._choose_conflicts(om,conflicts,choices)
        elif family=="H07":
            a.update(nodes=[],parents=base.copy())
            for node in dinos:
                tid=answers[f"H07/{node['id']}"]
                a["parents"].append(tid)
                value=j.result(tid)
                if value is None:
                    continue
                label=value["data"]["label"]
                a["log"].append(dict(uid=node["uid"],before=node["label"],after=label))
                if v=="agreement" and node["label"]==label:
                    a["nodes"].append(node)
                elif v=="reclassify" and label in d.CLASSES:
                    a["nodes"].append(dict(node,label=label,before_label=node["label"]))
        elif family=="H08":
            if v=="names":
                tid=answers["H08/names"]
                a["parents"]=[*base,tid]
                value=j.result(tid)
                if value is None:
                    continue
                names=value["data"]["labels"]
            else:
                names=[n["label"] for n in om]
            pred=[j.result(f"D00/{ident}/{k}") for k in range(10)]
            try:
                a["nodes"],a["log"]=c._select_names(pred,names)
            except ValueError as err:
                if str(err)!="Invalid DINO candidate in class subset":
                    raise
                j.append("checks",stage=code,event="invalid_subset",unit_id=ident,message=str(err))
        elif family=="H09":
            matched={p["uid"] for p,q in c.match(om,dinos)}
            nodes=[]
            a["parents"]=base.copy()
            for node in om:
                if node["uid"] in matched:
                    nodes.append(node)
                    continue
                tid=c._dkey(ident,m,node) if v=="D" else answers[f"H09/{node['id']}"]
                a["parents"].append(tid)
                value=j.result(tid)
                if value is None:
                    continue
                if v=="D":
                    value=d.select([value],[node["label"]],cap=None)
                    if value["status"]!="ok":
                        a["log"].append(dict(uid=node["uid"],invalid=value["invalid"]))
                        continue
                changed,entry=c._local_candidate(node,value["nodes"],j.tasks[tid]["meta"]["rect"],size,v)
                nodes.append(changed)
                a["log"].append(entry)
            a["nodes"]=nodes if len(nodes)==len(om) else None
        elif family=="H10":
            branch={"tiles":"D07-full-tiles","low":"D03-020"}[v]
            tid=f"{branch[:3]}/{ident}"
            a["parents"]=[*base,tid]
            output=j.result(tid)
            if output and output[branch]["status"]=="ok":
                extra=[dict(n,origin=branch,uid=branch+"/"+n["id"]) for n in output[branch]["nodes"]]
                a["nodes"],a["log"]=c.merge(om,extra)
        elif family=="H12":
            close=c.nearest(ident,union,size)
            a.update(nodes=union,pairs={"nearest":close,"random":c._rank_pairs(ident,union)[:len(close)],
                                        "source":None}[v])
        else:
            raise ValueError("Unknown scoped variant "+code)
    return specs


def tiles_control(j,record,m,server):
    """X02 tiles only. Other X02 variants and all unrelated X families stay out."""
    trial=solo.Trial(j,record,m,server)
    prompt,schema=vision.detection(m,False)
    with Image.open(io.BytesIO(trial.raw)) as image:
        rgb=image.convert("RGB")
    refs=[trial.obj_id]
    failed=[] if trial.om is not None else [trial.obj_id]
    candidates=[(n,trial.obj_id) for n in trial.nodes]
    rectangles=dx.tile_rectangles(rgb.size)
    for n,rect in enumerate(rectangles):
        j.plan(f"solo/{m}/{record['id']}/X02/tiles/{n}",f"X02-{m}-tiles","objects",record["id"],
               inputs=[record["sha256"]],meta={"rect":list(rect)})
    for rect in rectangles:
        crop=solo._jpg(rgb.crop(rect))
        tid,answer=trial.call("X02","tiles","objects",vision.request(m,prompt,crop,schema),
                              crop,{"rect":list(rect)})
        refs.append(tid)
        if answer is None:
            failed.append(tid)
            continue
        for node in answer["nodes"]:
            candidates.append((dict(node,bbox=dx._mapped(node["bbox"],rect,rgb.size)),tid))
    trace,nodes=[],[]
    for node,tid in candidates:
        dup=next((p["uid"] for p in nodes if c._collision(node,p,.8)),None)
        keep=not dup or tid==trial.obj_id
        event=dict(task_id=tid,source_id=node["id"],label=node["label"],bbox=node["bbox"],
                   suppressed_by=None if keep else dup)
        if keep:
            name=f"n{len(nodes)+1}"
            code=f"X02-{m}-tiles"
            event.update(uid=code+"/"+name,within_cap=len(nodes)<12)
            nodes.append(dict(node,id=name,uid=event["uid"],origin=code))
        trace.append(event)
    trial.server=None
    trial.finish("X02","tiles",solo._graph(nodes[:12],failed=failed,trace=trace,before_cap=len(nodes),
                                          unknown_nodes=bool(failed)),refs)


def vlm_stage(j,sources,plan,m):
    with contextlib.ExitStack() as stack:
        instance=None
        def server():
            nonlocal instance
            if instance is None:
                instance=stack.enter_context(vision.Server(m,j.folder).running())
            return instance
        for record,job in zip(sources,plan["records"],strict=True):
            ident=record["id"]
            require(ident==job["id"],"Wrong VLM source")
            pools=graphs.pools(j,ident)
            om,dinos=pools["O"+m],pools["D"]
            if job["h09"] and om is not None and dinos is not None:
                c._require_closed(j,[c._dkey(ident,m,n) for n in c._unmatched(om,dinos)])
            if job["x02"]:
                prerequisite="D07" if "H10-"+m+"-tiles" in job["sets"][m] else "D03"
                c._require_closed(j,[prerequisite+"/"+ident])
                tiles_control(j,record,m,server)
            raw=c._read(record)
            codes=job["sets"][m]
            responses=ask(j,server,m,ident,raw,om,dinos,codes)
            with Image.open(io.BytesIO(raw)) as src:
                specs=make_sets(j,ident,m,pools,responses,src.size,codes)
            c._infer_sets(j,server,m,ident,raw,specs,pools)
            j.snapshot()


def assemble(j,plan):
    for job in plan["records"]:
        i=job["id"]
        c._v_rules(j,i,graphs.pools(j,i))
        for m in "QG":
            if job["h11"]:
                c._h11(j,i,m)
            if job["t03"]:
                c._t03(j,i,m)
        if job["t02"]:
            c._require_closed(j,[f"graph/{k}/{i}" for m in "QG" for k in job["sets"][m]
                                 if k.startswith("T02-")])
            c._t02(j,i)
    j.snapshot()
