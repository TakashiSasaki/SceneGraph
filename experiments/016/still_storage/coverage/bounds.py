"""Question-specific upper bounds on recoverability. No changes to inference or ranking."""
import argparse
from collections import defaultdict
import gzip
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"visibility"))
import detail as d
from detail import c,m,D_ONLY,require,packed,digest,sha,save_or_check
import recognition

VOCAB={m.category({"label":term.strip()}) for line in recognition.VOCAB
       for term in line.split(".") if term.strip()}-{None}
SCOPES=("target","first","without_room","full","list","anchor_only","relation")


def subgoals(questions,ref,score):
    answers={a["id"]:a for a in score["answers"]}
    require(answers.keys()=={q["id"] for q in questions},"question mismatch")
    for q in questions:
        a=answers[q["id"]]
        if q["kind"]=="where":
            path=q["path"]
            require(len(path)>=2 and len(path)==len(q["predicates"])+1,"invalid path")
            n=len(path)
            if n>=3 and ref["nodes"][path[-1]]["category"]=="room":
                n-=1
                short=bool(a["guide"] and a["reported"][:n]==a["expected"][:n] and
                           a["relations"][:n-1]==q["predicates"][:n-1])
            else:
                short=a["full"]
            for kind,keys,obtained in (("target",path[:1],a["found"]),("first",path[:2],a["first"]),
                                     ("without_room",path[:n],short),("full",path,a["full"])):
                yield q["id"],kind,keys,obtained
        elif q["kind"]=="list":
            yield q["id"],"list",[q["anchor"]]+q["members"],a.get("members_ok",False)
        else:
            require(q["kind"]=="unknown","unsupported query")
            yield q["id"],"anchor_only",[q["anchor"]],a["status"]!="anchor_missing"
    for row in score["objects"]:
        if "hit" in row:
            yield score["id"]+"/"+row["id"],"relation",[row["id"],row["target"]],row["hit"]


def chances(ref,nodes,limit):
    """For every reference, record each candidate that could match by position and by type."""
    scores,typed={},{}
    labels={n["id"]:m.category(n) for n in nodes}
    for key,b in ref["nodes"].items():
        loc={n["id"]:v for n in nodes if (v:=m.iou(n["bbox"],b["bbox"]))>=limit}
        scores[key]=loc
        typed[key]={i:v for i,v in loc.items() if b["category"] and labels[i]==b["category"]}
    return scores,typed


def align(keys,matrix):
    """Maximum-cardinality bipartite matching. The witness ID is illustrative, not a ranked prediction."""
    require(keys and len(set(keys))==len(keys),"non-distinct reference set")
    owner={}
    def visit(k,seen):
        for i in sorted(matrix[k],key=lambda i:(-matrix[k][i],i)):
            if i in seen:
                continue
            seen.add(i)
            if i not in owner or visit(owner[i],seen):
                owner[i]=k
                return True
        return False
    for k in keys:
        visit(k,set())
    return {k:i for i,k in owner.items()}


def measure(g,ref,questions,original,limit):
    s=m.score(g,ref,questions,limit)
    if limit==.50:
        require(packed(s)==packed(original),"formal scores changed")
    official={x["id"]:x for x in s["objects"]}
    is_detector=g["condition"] in D_ONLY
    if is_detector:
        require(all(m.category(n) in VOCAB or m.category(n) is None for n in g["nodes"]),
                "detector outside query vocabulary")
    eligible,identified=chances(ref,g["nodes"],limit)
    for key,scope,keys,answer in subgoals(questions,ref,s):
        typed=scope not in ("list","anchor_only")
        labels=[ref["nodes"][k]["category"] for k in keys]
        require(not typed or all(labels),"unnamed reference")
        outside=sorted(set(labels)-VOCAB) if typed else []
        regions=align(keys,eligible)
        candidates=align(keys,identified) if typed else regions
        field="typed" if typed else "matched"
        fixed={k:official[k][field] for k in keys if official[k][field] is not None}
        require(int(bool(answer))<=int(len(fixed)==len(keys)) and
                len(fixed)<=len(candidates)<=len(regions)<=len(keys),"inconsistent upper bound")
        if is_detector and outside:
            require(len(candidates)<len(keys),"impossible vocabulary match")
        if answer:
            cause="obtained"
        elif g["outcome"]!="ok":
            cause="upstream"
        elif is_detector and outside:
            cause="vocabulary"
        elif len(regions)<len(keys):
            cause="position"
        elif len(candidates)<len(keys):
            cause="class"
        elif len(fixed)<len(keys):
            cause="assignment"
        else:
            cause="selection_or_edges"
        yield dict(medium=s["medium"],scene=s["scene"],image=s["id"],condition=g["condition"],
                   iou=limit,kind=scope,key=key,typed_required=int(typed),nodes=len(keys),
                   ok=int(g["outcome"]=="ok"),position=int(len(regions)==len(keys)),
                   eligible=int(len(candidates)==len(keys)),fixed=int(len(fixed)==len(keys)),actual=int(bool(answer)),
                   reason=cause,detector_outside="|".join(outside) or "-",required="|".join(keys),
                   categories="|".join(x or "?" for x in labels),
                   absent_region="|".join(k for k in keys if not eligible[k]) or "-",
                   selection="|".join(k+"="+regions.get(k,"-") for k in keys),
                   typed_selection="|".join(k+"="+candidates.get(k,"-") for k in keys) if typed else "-",
                   formal_selection="|".join(k+"="+fixed.get(k,"-") for k in keys))


