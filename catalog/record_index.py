"""Join the public 016 exports to their plans. Use only the last public snapshot per registration."""
from collections import Counter, defaultdict
import gzip
import json
import re

from record_proof import PAYLOAD, require

OUTCOMES = ("pending","ok","truncated","invalid","incomplete","upstream_failed")
FORMS = ("with_edges","nodes_only","text_only","count_only","empty")
CHECKS = ("nodes","edges","text","count","empty","ok","exported")


def form(status,nodes,edges,text,count):
    if status!="ok":
        require(not any((nodes,edges,text)) and count=="-", "unexpected nonempty failure record")
        return status
    require(not edges or nodes, "no endpoints")
    require(sum((bool(nodes),bool(text),count!="-"))<=1,"unclassified combination")
    if nodes:
        return "with_edges" if edges else "nodes_only"
    return "text_only" if text else "count_only" if count!="-" else "empty"


def population(rows):
    states = Counter(r["status"] for r in rows)
    forms = Counter(r["form"] for r in rows if r["status"]=="ok")
    require(set(states)<=set(OUTCOMES) and set(forms)<=set(FORMS),"unclassified record")
    return dict(planned=len(rows),exported=len(rows)-states["pending"],
                **{k:states[k] for k in OUTCOMES},
                nonempty_nodes=forms["with_edges"]+forms["nodes_only"],
                **{k:forms[k] for k in FORMS})


def versions(proofs,runs,packages):
    # The identical household-repeat-v1 summary is present in two different ZIPs.
    pointer = {(r["registration_sha256"],r["sha256"]):r for r in runs if r["sha256"]!="-"}
    receipts = defaultdict(list)
    sources = []
    for p in proofs:
        refs,root = p["inputs"],p["root"]
        key = (refs["manifest.json"][0],refs["summary.json"][0])
        require(key in pointer,"unknown summary "+root)
        r = pointer[key]
        require(r["path"].split("/")[-2]==root.split("/")[-1] and
                refs["summary.json"][2] in r["summary_packages"].split(), "summary location "+root)
        for name,(h,n,package) in refs.items():
            require(package in packages and n>=0 and re.fullmatch("[0-9a-f]{64}",h), "bad source "+name)
            sources.append(dict(run=root.split("/")[-1],version=r["version"],package=package,
                                path=root+"/"+name,sha256=h,bytes=n))
        receipts[key].append(p)
    histories = defaultdict(list)
    for key,copies in receipts.items():
        r = pointer[key]
        active, = [x for x in copies if x["root"]+"/summary.json"==r["path"]]
        for p in copies:
            if p is active:
                continue
            require(p["kind"]==active["kind"]=="image" and p["sources"]==active["sources"] and
                    p["methods"]==active["methods"] and p["after"]==active["after"] and
                    [x[:9]+x[10:] for x in p["records"]]==[x[:9]+x[10:] for x in active["records"]],
                    "different contents for same registration and summary")
        histories[key[0]].append((r,active))
    for history in histories.values():
        history.sort(key=lambda item:item[0]["version"])
        for (r,older),(s,later) in zip(history,history[1:]):
            require(older["kind"]==later["kind"], "changed unit")
            if older["kind"]=="image":
                require(older["methods"]==later["methods"] and older["sources"]==later["sources"],
                        "registration drift")
                before = {(x[0],x[1]):x[:9]+x[10:] for x in older["records"]}
                after = {(x[0],x[1]):x[:9]+x[10:] for x in later["records"]}
                require(before.items()<=after.items(),"inconsistent historical prediction "+r["path"])
            else:
                sets = lambda p:{(x[0],x[1],x[3]) for x in p["records"]}
                require(sets(older)==sets(later), "changed answer targets")
                for t in older["records"]:
                    require(t[2]=="pending" or t in later["records"],"changed answer")
    return histories,sources


def exports(proof,packages):
    run = proof["root"].split("/")[-1]
    matches = {}
    path = "predictions.jsonl"
    archive = proof["inputs"].get(path,["-",0,"-"])[2]
    for line,item in enumerate(proof["records"],1):
        method,image,status,nodes,edges,chars,count,imported,attempt,pkg,output,key = item
        shape = form(status,nodes,edges,chars,count)
        require((method,image) not in matches and shape!="pending" and archive in packages, "duplicate export")
        if attempt=="-":
            require(status=="upstream_failed" and output==pkg=="-","absent attempt")
            out_path = "-"
        else:
            require(re.fullmatch("[0-9a-f]{32}",attempt) and re.fullmatch("[0-9a-f]{64}",output)
                    and pkg in packages,"invalid raw response reference")
            out_path = proof["root"]+"/raw/"+attempt[:2]+"/"+attempt+"/output.json"
        matches[method,image]=(status,shape,nodes,edges,chars,count,imported,line,archive,
                               attempt,pkg,out_path,output,key)
    for method in proof["methods"]:
        for image,sha,clip,time,src in proof["sources"]:
            values = matches.pop((method,image),("pending","pending")+("-",)*12)
            status,shape,nodes,edges,chars,count,imported,line,package,attempt,pkg,out_path,output,key = values
            yield dict(run=run,method=method,image_id=image,clip=clip,t_ms=time,image_sha256=sha,
                       input_path=src,status=status,form=shape,nodes=nodes,edges=edges,text_chars=chars,
                       direct_count=count,imported=imported,line=line,package=package,
                       file=proof["root"]+"/"+path if line!="-" else "-",attempt=attempt,
                       output_package=pkg,output_path=out_path,output_sha256=output,record_sha256=key)
    require(not matches,"unassigned exports")


