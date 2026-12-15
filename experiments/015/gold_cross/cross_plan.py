"""Verify locked P inputs and three existing cells. Add only swap x subject-first."""
from collections import Counter
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP/"gold_schema"))
import gold_plan as gp
import gold_scores as gs
from gold_plan import digest,sha,read,packed,lines,require,wire,scoring
import role_probe
import baseline

TRIAL="gold-cross-v1"
EXPERIMENT="015-cross-presentation-key"
DEST=HERE/".local/runs"/TRIAL
ARM="subject_first"
LIMIT=80
OLD=gp.HERE/"reports"/gp.TRIAL
DIRECT=EXP/"measurements/direction-v1.json"


def first_swap(s,tid,spec,data,meta,crop):
    """direction-v1 stored a JPEG digest, not the JPEG. Check the independently saved original crop."""
    task=s.tasks[tid]
    (end,)=s.history[tid]
    aid=end["attempt_id"]
    files,result=wire.verify_files(s,task,end,spec)
    raw=read(files["response.bin"])
    require(task["meta"]==meta and task["stage"]=="P" and task["selected_attempt_id"]==aid
            and task["response_artifact_id"]==end["response_artifact_id"]
            and task["outcome"]==end["outcome"]=="ok" and end["attempt_no"]==1
            and set(files)=={"input.json","output.json","response.bin"}
            and sha(crop)==digest(data)==spec["image_sha256"] and sha(files["response.bin"])==result["response_sha256"],
            "wrong source or missing old crop")
    baseline.check_vlm(tid,"P",spec,data,result,dict(files,**{"crop.jpg":crop}),raw)
    server=result["server"]
    root=s.folder/"servers"/server
    baseline.check_server(spec["model"],server,read(root/"start.json")["cmd"],read(root/"props.json"),raw["model"])
    return dict(run=s.run_id,task=tid,producer=tid,attempt=aid,attempts=1,first_status="ok",last_status="ok",
                retry_used=False,artifact=end["response_artifact_id"],request_sha256=task["request_sha256"],
                wire_sha256=result["payload_sha256"],crop_sha256=digest(data),source_scope=spec["source_scope"],
                raw_file=files["response.bin"].relative_to(s.folder).as_posix(),raw_sha256=result["response_sha256"],
                crop_from_gold=crop.relative_to(gp.SOURCE).as_posix(),error=None,finish="stop",raw_text=result["text"]),result


def previous():
    """Verify all old reports from the original first calls without invoking any model."""
    old_cfg,paired=gp.protocol()
    require(old_cfg==read(gp.HERE/"preflight/config.json"),"normal plan drift")
    prior=gs.replay(gp.DEST,old_cfg,paired)
    reports,_=gs.tables(old_cfg,paired,prior)
    scoring.fix(OLD,reports,True)
    normal={}
    for r in gp.stream_rows(OLD/"responses.jsonl"):
        cell=normal.setdefault(r["case"],{})
        require(r["arm"] not in cell,"duplicate response")
        cell[r["arm"]]=r
    base=gp.ec.Snapshot(gp.SOURCE)
    s=gp.ec.Snapshot(gp.DIRECTION)
    gp.load_evidence(s)
    report=read(DIRECT)
    require(s.config==role_probe.config(base) and len(s.tasks)==480
            and base.fp==report["parent"] and report["trial"]==s.fp
            and read(gp.DIRECTION/"manifest.json")["experiment"]=="015-role-diagnostic",
            "wrong direction source")
    plan=[]
    for j in paired:
        if j["ticket"]["arm"]!=ARM:
            continue
        case=j["ticket"]["case"]
        model,ident=case.split("/")
        data=j["unit"]["data"]
        # Recreate only the role_probe swap (no role wording, no independent source).
        _,spec,meta=next(v for v in baseline.variants(j["spec"],j["meta"]) if v[0]=="swap")
        tid=f"GOLD-{model}-P-swap/{ident}"
        task=s.tasks[tid]
        require(task["condition_id"]==tid.split("/")[0] and task["unit_id"]==ident
                and task["input_artifact_ids"]==[digest(data)] and task["state"]=="finished"
                and not task["cacheable"] and not task["parent_task_ids"] and s.load(tid,request=True)==spec,
                "swap reference")
        proof,answer=first_swap(s,tid,spec,data,meta,j["raw_path"].with_name("crop.jpg"))
        require(proof["first_status"]=="ok" and proof["producer"]==tid and proof["attempts"]==1
                and proof["wire_sha256"]==answer["payload_sha256"],"no unique initial swap")
        row=dict(proof,**gp.classify(j["unit"],spec,meta,answer),case=case,mode="swap",arm="swap_object",
                 split=j["ticket"]["split"],conditions=j["unit"]["conditions"],server=answer["server"],
                 started=s.starts[proof["attempt"]]["utc"])
        saved,=(r for r in report["conditions"][model+"-P"]["rows"]["swap"] if r["id"]==ident)
        require(all(row[k]==saved[k] for k in ("hit","reverse","edges","normal_empty"))
                and (row["first_role"]=="A")==saved["subject_first"]
                and row["first_role"]!=normal[case][ARM]["first_role"],"old scoring drift")
        arm=normal[case]
        require(set(arm)==set(gp.KEYS) and arm["original"]["wire_sha256"]==arm["repeat"]["wire_sha256"]
                and arm[ARM]["canonical_sha256"]==arm["original"]["wire_sha256"]
                and all(x["crop_sha256"]==row["crop_sha256"] for x in arm.values()),"normal matrix")
        arms=dict(original=arm["original"],normal_object=arm["repeat"],normal_subject=arm[ARM],
                  swap_object=scoring.decorate(row,gp.SOURCE_KEYS))
        plan.append(dict(unit=j["unit"],model=model,spec=spec,meta=meta,base=row,old=arms,
                         raw_path=gp.DIRECTION/row["raw_file"]))
    require(len(plan)==len(normal)==LIMIT and len({j["base"]["ident"] for j in plan})==40,"original coverage")
    return old_cfg,s,plan


