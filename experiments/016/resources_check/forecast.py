"""Scenario calculator. Counts are observations. Multipliers in CASES are sensitivity assumptions."""
from collections import Counter
import json

from measure import (EXP, RUNS, GIB, END, check, digest, packed, read, lines,
                     stage_measured, task_rows)

# Extra non-full regions, names, nonempty batches, probe position in measure.crop_probe.
CASES = {"sparse":(0,5,1,0),"middle":(2,12,2,1),"dense":(6,24,4,2)}


def r5_work(k2):
    result = {}
    for dataset,frames in k2.items():
        for model in "QG":
            folder = RUNS/f"{dataset}-k2-r5-{model}-v2"
            manifest = read(folder/"manifest.json")
            cfg = manifest["config"]
            targets = [f"R5-{model}-D-{model}-"+s for s in ("global","local")]
            check(digest(packed(cfg))==manifest["config_sha256"] and manifest["run_id"]==folder.name and
                  cfg["sources"]==frames and cfg["conditions"]==targets and
                  (cfg["batch"],cfg["max_depth"],cfg["tiles"],cfg["model"])==(12,2,False,model),
                  "R5 plan drift "+folder.name)
            plan = [t["task_id"] for t,_ in lines(folder/"requests.jsonl")]
            check(len(plan)==2*len(frames) and set(plan)=={c+"/"+s["id"] for c in targets for s in frames},
                  "wrong R5 outputs")
            tasks = task_rows(folder)
            artifacts = {v["artifact_id"]:v for v,_ in lines(folder/"artifacts.jsonl")
                         if v["task_id"].startswith(("r5-words/","r5-pool/"))}
            def value(task):
                item = artifacts[task["response_artifact_id"]]
                path = (folder/item["path"]).resolve()
                check(path.is_relative_to(folder.resolve()/"raw"),"outside R5 run")
                content = path.read_bytes()
                check(digest(content)==item["sha256"],"R5 artifact changed")
                return json.loads(content)["result"]
            counts = r5_counts(frames,targets,tasks,value,cfg["batch"])
            result[folder.name] = dict(dataset=dataset,model=model,config=manifest["config_sha256"],
                                       registered=len(plan),counts=counts,measured=stage_measured(folder,tasks))
    return result


def r5_counts(frames,targets,tasks,value,batch):
    counts = Counter(inputs=len(frames))
    for frame in frames:
        unit = frame["id"]
        def task(key):
            return tasks.get(key+"/"+unit,{})
        pending = [k for k in targets if task(k).get("state") not in END]
        counts["ended_records"] += len(targets)-len(pending)
        counts["unsuccessful"] += sum(k not in pending and task(k).get("outcome")!="ok" for k in targets)
        if not pending:
            continue
        counts["incomplete_inputs"] += 1
        if task("proposed").get("outcome")!="ok":
            counts["propose_left"] += 1
        pooled = task("r5-pool")
        if pooled.get("outcome")=="ok":
            size = len(value(pooled)["nodes"])
            n = (size+batch-1)//batch
            counts["known_batches"] += len(pending)*n
            counts["known_local"] += int(targets[1] in pending)*n
            continue
        counts["unknown_graph_modes"] += len(pending)
        counts["unknown_local"] += int(targets[1] in pending)
        counts["pool_left"] += 1
        words = task("r5-words")
        if words.get("outcome")!="ok":
            counts["unknown_dino_inputs"] += 1
            continue
        source = value(words)
        for i,_ in enumerate(source["rects"]):
            for j,_ in enumerate(source["names"]):
                counts["known_initial_dino"] += 1
                if task(f"dino/{i}/{j}").get("state") not in END:
                    counts["known_initial_left"] += 1
                    counts["known_crop_left"] += int(i>0)
    return dict(counts)


def estimate(stats,n=1):
    return Counter(seconds=stats["mean_seconds"]*n,bytes=stats["mean_bytes"]*n)


