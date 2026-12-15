"""Verify imported D, component outputs, actual prompts, server identity and graph-to-count attribution."""
from trial import (Archive,CODES,task,make,need,read,sha,digest,number,r,selected)
from archive import verify_graph
from isolation.replay import check_server,check_vlm,payload_sha
from counts import derive


def validate_call(arc,row,raw,req,result,ref,model):
    tid = row["task_id"]
    status = row["outcome"]
    info = dict(call_status=status,request_sha256=arc.tasks[tid]["request_sha256"],source_ref=ref,
                payload_sha256=payload_sha(req,raw),answer_sha256=result.get("response_sha256"),
                finish=result.get("finish_reason"),issues=result.get("issues",[]),
                error=result.get("error"),attempt=arc.tasks[tid]["selected_attempt_id"])
    if status in ("failed","interrupted"):
        need(not result,"failed response cannot be reused")
        return info
    path = (arc.folder/ref).with_name("response.bin")
    need(result["payload_sha256"]==info["payload_sha256"] and result["response_sha256"]==sha(path)
         and result.get("_outcome","ok")==status,"wire or response mismatch "+tid)
    if "text" in result:
        answer = read(path)
        choice = answer["choices"][0]
        need(choice["finish_reason"]==result["finish_reason"] and choice["message"]["content"]==result["text"]
             and (status=="truncated")== (choice["finish_reason"]!="stop"),"raw completion mismatch "+tid)
        name = result["server"]
        directory = (arc.folder/"servers"/name).resolve()
        need(directory.parent==arc.folder/"servers","unexpected server directory")
        check_server(model,name,read(directory/"start.json")["cmd"],read(directory/"props.json"),answer["model"])
        if status=="ok":
            check_vlm(tid,"graph",req,raw,result,{},answer)
    else:
        need(status in ("invalid","http_error"),"unverified completion")
    return info


def verify(folder,cfg,anchors):
    arc = Archive(folder)
    expected = {c+"/"+i["id"] for i in cfg["sources"] for c in CODES}
    need(arc.cfg==cfg and arc.name==cfg["run"] and read(arc.folder/"manifest.json")["split"]=="development"
         and expected==set(arc.tasks)==set(arc.pred),"all four stages must finish; missing or different trial")
    observations = []
    for item in cfg["sources"]:
        ident = item["id"]
        raw = arc.raw(ident)
        prior = {}
        anchor,dino = anchors[ident]
        for c in CODES:
            expected_task = task(item,c,anchor)
            tid = expected_task["task_id"]
            t = arc.tasks[tid]
            need(all(t[k]==v for k,v in expected_task.items()) and t["state"] in ("finished","upstream_failed")
                 and not t.get("cacheable") and "reused_from" not in t,"unexpected task "+tid)
            row = arc.row(tid)
            need(row["imported"]==(c=="R2-D") and not row["text"],"wrong attribution")
            if not c.startswith("C-"):
                need(row["direct_count"] is None,"count leaked into graph")
            if c=="R2-D":
                req,out,ref,_ = arc.evidence(tid)
                need(row["outcome"]=="ok" and req==dict(imported=anchor) and out==dino and
                     digest(out)==anchor["imported_result"],"wrong DINO import")
                info = dict(call_status="imported",origin=anchor,source_ref=ref)
            else:
                if not c.startswith("C-"):
                    verify_graph(arc,item,c,raw,prior)
                else:
                    need(not row["nodes"] and not row["edges"],"direct answer contains support")
                if row["outcome"]=="upstream_failed":
                    need(c in r.REFINE and any(prior[k]["outcome"]!="ok" for k in r.upstream(c)),
                         "unjustified upstream failure")
                    info = dict(call_status="upstream_failed",blocked=[k for k in r.upstream(c) if prior[k]["outcome"]!="ok"])
                else:
                    req,out,ref,_ = arc.evidence(tid)
                    expected_req,pool = make(c,raw,{k:prior[k.split("/")[0]] for k in t["parent_task_ids"]})
                    need(req==expected_req,"different query "+tid)
                    if pool==[]:
                        need(row["outcome"]=="ok" and out==dict(nodes=[],edges=[],trace=[]),"empty upstream")
                        info = dict(call_status="no_candidates")
                    else:
                        info = validate_call(arc,row,raw,req,out,ref,c[-1])
                        if c.startswith("C-"):
                            if row["outcome"]=="ok":
                                need(row["direct_count"]==out["count"]==number(out["data"]),"wrong direct count")
                            else:
                                need(row["direct_count"] is None,"failure counted")
                        if pool is not None:
                            info.update(merged=len(pool),trace=req["trace"])
            prior[c] = row
            observations.append(dict(row,tag=anchor["tag"],evidence=info,counts=derive(row)))
    arc.check_pin()
    return observations,dict(files=arc.pin,config=arc.fp,requests=digest([selected(arc,k) for k in sorted(expected)]),
                             predictions=digest(observations))
