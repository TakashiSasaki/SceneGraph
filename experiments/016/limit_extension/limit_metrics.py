"""Freeze decisions and rankings for all four policies before reading any annotations."""
from collections import Counter,defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from design import (HERE,EXP,NAME,digest,packed,read,write,sha,require,lines,save,pilot,h,search,stream_rows)
import household_vote as vote

POLICIES=("A","B","C","D")
CONTROL=("D-representative","Q-whole","Q-crop","S")


def policy(p,status):
    if p=="A" or (p in ("B","D") and status!="truncated"):
        return "original"
    return "extend" if p=="B" else "zero"


def assignments(wire,earlier,new):
    samples=set(pilot.sample(wire))
    history={}
    for k,r in wire.items():
        if k.startswith("G-"):
            history[k]={"original":dict(r,source=k,tid=k,arm="original",group=pilot.stratum(r),
                        view=k.split("/")[0][2:],key=k.split("/")[1],run=h.NAME)}
    require(len(history)==300 and len(earlier)==72 and len(new)==315,"incomplete input")
    for rows,run in ((earlier,pilot.NAME),(new,NAME)):
        for r in rows:
            k,a=r["source"],r["arm"]
            require(k in history and a not in history[k] and r["tid"]==a+"/"+k and
                    (k in samples)==(run==pilot.NAME) and r["group"]==pilot.stratum(wire[k])
                    and r["key"]==k.split("/")[1] and r["view"]==k.split("/")[0][2:],"misattributed answer")
            history[k][a]=dict(r,run=run)
    chosen={p:dict(wire) for p in POLICIES}
    log=[]
    for k,options in history.items():
        status=wire[k]["status"]
        expected={"original","zero"}
        if k in samples or status=="truncated":
            expected.add("extend")
        if k in samples:
            expected.add("repeat")
        require(set(options)==expected,"unexpected arms")
        selected={p:policy(p,status) for p in POLICIES}
        for p,arm in selected.items():
            chosen[p][k]=options[arm]
        log.append(dict(source=k,sample="pilot24" if k in samples else "remaining276",
                        view=options["original"]["view"],group=pilot.stratum(wire[k]),selected=selected,arms=options))
    return chosen,log


def build(previous,new):
    cfg,pool,earlier=previous
    votes=vote.rc.checked(cfg,True)
    require(read(vote.RECHECK/"recheck.json")["votes"]==votes and pool["decisions"]==sha(vote.RECHECK/"recheck.json")
            and vote.wire(cfg,votes)==pool["wire"],"original wire changed")
    choices,log=assignments(pool["wire"],earlier,new)
    rows={p:vote.build(cfg,choices[p],pool["photos"]) for p in POLICIES}
    require(digest(rows["A"])==pool["output"] and list(rows["A"])==pool["methods"]
            and all(rows[p][k]==rows["A"][k] for p in POLICIES for k in CONTROL),"unfixed controls")
    return rows,log


def catalog(rows,score,root):
    """Reuse search.execute without allowing it to create any original files."""
    protocol=search.spec()
    require(read(EXP/"measurements/household-questions.json")==protocol,"query drift")
    with TemporaryDirectory(dir=HERE) as tmp:
        tmp=Path(tmp)
        write(tmp/"measurements/household-questions.json",protocol)
        for p in POLICIES:
            stem="policy-"+p
            path=tmp/".local"/stem
            if score:
                for name in ("rankings.jsonl","complete.json"):
                    write(path/name,(root/p/name).read_bytes())
            with patch.object(search,"HERE",tmp),patch.object(search,"spec",lambda:protocol), \
                    patch.object(search,"read_frames",lambda group,method:rows[p][method]):
                search.execute(stem,["oneproduct"],list(rows[p]),score)
            if not score:
                yield p,{n:(path/n).read_bytes() for n in ("rankings.jsonl","complete.json")}
            else:
                yield p,(read(tmp/"measurements"/(stem+".json")),(path/"assessment.jsonl").read_bytes())


def freeze(cfg,rows,log,root,verify):
    audit=lines(log)
    save(root/"decisions.jsonl",audit,verify)
    snapshots={}
    for p,files in catalog(rows,False,root):
        for name,data in files.items():
            save(root/p/name,data,verify)
        snapshots[p]=dict(predictions=digest(rows[p]),rankings=digest(files["rankings.jsonl"]),
                          protocol=digest(files["complete.json"]))
    require(snapshots["A"]["rankings"]==sha(vote.BASE/"rankings.jsonl"),"baseline ranking drift")
    seal=dict(config=digest(cfg),decisions=digest(audit),policies=snapshots)
    save(root/"seal.json",packed(seal)+b"\n",verify)
    return seal


def cost(a,r):
    a["n"]+=1
    a["tokens"]+=r["generation"] or 0
    a["missing_tokens"]+=int(r["generation"] is None)
    a["seconds"]+=r["seconds"] or 0
    a["missing_seconds"]+=int(r["seconds"] is None)
    a[r["status"]]+=1
    a["auxiliary"]+=int(r["auxiliary"] is True)
    a["empty"]+=int(r["empty"] is True)


