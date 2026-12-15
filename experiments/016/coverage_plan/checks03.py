"""Cross-check the fixed bin counts and supplementary development diagnostics. CPU, read only."""
from collections import Counter,defaultdict
import csv
from hashlib import sha256

import collect as c
from collect import EXP,PROJECT,check,load,digest,packed,rows,tab

FIRST = "bin_counts"
NEXT = FIRST+"/holdout"
DERIVED = "bin-wisdom-transfer-v2"
FAILED = "bin-wisdom-transfer-v1"


def verify_archive(x,run):
    path = run["path"]
    doc = x.doc(path+"/manifest.json",run["manifest_sha256"])
    tasks = c.task_table(rows(x.path(path+"/tasks.jsonl",run["task_prefix_sha256"])))
    attempts = rows(x.path(path+"/attempts.jsonl"))
    ends = {a["attempt_id"]:a for a in attempts if a["event"]=="end"}
    artifacts = rows(x.path(path+"/artifacts.jsonl"))
    index = {v["artifact_id"]:v for v in artifacts}
    check(len(index)==len(artifacts) and len(tasks)==run["logical"] and
          doc["config_sha256"]==sha256(packed(doc["config"])).hexdigest(),"archive identity")
    predictions = rows(x.path(path+"/predictions.jsonl",run["export_sha256"]))
    for row in artifacts:
        file = (EXP/path/row["path"]).resolve()
        check(file.is_relative_to(EXP/path/"raw") and row["run_id"]==doc["run_id"] and
              digest(file)==row["sha256"],"bin raw artifact")
    for task in tasks.values():
        check(task["config_sha256"]==doc["config_sha256"] and task["run_id"]==doc["run_id"],"foreign task")
        if task["state"]!="finished":
            continue
        aid = task["selected_attempt_id"]
        end = ends[aid]
        file = index[task["response_artifact_id"]]
        check(all(end[k]==task[k] for k in ("task_id","outcome","request_sha256","response_artifact_id"))
              and file["attempt_id"]==aid,"different selected response")
    for row in predictions:
        task = tasks[row["task_id"]]
        check(task.get("outcome",task["state"])==row["outcome"],"incorrect export")
        if row["outcome"]=="ok":
            file = index[task["response_artifact_id"]]["path"]
            check(row["source_ref"]==file and row["nodes"]==load(EXP/path/file)["result"]["nodes"],"box mismatch")
    raw = [v for v in artifacts if v["kind"]=="raw"]
    return dict(requests=sum(t["stage"]=="detection" for t in tasks.values()),raw=len(raw),artifacts=len(index),
                errors=sum("Invalid device id" in (r["error"] or "") for r in ends.values()),
                ends=len(ends),config=doc["config_sha256"])