STEPS=("ok","position","eligible","fixed","actual")


def any_method(rows,conditions):
    groups=defaultdict(list)
    for r in rows:
        groups[r["iou"],r["kind"],r["key"]].append(r)
    for _,subset in sorted(groups.items()):
        require(len(subset)==len(conditions) and {r["condition"] for r in subset}==conditions,
                "incomplete conditions")
        first=subset[0]
        names={k:"|".join(sorted(r["condition"] for r in subset if r[k])) for k in STEPS}
        info={k:first[k] for k in ("medium","scene","image","iou","kind","key","typed_required",
                                    "nodes","detector_outside","required","categories")}
        yield dict(**info,condition="any",**{k:int(bool(v)) for k,v in names.items()},
                   **{k+"_conditions":v or "-" for k,v in names.items()})


def totals(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r["iou"],r["medium"],r["kind"],r["condition"]].append(r)
    for (t,medium,kind,cond),items in sorted(groups.items()):
        counts={k:sum(r[k] for r in items) for k in STEPS}
        require(len(items)>=counts["ok"]>=counts["position"]>=counts["eligible"]>=
                counts["fixed"]>=counts["actual"],"unexplained totals")
        yield dict(iou=t,medium=medium,kind=kind,condition=cond,units=len(items),
                   needs_type=items[0]["typed_required"],
                   detector_missing_word=sum(r["detector_outside"]!="-" for r in items),**counts,
                   lost_position=counts["ok"]-counts["position"],lost_type=counts["position"]-counts["eligible"],
                   lost_assignment=counts["eligible"]-counts["fixed"],lost_answer=counts["fixed"]-counts["actual"])


def evaluate(mode):
    graphs,old,source=d.load(mode)
    refs,qs=c.refs()
    grouped=defaultdict(list)
    for q in qs:
        grouped[q["image"]].append(q)
    conditions={g["condition"] for g in graphs}
    require(len(conditions)*len(refs)==len(graphs) and len(qs)==36 and "any" not in conditions,"cohort")
    rows=[]
    for t in d.THRESHOLDS:
        for g in graphs:
            i=g["id"]
            rows.extend(measure(g,refs[i],grouped[i],old[i,g["condition"]],t))
    any_rows=list(any_method(rows,conditions))
    summary=list(totals(rows+any_rows))
    basis=[r for r in summary if r["iou"]==.5 and r["condition"]=="any"]
    require({k:sum(r["units"] for r in basis if r["kind"]==k) for k in SCOPES}==
            dict(target=24,first=24,without_room=24,full=24,list=10,anchor_only=2,relation=230),"missing cases")
    data={"summary.tsv":c.as_tsv(summary),"any.tsv":c.as_tsv(any_rows),
          "details.tsv.gz":gzip.compress(c.as_tsv(rows),mtime=0)}
    data["receipt.json"]=packed(dict(mode=mode,graphs=len(graphs),questions=len(qs),cases=len(rows),
                                      conditions=sorted(conditions),vocabulary=sorted(VOCAB),
                                      source=sha(source/"receipt.json"),protocol=sha(HERE/"PROTOCOL.md"),
                                      code=sha(Path(__file__)),validation=sha(Path(d.__file__)),
                                      recognition=sha(Path(recognition.__file__)),
                                      files={k:digest(v) for k,v in data.items()}))+b"\n"
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=d.MODES)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    res=evaluate(args.mode)
    for filename,data in res.items():
        save_or_check(HERE/"reports"/args.mode/filename,data,args.save)
    print(args.mode,"checked",digest(res["receipt.json"]))