def schedule(plan):
    def rank(j):
        return digest([TRIAL,"order",j["model"],j["base"]["ident"]])
    work=[]
    for j in sorted(plan,key=lambda x:(x["model"]=="G",rank(x))):
        r,spec,data=j["base"],j["spec"],j["unit"]["data"]
        before,after,info=gp.prepare(spec,data,ARM)
        require(info["canonical_sha256"]==r["wire_sha256"]==digest(before)
                and digest(after)!=r["wire_sha256"] and spec["model"]==r["model"],"swap payload")
        code="CROSS-P-"+r["model"]+"-swap-subject"
        ticket=dict(task_id=code+"/"+r["ident"],condition=code,case=r["case"],ident=r["ident"],model=r["model"],
                    split=r["split"],arm=ARM,slot=1,first_arm=ARM,mode="swap",ordinal=len(work)+1,rank=rank(j),
                    spec_sha256=digest(spec),prompt_sha256=digest(spec["prompt"].encode()),transport=info,
                    crop_sha256=digest(data),image_sha256=j["meta"]["original_sha256"],
                    meta_sha256=digest(j["meta"]),reference={k:r[k] for k in ("run","task","attempt","artifact",
                            "raw_sha256","raw_file","request_sha256","wire_sha256")})
        work.append(dict(j,ticket=ticket,req=dict(spec,transport=info)))
    require(len(work)==len({j["ticket"]["task_id"] for j in work}),"duplicate task")
    return work


def protocol():
    old,s,plan=previous()
    work=schedule(plan)
    tickets=[j["ticket"] for j in work]
    incoming={(t["model"],t["transport"]["wire_sha256"]) for t in tickets}
    past={(s.load(tid,request=True)["model"],s.result(tid,True)["payload_sha256"])
          for tid,t in s.tasks.items() if t["stage"]=="P"}
    normal={(r["model"],r["wire_sha256"]) for j in work for r in j["old"].values()}
    predicted={(t["model"],t["transport"][k]) for t in gp.stream_rows(gp.PAIR/"preflight/requests.jsonl")
               for k in ("canonical_sha256","wire_sha256")}
    require(len(work)==len(incoming)==LIMIT and len(past)==240 and not incoming&(past|normal|predicted)
            and [t["model"] for t in tickets]==list("Q"*40+"G"*40),"nonunique or uncovered requests")
    for model in "QG":
        require(Counter(j["old"]["normal_object"]["first_role"] for j in work if j["model"]==model)
                =={"A":25,"B":15},"subject mix")
    files=[HERE/name for name in ("cross_plan.py","cross_probe.py","cross_scores.py","PROTOCOL.md")]
    cfg=dict(run=TRIAL,phase="dev40",training=False,independent=False,normal_condition=False,cacheable=False,
             scope="exploratory only, locked pairs",planned=LIMIT,attempt_cap=LIMIT,
             settings=old["settings"],weights=old["weights"],source_run=s.run_id,source_sha256=s.fp,
             source_ledger_sha256=sha(s.folder/"attempts.jsonl"),source_report_sha256=sha(DIRECT),
             normal_config_sha256=digest(old),normal_report_sha256=sha(OLD/"summary.json"),
             changed_path=wire.PATH,requests_sha256=digest(lines(tickets)),
             prior_model_payloads_checked=len(past|normal|predicted),exact_prior_overlap=0,
             code={**old["code"],**{f.relative_to(gp.ROOT).as_posix():sha(f) for f in files}})
    return cfg,work


def preflight(cfg,work,verify):
    require(verify or not DEST.exists(),"cannot prepare after execution")
    # Use a local requests.PreparedRequest and old swap replies, never a socket or server.
    with TemporaryDirectory(dir=HERE) as temp:
        for i,j in enumerate(work):
            wire.exercise(j,Path(temp)/str(i))
    tickets=lines(j["ticket"] for j in work)
    require(digest(tickets)==cfg["requests_sha256"],"inventory changed")
    scoring.fix(HERE/"preflight",{"config.json":packed(cfg)+b"\n","requests.jsonl":tickets},verify)
    print(len(work),"swap-only requests checked",cfg["requests_sha256"],flush=True)