def selection(x,s):
    names = ["inputs/public.jsonl","books_media/inputs.jsonl","rack_media/inputs.jsonl",
             "bin_media/inputs/wisdom.jsonl","bin_media/inputs/armbench.jsonl",NEXT+"/inputs.jsonl"]
    collections = [rows(x.path(n)) for n in names]
    keys = [r["sha256"] for data in collections for r in data]
    check(len(keys)==len(set(keys)) and len(keys)==122,"still file overlap or missing image")
    for data in collections[3:]:
        for r in data:
            p = (PROJECT/r["path"]).resolve()
            check(p.is_relative_to(PROJECT) and digest(p)==r["sha256"],"bin input hash")
    docs = {}
    for tag,source in zip(("wisdom","armbench"),collections[3:5]):
        key = "bin_media/reference/"+tag
        summary = x.doc(key+".json")
        refs = rows(x.path(key+".jsonl",summary["reference_sha256"]))
        x.path("bin_media/inputs/"+tag+".jsonl",summary["input_sha256"])
        attr = "mask" if tag=="wisdom" else "annotation"
        for row in refs:
            p = (PROJECT/row[attr]).resolve()
            check(p.is_relative_to(PROJECT) and digest(p)==row[attr+"_sha256"],"bin labels")
        check(summary["license"]=="CC BY 4.0" and summary["images"]==len(source)==len(refs)
              and {(r["id"],r["sha256"]) for r in refs}=={(r["id"],r["sha256"]) for r in source},
              "wrong original attribution")
        docs[tag]=refs
    cohort = x.doc(NEXT+"/cohort.json")
    archive=cohort["archive"]
    check(digest(PROJECT/".local/data/bin016/wisdom-real.rar")==archive["sha256"],"WISDOM archive")
    train = rows(x.path("bin_media/reference/wisdom-selection.jsonl",x.doc("bin_media/reference/wisdom.json")["selection_sha256"]))
    scenes = {r["index"] for r in train}
    prior = {r["scene"] for r in docs["wisdom"]}
    ranked = sorted((sha256((cohort["prefix"]+str(k)).encode()).hexdigest(),k) for k in scenes-prior)
    check(len(scenes)==100 and len(prior)==12 and sorted(prior)==cohort["excluded"]
          and cohort["split"]=="train" and cohort["ranked"]==[dict(rank=n,scene=k,sha256=h,selected=n<=20)
          for n,(h,k) in enumerate(ranked,1)],"selection changed")
    mapping=rows(x.path(NEXT+"/mapping.jsonl"))
    chosen = {(i,v) for _,i in ranked[:20] for v in ("high-res","low-res")}
    check({(r["scene"],r["view"]) for r in mapping}==chosen and
          {(r["id"],r["sha256"]) for r in collections[-1]}=={(r["id"],r["sha256"]) for r in mapping},
          "paired transfer views")
    refs=x.gz(NEXT+"/reports-v1/references.jsonl.gz",multi=True)
    check([(r["id"],r["view"],r["scene"],r["sha256"],r["mask"]) for r in refs]==
          [(r["id"],r["view"],r["scene"],r["sha256"],r["source_mask"]) for r in mapping],"wrong masks")
    docs["transfer"]=refs
    check(s["extra"]["photos"]["total"]==sum(map(len,collections[:3])),"old photos changed")
    for name,group in docs.items():
        check(len({d["id"] for d in group})==len(group)
              and all(len({o["id"] for o in d["objects"]})==d["quantity"]==len(d["objects"]) for d in group),
              "reference counts "+name)
    return docs,dict(total=len(keys),digest=sha256(packed(sorted(keys))).hexdigest(),groups=list(map(len,collections)),
                     previous=len(prior),new=len(chosen)//2,objects={k:sum(r["quantity"] for r in v) for k,v in docs.items()})


def counts(x,root,docs,runs,bindings):
    decision = x.doc(root+"/decisions-v1/manifest.json")
    folder = root+"/reports-v1"
    receipt = x.bundle(folder,"receipt.json")
    check(receipt["decisions"]==sha256(packed(decision)).hexdigest() and decision["primary"] in ("full",["R2-D","full"]),
          "wrong scoring provenance")
    x.path(root+("/evaluate_counts.py" if root==FIRST else "/transfer_score.py"),receipt["script"])
    if root==NEXT:
        x.path(FIRST+"/decisions-v1/manifest.json",decision["prior"])
        x.path(root+"/cohort.json",decision["cohort"])
        x.path(root+"/mapping.jsonl",decision["mapping"])
        check(decision["options"]==x.doc(FIRST+"/decisions-v1/manifest.json")["options"],"changed filters")
    else:
        for k,v in decision["code"].items():
            check(digest(PROJECT/k)==v,"wrong selection code")
    plans=rows(x.path(root+"/decisions-v1/decisions.jsonl",decision["digest"]))
    details=x.gz(folder+"/details.jsonl.gz",multi=True)
    reference = {r["id"]:r for group in docs.values() for r in group}
    check(len(plans)==len(details)==decision["count"]==27*len(reference),"trial count")
    by_group=defaultdict(list)
    for name,group in docs.items():
        source="wisdom" if name=="transfer" else name
        job = DERIVED if name=="transfer" else "bin-"+name+"-v1"
        proof = decision["source"] if root==NEXT else decision["source"][name]
        check(proof["export"]==runs[job]["export_sha256"] and proof["fp"]==bindings[job]["config"],"wrong detector")
        if root==FIRST:
            summary=x.doc("bin_media/reports/"+job+"/summary.json")
            check(proof==summary["provenance"],"original audit")
            x.path("bin_media/reports/"+job+"/details.jsonl",summary["details"])
        by_group[source] = {r["id"] for r in group}
    pairs=defaultdict(list)
    for plan,row in zip(plans,details,strict=True):
        key=(row["id"],row["condition"],row["policy"])
        check(key==(plan["id"],plan["condition"],plan["policy"]) and row["id"] in by_group[row["source"]]
              and row["outcome"]=="ok" and row["count"]==len(plan["trace"]["selected"])==len(row["selected_ids"])
              and row["expected"]==reference[row["id"]]["quantity"],"bad count link")
        hits=len(row["scores"]["0.5"]["pairs"])
        check(row["count_exact"]==(row["count"]==row["expected"])
              and row["supported_exact"]==(row["count"]==row["expected"]==hits)
              and row["absolute_error"]==abs(row["count"]-row["expected"]),"count metric")
        pairs[row["source"],row["condition"],row["policy"]].append(row)
    result = {}
    for r in tab(EXP/folder/"summary.tsv"):
        if r["part"]!="all":
            continue
        group = pairs[r["dataset"],r["parent"],r["policy"]]
        check({v["id"] for v in group}==by_group[r["dataset"]] and len(group)==len(by_group[r["dataset"]]),"coverage")
        stats = dict(images=len(group),objects=sum(v["expected"] for v in group),
                     proposed=sum(v["count"] for v in group),count_exact=sum(v["count_exact"] for v in group),
                     supported_exact=sum(v["supported_exact"] for v in group),
                     mae=round(sum(v["absolute_error"] for v in group)/len(group),6))
        for t in ("0.3","0.5","0.7"):
            stats["matched"+str(int(float(t)*100))]=sum(len(v["scores"][t]["pairs"]) for v in group)
        check(all(float(r[k])==v for k,v in stats.items()),"published counts")
        result["/".join((r["dataset"] if root==FIRST else "transfer",r["parent"],r["policy"]))]=stats
    check(len(result)==len(pairs)==27*len(docs),"missing contrast")
    return result


def bins(x,s):
    runs=s["runs"]
    docs,inventory=selection(x,s)
    links={k:verify_archive(x,runs[k]) for k in ("bin-armbench-v1","bin-wisdom-v1",FAILED,DERIVED)}
    for k,b in links.items():
        r=runs[k]
        if k==FAILED:
            check(b["ends"]==b["errors"]==r["starts"]-1 and r["attempts_open"]==1 and not r["success"],
                  "unexpected V1 evidence")
        else:
            check(b["raw"]==b["requests"] and r["terminal"]==r["success"]==r["logical"]
                  and r["logical"]==r["exported"]+b["requests"],"incomplete bin data")
    first=x.doc(NEXT+"/plan.json")
    second=x.doc(NEXT+"/plan-v2.json")
    check(set(first)==set(second) and all(first[k]==second[k] for k in first if k not in ("code","run")),"V2 changed")
    result = counts(x,FIRST,{k:docs[k] for k in ("wisdom","armbench")},runs,links)
    result.update(counts(x,NEXT,{"transfer":docs["transfer"]},runs,links))
    paired=tab(EXP/NEXT/"reports-v1/paired_views.tsv")
    total=sum(int(r["both_supported"]) for r in paired if r["parent"]=="R2-D" and r["policy"]=="full")
    check(len(paired)==inventory["new"]*27,"layout count")
    graph=x.doc("bin_media/graph_compare/plan.json")
    tasks=rows(x.path("bin_media/graph_compare/tasks.jsonl",graph["planned"]))
    check(Counter(r["meta"]["phase"] for r in tasks)==graph["counts"] and len({r["task_id"] for r in tasks})==len(tasks)
          and {r["unit_id"] for r in tasks}=={r["id"] for tag in ("wisdom","armbench") for r in docs[tag]},"graph plan")
    return dict(images=inventory,archive=links,stats=result,both=total,graph=graph["counts"],name=graph["run"])


def support(x,s):
    runs=s["runs"]
    repeat=x.doc("measurements/household-repeat-v1.json")
    x.path(".local/household-repeat-v1/lock.json",repeat["evidence"])
    check(len(repeat["rows"])==36 and sum(r["run"]=="household-repeat-v1" for r in repeat["rows"])==
          runs["household-repeat-v1"]["terminal"],"repeat outcomes")
    schema=defaultdict(Counter)
    for path in ("reports","remaining"):
        root="schema_order/"+path
        data=rows(x.path(root+"/responses.jsonl"))
        summary=x.doc(root+"/summary.json")
        x.path("household_media/truth.jsonl",summary.get("truth",summary.get("answers")))
        for key,v in summary["totals"].items():
            group=[r for r in data if r["model"]+"/"+r["arm"]==key]
            check(Counter(r["outcome"] for r in group)==v["outcomes"],"schema outcomes")
            schema[key].update(v["outcomes"])
    scores = {}
    for kind in ("schema","recheck","solo"):
        key="household-search-"+kind+"-v1"
        doc=x.doc("measurements/"+key+".json")
        x.path("household_media/truth.jsonl",doc["answers"])
        x.path(".local/"+key+"/rankings.jsonl",doc["seal"]["rankings"])
        data=rows(x.path(".local/"+key+"/assessment.jsonl",doc["details"]))
        for method,v in doc["scores"].items():
            case=[r for r in data if r["method"]==method]
            positive=[r for r in case if r["annotated"]]
            check(len(case)==len({r["q"] for r in case})==21 and len(positive)==v["positive_queries"]==10
                  and all(sum(r[k] for r in positive)==v[k] for k in ("top1","top3")),"rank support")
            if method.endswith("/product"):
                scores[kind+"/"+method]=dict(top1=v["top1"],positive=len(positive))
    limit=x.doc("measurements/household-limit-v1.json")
    changes={}
    for arm in ("original","repeat","extend","zero"):
        trial = [p for p in limit["details"] if p["arm"]==arm]
        stats=limit["summary"]["all/"+arm]
        check(len(trial)==len({r["source"] for r in trial})==stats["tested"]==24 and
              sum(r["status"]=="ok" for r in trial)==stats["ok"] and
              sum(bool(r["correct"]) for r in trial)==stats["correct"],"limit selection")
        changes[arm]={k:stats[k] for k in ("tested","ok","correct","unmatched_returned")}
    check(len(limit["details"])-changes["original"]["tested"]==runs["household-limit-v1"]["terminal"],"limit requests")
    rank=x.doc("measurements/household-rank-solo-v1.json")
    samples=x.gz("runs/household-rank-solo-v1/assessments.jsonl.gz",rank["details"],True)
    arms=Counter("/".join((r["condition"],r["level"],r["method"],str(r["alternate"]))) for r in samples)
    check(len(samples)==rank["rows"] and set(arms)==set(rank["totals"]) and
          all(arms[k]==v["annotated"]+v["unannotated"] for k,v in rank["totals"].items()),"rank size")
    vote=x.doc("measurements/household-search-vote-v1-fixed.json")
    x.path("household_media/truth.jsonl",vote["reference"])
    x.path(".local/household-search-vote-v1/answers.json",vote["seal"])
    paired=rows(x.path(".local/household-search-vote-v1/pairs.jsonl",vote["matches"]))
    by_model={k:sum(bool(r["answers"][k]["product"]) for r in paired) for k in vote["metrics"]}
    check(all(by_model[k]==v["correct"] for k,v in vote["metrics"].items()),"fixed pair vote")
    voters=Counter(r["status"] for r in paired)
    check(voters["matched"]+voters["missed"]==s["materials"]["inventory"]["ycb"]["objects"],"pair masks")
    review=x.bundle("household_rank_review","review.json")
    cost=x.bundle("cost_audit/reports/base-v1","summary.json","tables")
    for model in "QG":
        x.bundle("household_salvage/"+model,"summary.json","tables")
    windows=x.doc("measurements/rack-windows-v1.json")
    x.path(".local/rack-join-v1/lock.json",windows["seal"])
    case=x.gz(".local/rack-join-v1/scores.jsonl.gz",windows["score_sha256"],True)
    for key,v in windows["groups"].items():
        items=[r for r in case if r["group"]+"/"+r["condition"]==key]
        check(len(items)==len({r["id"] for r in items})==6 and sum(r["node_count"] for r in items)==v["candidates"] and
              all(sum(len(r["box_scores"][k]["matches"]) for r in items)==v["localization"][k]["matched"]
                  for k in ("geometry","standard","expanded")),"tile coverage")
    measured={key:windows["groups"]["single/"+key+"-R2-low"]["localization"]["expanded"]["matched"]
              for key in ("full-name","all-name","all-alias_inner")}
    for name in ("native","prompt"):
        x.bundle("rack_small/reports/"+name+"-v1",key="outputs")
    with x.path("rack_small/reports/native-v1/targets.csv").open(encoding="utf-8-sig",newline="") as f:
        small={(v["photo"],v["target"]) for v in csv.DictReader(f)}
    base=x.bundle("storage_replay/reports","summary.json")
    ordered=x.bundle("storage_replay/prompt_trial/reports","summary.json")
    x.path("storage_replay/prompt_trial/registration.json",ordered["registered"])
    data=rows(x.path("storage_replay/prompt_trial/reports/ordered.jsonl"))
    selected=ordered["groups"]["all"]["results"]
    stats={k:sum(bool(r[k]) for r in data) for k in ("pair_cited","last_cited","chain_covered")}
    check(len(data)==runs["ordered-v1"]["terminal"]==len({r["task"] for r in data}) and
          all(selected[k]==v for k,v in stats.items()),"ordered evidence")
    phrase=x.bundle("render_phrase/reports/dev-v1")
    detail=x.gz("render_phrase/reports/dev-v1/questions.jsonl.gz",multi=True)
    check(len(detail)==phrase["rankings"] and len({r["clip"] for r in detail})==24,"render ranking scope")
    return dict(schema=dict(schema),search=scores,limit=changes,rankings=len(samples),audit=review["checked"],
                rank_keys=dict(arms),counts=dict(voters),classes=by_model,
                cost_attempts=cost["totals"]["attempts"],windows=len(case),tile_cells=len(windows["groups"]),
                small=len(small),warehouse=measured,ordered=stats,base=len(base["results"]),phrase=len(detail))
