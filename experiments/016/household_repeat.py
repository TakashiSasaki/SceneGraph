"""Paired repeat controls on the first sampled frame of each YCB-Video recording."""
import argparse
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch
import re
import sys
import household_run as h
import extended as ext
from recognition import HERE,ROOT,read,packed,digest,sha
from render_search import require,stored

NAME="household-repeat-v1"
SCOPE=HERE/"measurements"/(NAME+"-plan.json")


def plan():
    rows,cfg=h.plan("common")
    selected=[min((r for r in rows if r["clip_id"]==c),key=lambda r:r["t_ms"])
              for c in sorted({r["clip_id"] for r in rows})]
    require(len(selected)==3,"clip change")
    return dict(parent=h.name("common"),parent_config=cfg,selection="earliest frame in each input clip",
                sources=selected,variants=ext.variants("repeat"),run=NAME,code=sha(Path(__file__)),
                repeat=sha(Path(ext.__file__)),vocabulary=h.PROMPTS["common"])


def execute(scope):
    args=argparse.Namespace(dataset="ycb-video",selection="fixed_"+digest(scope)[:20],run=NAME,mode="repeat")
    with patch.object(ext.base,"sources",lambda dataset,selection:scope["sources"]):
        ext.run(args)


def probe(text):
    sentences=[s.strip() for s in text.split(".") if len(s.strip())>=30]
    triples=re.findall(r'\{[^{}]*"subject_id"\s*:\s*"[^"]+"[^{}]*\}',text)
    edges=[]
    for x in triples:
        try:
            d=json.loads(x)
        except json.JSONDecodeError:
            continue
        if all(isinstance(d.get(k),str) for k in ("subject_id","predicate","object_id")):
            edges.append((d["subject_id"],d["predicate"],d["object_id"]))
    peak=lambda rows:max(Counter(rows).values(),default=0)
    return dict(peak_segment=peak(sentences),triples=len(edges),peak_edge=peak(edges),
                self_count=sum(x==y for x,_,y in edges),characters=len(text))


def inspect_rows(a,scope,mode):
    for f in scope["sources"]:
        raw=a.raw(f["id"])
        for kind in ("R0","R1"):
            for m in "QG":
                for setting in (["original"] if mode=="original" else list(ext.RETEST)):
                    c=f"{kind}-{m}"+("-"+setting if setting!="original" else "")
                    tid=c+"/"+f["id"]
                    row=a.row(tid)
                    req,out,ref,dur=a.evidence(tid)
                    spec=(h.r.v.request(m,h.r.DESCRIBE,raw) if kind=="R0" else h.r.graph_request(m,raw))
                    if setting=="brief":
                        spec["prompt"]+=" Be concise. Mention each item and each relationship only once."
                    if setting=="penalty":
                        spec["settings"]["repeat_penalty"]=1.10
                    require(req==spec and row["sha256"]==f["sha256"] and not a.tasks[tid]["parent_task_ids"],
                            "not comparable "+tid)
                    detail={}
                    if "response_sha256" in out and out.get("http_status")==200:
                        body=read((a.folder/ref).parent/"response.bin")
                        detail=probe(body["choices"][0]["message"]["content"])
                    if row["outcome"]=="ok" and kind=="R1":
                        dec=h.r.decode(m,out["data"])
                        require(all(row[k]==dec[k] for k in ("nodes","edges")),"parse drift")
                    yield dict(run=a.name,tid=tid,ref=ref,condition=c,source_ref=ref,sha256=f["sha256"],model=m,kind=kind,id=f["id"],
                               variant=setting,outcome=row["outcome"],seconds=dur,
                               tokens=out.get("usage",{}).get("completion_tokens"),probe=detail,
                               nodes=row["nodes"],edges=row["edges"])
    a.check_pin()


def analyse(scope,score):
    sys.path.insert(0,str(HERE/"household_eval"))
    from survey_reference import load,TRUTH
    from records import Archive
    import survey_score as grading
    parent=Archive(HERE/"runs"/scope["parent"])
    now=Archive(HERE/"runs"/NAME)
    require(parent.cfg["selection"]=="fixed_"+digest(scope["parent_config"])[:20] and
            now.cfg["selection"]=="fixed_"+digest(scope)[:20] and now.cfg["conditions"]==scope["variants"]
            and now.cfg["sources"]==scope["sources"],"wrong experiment")
    rows=list(inspect_rows(parent,scope,"original"))+list(inspect_rows(now,scope,"repeat"))
    require(len(rows)==len({(x["id"],x["model"],x["kind"],x["variant"]) for x in rows})==36,"missing response")
    folder=HERE/".local"/NAME
    results=b"".join(packed(x)+b"\n" for x in rows)
    lock=packed(dict(responses=digest(results),plan=sha(SCOPE),configs=[parent.fp,now.fp],
                     scoring=sha(Path(grading.__file__))))+b"\n"
    if not score:
        stored(folder/"rows.jsonl",results)
        stored(folder/"lock.json",lock)
        print("sealed",len(rows))
        return
    require((folder/"rows.jsonl").read_bytes()==results and (folder/"lock.json").read_bytes()==lock,"changed archive")
    samples,stats=load()
    refs={r["id"]:r for r in samples}
    totals={}
    for c in sorted({(r["kind"],r["model"],r["variant"]) for r in rows}):
        group=[r for r in rows if (r["kind"],r["model"],r["variant"])==c]
        v=dict(outcomes=Counter(r["outcome"] for r in group),seconds=sum(r["seconds"] for r in group),
               tokens=sum(r["tokens"] or 0 for r in group),repetition=[r["probe"] for r in group])
        if c[0]=="R1":
            results=[x for r in group for x in grading.score(refs[r["id"]],r,[])]
            v["geometry"]=grading.summarize(results)
        totals["/".join(c)]=v
        print(c,v["outcomes"],v.get("geometry",{}).get("matched"))
    stored(HERE/"measurements"/(NAME+".json"),packed(dict(truth=sha(TRUTH),evidence=digest(lock),totals=totals,
            rows=[{k:v for k,v in x.items() if k not in ("nodes","edges")} for x in rows]))+b"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["plan","run","audit","score"])
    a=p.parse_args()
    cfg=plan()
    if a.stage=="plan":
        stored(SCOPE,packed(cfg)+b"\n")
    require(read(SCOPE)==cfg,"modified plan")
    if a.stage=="run":
        execute(cfg)
    elif a.stage!="plan":
        analyse(cfg,a.stage=="score")
