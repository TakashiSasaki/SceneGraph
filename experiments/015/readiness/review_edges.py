"""Assemble one blinded 015 packet for core and scoped graph outputs, without any positive targets."""
import argparse
from collections import Counter,defaultdict
import importlib.util
import json
from pathlib import Path
import random
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"test_extensions"),str(EXP)]
import score
import run
import evaluate_extras as extra
import review_human as human
from catalog import FIXED
from selection import require
from sg_log import ROOT,digest,read,sha,write


def scope(parent,child):
    cfg = parent.config
    ids = [s["id"] for s in cfg["sources"]]
    require(cfg["phase"] in ("smoke","dev8","dev40","test"),"unexpected parent")
    primary = ids
    sample = []
    if child:
        require(child.config["source_run"]==parent.run_id and child.plan["phase"]==cfg["phase"],"wrong child")
        sample = child.plan["decision"]["sample_ids"]
        require(set(sample)<=set(ids) and len(sample)==len(set(sample)),"invalid sample")
    if cfg["phase"]=="test":
        require(child is not None and len(ids)==60 and len(sample)==20, "include scoped child on test")
        # The default is all 60. There is deliberately no post-inference sample override.
        decision = read(run.FREEZE)
        short = decision.get("review_scope","all")
        require(short in ("all","sample20"),"unknown review_scope convention")
        if short=="sample20":
            primary = sample
    return primary,sample


def selected(s,id,code,key,suffix=""):
    state = s.status(key,False)
    require(state not in ("unplanned","planned","running"),"unfinished "+key)
    g = s.result(key,False)
    name = code+(":"+suffix if suffix else "")
    if g is None:
        return name,key,state,None
    if code=="V03":
        base = s.result("D00/"+id,False)
        require(base is not None,"V03 missing D00")
        g = dict(g,nodes=[dict(n,uid=n["id"]) for n in base["nodes"]])
    else:
        g = extra.branch(g,suffix)
    if g.get("failed"):
        state = "partial"
    elif not g.get("edges"):
        state = "empty"
    return name,key,state,g


def views(parent,child,id,primary,sample):
    if id in primary:
        for c in FIXED:
            code = c["condition_id"]
            yield selected(parent,id,code,f"graph/{code}/{id}")
    if id in sample:
        rec, = [r for r in child.plan["records"] if r["id"]==id]
        for kind,branch in (("graph","graphs"),("consensus","consensus")):
            for code in rec[branch]:
                if code.split("-")[0] in extra.NO_RELATION:
                    continue
                for suffix in extra.secondary(code):
                    yield selected(child,id,code,f"{kind}/{code}/{id}",suffix)
        if rec["v03"]:
            yield selected(child,id,"V03","V03/"+id)


def collect(parent,child=None):
    primary,sample = scope(parent,child)
    sources = [r for r in parent.config["sources"] if r["id"] in set(primary)|set(sample)]
    cases,origins = defaultdict(dict),defaultdict(list)
    audit = []
    seen = set()
    for src in sources:
        i = src["id"]
        for code,key,state,graph in views(parent,child,i,primary,sample):
            require((code,i) not in seen,"duplicate condition")
            seen.add((code,i))
            edges = graph.get("edges",[]) if graph else []
            audit.append(dict(condition=code,id=i,key=key,state=state,edges=len(edges)))
            if not edges:
                continue
            lookup = {n["uid"]:n for n in graph["nodes"]}
            require(len(lookup)==len(graph["nodes"]),"duplicate nodes")
            for edge in edges:
                value = human.case_key(src,edge,lookup)
                token = digest([human.VERSION,value])[:24]
                item = dict(case_id=token,a=value["a"],b=value["b"],predicate=value["predicate"])
                require(cases[i].setdefault(token,item)==item,"hash collision")
                origins[token].append(dict(graph=key,edge=edge,condition=code,unit_id=i,source=src["sha256"]))
    rng = random.Random(human.SEED)
    rng.shuffle(sources)
    public = []
    images = {}
    for src in sources:
        items = list(cases[src["id"]].values())
        rng.shuffle(items)
        if items:
            alias = digest([human.VERSION,src["sha256"]])[:16]+".jpg"
            require(alias not in images,"duplicate source")
            images[alias]=src
            public.extend(dict(image=alias,**item) for item in items)
    require(len(public)==len(origins),"duplicate review key")
    status = dict(core_images=len(primary),extra_images=len(sample),unique=len(public),
                  edges=sum(len(v) for v in origins.values()),states=dict(Counter(a["state"] for a in audit)),
                  case_sha256=digest(public),origin_sha256=digest(origins),conditions=sorted({a["condition"] for a in audit}),
                  protocol=human.VERSION,seed=human.SEED)
    return public,origins,audit,images,status


def folder(name):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}",name),"invalid packet name")
    out = HERE/".local"/name
    require(out.resolve().is_relative_to(HERE),"unsafe folder")
    return out


def build(name,parent_name,child_name=None):
    parent = run.Source(run.directory(parent_name))
    initial = run.seal(run.directory(child_name)) if child_name else None
    child = score.Snapshot(run.directory(child_name),parent) if child_name else None
    if child:
        require(score.audit(child)["terminal"],"incomplete child")
    public,origins,rows,images,status = collect(parent,child)
    require(run.seal(parent.folder)==parent.hashes and (not child or run.seal(child.folder)==initial),
            "source changed during review")
    status.update(parent=parent.run_id,parent_seal=parent.hashes,child=child_name,child_seal=initial)
    if name:
        out = folder(name)
        out.mkdir(parents=True,exist_ok=False)
        for alias,src in images.items():
            img = (ROOT/src["path"]).read_bytes()
            require(digest(img)==src["sha256"],"changed picture")
            write(out/"blind"/alias,img)
        page = (EXP/"review.html").read_text("utf-8")
        require(page.count("/*ITEMS*/[]")==1,"review template changed")
        data = json.dumps(public,ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
        write(out/"blind/index.html",page.replace("/*ITEMS*/[]",data).encode())
        write(out/"blind/cases.json",public)
        write(out/"audit/mapping.json",origins)
        write(out/"audit/rows.json",rows)
        write(out/"audit/summary.json",status)
    return status


def tabulate(name,files):
    out = folder(name)
    status = read(out/"audit/summary.json")
    require(digest(read(out/"audit/mapping.json"))==status["origin_sha256"] and
            digest(read(out/"blind/cases.json"))==status["case_sha256"],"review data changed")
    # Isolated namespace so the existing core-only tabulator can also count extra conditions.
    spec = importlib.util.spec_from_file_location("packet_review",EXP/"review_human.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FIXED = [{"condition_id":c} for c in status["conditions"]]
    return module.tabulate(out,files)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command",required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("parent")
    prepare.add_argument("--child")
    prepare.add_argument("--save",help="local-only packet, never overwritten")
    review = commands.add_parser("tabulate")
    review.add_argument("packet")
    review.add_argument("files",nargs="+",type=Path)
    a = p.parse_args()
    data = build(a.save,a.parent,a.child) if a.command=="prepare" else tabulate(a.packet,a.files)
    print(json.dumps(data,ensure_ascii=False,indent=2))
