"""Look up ten last-seen questions with a fixed deadline and different subsets of nine registered frames."""
import argparse
from collections import Counter
import json
from pathlib import Path

import ego_lookup as e
from still38 import read,rows,packed,bridge
from tum_lookup import check, unique, tsv, write_or_verify
import recognition
from sg_log import digest,sha
import history

DEST=Path(__file__).resolve().parent/"inventory/box-anchors"
FROZEN=e.EX.parents[1]/".local/recognition-016/runs"
RUN="box-anchor-v1"
CLIP="ego_7115c084e3af"
DUE=18967
CASES=tuple(recognition.CONDITIONS)
FRAMES="inputs.json"
OUTPUT="predictions.jsonl.gz"


def selection():
    source=[r for r in rows(e.EX/"inputs/ego.jsonl")if r["clip_id"]==CLIP]
    idx=[round(n*(len(source)-1)/7)for n in range(8)]
    pick=[source[i] for i in idx]
    ref=source[len(source)//2]
    check(len(source)==60 and len(set(idx))==8 and ref not in pick,"anchor registration")
    cfg=dict(clip=CLIP,dataset="ego",count=8,sampling="anchor",start=0,end=DUE,
             inputs=digest(pick),code=sha(e.EX/"trajectory.py"))
    return pick,ref,cfg


def inputs():
    anchor,pivot,cfg=selection()
    frames=bridge.segments("ego")[CLIP]
    ids={x["frame_id"]:x for x in anchor+[pivot]}
    used=[f for f in frames if f["frame_id"]in ids]
    qs=[q for q in e.questions().values() if q["segment"]==CLIP]
    check(len(used)==9 and len(qs)==10 and all(q["at_ms"]==DUE and history.parsed(q)["mode"]=="last"for q in qs),
          "wrong scene or time")
    check(all(f["t_ms"]==ids[f["frame_id"]]["t_ms"]and "K2"in f["selected"]for f in used),"input clock")
    return dict(registered=cfg,images=used,questions=qs,anchor=anchor,pivot=pivot)


def snapshots(root):
    anchor,pivot,cfg=selection()
    check(read(root/RUN/"trajectory.json")==cfg,"trajectory mismatch")
    out=[]
    for k,sources in ((RUN,anchor),(e.SOURCE,[pivot])):
        folder=root/k
        manifest=read(folder/"manifest.json")
        config=manifest["config"]
        check(manifest["run_id"]==k and manifest["config_sha256"]==digest(config)and
              config["selection"]==("pilot"if k==e.SOURCE else "anchor-"+CLIP)and
              [x for x in config["sources"]if x["clip_id"]==CLIP]==sources,
              "changed image selection")
        summary=read(folder/"summary.json")
        check(summary["first_open"]is None and summary["logical_tasks"]==168 and
              summary["attempts"]==summary["attempt_ends"],"incomplete "+k)
        ids={s["frame_id"]:s for s in sources}
        for s in sources:
            check(sha(e.EX.parents[1]/s["path"])==s["sha256"],"image change")
        out.extend(r for r in rows(folder/"predictions.jsonl")if r["frame_id"]in ids)
    return b"".join(packed(r)for r in out)


def groupings(inputs):
    lookup=unique(inputs["images"],"frame_id")
    anchor=[lookup[r["frame_id"],]for r in inputs["anchor"]]
    pivot=lookup[inputs["pivot"]["frame_id"],]
    for n in range(1,9):
        yield "first"+str(n),anchor[:n],RUN
        if n>1:
            yield "only"+str(n),anchor[n-1:n],RUN
    yield "pivot",[pivot],e.SOURCE


def validated(g,raw):
    known={v["frame_id"]:v for v in g["anchor"]+[g["pivot"]]}
    by=unique(raw,"frame_id","condition")
    check(len(by)==144 and set(by)=={(f,k)for f in known for k in CASES},"9 frames × 16 methods")
    for (f,k),p in by.items():
        s=known[f]
        run=e.SOURCE if f==g["pivot"]["frame_id"] else RUN
        check(p["run_id"]==run and p["task_id"]==k+"/"+s["id"]and p["id"]==s["id"]and
              p["t_ms"]==s["t_ms"]and p["sha256"]==s["sha256"]and p["clip_id"]==CLIP,"wrong record")
    return by


def look(g,by,selection,frames,source,condition):
    selected={f["frame_id"]:by[f["frame_id"],condition] for f in frames}
    check(len(selected)==len(frames) and all(r["run_id"]==source for r in selected.values()),"selection")
    events,links,problems=bridge.convert(frames,selected,"features")
    index=history.index_frames(frames,events,"K2")
    groups={f["frame_id"]:f for f in frames}
    states=Counter(p["outcome"]for p in selected.values())
    level=0 if condition.startswith("R0")else 4
    st=dict(condition=condition,selection=selection,source=source,frames=len(frames),
            last_input_ms=frames[-1]["t_ms"],ok=states["ok"],upstream=states["upstream_failed"],
            invalid=states["invalid"],truncated=states["truncated"],events=len(events),
            accepted=sum(bool(link.get("accepted"))for link in links),conflicts=problems.get("multiple_parents",0))
    answers=[]
    for q in g["questions"]:
        ans=bridge.answer(index,q,level)
        ranked=ans["ranked"]
        for hit in ranked:
            check(hit["last_seen_ms"]<=frames[-1]["t_ms"]<=DUE and
                  all(z["frame_id"]in groups and groups[z["frame_id"]]["t_ms"]==z["t_ms"]for z in hit["links"]),
                  "outside selection")
        top=ranked[0]if ranked else {}
        seen=top.get("last_seen_ms","-")
        answers.append(dict(condition=condition,selection=selection,question=q["query_id"],text=q["text"],
            level="I"+str(level),at_ms=q["at_ms"],state=ans["state"],returned=int(bool(top)),candidates=len(ranked),
            top=top.get("entity_id","-"),name=e.single_line(top.get("name","-")),seen_ms=seen,
            earlier=int(seen<frames[-1]["t_ms"])if top else "-",age_ms=DUE-seen if top else "-",
            depth=len(top.get("path",[])),path=json.dumps(top.get("path",[]),ensure_ascii=False,separators=(",",":")),
            issues="|".join(top.get("issues",[]))or "-",
            cites="|".join(x["event_id"]for x in top.get("links",[]))or "-"))
    states=Counter(r["state"]for r in answers)
    st.update(questions=len(answers),returned=sum(x["returned"]for x in answers),
              earlier=sum(x["earlier"]==1 for x in answers),confirmed=states["confirmed"],
              ambiguous=states["ambiguous"],unknown=states["unknown"],caption_only=states["caption_only"],
              with_path=sum(x["depth"]>0 for x in answers))
    return st,answers


def crosscheck(answers,pivot_rows=None):
    ref={}
    if pivot_rows is None:
        pivot_rows=e.read_rows(e.LEX,"questions")
    for r in pivot_rows:
        if r["clip"]==CLIP and r["level"]in (0,4):
            key=(r["condition"],r["question"]["query_id"])
            check(key not in ref,"repeated pivot question")
            ref[key]=r["top"]
    check(len(ref)==140,"pivot scope")
    for r in answers:
        key=r["condition"],r["question"]
        if r["selection"]!="pivot"or key not in ref:
            continue
        top=ref.pop(key)
        check((r["state"],r["top"],r["seen_ms"],r["depth"])==
              (top["state"],top["item"]or "-",top["seen"] if top["seen"]is not None else "-",top["depth"]),
              "pivot changed")
    check(not ref,"missing reference question")


def contrasts(answers):
    by=unique(answers,"condition","selection","question")
    questions=sorted({r["question"]for r in answers})
    for k in CASES:
        for left,right in [("only8","first8"),("pivot","first8"),("first1","first8")]:
            both=lost=gained=neither=older=newer=0
            for q in questions:
                a,b=by[k,left,q],by[k,right,q]
                if a["returned"]and b["returned"]:
                    both+=1
                    older+=int(a["seen_ms"]>b["seen_ms"])
                    newer+=int(a["seen_ms"]<b["seen_ms"])
                elif a["returned"]:
                    lost+=1
                elif b["returned"]:
                    gained+=1
                else:
                    neither+=1
            yield dict(condition=k,left=left,right=right,questions=len(questions),both=both,
                       left_only=lost,right_only=gained,neither=neither,earlier_on_right=older,later_on_right=newer)


def compute(g,raw,*,pivot_rows=None):
    check(g==inputs(),"registered scenario changed")
    by=validated(g,raw)
    summaries=[]
    answers=[]
    for selection,frames,source in groupings(g):
        for k in CASES:
            s,t=look(g,by,selection,frames,source,k)
            summaries.append(s)
            answers+=t
    check(len(summaries)==256 and len(answers)==2560,"unbalanced selections")
    crosscheck(answers,pivot_rows)
    return {"methods.tsv":tsv(summaries),"by-question.tsv.gz":tsv(answers),"pairs.tsv":tsv(list(contrasts(answers)))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",action="store_true")
    p.add_argument("--original",action="store_true")
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    check(not opts.original or opts.runs,"--original requires --runs")
    if opts.runs:
        data=snapshots(e.EX/"runs"if opts.original else FROZEN)
        check(validated(inputs(),list(map(json.loads,data.splitlines()))),"no predictions")
        write_or_verify(DEST,{FRAMES:packed(inputs(),True),OUTPUT:data},opts.save)
    write_or_verify(DEST,compute(read(DEST/FRAMES),list(rows(DEST/OUTPUT))),opts.save)


if __name__=="__main__":
    main()
