"""Post hoc, read-only sensitivity check. Keep all formal exclusions in the main report."""
from collections import Counter
import json
import statistics

import sequence_followup as seq
from sequence_followup import qa,log
from sequence_compare import references


def check(name):
    folder = seq.location(name)
    tasks = {t["task_id"]:t for t in log.stream_rows(folder/"tasks.jsonl")}
    if len(tasks)!=120 or any(t["state"] not in seq.TERMINAL for t in tasks.values()):
        raise ValueError("incomplete run")
    refs = {r["query_id"]:r["provisional_status"] for r in references(qa.load_inputs()[0])}
    unique,dupes,main,alternative = {},{},Counter(),Counter()
    for tid,t in tasks.items():
        if t["state"]=="upstream_failed":
            continue
        stage,model,mode = t["condition_id"].split("-")
        aid = t["selected_attempt_id"]
        path = folder/"raw"/aid[:2]/aid
        result = log.read(path/"output.json")["result"]
        if t["outcome"] not in ("ok","invalid"):
            continue
        if log.sha(path/"response.bin")!=result["response_sha256"]:
            raise ValueError("response hash")
        text = log.read(path/"response.bin")["choices"][0]["message"]["content"]
        if stage=="FIRST":
            if t["outcome"]=="ok":
                unique[aid] = len(text.strip())
            continue
        data = json.loads(text)
        valid = t["outcome"]=="ok"
        if not valid:
            tokens = data.get("evidence_frames",[])
            if result.get("error")!="invalid evidence IDs" or len(set(tokens))>=len(tokens):
                continue
            reduced = dict(data,evidence_frames=list(dict.fromkeys(tokens)))
            qa.validate(dict(reduced,answer="checked"),t["meta"]["codes"])
            dupes[tid] = tokens
        cond = model+"-"+mode
        same = data["category"]==refs[t["unit_id"]]
        if valid and same:
            main[cond] += 1
        if same:
            alternative[cond] += 1
    return dict(answer_count=len(unique),median_stripped_length=statistics.median(unique.values()),
                repeated_citations=dupes,matches=main,matches_if_duplicate_removed=alternative)


if __name__=="__main__":
    print(json.dumps(check("storage-qa-v2"),sort_keys=True))