def amounts(c):
    return dict(estimated_gib=round(c["bytes"]/GIB,5),estimated_worker_days=round(c["seconds"]/86400,5))


def rates(ref,m):
    # Same 6-image TUM pilot for both datasets, kept fixed as EgoViz results arrive.
    p = ref["tum-pilot-v1"]
    return {k:p[k+"-"+m] for k in ("R0","R1","R3","R4","R6-noD","R6-withD")} | {
            "reduce":p["reduce"],"D":ref["objects-v1"]["fixed"]}


def stage_counts(n,extra,batches):
    # No recursion. Global/local each judge twice (relationship, review) in R1.
    return Counter(inventory=n*(2+extra),judgement=n*4*batches,reduce=n*9,crops=n*(extra+2*batches))


def r5_model(counts,extra,names,batches):
    c = Counter(counts)
    # Global/local each judge once in R5. Initial requests use actual words as soon as available.
    dino = c["known_initial_left"] + c["unknown_dino_inputs"]*names*(extra+1)
    local = c["known_local"]+c["unknown_local"]*batches
    judges = c["known_batches"]+c["unknown_graph_modes"]*batches
    reduce = c["propose_left"]*3+c["pool_left"]+2*(2*c["inputs"]-c["ended_records"])
    crops = local+c["known_crop_left"]+c["unknown_dino_inputs"]*extra*names
    return Counter(inventory=c["propose_left"]*2,judgement=judges,reduce=reduce,crops=crops,dino=dino)


def cost(ops,unit,crop_bytes):
    out = Counter(bytes=crop_bytes*ops["crops"])
    for k,key in (("inventory","R1"),("judgement","R3"),("reduce","reduce"),("dino","D")):
        out.update(estimate(unit[key],ops[k]))
    return out


def frame_costs(case,by,r5,bench,ref):
    extra,names,batches,probe = case
    total = Counter()
    parts = {}
    for kind in ("one","stage","r5"):
        bill,ops = Counter(),Counter()
        for ds in ("tum","ego"):
            for m in "QG":
                unit = rates(ref,m)
                if kind=="r5":
                    x = next(v for v in r5.values() if v["dataset"]==ds and v["model"]==m)
                    work = r5_model(x["counts"],extra,names,batches)
                else:
                    n = sum(v["remaining"] for (d,model,mode,_),v in by.items() if (d,model,mode)==(ds,m,kind))
                    work = Counter(inventory=n) if kind=="one" else stage_counts(n,extra,batches)
                ops.update(work)
                # frame_stage.run_stage.crop_receipt retains only crop.json. R5 keeps JPEG bytes.
                per_crop = bench[ds]["mean_rounded"][probe] if kind=="r5" else bench[ds]["cluster"]
                bill.update(cost(work,unit,per_crop))
        parts[kind] = dict(work=dict(ops),**amounts(bill))
        total.update(bill)
    return total,parts


