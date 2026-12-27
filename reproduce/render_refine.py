"""Paired 3D assessment of all eight rechecks on the original 144 views and 54 separate views."""
import argparse
from collections import Counter
from contextlib import contextmanager,ExitStack,redirect_stdout
import io
from itertools import combinations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import render_queries as q
import render_observations as obs
from render_queries import BASE,DEST,CLIPS,require,read,sha,packed,check_or_save,table,blobs
from restore import ROOT

HERE=DEST/"refine"
ADDED=HERE/"views"
METHODS="R3-Q R3-G R4-Q R4-G R6-noD-Q R6-noD-G R6-withD-Q R6-withD-G".split()
EARLIER=[m for _,ms in q.SETS.values()for m in ms]
ALL=EARLIER+METHODS
BASELINE=ROOT/".local/recognition-016"
FULL=ROOT/".local/recognition-full-016"
NAMES=("render-pilot-v1","render-v1","extra-views-v1")


def register():
    base=q.registration()
    check_or_save(DEST/"protocol.json",packed(base)+b"\n",False)
    inputs=[DEST/"protocol.json",DEST/"reference.json.gz",BASE/"extra_views.py",BASE/"extra_views_score.py"]
    inputs.extend(BASE/"render3d_eval"/name for name in ("audit.py","scoring.py","reference.py"))
    for k,name in obs.STAGES.items():
        inputs.extend((DEST/k/"assessments.jsonl.gz",DEST/k/"scenes.json.gz",obs.REPORTS/name/"summary.json"))
    return dict(plan=q.search.spec(METHODS,"all"),methods=ALL,baselines=EARLIER,
        query_forms=q.FORMS,per_form=240,levels=[1,2,3,4],primary=144,clips=CLIPS,units=["visible","joint_ok"],
        extra=dict(views=54,segments=["r16","r17","r18","r22","r23","r24"],phases=[0,2],
                   methods=METHODS,disjoint_from_retrieval=True),
        hashes={p.relative_to(ROOT).as_posix():sha(p)for p in inputs})


def archived(name):
    require(name in NAMES,"unknown run")
    return (BASELINE if name==NAMES[0] else FULL)/"runs"/name


@contextmanager
def sources(restored):
    """Resolve only the requested historical revisions. Keep the base 6 and 138 apart."""
    with ExitStack() as stack:
        if restored:
            import staged
            real=q.find_history.load_run
            stack.enter_context(patch.object(staged,"run_path",archived))
            def load(name,*args):
                with patch.object(q.find_history,"HERE",archived(name).parent.parent):
                    return real(name,*args)
            stack.enter_context(patch.object(q.find_history,"load_run",load))
            stack.enter_context(patch.object(q.search,"load_run",load))
        yield


def export_images(save,restored):
    sys.path.insert(0,str(BASE/"render3d_eval"))
    import audit
    with sources(restored):
        report,records=audit.evaluate("all",METHODS)
        require(len(report["selected"])==144*8 and not any("pending" in r["outcomes"]
                for r in report["results"].values()),"incomplete rechecks")
        refs,graphs=q.source_arrays(METHODS)
    q.check_frames(graphs,refs,METHODS)
    check_or_save(DEST/"reference.json.gz",q.encode(refs),False)
    check_or_save(HERE/"scenes.json.gz",q.encode(graphs),save)
    check_or_save(HERE/"matches.jsonl.gz",audit.lines(r for group in records.values()for r in group),save)
    report["sha256"]={"matches.jsonl.gz":sha(HERE/"matches.jsonl.gz")}
    check_or_save(HERE/"summary.json",packed(report)+b"\n",save)


def cohort(methods,graphs):
    seen=set()
    for clip,by in graphs.items():
        for m in methods:
            for f in by[m]:
                key=(m,f["id"])
                require(key not in seen and f["outcome"] in ("ok","upstream_failed","truncated","invalid")
                        and (f["outcome"]=="ok"or not(f["nodes"]or f["links"])),"invalid frame")
                seen.add(key)
                yield dict(condition=m,scene=CLIPS[clip],clip=clip,frame=f["id"],time=f["t_ms"],
                           outcome=f["outcome"],nodes=len(f["nodes"]),links=sum(map(len,f["links"].values())),
                           problems=len(f["problems"]))


