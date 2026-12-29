"""Compare four rechecks with the same model's first graph on each finished TUM clip."""
import argparse
from collections import Counter, defaultdict

import tum_recheck as rc
from tum_recheck import check, tsv, td, unique, write_or_verify

PILOT = rc.HOME/"pilot"


def load(model, through):
    check(model in ("Q","G") and 0<=through<=6,"invalid trial")
    clips = td.indices(through) if through else list(td.ORDER)
    base = rc.gate.BASE/("through-6" if through else "pilot")
    frames = unique([v for v in rc.gl.read_table(base/"frames.tsv") if v["clip"] in clips],"frame")
    expected = {clip:(td.CLIPS[clip] if through else 1) for clip in clips}
    check(Counter(v["clip"] for v in frames.values())==expected, "wrong frame set")
    folders = [rc.HOME/model/c for c in clips] if through else [PILOT]
    rows = []
    for folder in folders:
        block = [x for x in td.rows(folder/"outcomes.tsv.gz") if x["model"]==model]
        check(not through or {x["clip"] for x in block}=={folder.name},"recording mismatch")
        rows.extend(block)
    check(set(unique(rows,"frame","condition"))=={(f,c) for f, in frames for c in rc.methods(model)},
          "missing or extra rechecks")
    unique([r for r in rows if r["kind"]=="reply"],"attempt")
    for x in rows:
        f = frames[x["frame"],]
        check((x["clip"],x["source"],x["q_nodes"],x["g_nodes"],x["d_nodes"])==
              (f["clip"],f["image"],f["Q_nodes"],f["G_nodes"],f["D_nodes"]),"inputs have changed")
        for m in "QG":
            before = f[m+"_status"]
            check(x[m]==("ok" if before in ("empty","nodes","edges") else before),"wrong parent status")
        for k in ("nodes","edges","call_us","dino_only","prompt","generated","cap","context","spare",
                  "edge_run","self_edges","span","width","copies"):
            if x[k]!="-":
                x[k] = int(x[k])
        x["first"] = f[model+"_status"]
        x["pilot"] = int(f["pilot"])
        check(x["first"] in ("empty","nodes","edges","invalid","truncated") and
              (f[model+"_nodes"]!="0")==bool(x["first"] in ("nodes","edges")) and
              (f[model+"_edges"]!="0")==bool(x["first"]=="edges"),"unexpected first graph")
        check(bool(x["nodes"])==(x["status"] in ("nodes","edges")) and
              bool(x["edges"])==(x["status"]=="edges"),"wrong accepted counts")
        if x["kind"]=="reply":
            lim = rc.timing.finish_limit("length" if x["status"]=="truncated" else "stop",
                                         x["status"],x["generated"],x["cap"],x["prompt"],x["context"])
            check(lim==x["boundary"] and x["spare"]==x["context"]-x["prompt"]-x["generated"],
                  "stop classification mismatch")
        else:
            check(x["kind"] in ("no_candidates","upstream_failed") and x["attempt"]==x["boundary"]=="-"
                  and not x["nodes"] and not x["edges"],"bad unsent row")
    return rows


def compare(rows):
    groups = defaultdict(list)
    for x in rows:
        for name in ("all",x["first"]):
            groups[name,x["condition"]].append(x)
    for (name,cond),a in sorted(groups.items()):
        calls = [r for r in a if r["kind"]=="reply"]
        cut = [r for r in calls if r["status"]=="truncated"]
        levels = Counter(r["status"] for r in calls)
        stops = Counter(r["boundary"] for r in cut)
        skip = Counter(r["kind"] for r in a)
        results = {}
        for kind in ("nodes","edges"):
            def pair(r):
                return (r["first"]=="edges" or (kind=="nodes" and r["first"]=="nodes"),bool(r[kind]))
            sides = Counter(pair(r) for r in a)
            tally = (sides[True,True],sides[False,True],sides[True,False],sides[False,False])
            check(sum(tally)==len(a) and sum(bool(r[kind])for r in calls)==sum(tally[:2]),"incomplete pairs")
            for col,num in zip(("both","new","lost","neither"),tally):
                results[kind+"_"+col] = num
            results[kind+"_lost_unsent"] = sum(pair(r)==(True,False) and r["kind"]!="reply" for r in a)
        check(len(a)==skip["upstream_failed"]+skip["no_candidates"]+len(cut)+levels["invalid"]+
              levels["empty"]+levels["nodes"]+levels["edges"],"inconsistent outcomes")
        yield dict(first=name,condition=cond,frames=len(a),overlap_pilot=sum(r["pilot"]for r in a),
                   upstream_failed=skip["upstream_failed"],no_candidates=skip["no_candidates"],calls=len(calls),
                   cut=len(cut),output=stops["output"],context=stops["context"],both=stops["both"],
                   invalid=levels["invalid"],empty=levels["empty"],with_nodes=levels["nodes"]+levels["edges"],
                   with_edges=levels["edges"],**results,
                   repeated_edge_end=sum(r["edge_run"]>=8 for r in cut),
                   periodic_end=sum(bool(r["span"])for r in cut),
                   no_signal=sum(r["edge_run"]<8 and not r["span"]for r in cut),
                   seconds=round(sum(r["call_us"] for r in calls)/1e6,6),
                   cut_seconds=round(sum(r["call_us"]for r in cut)/1e6,6))


def cross(q,g):
    by = unique(g,"condition","frame")
    check(len(q)==len(g)==len(unique(q,"condition","frame")),"different total lengths")
    groups = defaultdict(list)
    for a in q:
        method = a["condition"][:-2]
        b = by[method+"-G",a["frame"]]
        check(a["model"]=="Q" and b["model"]=="G" and a["source"]==b["source"] and
              a["clip"]==b["clip"],"different frame")
        groups[method].append((a,b))
    for method,pairs in sorted(groups.items()):
        joint = [(a,b)for a,b in pairs if a["kind"]==b["kind"]=="reply"]
        def counts(p,field):
            t = Counter((bool(a[field]),bool(b[field])) for a,b in p)
            return [t[True,True],t[True,False],t[False,True],t[False,False]]
        info = {}
        for scope,eligible in [("all",pairs),("joint",joint)]:
            for field in ("nodes","edges"):
                for col,num in zip(("both","Q","G","neither"),counts(eligible,field)):
                    info[scope+"_"+field+"_"+col] = num
        yield dict(method=method,frames=len(pairs),joint=len(joint),
                   sent_Q=sum(a["kind"]=="reply"for a,_ in pairs),sent_G=sum(b["kind"]=="reply"for _,b in pairs),
                   **info)


def collect(model,through,write=False):
    m = load(model,through)
    dest = (rc.HOME/model/f"through-{through}") if through else (PILOT/model)
    out = {"changes.tsv":tsv(list(compare(m))),"paired.tsv":tsv(list(rc.common(m))),
           "summary.tsv":tsv(list(rc.summarize(m)))}
    if model=="G":
        q = load("Q",through)
        out["models.tsv"] = tsv(list(cross(q,m)))
    write_or_verify(dest,out,write)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_mutually_exclusive_group(required=True)
    s.add_argument("--pilot",action="store_true")
    s.add_argument("--through",type=int,choices=range(1,7))
    p.add_argument("--model",choices=("Q","G"))
    p.add_argument("--write",action="store_true")
    args = p.parse_args()
    check(args.pilot or args.model,"specify a model for a main run")
    for m in args.model or "QG":
        collect(m,args.through or 0,args.write)