def other_work(k2,redundant,ref):
    # Specific scheduled tasks outside the R1 matrix and R5 manifests. No double-count of their R1 rows.
    report = {}
    total = Counter()
    def item(name,planned,remaining,bill):
        report[name]=dict(planned=planned,remaining=remaining,**amounts(bill))
        total.update(bill)

    for dataset,frames in k2.items():
        for suffix,group in [("k2",frames),("deadline",[s for s,_ in lines(
                EXP/f"k2_deadline/plan/deadline-gap-{dataset}-v1.jsonl")])]:
            p = (RUNS/(dataset+"-k2-v1") if suffix=="k2" else
                 EXP/"k2_deadline/.local/runs"/("deadline-gap-"+dataset+"-v1"))
            t = task_rows(p)
            tasks = [f'D/{x["id"]}/{i}' for x in group for i in range(5)]
            derived = ("R2-D","R2-geo") if suffix=="deadline" else ("R2-D","R2-geo","R2-low","R2-cap12")
            reduce = [k+"/"+x["id"] for x in group for k in derived]
            for key,seq,price in (("queries",tasks,"D"),("derived",reduce,"reduce")):
                left = sum(t.get(tid,{}).get("state") not in END for tid in seq)
                item(p.name+"."+key,len(seq),left,estimate(ref["box-k2-v1"][price],left))

    transfer = EXP/"objects_replica/record"
    for name,folder,plan,prices in [
        ("perception",EXP/"perception_eval/.local/runs/uniform-v1",EXP/"perception_eval/registration/tasks.jsonl",
         ref["uniform-v1"]),
        ("replica",transfer/".local/runs/objects-replica-v1",transfer/"tasks.jsonl",
         {"D-bare":ref["objects-v1"]["fixed"],**ref["groups-v1"]})]:
        all_tasks = [j for j,_ in lines(plan)]
        if name=="perception":
            # Same ledger prefix as the calibration while this workload is running.
            remaining = Counter(j["condition"] for j in all_tasks)
            remaining.subtract({code:row["n"] for code,row in prices.items()})
            check(min(remaining.values())>=0,"negative task deficit")
        else:
            tasks = task_rows(folder)
            remaining = Counter(j["condition"] for j in all_tasks if tasks.get(j["task_id"],{}).get("state") not in END)
        bill = Counter()
        for code,n in remaining.items():
            bill.update(estimate(prices[code],n))
        item(name,len(all_tasks),sum(remaining.values()),bill)

    for dataset,frames in [*k2.items(),("box-k2",None),("box-gap",None)]:
        path = RUNS/(dataset+("-k2-v1" if frames else "-v1"))
        tasks = task_rows(path)
        if not frames:
            frames = read(path/"manifest.json")["config"]["sources"]
        bill = Counter()
        planned = left = 0
        for model in "QG":
            price = rates(ref,model)
            for family in ("R0","R1","R3","R4","R6-noD","R6-withD"):
                ids = [family+"-"+model+"/"+x["id"] for x in frames]
                if family=="R1":
                    ids = [tid for tid in ids if dataset=="ego" and tid in redundant]
                remaining = sum(tasks.get(tid,{}).get("state") not in END for tid in ids)
                planned += len(ids)
                left += remaining
                bill.update(estimate(price[family],remaining))
        item(path.name+".other_vlm",planned,left,bill)
    return total,report


def unpriced():
    result = {}
    for label,folder,planned in [
        ("box requery",RUNS/"box-requery-v2",2580),
        ("i5 bridge",EXP/"i5_bridge/.local/runs/i5-tum-q03-v1",362)]:
        tasks = [t for t in task_rows(folder).values() if t["stage"]=="question_frame"]
        check(len(tasks)==planned,"question registration changed")
        result[label] = dict(registered=len(tasks),remaining=sum(t["state"] not in END for t in tasks))
    for stage in ["solo","augmented"]:
        plan = EXP/f"perception_eval/registration/{stage}/tasks.jsonl"
        if not plan.is_file():
            result["interaction "+stage] = dict(registered=None,remaining=None)
            continue
        tasks = task_rows(EXP/f"perception_eval/.local/runs/interactions-{stage}-v1")
        expected = [x["task_id"] for x,_ in lines(plan)]
        result["interaction "+stage] = dict(registered=len(expected),remaining=sum(
            tasks.get(tid,{}).get("state") not in END for tid in expected))
    for name in ["objects_transfer/.local/runs/objects-v1","runs/household-common-v1","runs/render-v1",
                 "runs/extra-views-v1","runs/public-v1","runs/storage-v1","runs/ego-pilot-v1"]:
        t = [x for x in task_rows(EXP/name).values() if x["condition_id"].startswith(("R0","R1","R3","R4","R6"))
             or x["stage"] in ("Q","G")]
        result[name] = dict(registered=len(t),remaining=sum(r["state"] not in END for r in t))
    return result
