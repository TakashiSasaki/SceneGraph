"""Read only completed attempts. Retain the presence flag for auxiliary output, never its text."""
import json
from design import (sha,digest,read,require,stream_rows,inventory,pilot,h,CHOICES)


def command(j):
    prior=read(h.DEST/j["meta"]["origin"]/"output.json")["result"]
    parent=read(h.DEST/"servers"/prior["server"]/"start.json")["cmd"]
    return pilot.control(parent)+(["--reasoning-budget","0"] if j["arm"]=="zero" else [])


def parse(j,path,outcome,result,files):
    if outcome in ("failed","interrupted"):
        return dict(answer=None,generation=None,auxiliary=None,empty=None,start=None,
                    response=files.get("response.bin"),wire=None)
    require(files["response.bin"]==result["response_sha256"] and
            result.get("_outcome","ok")==outcome and result["payload_sha256"]==j["meta"]["wire"],
            "sent or received data differ")
    root=path.parents[2]/"servers"/result["server"]
    start=root/"start.json"
    props=read(root/"props.json")
    require(root.parent==path.parents[2]/"servers" and pilot.control(read(start)["cmd"])==command(j)
            and props["default_generation_settings"]["n_ctx"]==8192 and props["total_slots"]==1,
            "server drift")
    fields=dict(answer=None,generation=None,auxiliary=None,empty=None,start=sha(start),
                response=files["response.bin"],wire=result["payload_sha256"])
    if result["http_status"]!=200:
        require(outcome=="http_error" and result["http_status"]>=400,"HTTP status")
        return fields
    try:
        body=read(path/"response.bin")
        choice=body["choices"][0]
        message=choice["message"]
        text=message["content"]
        finish=choice["finish_reason"]
    except (ValueError,KeyError,TypeError,IndexError):
        require(outcome=="invalid","invalid raw reply")
        return fields
    require(result["text"]==text and result["finish_reason"]==finish and
            body["usage"]==result["usage"] and (finish!="stop")== (outcome=="truncated") and
            0<=body["usage"]["completion_tokens"]<=pilot.ARMS[j["arm"]],"response mismatch")
    fields.update(empty=not bool(text),auxiliary=bool(message.get("reasoning_content")),
                  generation=body["usage"]["completion_tokens"])
    if finish=="stop":
        try:
            obj=json.loads(text)
            value=obj["answer"]
        except (TypeError,ValueError,KeyError):
            value=None
        if value in CHOICES:
            require(outcome=="ok" and obj==result["data"],"changed decision")
            fields["answer"]=value
        else:
            require(outcome=="invalid","unlisted answer")
    return fields


def audit(folder,cfg,work):
    manifest=read(folder/"manifest.json")
    fp=digest(cfg)
    require(manifest["run_id"]==folder.name and manifest["config"]==cfg
            and manifest["config_sha256"]==fp and len(work)==cfg["count"],"config drift")
    pins={k:sha(folder/(k+".jsonl")) for k in ("tasks","attempts","artifacts")}
    ends=inventory(folder,len(work))
    tasks={}
    for i,r in enumerate(stream_rows(folder/"tasks.jsonl"),1):
        require(r["run_id"]==folder.name and r["config_sha256"]==fp and r["event_seq"]==i,"task ledger drift")
        tasks[r["task_id"]]=r
    require(list(tasks)==list(ends)==[j["id"] for j in work],"wrong order")
    arts={x["artifact_id"]:x for x in stream_rows(folder/"artifacts.jsonl")}
    rows=[]
    for j in work:
        tid=j["id"]
        t,a=tasks[tid],ends[tid]
        aid=a["attempt_id"]
        path=folder/"raw"/aid[:2]/aid
        require(t["state"]=="finished" and not t["cacheable"] and t["stage"]=="completion"
                and t["selected_attempt_id"]==aid and t["condition_id"]==j["arm"] and t["unit_id"]==j["region"]
                and t["input_artifact_ids"]==j["inputs"] and t["meta"]==j["meta"]
                and t["request_sha256"]==a["request_sha256"]==digest([fp,j["req"]])
                and t["response_artifact_id"]==a["response_artifact_id"]
                and t["output_artifact_ids"]==a["output_artifact_ids"]
                and path==folder/a["log_ref"] and not a["retryable"],"attempt mismatch")
        files={}
        for k in a["output_artifact_ids"]:
            art=arts.pop(k)
            p=(folder/art["path"]).resolve()
            require(p.parent==path and art["run_id"]==folder.name and art["attempt_id"]==aid and
                    art["task_id"]==tid and k==digest([aid,art["path"]]) and sha(p)==art["sha256"]
                    and (k==a["response_artifact_id"])==(p.name=="output.json"),"evidence drift")
            files[p.name]=art["sha256"]
        blob=read(path/"output.json")
        status=t["outcome"]
        require("input.json" in files and read(path/"input.json")==j["req"] and
                blob["request_sha256"]==a["request_sha256"] and blob["outcome"]==a["outcome"]==status
                and blob["duration_s"]==a["duration_s"],"result drift")
        decoded=parse(j,path,status,blob["result"],files)
        rows.append(dict(tid=tid,source=j["meta"]["source"],arm=j["arm"],key=j["region"],
                     view=j["meta"]["view"],group=j["meta"]["group"],ref=a["log_ref"],attempt=aid,status=status,
                     seconds=a["duration_s"],**decoded))
    require(not arts and pins=={k:sha(folder/(k+".jsonl")) for k in pins},"unaccounted artifacts or live edits")
    return rows
