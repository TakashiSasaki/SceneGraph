"""Secondary scoring of previously produced graphs against all in-vocabulary public positives on dev40."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import evaluate_core as ec
from evaluate_extras import branch
from graphs import edge_key
from sg_log import HERE, digest, packed, read, sha, stream_rows
from summary_solo import check, table
sys.path.insert(0,str(HERE/"negative_audit"))
import sources as src

OUT=HERE/"known_relations"
FOLDER=HERE/"runs/dev40-v1"
SELECTION=HERE/"dataset/evaluation/dev40-annotations.jsonl"
BASE=HERE/"measurements/dev40-v1.json"
EXTRA=HERE/"measurements/dev40-v1-extras.json"


def assign(links):
    """Maximum-cardinality one-to-one matching. Neither a prediction nor a reference is counted twice."""
    used={}
    def find(i,visited):
        for e in sorted(links[i]):
            if e in visited:
                continue
            visited.add(e)
            if e not in used or find(used[e],visited):
                used[e]=i
                return True
        return False
    for i in sorted(links):
        find(i,set())
    return {i:e for e,i in used.items()}


def signature(r):
    return digest([r[s] for s in ("subject","predicate","object")])


def facts():
    main={x["id"]:x for x in stream_rows(SELECTION)}
    labels,_,all_edges=src.reference(main,[])
    absent={(i,k):r["negative_lines"] for (i,k),r in labels.items() if r["state"]=="absent"}
    refs={}
    for i,items in all_edges.items():
        current=[dict(t,id=i,group=main[i]["group"],primary=signature(t)==signature(main[i]))
                 for t in items if all(t[s]["label"] in src.CLASSES for s in ("subject","object"))
                 and t["predicate"] in ec.CONFIG["predicates"]]
        check(sum(t["primary"] for t in current)==1 and len(current)==len({signature(t) for t in current}),"annotation "+i)
        refs[i]=current
    check(len(main)==len(refs)==40 and sum(map(len,refs.values()))==88 and len(absent)==7,"cohort")
    return refs,absent


class Graphs:
    def __init__(self,core,extra):
        self.tasks={}
        self.consensus=set(extra["coverage"]["consensus"]["by_condition"])
        last=0
        for r in stream_rows(FOLDER/"tasks.jsonl"):
            last=r["event_seq"]
            if r["task_id"].startswith(("graph/","consensus/")):
                check(r["config_sha256"]==core["config_sha256"],"wrong model configuration")
                self.tasks[r["task_id"]]=r
        check(last==core["event_seq"]==extra["event_seq"] and core["complete"] and extra["complete"],"different cut")
        wanted={t.get("response_artifact_id") for t in self.tasks.values()}
        self.response={a["artifact_id"]:a for a in stream_rows(FOLDER/"artifacts.jsonl") if a["artifact_id"] in wanted}
        self.cache={}

    def get(self,k,i,pool=None):
        code,_,suffix=k.partition(":")
        prefix="consensus" if code in self.consensus else "graph"
        tid=f"{prefix}/{code}/{i}"
        t=self.tasks[tid]
        if t["state"]=="upstream_failed":
            # A failed text extraction still has accepted S3 object detections.
            # Retain those candidates, never the relations predicted by S3.
            if pool in {"OQ","OG"}:
                check(k=="C-T"+pool[-1],"unexpected missing core output")
                return tid,self.get("A-"+pool+"-P"+pool[-1],i)[1],[]
            return tid,[],[]
        check(t["outcome"]=="ok",tid)
        a=self.response[t["response_artifact_id"]]
        if tid not in self.cache:
            f=FOLDER/a["path"]
            check(a["attempt_id"]==t["selected_attempt_id"] and sha(f)==a["sha256"],tid)
            self.cache[tid]=read(f)["result"]
        g=branch(self.cache[tid],suffix)
        return tid,g["nodes"],g.get("edges",[])


def measure(facts,nodes,edges,absences):
    index={n["uid"]:ec.norm(n["label"]) for n in nodes}
    triples=[edge_key(e) for e in edges]
    check(len(triples)==len(set(triples)) and len(index)==len(nodes),"duplicates")
    linked,opposite,present,selected={},{},{},None
    for r in facts:
        d=ec.detect(r,nodes)
        pos,rev,_,_=ec.match(r,d,edges)
        linked[r["line"]]={edge_key(e) for e in pos}
        opposite[r["line"]]={edge_key(e) for e in rev}
        present[r["line"]]=d["both"]
        if r["primary"]:
            selected=dict(hit=bool(pos),reverse=bool(rev),both=d["both"])
    matches=assign(linked)
    backwards=assign(opposite)
    extra=assign({r["line"]:linked[r["line"]] for r in facts if not r["primary"]})
    against={e:sorted({index[t] for t in e[::2]}&absences) for e in triples}
    against={e:v for e,v in against.items() if v}
    summary=dict(images=1,annotated=len(facts),covered=sum(present.values()),matched=len(matches),
                 selected=int(selected["hit"]),other_total=len(facts)-1,other_matched=len(extra),
                 ambiguous_assignment=sum(map(bool,linked.values()))-len(matches),reversed=len(backwards),
                 both_directions=sum(bool(linked[l] and opposite[l]) for l in linked),
                 complete_images=int(len(matches)==len(facts)),predicted=len(triples),
                 known_absent_classes=len(absences),absent_classes_in_edges=len(set(k for v in against.values() for k in v)),
                 edges_touching_absent=len(against))
    for pred in ec.CONFIG["predicates"]:
        lines=[r["line"] for r in facts if r["predicate"]==pred]
        summary[pred+"_total"]=len(lines)
        summary[pred+"_hit"]=sum(l in matches for l in lines)
    return selected,summary,matches,against


def output():
    core,extra=read(BASE),read(EXTRA)
    check(core["annotation_sha256"]==extra["annotation_sha256"]==sha(SELECTION),"annotation changed")
    refs,absent=facts()
    outputs=Graphs(core,extra)
    totals,cases,failures=[],[],[]
    for k,xs in sorted({**core["selected"]["rows"],**extra["selected"]["rows"]}.items()):
        if k.startswith(("V00-","X02-")):
            continue
        check({x["id"] for x in xs}==(set(extra["t02_ids"]) if k.startswith("T02-") else set(refs)),k)
        counts=Counter()
        for x in xs:
            i=x["id"]
            tid,ns,es=outputs.get(k,i,x.get("pool"))
            sel,metrics,matched,bad=measure(refs[i],ns,es,{a for j,a in absent if j==i})
            check(all(x[p]==v for p,v in sel.items()) and len(es)==x["e"],"primary mismatch "+tid)
            counts.update(metrics)
            cases.append(dict(condition=k,image=i,graph=tid,
                              annotated=" ".join(str(r["line"]) for r in refs[i]),covered=metrics["covered"],
                              primary=metrics["selected"],matched=packed(matched).decode(),edges=len(es),
                              reversed=metrics["reversed"],touching_absent=len(bad)))
            for (a,p,b),classes in bad.items():
                failures.append(dict(condition=k,image=i,graph=tid,subject=a,predicate=p,object=b,
                                    absent=packed(classes).decode(),source_lines=packed([absent[i,v] for v in classes]).decode()))
        check(counts["images"]==len(xs) and counts["matched"]<=counts["covered"]<=counts["annotated"],k)
        totals.append(dict(condition=k,**counts))
    check(len(totals)==270 and len(cases)==10288,"unexpected table size")
    sources=[BASE,EXTRA,SELECTION,ec.ALIASES,Path(__file__),*src.INPUT_FILES[:4],Path(src.__file__)]
    return {"summary.tsv":table(totals),"per_image.tsv":table(cases),"absence.tsv":table(failures),
            "references.jsonl":b"".join(packed(r)+b"\n" for i in sorted(refs) for r in refs[i]),
            "inputs.json":packed(src.hashed(sources))+b"\n"}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    for name,data in output().items():
        f=OUT/name
        if args.save and not f.exists():
            OUT.mkdir(exist_ok=True)
            with f.open("xb") as s:
                s.write(data)
        check(f.read_bytes()==data,"mismatch "+name)
        print(name,digest(data))
