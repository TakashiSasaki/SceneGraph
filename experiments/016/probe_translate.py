"""Translate unseen Japanese questions with the two frozen local VLMs in text-only mode."""
from pathlib import Path
import argparse
from contextlib import ExitStack
import re
import sys

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"independent_media/probes/queries.jsonl"
sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import ROOT,Journal,lock,read,write,sha,stream_rows,digest,utc,packed
from run_core import check_model_files,monitor
import vision as v

INSTRUCTIONS={
 "literal":"Translate this Japanese question into English. Keep all clues, including quoted text, numbers and proper names. Do not answer it.",
 "visual":"Write a single brief English image search query that captures only the visible clues in this Japanese request. Keep object names, colors, layout, and exact printed text. Do not guess missing details. Omit requests to search or show something."
}
MODELS="QG"


def cases():
    qs=list(stream_rows(SOURCE))
    if len(qs)!=36 or len(set(r["query_id"] for r in qs))!=36:
        raise ValueError("unexpected questions")
    for name,prompt in INSTRUCTIONS.items():
        for q in qs:
            if set(q)!={"query_id","text","paraphrase"} or q["query_id"]!="ip"+digest(q["text"].encode())[:10]:
                raise ValueError("questions changed")
            for form in ["text","paraphrase"]:
                yield dict(mode=name,query_id=q["query_id"],form=form,prompt=prompt+"\n"+q[form])


def spec(m,item):
    return v.request(m,item["prompt"],schema=v.obj(english=dict(type="string")),max_tokens=128)


def tag(m,c):
    return "/".join([m,c["mode"],c["form"],c["query_id"]])


def config(weights):
    return dict(prompts=INSTRUCTIONS,query_sha256=sha(SOURCE),models=MODELS,weights=weights,
        code={f.name:sha(f) for f in (Path(__file__),Path(v.__file__),
             HERE.parent/"015/sg_log.py",HERE.parent/"015/run_core.py")},
        requests=digest([spec(m,c) for m in MODELS for c in cases()]))


def one(path,server,req):
    out=server.call(path,req,None,"translate")
    if "_outcome" not in out:
        en=out["data"].get("english")
        if not isinstance(en,str) or not re.search("[A-Za-z]",en):
            out.update(_outcome="invalid",error="missing Latin text")
        else:
            out["translation"]=en.strip()
    return out


def execute(base,stages):
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(base/"writer.lock"):
        cfg=config(check_model_files())
        fp=digest(cfg)
        manifest=base/"manifest.json"
        if manifest.exists():
            previous=read(manifest)
            if previous["config"]!=cfg or previous["config_sha256"]!=fp:
                raise ValueError("changed inputs")
        else:
            write(manifest,dict(schema_version=1,run_id=base.name,created=utc(),config=cfg,config_sha256=fp,
                                experiment="016",split="probe-followup"))
        j=Journal(base,fp)
        work=list(cases())
        for m in MODELS:
            for c in work:
                j.plan(tag(m,c),m+"-"+c["mode"],"translate",c["query_id"]+"/"+c["form"])
        print(j.snapshot(),flush=True)
        for m in stages:
            j.append("checks",event="start",stage=m,argv=sys.argv)
            try:
                with ExitStack() as stack:
                    server=None
                    for i,c in enumerate(work):
                        key=tag(m,c)
                        if server is None and j.tasks[key]["state"] in ("planned","running"):
                            stack.enter_context(monitor(j,"translate"+m))
                            server=stack.enter_context(v.Server(m,base).running())
                        req=spec(m,c)
                        j.execute(key,req,lambda path:one(path,server,req),cacheable=False)
                        if (i+1)%24==0:
                            print(m,i+1,j.snapshot()["outcomes"],flush=True)
                j.append("checks",event="done",stage=m)
            except BaseException as error:
                j.append("checks",event="error",stage=m,message=str(error))
                raise
            finally:
                j.snapshot()
        export(j)


def export(j):
    rows=[]
    for m in MODELS:
        for c in cases():
            key=tag(m,c)
            t=j.tasks[key]
            if t["state"]!="finished":
                continue
            j.verify(t)
            result=j.result(key)
            rows.append(dict(query_id=c["query_id"],form=c["form"],method=m+"-"+c["mode"],
                             outcome=t["outcome"],task_id=key,english=result["translation"] if result else None,
                             response=j.artifacts[t["response_artifact_id"]]["path"]))
    write(j.folder/"translations.jsonl",b"".join(packed(r)+b"\n" for r in rows))
    print(len(rows),"recorded translations")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("stages",nargs="*",choices=list(MODELS))
    args=parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.run):
        raise ValueError("unsafe name")
    base=HERE/"runs"/args.run
    base.mkdir(parents=True,exist_ok=True)
    execute(base,args.stages)
