"""Hold S3 display IDs fixed in the recropped H05 trials. Never read annotation or score files here."""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
from sg_log import digest, packed, read, stream_rows, sha, Journal, ROOT, write, utc, lock
from run_core import monitor, check_model_files
import graphs
import vision

SOURCE=EXP/"runs/dev40-v1"
BASE=ROOT/".local/crop-order-v1"
RUN=BASE/"inference"
LEDGER=BASE/"pairs.jsonl"
CONFIG=HERE/"registration.json"
MODES=("D","mean")


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def code(m,method):
    return f"H05-{m}-{method}-recrop"


def bindings():
    inputs=[EXP/k for k in ("graphs.py","sg_log.py","vision.py","combinations.py","run_core.py")]
    return dict(files={p.name:sha(p) for p in inputs+[HERE/"run.py",HERE/"PROTOCOL.md"]},
                parent={name:sha(SOURCE/name) for name in ("manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl")})


def swapped(req):
    head,tail=req["prompt"].rsplit("Candidates: ",1)
    pair=json.loads(tail)
    check([x["id"] for x in pair]==["A","B"] and packed(pair).decode()==tail,"candidate order")
    swapped=[dict(n,id=i) for n,i in zip(pair[::-1],"AB",strict=True)]
    return dict(req,prompt=head+"Candidates: "+packed(swapped).decode())


def path(a):
    check(len(a)==32 and all(ch in "0123456789abcdef" for ch in a),"invalid attempt")
    return SOURCE/"raw"/a[:2]/a


def resp(t):
    f=path(t["selected_attempt_id"])
    reply=read(f/"output.json")
    check(t["request_sha256"]==reply["request_sha256"] and reply["outcome"]==t["outcome"]=="ok",t["task_id"])
    return reply["result"]


def load_parents():
    keep=tuple(["graph/"+code(m,z)+"/" for m in "QG" for z in MODES]+
               ["graph/A-OQ-PQ/","graph/A-OG-PG/","link/Q/P/","link/G/P/","combo/Q/","combo/G/"])
    return {r["task_id"]:r for r in stream_rows(SOURCE/"tasks.jsonl") if r["task_id"].startswith(keep)}


def edges(g):
    return {graphs.edge_key(e) for e in g["edges"]}


def build():
    keys=bindings()
    parent=read(SOURCE/"manifest.json")
    tasks=load_parents()
    checks,ledger=[],[]
    fp=parent["config_sha256"]
    sources=parent["config"]["sources"]
    for m in "QG":
        for src in sources:
            i=src["id"]
            orig=resp(tasks[f"graph/A-O{m}-P{m}/{i}"])
            base={x["uid"]:x for x in orig["nodes"]}
            for method in MODES:
                condition=code(m,method)
                g=resp(tasks["graph/"+condition+"/"+i])
                nodes={x["uid"]:x for x in g["nodes"]}
                check(base.keys()==nodes.keys() and all(base[u]["label"]==x["label"] and x["origin"]=="O"+m
                      for u,x in nodes.items()),"identity drift")
                pairs=set()
                restored=set()
                n_changed=0
                for ref in g["requests"]:
                    tid=ref["task_id"]
                    t=tasks[tid]
                    display=ref["display"]
                    u,v=display["A"],display["B"]
                    pair=tuple(sorted((u,v)))
                    check(pair not in pairs and u!=v,"duplicate")
                    pairs.add(pair)
                    base_id=graphs.link_id(m,"P",i,"",[base[u],base[v]])
                    initial=tasks[base_id]
                    old=initial["meta"]["display"]
                    check(set(old.values())=={u,v} and old["A"]==min(pair,key=lambda j:graphs.order(i,base[j])),"initial order")
                    check(u==min(pair,key=lambda j:graphs.order(i,nodes[j])),"actual order")
                    check(initial["outcome"]=="ok" and t["unit_id"]==i and t["stage"]=="P" and t["config_sha256"]==fp,tid)
                    folder=path(t["selected_attempt_id"])
                    request=read(folder/"input.json")
                    check(request["source_scope"]==["O"+m] and request["model"]==m and
                          t["request_sha256"]==digest([fp,request]),"parent request")
                    check(request["settings"]==vision.SETTINGS and request["image_sha256"]==sha(folder/"crop.jpg"),"source crop")
                    raw=resp(t)
                    check(json.loads(raw["text"])==raw["data"],"parent reply")
                    restored.update(graphs.edge_key(e) for e in graphs.decode(raw,ref)["edges"])
                    moved=old!=display
                    n_changed+=int(moved)
                    spec=swapped(request) if moved else request
                    check(not moved or swapped(spec)==request,"permutation")
                    key=f"{condition}/{i}/{pair[0].split('/')[-1]}+{pair[1].split('/')[-1]}"
                    ledger.append(dict(task=key,condition=condition,model=m,method=method,id=i,
                                  original=base_id,source=tid,attempt=t["selected_attempt_id"],display=display,
                                  fixed=old,change=moved,request=digest(spec),response=sha(folder/"output.json")))
                check(pairs==set(itertools.combinations(sorted(base),2)) and restored==edges(g),"incomplete replay "+i)
                checks.append(dict(condition=condition,id=i,pairs=len(pairs),changed=n_changed))
    check(len(sources)==len({r["id"] for r in sources})==40 and len(checks)==160 and len(ledger)==3580,"cohort")
    check(keys==bindings(),"source modified")
    blob=b"".join(packed(r)+b"\n" for r in ledger)
    config=dict(schema_version=1,run="dev40-v1",**keys,settings=vision.SETTINGS,weights=parent["config"]["weights"],
                ledger_sha256=digest(blob),images=[s["id"] for s in sources],cells=checks,
                logical_pairs=len(ledger),changed_pairs=dict(Counter(r["model"] for r in ledger if r["change"])))
    return config,blob