def outcomes(rows):
    for scene in ("all",*q.SCENES):
        for m in ALL:
            subset=[x for x in rows if x["condition"]==m and scene in ("all",x["scene"])]
            require(len(subset)==(144 if scene=="all"else 18),"incomplete primary sample")
            n=Counter(r["outcome"]for r in subset)
            yield dict(scene=scene,condition=m,frames=len(subset),valid=n["ok"],empty=sum(
                r["outcome"]=="ok"and not r["nodes"]for r in subset),
                with_nodes=sum(bool(r["nodes"])for r in subset),with_links=sum(bool(r["links"])for r in subset),
                upstream=n["upstream_failed"],truncated=n["truncated"],invalid=n["invalid"],
                nodes=sum(r["nodes"]for r in subset),links=sum(r["links"]for r in subset))


def evidence():
    full={}
    frames=[]
    for key in [*obs.STAGES,"refine"]:
        ms=METHODS if key=="refine" else q.SETS[key][1]
        args=obs.load_frames(HERE,ms,refined=True) if key=="refine" else obs.evidence(obs.STAGES[key],ms)
        batch=obs.rows_for(*args)
        require(not full or batch[obs.CONTROL]==full[obs.CONTROL],"mask changed")
        full.update(batch)
        graphs=json.loads(blobs(DEST/key/"scenes.json.gz"))
        q.check_frames(graphs,json.loads(blobs(DEST/"reference.json.gz")),ms)
        for f in cohort(ms,graphs):
            require(f["outcome"]==args[0][f["condition"]][f["frame"]]["outcome"],"inconsistent state")
            frames.append(f)
    require(len(frames)==144*len(ALL),"image count")
    return full,frames


def retrieval(plan,save):
    refs,graphs=(json.loads(blobs(p))for p in (DEST/"reference.json.gz",HERE/"scenes.json.gz"))
    q.check_frames(graphs,refs,METHODS)
    with TemporaryDirectory()as scratch,ExitStack()as stack:
        root=Path(scratch)
        run=root/"search3d-all-refine-v1"
        stack.enter_context(patch.object(q.search,"HERE",root))
        stack.enter_context(patch.object(q.search,"graph",lambda clip,k:graphs[clip][k]))
        stack.enter_context(redirect_stdout(io.StringIO()))
        q.search.rank(plan,run)
        assessments=q.validate(run,plan)
        stack.enter_context(patch.object(q.search,"reference",lambda c:refs[c]))
        q.search.score(plan,run)
        for name in ("plan.json","complete.json"):
            check_or_save(HERE/name,(run/name).read_bytes(),save)
        check_or_save(HERE/"assessments.jsonl.gz",assessments.read_bytes(),save)
        check_or_save(HERE/"score.json",(root/"measurements"/(run.name+".json")).read_bytes(),save)
    results=[json.loads(line)for key in [*q.SETS,"refine"]
             for line in blobs(DEST/key/"assessments.jsonl.gz").splitlines()]
    return q.summaries(results,ALL,q.registration())


def primary(record,save):
    data,frames=evidence()
    totals,pairs=obs.compare(data,ALL)
    detail,summary,comparisons=retrieval(record["plan"],save)
    require(len(detail)==26880 and len(comparisons)==65520,"unexpected query grid")
    for name,rows in (("frames.tsv.gz",frames),("outcomes.tsv",list(outcomes(frames))),
                      ("observations.tsv",totals),("observation-pairs.tsv.gz",pairs),
                      ("questions.tsv.gz",detail),("summary.tsv",summary),("pairs.tsv.gz",comparisons)):
        check_or_save(HERE/name,table(rows),save)
    print("Verified",len(frames),"frames,",len(detail),"ranked answers,",len(pairs),"paired object rows,",
          len(comparisons),"paired query rows")


def view_path(ms):
    return BASE/"measurements"/("extra-views-all-"+obs.digest(ms)[:8]+".json")


def recompute_views(restored):
    import extra_views_score as score
    with sources(restored),patch.object(score,"load_run",q.find_history.load_run):
        fresh=score.measure("all",METHODS)
    require(view_path(METHODS).read_bytes()==packed(fresh)+b"\n","different supplementary result")


def item_key(r):
    return (r["clip"],r["phase"],r["object"])