def diagnostics(log,matched):
    truth={r["frame"].replace(":","_")+"-"+r["pred"]:r["truth"] for r in matched if r["pred"]}
    require(len(truth)==150,"proposal drift")
    strata=defaultdict(Counter)
    actual=defaultdict(Counter)
    policies=defaultdict(Counter)
    changes=[]
    for line in log:
        k=line["source"]
        old=line["arms"]["original"]
        name=truth[old["key"]]
        arm_rows={}
        for arm,r in line["arms"].items():
            correct=name is not None and r["answer"]==name
            returned=r["answer"] in search.PRODUCTS
            changed=(r["status"],r["answer"])!=(old["status"],old["answer"])
            arm_rows[arm]=dict(status=r["status"],answer=r["answer"],correct=correct,changed=changed,
                               ref=r["ref"],run=r["run"],attempt=r["attempt"],response=r["response"])
            cost(actual[r["run"]+"/"+arm],r)
            for subset in ("all",line["sample"]):
                for test in ("all",line["group"]):
                    for view in ("all",line["view"]):
                        a=strata["/".join([subset,test,view,arm])]
                        cost(a,r)
                        a["matched"]+=int(name is not None)
                        a["correct"]+=int(correct)
                        a["wrong"]+=int(returned and name is not None and not correct)
                        a["held_matched"]+=int(not returned and name is not None)
                        a["unmatched_returned"]+=int(returned and name is None)
                        a["different"]+=int(changed)
                        a["gain"]+=int(correct and old["answer"]!=name)
                        a["loss"]+=int(not correct and name is not None and old["answer"]==name)
        for p,arm in line["selected"].items():
            row=line["arms"][arm]
            cost(policies[p],row)
            if p in ("B","D") and arm!="original":
                cost(policies[p],old)
        changes.append(dict(source=k,sample=line["sample"],group=line["group"],truth=name,
                            selected=line["selected"],arms=arm_rows))
    require([policies[p]["n"] for p in POLICIES]==[300,347,300,347],"policy costs")
    return dict(arms=strata,recorded=actual,policy_cost=policies),changes


def score_all(rows,log,root,seal):
    fixed=read(vote.MEAS/(vote.STEM+"-fixed.json"))
    old=read(vote.MEAS/(vote.STEM+".json"))
    require(sha(vote.BASE/"pairs.jsonl")==fixed["matches"] and fixed["seal"]==sha(pilot.POOL)
            and fixed["rankings"]==seal["policies"]["A"]["rankings"]
            and fixed["reference"]==sha(vote.refs.TRUTH),"reference drift")
    results={}
    detail=[]
    questions=[]
    matrix=None
    for p,(report,qrows) in catalog(rows,True,root):
        pairs,metrics=vote.fixed(rows[p])
        if p=="A":
            require(metrics==fixed["metrics"] and digest(lines(pairs))==fixed["matches"] and report==old,
                    "baseline score drift")
            matrix=pairs
        require(all({k:v for k,v in x.items() if k!="answers"}=={k:v for k,v in y.items() if k!="answers"}
                    for x,y in zip(matrix,pairs,strict=True)),"changed matching")
        require(all(metrics[m]==fixed["metrics"][m] and
                    all(report["scores"]["oneproduct/"+m+"/"+k]==old["scores"]["oneproduct/"+m+"/"+k]
                        for k in search.MODES) for m in CONTROL),"control drift")
        gains={}
        for m in metrics:
            counts=Counter()
            for x,y in zip(matrix,pairs,strict=True):
                a,b=x["answers"][m],y["answers"][m]
                counts["gain"]+=int(not a["product"] and b["product"])
                counts["loss"]+=int(a["product"] and not b["product"])
                counts["changed"]+=int(a["answer"]!=b["answer"])
            require(metrics[m]["correct"]-fixed["metrics"][m]["correct"]==counts["gain"]-counts["loss"],
                    "paired change mismatch")
            gains[m]=counts
        results[p]=dict(fixed=metrics,vs_A=gains,search=report["scores"],reference=report["answers"])
        detail.extend(dict(x,policy=p) for x in pairs)
        questions.extend(dict(json.loads(r),policy=p) for r in qrows.splitlines())
    counts,changes=diagnostics(log,matrix)
    files={"pairs.jsonl":lines(detail),"questions.jsonl":lines(questions),"changes.jsonl":lines(changes)}
    summary=dict(scope="exploratory selected development images only",inference=counts,policies=results,
                 seal=seal,files={k:digest(v) for k,v in files.items()})
    files["summary.json"]=(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    return files,summary


def evaluate(cfg,previous,new,score,verify):
    rows,log=build(previous,new)
    root=HERE/".local"/"rankings"
    seal=freeze(cfg,rows,log,root,score)
    print("verified seal",digest(seal),flush=True)
    if score:
        files,summary=score_all(rows,log,root,seal)
        for k,v in files.items():
            save(HERE/"reports"/k,v,verify)
        for k,r in summary["policies"].items():
            for method in ("G-whole","G-crop","majority-whole","majority-crop"):
                x,y=r["fixed"][method],r["search"]["oneproduct/"+method+"/product"]
                print(k,method,x["correct"],x["wrong"],x["held"],y["top1"],y["last"],y["unverified_proposals"])
