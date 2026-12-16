"""Score S3, static and recropped H05 and the matched display-order trial on all 40 images."""
import argparse
from collections import Counter,defaultdict

import run as c
from run import check, digest, packed, read, stream_rows, sha, graphs
from evaluate_core import detect, match
from summary_solo import table

OUT=c.HERE/"reports"


def score(gt,nodes,edges):
    det=detect(gt,nodes)
    pos,rev,_,_=match(gt,det,edges)
    pairs={tuple(sorted((s,o))) for s in det["subject"]["matches"] for o in det["object"]["matches"] if s!=o}
    return dict(hit=int(bool(pos)),reverse=int(bool(rev)),edges=len(edges),both=int(det["both"]),
                bidirectional=int(bool(pos and rev))),pairs


def change(x,y):
    return "gained" if x<y else "lost" if x>y else "both" if x else "neither"


def child(cfg,tickets):
    folder=c.RUN
    jobs={t["task"]:t for t in tickets if t["change"]}
    check(read(folder/"manifest.json")["config_sha256"]==digest(cfg),"wrong configuration")
    events=list(stream_rows(folder/"tasks.jsonl"))
    tasks={x["task_id"]:x for x in events}
    check(all(r["event_seq"]==j and r["config_sha256"]==digest(cfg) for j,r in enumerate(events,1)),"events")
    check(set(jobs)==set(tasks),"unexpected or missing requests")
    hist=defaultdict(list)
    for r in stream_rows(folder/"attempts.jsonl"):
        if r["event"]=="end":
            hist[r["task_id"]].append(r)
    out={}
    for key,t in tasks.items():
        check(t["state"] in ("finished","reused"),key)
        ticket=jobs[key]
        seq=hist[t.get("reused_from",key)]
        check(seq and seq[-1]["attempt_id"]==t["selected_attempt_id"],key)
        out[key]={}
        for view,a in (("first",seq[0]),("selected",seq[-1])):
            ident=a["attempt_id"]
            f=folder/"raw"/ident[:2]/ident
            req=read(f/"input.json")
            reply=read(f/"output.json")
            check(digest(req)==ticket["request"] and
                  digest([t["config_sha256"],req])==reply["request_sha256"]==t["request_sha256"]==a["request_sha256"],key)
            check(t["meta"]["fixed"]==ticket["fixed"] and t["meta"]["source"]==ticket["source"],key)
            check(a["outcome"]==reply["outcome"] and sha(f/"crop.jpg")==req["image_sha256"],key)
            result=reply["result"] if reply["outcome"]=="ok" else None
            out[key][view]=(result,a["attempt_id"],reply["outcome"])
    return out,Counter(t["state"] for t in tasks.values()),sum(map(len,hist.values()))


def scoring_parents(images,rows):
    """The static H05 control is needed only at scoring time, alongside S3 and the recrop."""
    codes={f"A-O{m}-P{m}" for m in "QG"}
    for m in "QG":
        for how in c.MODES:
            key=c.code(m,how)
            codes.update((key,key.replace("-recrop","-static")))
    wanted={f"graph/{k}/{ident}" for k in codes for ident in images}
    found={r["task_id"]:r for r in rows if r["task_id"] in wanted}
    check(len(wanted)==10*len(images) and found.keys()==wanted,"incomplete S3/H05 controls")
    for tid,row in found.items():
        check(row["state"] in ("finished","reused") and row["outcome"]=="ok" and
              tid==f"graph/{row['condition_id']}/{row['unit_id']}", "invalid control "+tid)
    return found