def added_views(groups):
    reference={}
    totals=[]
    items=[]
    all_frames=set()
    for methods in groups:
        totals.extend(obs.supplemental_rows(methods))
        info=read(view_path(methods))
        for case in info["details"]:
            c,clip,t=case["condition"],case["clip"],case["phase"]
            require(CLIPS[clip]in ("warehouse","nested")and t in (0,2),"wrong scene or time")
            if c=="visibility":
                continue
            steps={x["frame"]:x["outcome"] for x in case["failed_frames"]}
            require(len(steps)==len(case["failed_frames"])and set(steps.values())<=
                    {"invalid","truncated","upstream_failed"},"unclassified failure")
            frames={(r["frame"],r["extra"])for item in case["items"]for r in item["observations"]}
            require(len(frames)==(8 if CLIPS[clip]=="warehouse"else 5) and
                    sum(not f for k,f in frames)==2 and steps.keys()<={f for f,_ in frames},"coverage mismatch")
            all_frames.update(frames)
            for item in case["items"]:
                row=dict(scene=CLIPS[clip],clip=clip,phase=t,object=item["id"],
                         category=item["category"],parent=item["parent"],condition=c)
                views=item["observations"]
                signature=[(z["frame"],z["pixels"],z["extra"])for z in views]
                ref=(row["category"],row["parent"],signature)
                require(reference.setdefault(item_key(row),ref)==ref and len(set(z[0]for z in signature))==
                        len(signature),"different physical object or camera")
                for k in ("pixels","position","category"):
                    for m,v in item["metrics"][k].items():
                        row[k+"_"+m]=int(v)
                for stage,new in (("baseline",False),("additional",True)):
                    seen=[z for z in views if z["extra"]==new]
                    usable=[z for z in seen if z["frame"]not in steps]
                    require(all(not z["category"]and not z["position"]for z in seen if z["frame"]in steps),
                            "failed frame counted as a hit")
                    row[stage+"_visible"]=len(seen)
                    row[stage+"_valid"]=len(usable)
                    row[stage+"_position"]=" ".join(z["frame"]for z in usable if z["position"])or "-"
                    row[stage+"_category"]=" ".join(z["frame"]for z in usable if z["category"])or "-"
                items.append(row)
    require(len(reference)==252 and len(all_frames)==78 and sum(v for _,v in all_frames)==54,
            "unexpected views")
    return items,totals


def paired_views(items,methods):
    for scene in ("warehouse","nested"):
        for t in (0,2):
            cohort={m:{}for m in methods}
            for v in items:
                if v["scene"]==scene and v["phase"]==t:
                    selected=cohort[v["condition"]]
                    key=item_key(v)
                    require(key not in selected,"two scores for one physical state")
                    selected[key]=v
            require(all(len(rows)==(105 if scene=="warehouse"else 21)for rows in cohort.values()),
                    "missing physical items")
            for a,b in combinations(methods,2):
                for metric in ("position","category"):
                    for period in ("before","union","new"):
                        yield dict(scene=scene,phase=t,metric=metric,view=period,a=a,b=b,
                                   **q.paired(cohort[a],cohort[b],metric+"_"+period))


def extra(save):
    groups=[["R2-D","R2-low","R2-cap12","R2-geo"],q.SETS["direct"][1],METHODS]
    rows,totals=added_views(groups)
    pairs=list(paired_views(rows,ALL))
    require(len(rows)==3528 and len(pairs)==2184 and len(totals)==56,"wrong supplemental table size")
    for name,values in (("items.tsv.gz",rows),("supplementary.tsv",totals),("pairs.tsv.gz",pairs)):
        check_or_save(ADDED/name,table(values),save)
    print("Verified 54 additional views,",len(rows),"item states and",len(pairs),"contrasts")