def collect(runs,pack):
    proofs = json.loads(gzip.decompress(PAYLOAD.read_bytes()))
    packages = {x["package"] for x in pack}
    histories,files = versions(proofs,runs,packages)
    views,images,answers,methods,periods,tails = [],[],[],[],[],[]
    assigned = set()
    for h in histories.values():
        for i,(r,p) in enumerate(h):
            name = p["root"].split("/")[-1]
            image = p["kind"]=="image"
            last = i==len(h)-1
            if image:
                rows = list(exports(p,packages))
                status = population(rows)
                units = len(p["sources"])
                choices = p["methods"]
                for pos,key,step,state,outcome,utc in p["after"]:
                    tails.append(dict(run=name,version=r["version"],event=pos,task=key,stage=step,state=state,
                                      outcome=outcome,utc=utc,package=p["inputs"]["tasks.jsonl"][2],
                                      path=p["root"]+"/tasks.jsonl"))
            else:
                result = []
                for query,method,state,expected,pending,pos,ranked,token in p["records"]:
                    result.append(dict(run=name,method=method,query=query,status=state,planned_frames=expected,
                                       pending_frames=pending,candidates=ranked,line=pos,
                                       package=p["inputs"]["answer_status.json"][2],
                                       status_file=p["root"]+"/answer_status.json",
                                       file=p["root"]+"/answers.jsonl" if pos!="-" else "-",answer_sha256=token))
                units = len({r["query"] for r in result})
                choices = list(dict.fromkeys(r["method"] for r in result))
                stats = Counter(t["status"] for t in result)
                require(set(stats)<=set(OUTCOMES),"answer state")
                status = dict(planned=len(result),exported=len(result)-stats["pending"],
                              **{k:stats[k] for k in OUTCOMES},nonempty_nodes="-",**dict.fromkeys(FORMS,"-"))
            shared = dict(id=name,study=r["study"],kind=p["kind"],version=r["version"],utc=r["utc"],
                          units=units,methods=" ".join(choices),**status,summary=r["path"],package=r["archive"],
                          run_key=r["source"]+"/"+r["path"])
            periods.append(dict(**shared,last_public=int(last),manifest_sha256=r["registration_sha256"],
                                summary_sha256=r["sha256"]))
            if not last:
                continue
            require(name not in assigned, "ambiguous run name "+name)
            assigned.add(name)
            views.append(shared)
            if image:
                images.extend(rows)
                groups = defaultdict(list)
                for row in rows:
                    groups[row["method"]].append(row)
                for method in choices:
                    methods.append(dict(run=name,study=r["study"],method=method,**population(groups[method])))
            else:
                answers.extend(result)
    featured = ["storage-v1","book-common-v1","tum-k2-v1","ego-k2-v1","synthetic-pilot-v1","ego-pilot-v1","public-v1","public-tile-v1","scene-v1","synthetic-all-v1","box-k2-v1","box-anchor-v1","box-requery-v2","i5-tum-q03-v1"]
    views.sort(key=lambda x:(featured.index(x["id"]) if x["id"] in featured else len(featured),
                             x["kind"]!="image",not x["exported"],x["id"]))
    return dict(output_sets=views,record_images=images,record_methods=methods,record_queries=answers,
                record_versions=periods,record_files=files,record_tails=tails)


def presence(r,metric):
    if metric=="exported":
        return int(r["status"]!="pending")
    if metric=="ok":
        return int(r["status"]=="ok")
    if metric=="nodes":
        return int(r["form"] in ("with_edges","nodes_only"))
    return int(r["form"]=={"edges":"with_edges","count":"count_only","text":"text_only","empty":"empty"}[metric])


def paired(rows,run,left,right,metric="nodes"):
    require(metric in CHECKS and left!=right,"choose two distinct methods and an output measure")
    groups = {left:{},right:{}}
    for r in rows:
        if r["run"]==run and r["method"] in groups:
            group = groups[r["method"]]
            require(r["image_id"] not in group, "duplicate image")
            group[r["image_id"]] = r
    a,b = groups[left],groups[right]
    require(a and a.keys()==b.keys(),"expected two methods in the same registered run")
    for k,x in a.items():
        y = b[k]
        require(x["image_sha256"]==y["image_sha256"],"changed input")
        m,n = presence(x,metric),presence(y,metric)
        result = ("neither","right_only","left_only","both")[m*2+n]
        if metric!="exported" and "pending" in (x["status"],y["status"]):
            result = "pending"
        yield dict(run=run,metric=metric,left=left,right=right,image_id=k,clip=x["clip"],t_ms=x["t_ms"],
                   image_sha256=x["image_sha256"],result=result,left_form=x["form"],right_form=y["form"],
                   left_nodes=x["nodes"],right_nodes=y["nodes"],left_edges=x["edges"],right_edges=y["edges"],
                   left_attempt=x["attempt"],right_attempt=y["attempt"])