def calculate():
    cfg,tickets=c.load()
    replies,states,count=child(cfg,tickets)
    src=scoring_parents(cfg["images"],stream_rows(c.SOURCE/"tasks.jsonl"))
    gt={t["id"]:t for t in stream_rows(c.EXP/"dataset/evaluation/dev40-annotations.jsonl")}
    check(set(gt)==set(cfg["images"]),"different cohort")
    core=read(c.EXP/"measurements/dev40-v1.json")
    ext=read(c.EXP/"measurements/dev40-v1-extras.json")
    check(core["complete"] and ext["complete"] and core["annotation_sha256"]==ext["annotation_sha256"]==
          sha(c.EXP/"dataset/evaluation/dev40-annotations.jsonl"),"input changed")
    by_cell=defaultdict(list)
    for t in tickets:
        by_cell[t["condition"],t["id"]].append(t)
    allrows,totals,art=[],[],[]
    for m in "QG":
        base=f"A-O{m}-P{m}"
        for how in c.MODES:
            key=c.code(m,how)
            static=key.replace("-recrop","-static")
            references={k:{q["id"]:q for q in (core if k==base else ext)["selected"]["rows"][k]}
                        for k in (base,static,key)}
            for ident in cfg["images"]:
                a,b,g=[c.resp(src[f"graph/{k}/{ident}"]) for k in (base,static,key)]
                check(c.edges(a)==c.edges(b) and b["nodes"]==g["nodes"],"different samples")
                prev={}
                for k,ref in ((base,a),(static,b),(key,g)):
                    prev[k],_ = score(gt[ident],ref["nodes"],ref["edges"])
                    z=references[k][ident]
                    check(all(int(z[p])==prev[k][p] for p in ("hit","reverse","both")) and
                          len(ref["edges"])==z["e"],"baseline replay "+k)
                _,targets=score(gt[ident],g["nodes"],[])
                cell=by_cell[key,ident]
                moved={tuple(sorted(t["fixed"].values())) for t in cell if t["change"]}
                unchanged=[e for e in g["edges"] if tuple(sorted((e["subject_id"],e["object_id"]))) not in moved]
                check(len(cell)==len(g["requests"]) and len(moved)==sum(r["change"] for r in cell),key)
                for view in ("first","selected"):
                    chosen={graphs.edge_key(e):e for e in unchanged}
                    issues=failures=0
                    for t in cell:
                        if not t["change"]:
                            continue
                        result,aid,outcome=replies[t["task"]][view]
                        if result is None:
                            failures+=1
                            continue
                        decoded=graphs.decode(result,{"display":t["fixed"]})
                        issues+=len(decoded["issues"])
                        for e in decoded["edges"]:
                            chosen[graphs.edge_key(e)]=dict(e,task_id=t["task"],attempt=aid)
                    fixed=list(chosen.values())
                    metric,_=score(gt[ident],g["nodes"],fixed)
                    art.append(dict(view=view,model=m,method=how,id=ident,edges=fixed))
                    allrows.append(dict(view=view,model=m,method=how,id=ident,group=gt[ident]["group"],
                        pairs=len(cell),reordered=len(moved),target_reordered=int(bool(targets&moved)),
                        failed_pairs=failures,issues=issues,**{label+"_"+k:v for label,r in
                          (("source",prev[base]),("static",prev[static]),("recrop",prev[key]),("fixed",metric))
                           for k,v in r.items()},fixed_vs_recrop=change(prev[key]["hit"],metric["hit"]),
                        fixed_vs_source=change(prev[base]["hit"],metric["hit"]),
                        fixed_vs_static=change(prev[static]["hit"],metric["hit"])))
    for view in ("first","selected"):
        for m in "QG":
            for how in c.MODES:
                subset=[r for r in allrows if r["view"]==view and r["model"]==m and r["method"]==how]
                check(len(subset)==40,"scope")
                stat=Counter()
                for r in subset:
                    stat.update({k:v for k,v in r.items() if type(v) is int})
                    for k in ("source","static","recrop"):
                        for event in ("gained","lost"):
                            stat[f"vs_{k}_{event}"]+=int(r["fixed_vs_"+k]==event)
                    if not r["target_reordered"]:
                        check(r["fixed_hit"]==r["recrop_hit"] and r["fixed_reverse"]==r["recrop_reverse"],
                              "unaffected target changed")
                totals.append(dict(view=view,model=m,method=how,images=40,**stat))
    info=dict(config=sha(c.CONFIG),states=dict(states),attempts=count,
              attempts_sha256=sha(c.RUN/"attempts.jsonl"),tasks_sha256=sha(c.RUN/"tasks.jsonl"),
              score_code=sha(c.HERE/"results.py"),annotations=core["annotation_sha256"])
    return {"summary.tsv":table(totals),"images.tsv":table(allrows),"graphs.jsonl":b"".join(packed(r)+b"\n" for r in art),
            "source.json":packed(info)+b"\n"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    opt=p.parse_args()
    for name,data in calculate().items():
        f=OUT/name
        if opt.save and not f.exists():
            f.parent.mkdir(exist_ok=True)
            with f.open("xb") as s:
                s.write(data)
        check(f.read_bytes()==data,"changed report "+name)
    print(sha(OUT/"summary.tsv"))


if __name__=="__main__":
    main()