def attempt_rows(folder):
    def lines(name):
        return q.stream_rows(folder/(name+".jsonl"))
    selected={v["task_id"]:v for v in lines("tasks")if v["condition_id"]in METHODS}
    ends={v["attempt_id"]:v for v in lines("attempts")if v["event"]=="end"}
    artifacts={v["path"]:v for v in lines("artifacts")}
    observed={p["task_id"]:p for p in lines("predictions")if p["condition"]in METHODS}
    require(selected.keys()==observed.keys(),"open tasks")
    for tid,t in sorted(selected.items()):
        r=observed[tid]
        condition,ident=tid.split("/")
        require(r["outcome"]==t.get("outcome",t["state"])and r["condition"]==condition and r["id"]==ident,
                "wrong result")
        seconds=0
        count=dino="-"
        if t["state"]=="upstream_failed":
            branch="upstream"
            require(not t.get("selected_attempt_id")and not r["nodes"],"failed task was run")
            attempt="-"
        else:
            attempt=t["selected_attempt_id"]
            e=ends[attempt]
            path="raw/"+attempt[:2]+"/"+attempt+"/input.json"
            a=artifacts[path]
            require(e["outcome"]==r["outcome"]and e["task_id"]==tid==a["task_id"] and t["state"]=="finished"
                    and a["attempt_id"]==attempt and a["sha256"]==sha(folder/path) and
                    a["artifact_id"] in e["output_artifact_ids"],"different candidate evidence")
            req=read(folder/path)
            offers=[v for v in req.get("trace",[])if v["kept"]]
            count=len(offers)
            dino=sum(v["origin"]=="R2-D"for v in offers)
            if req.get("no_candidates"):
                branch="empty_input"
                require(not offers and not r["nodes"]and r["outcome"]=="ok","nonempty task")
            else:
                require(count and count>=len(r["nodes"])and req["image_sha256"]==r["sha256"],"input drift")
                seconds=e["duration_s"]
                branch="reply"
        yield dict(condition=condition,scene=CLIPS[r["clip_id"]],clip=r["clip_id"],frame=ident,time=r["t_ms"],
                   branch=branch,outcome=r["outcome"],offered=count,dino=dino,kept=len(r["nodes"]),
                   edges=len(r["edges"]),seconds=seconds,attempt=attempt)


def request_tables(views,save,source):
    names=NAMES[2:] if views else NAMES[:2]
    target=ADDED if views else HERE
    detail=target/"requests.jsonl.gz"
    if save or source:
        batch=[r for name in names for r in attempt_rows(archived(name) if source else BASE/"runs"/name)]
        check_or_save(detail,b"".join(packed(x)+b"\n"for x in batch),save)
    batch=[json.loads(v)for v in blobs(detail).splitlines()]
    n=54 if views else 144
    common=None
    stats=[]
    for k in METHODS:
        cases=[r for r in batch if r["condition"]==k]
        keys={(r["frame"],r["time"],r["clip"])for r in cases}
        require((common is None or common==keys) and len(keys)==len(cases)==n,"inconsistent frames")
        common=keys
        for scene in ("all",*sorted({x["scene"]for x in cases})):
            rows=[r for r in cases if scene in ("all",r["scene"])]
            branches=Counter(r["branch"]for r in rows)
            outcomes=Counter(r["outcome"]for r in rows)
            calls=[r for r in rows if r["branch"]=="reply"]
            empty=sum(x["outcome"]=="ok" and not x["kept"]for x in calls)
            with_nodes=sum(bool(x["kept"])for x in calls)
            require(branches["upstream"]==outcomes["upstream_failed"]and
                    len(calls)==empty+with_nodes+outcomes["invalid"]+outcomes["truncated"]and
                    len(rows)==len(calls)+branches["upstream"]+branches["empty_input"],"unclassified output")
            stats.append(dict(condition=k,scene=scene,frames=len(rows),blocked=branches["upstream"],
                empty_input=branches["empty_input"],calls=len(calls),empty_answer=empty,with_nodes=with_nodes,
                truncated=outcomes["truncated"],invalid=outcomes["invalid"],offered=sum(x["offered"]for x in calls),
                dino=sum(x["dino"]for x in calls),kept=sum(r["kept"]for r in rows),
                seconds=round(sum(r["seconds"]for r in calls),3)))
    require(len(batch)==len(METHODS)*n,"unknown method")
    check_or_save(target/"requests.tsv.gz",table(batch),save)
    check_or_save(target/"calls.tsv",table(stats),save)
    if not views:
        frames={(x["condition"],x["frame"]):(x["outcome"],x["nodes"]) for x in evidence()[1]if x["condition"]in METHODS}
        require(frames=={(x["condition"],x["frame"]):(x["outcome"],x["kept"])for x in batch},
                "candidate output disagrees with the primary graph")
    print("Verified",len(batch),"candidate requests and unexecuted tasks")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("step",choices=["protocol","primary","views","both"])
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--source",action="store_true",help="include source images, masks and restored runs")
    mode.add_argument("--save",action="store_true",help="maintainer only, freeze the original records once")
    a=p.parse_args()
    record=register()
    check_or_save(HERE/"protocol.json",packed(record)+b"\n",a.step=="protocol" and a.save)
    if a.step in ("primary","both"):
        if a.source or a.save:
            export_images(a.save,a.source)
        primary(record,a.save)
        request_tables(False,a.save,a.source)
    if a.step in ("views","both"):
        if a.source or a.save:
            recompute_views(a.source)
        extra(a.save)
        request_tables(True,a.save,a.source)


if __name__=="__main__":
    main()
