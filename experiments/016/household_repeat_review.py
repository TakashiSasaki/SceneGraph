"""Replay the original immutable repeat protocol, including both settings applied in extended.repeat."""
import argparse
import base64
from collections import Counter
from pathlib import Path
import sys
from household_repeat import (SCOPE,NAME,plan,probe,h,ext,HERE,read,sha,packed,digest,stored,require)


def payload_digest(spec,raw):
    msg=[dict(type="image_url",image_url=dict(url="data:image/jpeg;base64,"+base64.b64encode(raw).decode())),
         dict(type="text",text=spec["prompt"])]
    data=dict(model="local",messages=[dict(role="user",content=msg)],**spec["settings"])
    if spec["schema"]:
        data["response_format"]=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"]))
    return digest(data)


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
                        spec["settings"].update(repeat_penalty=1.10,repeat_last_n=128)
                    require(req==spec and row["sha256"]==f["sha256"] and not a.tasks[tid]["parent_task_ids"],
                            "not comparable "+tid)
                    require(out.get("payload_sha256")==payload_digest(spec,raw),"wrong wire data "+tid)
                    detail={}
                    if "response_sha256" in out and out.get("http_status")==200:
                        body=read((a.folder/ref).parent/"response.bin")
                        message=body["choices"][0]["message"]["content"]
                        require(out["text"]==message and out["usage"]==body["usage"] and
                                out["finish_reason"]==body["choices"][0]["finish_reason"],"changed response")
                        detail=probe(message)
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
                     scoring=sha(Path(grading.__file__)),auditor=sha(Path(__file__))))+b"\n"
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
    cli=argparse.ArgumentParser()
    cli.add_argument("mode",choices=["audit","score"])
    stage=cli.parse_args().mode
    cfg=plan()
    require(cfg==read(SCOPE),"immutable experiment changed")
    analyse(cfg,stage=="score")
