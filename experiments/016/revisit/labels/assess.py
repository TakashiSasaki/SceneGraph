"""Apply the static rectangle and edge tests only after the alternatives have been frozen."""
from collections import Counter,defaultdict
from itertools import combinations
from decode import (PLAN, OUTPUT, PROOF, SRC, HERE, EXP, BASELINE, conditions, require, iou,
                    sys, sha, read, digest, packed, json, gzip, freeze, zipped, Path, argparse)
sys.path.insert(0,str(SRC))
from retake_metrics import match,counts
from retake_score import table


def rows(file):
    with gzip.open(file,"rb") as f:
        for line in f:
            require(line.endswith(b"\n"),"uncommitted row")
            yield json.loads(line)


def references():
    tables=SRC/"tables"
    words=SRC/"word_audit"
    refs=read(tables/"proof.json")
    hist=read(words/"receipt.json")
    filename="objects.jsonl.gz"
    require(sha(tables/filename)==refs["tables"][filename]
            and sha(words/filename)==hist["files"][filename] and hist["upstream"]==sha(tables/"proof.json"),
            "changed references")
    receipts=EXP/".local/revisit-v1/receipts.jsonl"
    require(sha(receipts)==read(receipts.parent/"complete.json")["files"]["receipts.jsonl"],"changed order")
    previous={q["task"]:q for q in rows(tables/filename) if q["task"].split("/")[0] in BASELINE.values()}
    loss={q["task"]:q["objects"] for q in rows(words/filename)}
    require(previous.keys()==loss.keys() and len(loss)==320,"wrong audit sample")
    order={q["id"]:[g["id"] for g in q["visible"] if g["id"]!="room"]
           for q in map(json.loads,receipts.read_bytes().splitlines())}
    return previous,loss,order


def conflict(nodes):
    ids=set()
    pairs=0
    for a,b in combinations(nodes,2):
        if a["label"]!=b["label"] and iou(a["bbox"],b["bbox"])>=.8:
            ids.update([a["id"],b["id"]])
            pairs+=1
    return Counter(nodes=len(nodes),conflict_nodes=len(ids),conflict_pairs=pairs)


def assess():
    proof=read(PROOF)
    design=read(PLAN)
    require(proof["graphs"]==sha(OUTPUT) and proof["design"]==sha(PLAN)
            and design["conditions"]==conditions(),"invalid predictions")
    previous,loss,order=references()
    rules={cfg["id"]:cfg for cfg in conditions()}
    cohort=defaultdict(Counter)
    ref={}
    examples=[]
    def record(c,scene,role,z):
        for s in (scene,"all"):
            cohort[c,s,role].update(z)
    for expected,pred in zip(design["tasks"],rows(OUTPUT),strict=True):
        require(expected==pred["task"],"submission out of order")
        c,k=expected.split("/")
        cfg=rules[c]
        task=BASELINE[cfg["box"]]+"/"+k
        old=previous[task]
        scene=str(old["meta"]["scene"]+1)
        kind=cfg["limit"]
        paired=k,cfg["box"],kind
        truth={i:dict(old["objects"][i],relation=old["objects"][i]["predicate"]) for i in order[k]}
        # Discard any previous predictions before matching.
        truth={i:{key:g[key] for key in ("id","pixels","role","category","parent","bbox","relation")}
               for i,g in truth.items()}
        obj=match(truth,pred)
        z=conflict(pred["nodes"])
        z.update(images=1,edges=len(pred["edges"]))
        if kind=="distinct":
            require(not z["conflict_pairs"],"overlap still present")
        if kind=="budget":
            require(z["nodes"]<=pred["before_cap"],"budget exceeded")
        if cfg["method"]=="native":
            ref[paired]=obj
            if kind!="distinct":
                for i,g in obj.items():
                    require(all(g[n]==old["objects"][i][n] for n in g if n!="link"), "baseline drift")
                    if cfg["box"]==.30:
                        require(not g["link"],"unexpected baseline edge")
        record(c,scene,"all",z)
        gained,lost,links,multi=[],[],[],[]
        for i,g in obj.items():
            a=ref[paired][i]
            delta=counts(g)
            if g["pixels"]:
                changed=g["typed"]!=a["typed"]
                delta.update(gain=int(changed and g["typed"]),loss=int(changed and not g["typed"]))
                if changed:
                    (gained if g["typed"] else lost).append(i)
                if g["link"]:
                    links.append(dict(child=i,parent=g["parent"],child_node=g["typed_node"],
                                      parent_node=obj[g["parent"]]["typed_node"]))
                if loss[task][i]["stage"]=="combined_label":
                    delta.update(combined=1,restored=int(g["typed"]))
                    if g["typed"]:
                        multi.append(i)
            record(c,scene,"all",delta)
            record(c,scene,g["role"],delta)
        examples.append(dict(task=expected,gained=gained,lost=lost,links=links,
                             restored=multi,typed={i:g["typed_node"] for i,g in obj.items() if g["typed"]}))
    require(len(examples)==2880 and len(ref)==960,"missing pairings")
    for (c,s,r),z in cohort.items():
        cfg=rules[c]
        tag=c.split("-")[0]+"-native-"+cfg["limit"]
        control=cohort[tag,s,r]
        require(control["typed"]+z["gain"]-z["loss"]==z["typed"] and
                control["visible"]==z["visible"] and z["both"]>=z["direct"],"delta mismatch")
        if r=="all" and s=="all":
            require(z["images"]==160 and z["visible"]==3128,"wrong denominator")
    return {"accuracy.tsv":table(cohort,["condition","scene","role"]),"matches.jsonl.gz":zipped(examples)}


def main(save):
    outputs=assess()
    meta=dict(graphs=sha(PROOF),truth=sha(SRC/"tables/proof.json"),loss=sha(SRC/"word_audit/receipt.json"),
              files={p:digest(raw) for p,raw in outputs.items()},
              code={p.name:sha(p) for p in (Path(__file__),SRC/"retake_metrics.py",SRC/"retake_score.py")})
    outputs["assessment.json"]=packed(meta)+b"\n"
    for name,data in outputs.items():
        freeze(HERE/name,data,save)
    print("verified",digest(meta))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("save","check"))
    main(parser.parse_args().action=="save")