def verify(save):
    cfg,blob=build()
    for f,raw in ((LEDGER,blob),(CONFIG,packed(cfg)+b"\n")):
        if save and not f.exists():
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open("xb") as stream:
                stream.write(raw)
        check(f.read_bytes()==raw,"plan mismatch "+str(f))
    print(sha(CONFIG),cfg["logical_pairs"],cfg["changed_pairs"])


def load():
    cfg=read(CONFIG)
    check(all(cfg[k]==v for k,v in bindings().items()) and cfg["ledger_sha256"]==sha(LEDGER),"planning drift")
    return cfg,list(stream_rows(LEDGER))


def material(ticket):
    folder=path(ticket["attempt"])
    req=read(folder/"input.json")
    payload=(folder/"crop.jpg").read_bytes()
    if ticket["change"]:
        req=swapped(req)
    check(digest(req)==ticket["request"] and digest(payload)==req["image_sha256"] and
          sha(folder/"output.json")==ticket["response"],"parent changed")
    return req,payload


def infer():
    cfg,rows=load()
    todo=[t for t in rows if t["change"]]
    RUN.mkdir(parents=True,exist_ok=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(RUN/"writer.lock"):
        check(check_model_files()==cfg["weights"],"different models")
        info=dict(run_id=RUN.name,config=cfg,config_sha256=digest(cfg))
        if not (RUN/"manifest.json").exists():
            write(RUN/"manifest.json",dict(info,created=utc()))
        check(all(read(RUN/"manifest.json")[k]==v for k,v in info.items()),"manifest mismatch")
        j=Journal(RUN,digest(cfg))
        for r in todo:
            j.plan(r["task"],r["condition"],"P",r["id"],inputs=[r["request"],r["response"]],
                   meta={k:r[k] for k in ("fixed","display","original","source","attempt")})
        check(set(j.tasks)=={r["task"] for r in todo},"reservation mismatch")
        print("reserved",j.snapshot(),flush=True)
        for m in "QG":
            jobs=[r for r in todo if r["model"]==m and j.tasks[r["task"]]["state"] in ("planned","running")]
            if not jobs:
                continue
            with monitor(j,"order/"+m),vision.Server(m,RUN).running() as server:
                for seq,row in enumerate(jobs,1):
                    req,img=material(row)
                    def call(folder):
                        write(folder/"crop.jpg",img)
                        return server.call(folder,req,img,"P")
                    j.execute(row["task"],req,call)
                    if seq%100==0 or seq==len(jobs):
                        print(m,seq,len(jobs),j.snapshot()["outcomes"],flush=True)
        check(not j.snapshot()["first_open"],"incomplete")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=["freeze","check","infer"])
    opt=cli.parse_args().mode
    if opt=="infer":
        infer()
    else:
        verify(opt=="freeze")
