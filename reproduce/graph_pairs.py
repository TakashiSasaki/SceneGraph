"""Compare 016 pipelines on shared images. Measures structural outputs, not object correctness."""
import argparse
from collections import Counter,defaultdict
import json

import reply_time as rt
from reply_evidence import COST,audit,pair
from series_diagrams import parent_nodes
from tum_lookup import check, read_rows, unique, tsv, write_or_verify

DINO=("R2-D","R2-geo","R2-low","R2-cap12")
SINGLE=("R1-Q","R1-G",*DINO)
REFINE=tuple(label+"-"+m for label in ("R3","R4","R6-noD","R6-withD") for m in "QG")
COMPARE=[("R1-Q","R1-G"),("R2-D","R2-geo"),("R2-D","R2-low"),("R2-D","R2-cap12")]
DUAL=COMPARE+[("R3-Q","R3-G"),("R4-Q","R4-G"),("R6-noD-Q","R6-noD-G"),("R6-withD-Q","R6-withD-G")]
for m in "QG":
    DUAL.extend([("R1-"+m,"R3-"+m),("R2-geo","R3-"+m),("R3-"+m,"R4-"+m),
                 ("R1-"+m,"R4-"+m),("R6-noD-"+m,"R6-withD-"+m),("R3-"+m,"R6-withD-"+m)])


def parents(c):
    if c.startswith("R3-"):
        return ["R2-D"]
    if c.startswith("R4-"):
        return ["R1-"+c[-1],"R2-D"]
    if c.startswith("R6-"):
        return ["R1-Q","R1-G"]+(["R2-D"]if "withD" in c else [])
    return []


def verify_model(c,replies,t,r,source,group,decode):
    row=group[c]
    raw=replies.get(pair(t))
    dep=parents(c)
    blocked=any(group[m]["outcome"]!="ok"for m in dep)
    pool=[]
    if c in REFINE and not blocked:
        pool=[n for m in dep for n in group[m]["nodes"]]
    empty=c in REFINE and not blocked and not pool
    kind="upstream_failed"if blocked else "no_candidates"if empty else "reply"
    check(t["kind"]==kind and row["outcome"]==("upstream_failed"if blocked else t["outcome"])
          and bool(raw)==(kind=="reply"),"status mismatch "+t["task"])
    if not raw:
        check(not row["nodes"] and not row["edges"],"output without a call")
        return
    req=raw["request"]
    check(req["image_sha256"]==source and raw["attempt"]==t["attempt"] and
          row["source_ref"]=="raw/"+t["attempt"][:2]+"/"+t["attempt"]+"/output.json","response source")
    if c in REFINE:
        check(req["source_scope"]==dep and len(req["trace"])==len(pool),"parent list changed")
    if row["outcome"]=="ok":
        check(len(row["nodes"])==t["nodes"] and len(row["edges"])==t["edges"],"decoded shape")
    if not decode:
        return
    if c in REFINE:
        check(dep==r.upstream(c),"different parents")
        candidates,trace=r.merge([(m,group[m]["nodes"])for m in dep])
        spec=dict(r.graph_request(c[-1],None,candidates),image_sha256=source,trace=trace,source_scope=dep)
    else:
        candidates=None
        spec=dict(r.graph_request(c[-1],None),image_sha256=source)
    check(req==spec,"different request from parent graphs")
    if row["outcome"]=="ok":
        content=json.loads(raw["raw"])["choices"][0]["message"]["content"]
        graph=r.decode(c[-1],json.loads(content),candidates)
        check(row["nodes"]==graph["nodes"] and row["edges"]==graph["edges"] and
              t["issues"]==len(graph["issues"]),"decoded graph")


def features(row,kind):
    nodes=row["nodes"]
    edges=row["edges"]
    check(row["outcome"]=="ok" or not (nodes or edges),"graph on failed row")
    names={k for k, in unique(nodes,"id")}
    triples=set()
    for e in edges:
        link=e["subject_id"],e["predicate"],e["object_id"]
        check(link not in triples and {link[0],link[2]}<=names and link[0]!=link[2] and
              link[1]in ("inside","on","part_of","located_in","left_of","next_to","held_by"),"invalid exported edge")
        triples.add(link)
    return dict(kind=kind,status=row["outcome"],valid=int(row["outcome"]=="ok" and kind!="no_candidates"),
                nodes=len(nodes),edges=len(edges),has_nodes=int(bool(nodes)),has_edges=int(bool(edges)),
                other=sum(e["predicate"]not in ("inside","on")for e in edges),
                inside=sum(e["predicate"]=="inside"for e in edges),on=sum(e["predicate"]=="on"for e in edges))


