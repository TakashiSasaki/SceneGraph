"""Read-only cross-check of the published comparison against actual llama.cpp responses."""
from collections import Counter
import json

import sequence_qa as qa
from sequence_qa import log

RUN = "storage-qa-v1"
REPORT = qa.HERE/".local"/"comparisons"/RUN/"1c3793be54fb940a"


def audit():
    folder = qa.location(RUN)
    summary = log.read(REPORT/"summary.json")
    if (log.sha(folder/"tasks.jsonl")!=summary["journal_sha256"]
            or not log.digest(summary).startswith(REPORT.name)):
        raise ValueError("different journal or comparison")
    tasks = {r["task_id"]:r for r in log.stream_rows(folder/"tasks.jsonl")}
    rows = list(log.stream_rows(REPORT/"outputs.jsonl"))
    if len(rows)!=60 or len(tasks)!=60 or log.digest(rows)!=summary["results_sha256"]:
        raise ValueError("changed results")
    unique = set()
    counts = Counter()
    matched = Counter()
    for r in rows:
        task = tasks[r["task_id"]]
        aid = r["attempt"]
        raw = folder/"raw"/aid[:2]/aid
        payload = log.read(raw/"response.bin")
        completion = json.loads(payload["choices"][0]["message"]["content"])
        response = log.read(raw/"output.json")["result"]
        if (task["selected_attempt_id"]!=aid or response["response_sha256"]!=log.sha(raw/"response.bin")
                or log.sha(raw/"panel.jpg")!=task["meta"]["panel_sha256"]
                or completion!=r["model_answer"] or completion!=response["data"]):
            raise ValueError("wrong raw input or output")
        lookup = task["meta"]["codes"]
        ids = [lookup[code]["frame_id"] for code in completion["evidence_frames"]]
        if (ids!=r["cited"] or any(x["head_relative_ns"]>r["at_ms"]*10**6 for x in lookup.values())):
            raise ValueError("wrong evidence or future observation")
        paired = tasks[f"SEQ-{r['model']}-both/{r['query_id']}"]["meta"]["codes"]
        if any(f["camera_id"]!="head" for f in paired.values()) and r["candidate"]==r["category"]:
            matched[r["model"]+"-"+r["mode"]] += 1
        if aid in unique:
            continue
        unique.add(aid)
        if completion["answer"] in qa.STATUS:
            counts["answer_only_status"] += 1
            if completion["category"]!=completion["answer"]:
                counts["status_disagrees"] += 1
    return dict(verified=len(rows),unique=len(unique),changed_inputs_matching_ai=matched,**counts)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
