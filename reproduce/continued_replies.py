"""Extend the 016 cost and graph comparisons without replacing earlier evidence."""
import argparse
from collections import defaultdict
import json

import graph_pairs as gp
import reply_time as time
import reply_evidence as ev
from reply_evidence import ROOT,COST,audit
from tum_lookup import check,read_rows,unique,tsv,write_or_verify

PROFILES={
    "box-k2-v1":("box-history","recognition-016",60,9,0),
    "public-v1":("public-stills/refine","recognition-full-016",38,38,232),
}


def locations(name):
    dest,storage,*counts=PROFILES[name]
    here=COST.parent/dest
    return here,here/"service",ROOT/".local"/storage/"runs"/name,counts


def export(folder):
    tasks,recs,planned=ev.select(folder)
    check(len(tasks)==planned,"unfinished recognition")
    return {"tasks.tsv":audit.tsv(tasks),"responses.jsonl.gz":ev.pack(recs)}


def response_groups(name,tasks,raw,img,count):
    """Track collisions by pixels, and same-run resumption separately from repeated calls."""
    old,earlier,_=time.get_data()
    audited=unique(old,"run","task")
    aliases=unique((dict(source=x["request"]["image_sha256"],run=x["run"],unit=x["task"].split("/",1)[1])
                   for x in earlier.values()if x["task"].startswith("R1-Q/")),"source")
    repeats={u:aliases[s,]for u,s in img.items()if (s,)in aliases}
    check(len(repeats)==count,"incorrect earlier-photo count")
    for t in tasks:
        uid=t["task"].split("/",1)[1]
        if uid not in repeats:
            yield dict(run=name,unit=uid,source=img[uid],condition=t["condition"],status=time.category(t),
                       relation="new_image",before_run="-",before_unit="-",before="-",old_attempt="-",
                       attempt=t["attempt"]or "-",same_reply="-")
            continue
        ref=repeats[uid]
        key=ref["run"],t["condition"]+"/"+ref["unit"]
        prior=audited.get(key)
        same=key==ev.pair(t) and prior is not None
        if same:
            check(t==prior and raw.get(key)==earlier.get(key),"earlier task or selected attempt changed")
        if prior and t["kind"]==prior["kind"]=="reply" and not same:
            check(t["attempt"]!=prior["attempt"],"response reused as repetition")
        have=prior and prior["kind"]==t["kind"]=="reply"
        def content(z):
            return json.loads(z["raw"])["choices"][0]["message"]["content"]
        eq=int(content(raw[ev.pair(t)])==content(earlier[key])) if have else "-"
        yield dict(run=name,unit=uid,source=img[uid],condition=t["condition"],status=time.category(t),
                   relation="continued"if same else "repeated"if prior else "added_method",
                   before_run=ref["run"],before_unit=ref["unit"],before=time.category(prior)if prior else "-",
                   old_attempt=(prior["attempt"]or "-")if prior else "-",attempt=t["attempt"]or "-",same_reply=eq)


def profiles(name,all_tasks,answers,data,expected,decode=False,prefix=False):
    n,repeats,prior=expected
    items=unique(all_tasks,"run","task")
    image={(r["id"]):r["sha256"]for r in data if r["condition"]=="R2-D"}
    conditions={k for k in (*gp.SINGLE,*gp.REFINE,"R0-Q","R0-G")if k not in gp.DINO}
    check(len(image)==n==len(set(image.values())) and set(items)=={(name,c+"/"+uid)for uid in image for c in conditions},
          "incomplete registration")
    check(len(unique(data,"run_id","task_id"))==16*n,"output count")
    for z in data:
        uid=z["id"]
        check(z["run_id"]==name and z["sha256"]==image[uid] and z["task_id"]==z["condition"]+"/"+uid,
              "wrong export")
        if z["condition"] in gp.DINO:
            continue
        t=items[name,z["task_id"]]
        check((t["outcome"]or t["state"])==z["outcome"],"wrong status")
        if t["kind"]=="reply":
            req=answers[ev.pair(t)]
            check(req["request"]["image_sha256"]==image[uid],"different request image")
            if z["condition"].startswith("R0-"):
                text=json.loads(req["raw"])["choices"][0]["message"]["content"]
                check((text if z["outcome"]=="ok" else "")==z["text"],"caption changed")
    links=list(response_groups(name,all_tasks,answers,image,repeats))
    check(sum(t["relation"]=="continued" for t in links)==prior,"wrong number of continued tasks")
    classes={(r["run"],r["condition"]+"/"+r["unit"]):r["relation"]for r in links}
    output,calls=time.analyze(all_tasks,answers,classes,prefix)
    by=unique(calls,"run","task")
    scans=gp.extract(all_tasks,answers,[r for r in data if not r["condition"].startswith("R0-")],decode,(n,n))
    output.update(gp.panels(scans))
    summary=[]
    flags=[]
    panels=defaultdict(list)
    for t in all_tasks:
        for tag in ("all",classes[ev.pair(t)]):
            panels[tag,t["condition"]].append(t)
    for (tag,c),part in sorted(panels.items()):
        subset=[by[ev.pair(t)]for t in part if t["kind"]=="reply"]
        typ="caption" if c.startswith("R0-")else "graph"
        summary.append(dict(sample=tag,condition=c,**time.summary(part,by)))
        flags.append(dict(sample=tag,condition=c,**time.assessment(subset,time.PRIMARY[typ],3072)))
    reasons=list(audit.summarize(all_tasks))
    check(len(reasons)==12,"incomplete failure summary")
    output.update({"errors.tsv":tsv(reasons),"overlap.tsv.gz":tsv(links),"cohorts.tsv":tsv(summary),"check-prefix.tsv":tsv(flags),
                   "paired.tsv":tsv(time.paired(calls,n))})
    return output


def tables(name,decode=False,prefix=False):
    root,here,_,requirements=locations(name)
    tasks,records=ev.block(here,decode)
    data=read_rows(root,"predictions")
    if name=="public-v1":
        # Only new refinements are repeated in the photo report. Pin the old eight methods.
        from still_refine import inputs,validated
        data=inputs()+data
        validated(data)
    return profiles(name,tasks,unique(records,"run","task"),data,requirements,decode,prefix)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",choices=tuple(PROFILES))
    p.add_argument("--save",action="store_true")
    p.add_argument("--decode",action="store_true")
    p.add_argument("--prefix",action="store_true")
    p.add_argument("--raw",action="store_true")
    a=p.parse_args()
    _,dest,folder,_=locations(a.name)
    if a.raw:
        write_or_verify(dest,export(folder),a.save)
    write_or_verify(dest,tables(a.name,a.decode,a.prefix),a.save)