def extract(tasks,raw,preds,decode=False,expected=None):
    r=None
    if decode:
        from replay_recognition import r
    known={pair(t):t for t in tasks if t["condition"]in (*audit.DIRECT,*REFINE)}
    units={(k,v.split("/",1)[1])for k,v in known if v.startswith("R1-Q/")}
    full={(k,v.split("/",1)[1])for k,v in known if v.startswith("R3-Q/")}
    check(full<=units and len(known)==4*len(units)+8*len(full),"unbalanced task cohort")
    if expected is not None:
        check((len(units),len(full))==expected,"unexpected image cohort")
    outputs=unique(preds,"run_id","task_id")
    check(len(outputs)==len(SINGLE)*len(units)+len(REFINE)*len(full),"unexpected graph inventory")
    photos=set()
    rows=[]
    for run,uid in sorted(units):
        add=(run,uid)in full
        methods=(*SINGLE,*REFINE)if add else SINGLE
        g={c:outputs[run,c+"/"+uid]for c in methods}
        photo=raw[run,"R1-Q/"+uid]["request"]["image_sha256"]
        check(photo not in photos,"repeated pixel hash")
        photos.add(photo)
        check(all(g[c]["outcome"]=="ok"for c in DINO) and g["R2-D"]["nodes"]==g["R2-geo"]["nodes"] and
              parent_nodes(g["R2-D"]["nodes"])==g["R2-geo"]["edges"] and
              not any(g[k]["edges"]for k in ("R2-D","R2-low","R2-cap12")),"geometry control")
        for c in methods:
            z=g[c]
            check(z["id"]==uid and z["condition"]==c and z["sha256"]==photo and
                  all(z[k]==g["R2-D"][k] for k in ("clip_id","frame_id","t_ms")),"frame mismatch")
            if c in DINO:
                kind="detector"
            else:
                t=known[run,c+"/"+uid]
                verify_model(c,raw,t,r,photo,g,decode)
                kind=t["kind"]
            rows.append(dict(run=run,unit=uid,source=photo,complete_panel=int(add),condition=c,
                             frame=z["frame_id"],ms=z["t_ms"],**features(z,kind)))
    return rows

def summarize(rows):
    images=len(rows)
    ct=Counter(r["status"] for r in rows)
    sums={k:sum(r[k]for r in rows)for k in ("valid","has_nodes","has_edges","nodes","edges","inside","on","other")}
    null=sum(r["kind"]=="no_candidates"for r in rows)
    check(images==sum(ct[k]for k in ("ok","invalid","truncated","upstream_failed")) and
          sums["valid"]+null==ct["ok"] and sums["inside"]+sums["on"]+sums["other"]==sums["edges"],"coverage")
    return dict(images=images,calls=sum(r["kind"]=="reply"for r in rows),blocked=ct["upstream_failed"],
                no_candidates=null,truncated=ct["truncated"],invalid=ct["invalid"],
                empty=sums["valid"]-sums["has_nodes"],**sums)


def contrast(rows,a,b):
    by=unique((r for r in rows if r["condition"]in (a,b)),"source","condition")
    photos=sorted({k for k,c in by})
    check(all((p,a)in by and (p,b)in by for p in photos),"unmatched conditions")
    for key in ("valid","has_nodes","has_edges"):
        delta=Counter((by[p,a][key],by[p,b][key]) for p in photos)
        yield dict(left=a,right=b,metric=key,images=len(photos),both=delta[1,1],left_only=delta[1,0],
                   right_only=delta[0,1],neither=delta[0,0],left_total=delta[1,1]+delta[1,0],
                   right_total=delta[1,1]+delta[0,1])


def panels(rows):
    summaries=[]
    contrasts=[]
    for name,methods,pairs in (("base",SINGLE,COMPARE),("full",(*SINGLE,*REFINE),DUAL)):
        grouped=defaultdict(list)
        for r in rows:
            if r["condition"]in methods and (name=="base" or r["complete_panel"]):
                grouped["all"].append(r)
                grouped[r["run"]].append(r)
        for run,part in sorted(grouped.items()):
            check(len(part)==len(unique(part,"source","condition"))==len(methods)*len({r["source"]for r in part}),
                  "incomplete comparison")
            for c in methods:
                summaries.append(dict(panel=name,run=run,condition=c,**summarize([r for r in part if r["condition"]==c])))
            for a,b in pairs:
                contrasts.extend(dict(panel=name,run=run,**row)for row in contrast(part,a,b))
    return {"structural.tsv":tsv(summaries),"contrasts.tsv":tsv(contrasts),"outputs.tsv.gz":tsv(rows)}


def tables(decode=False):
    tasks,raw,_=rt.get_data(decode)
    rows=extract(tasks,raw,read_rows(COST,"graphs"),decode,(424,211))
    return panels(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decode",action="store_true",help="rebuild verification requests and reparse graph outputs")
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    write_or_verify(COST,tables(a.decode),a.save)
