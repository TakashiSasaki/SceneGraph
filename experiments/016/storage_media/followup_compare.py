"""Read-only input and answer audit, then compare the frozen first and second studies."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from sequence_followup import qa,log
import sequence_followup as seq
from sequence_compare import clean,references
from check_responses import REPORT

OLD_SHA = "5297f2d9cd136f93f595c2176002cce285483cfafee976a8bcd2208dd5fdc5e7"
BASE = qa.HERE/".local"/"comparisons"


def audit_one(folder,task,arts,spec,raw,codes):
    if (task["meta"]["codes"]!=codes or task["meta"]["panel_sha256"]!=log.digest(raw)
            or task["request_sha256"]!=log.digest([task["config_sha256"],spec])):
        raise ValueError("task or panel changed")
    for k in task["output_artifact_ids"]:
        art = arts[k]
        if log.sha(folder/art["path"])!=art["sha256"]:
            raise ValueError("changed artifact "+art["path"])
    body = folder/arts[task["response_artifact_id"]]["path"]
    record = log.read(body)
    if record["outcome"]!=task["outcome"] or record["request_sha256"]!=task["request_sha256"]:
        raise ValueError("unexpected outcome")
    if task["outcome"]!="ok":
        return None
    if body.parent.name!=task["selected_attempt_id"] or log.read(body.parent/"input.json")!=spec:
        raise ValueError("wrong attempt or request")
    if log.sha(body.parent/"panel.jpg")!=task["meta"]["panel_sha256"]:
        raise ValueError("image different from v1")
    result = record["result"]
    source = body.parent/"response.bin"
    if result["response_sha256"]!=log.sha(source):
        raise ValueError("response drift")
    text = log.read(source)["choices"][0]["message"]["content"]
    if text!=result["text"] or (spec["schema"] is not None and json.loads(text)!=result["data"]):
        raise ValueError("mismatched response")
    return result


def load(folder):
    expected = log.digest(seq.cfg())
    if log.digest(log.read(folder/"config.json"))!=expected:
        raise ValueError("configuration drift")
    tasks = {}
    for i,t in enumerate(log.stream_rows(folder/"tasks.jsonl"),1):
        if t["event_seq"]!=i or t["config_sha256"]!=expected:
            raise ValueError("broken journal")
        tasks[t["task_id"]] = t
    if len(tasks)!=120 or any(t["state"] not in seq.TERMINAL for t in tasks.values()):
        raise ValueError("incomplete followup")
    artifacts = {r["artifact_id"]:r for r in log.stream_rows(folder/"artifacts.jsonl")}
    questions,images = seq.matched_inputs()
    if log.sha(REPORT/"outputs.jsonl")!=OLD_SHA:
        raise ValueError("v1 comparison changed")
    old = {(r["query_id"],r["model"],r["mode"]):r for r in log.stream_rows(REPORT/"outputs.jsonl")}
    results = []
    for q,ref in zip(questions,references(questions),strict=True):
        key = q["query_id"]
        for model in qa.MODELS:
            for mode in qa.MODES:
                raw,codes = images[key,mode]
                first = tasks[f"FIRST-{model}-{mode}/{key}"]
                check = tasks[f"CHECK-{model}-{mode}/{key}"]
                if check["parent_task_ids"]!=[first["task_id"]] or first["event_seq"]>=check["event_seq"]:
                    raise ValueError("review order")
                a = audit_one(folder,first,artifacts,seq.request_a(model,q,raw),raw,codes)
                b = None
                if a is None:
                    if check["state"]!="upstream_failed":
                        raise ValueError("absent first answer was reviewed")
                else:
                    if log.digest(a["text"].encode())!=check["meta"]["answer_sha256"]:
                        raise ValueError("answer not frozen")
                    spec = seq.request_b(model,q,raw,codes,a["text"])
                    b = audit_one(folder,check,artifacts,spec,raw,codes)
                baseline = old[key,model,mode]
                category = b["data"]["category"] if b else None
                ids = [codes[k] for k in b["data"]["evidence_frames"]] if b else []
                results.append(dict(
                    model=model,mode=mode,query_id=key,at_ms=q["at_ms"],question=q["text"],
                    candidate=ref["provisional_status"],candidate_text=ref["provisional_answer"],
                    physical_ground_truth=False,review_status="AI_needs_review",
                    original=baseline["model_answer"],original_cited=baseline["cited"],
                    text=a["text"] if a else None,review=b["data"] if b else None,category=category,
                    cited=[v["frame_id"] for v in ids],wrist_cited=any(v["camera_id"]!="head" for v in ids),
                    answer_outcome=first["outcome"],review_outcome=check.get("outcome",check["state"]),
                    answer_state=first["state"],review_state=check["state"],
                    answer_attempt=first.get("selected_attempt_id"),review_attempt=check.get("selected_attempt_id"),
                    answer_tokens=a["usage"]["completion_tokens"] if a and a.get("usage") else None,
                    panel_sha256=first["meta"]["panel_sha256"],has_wrist=baseline["wrist_available"]))
    return results


def summarize(rows):
    summary = dict(physical_ground_truth=False,review_status="AI_needs_review",conditions={},paired={})
    distinct = [r for r in rows if r["answer_state"]=="finished"]
    completed = [r for r in distinct if r["text"] is not None]
    summary["distinct"] = dict(
        submitted=len(distinct),completed=len(completed),
        answer_only_status=sum(r["text"].strip() in qa.STATUS for r in completed),
        old_answer_only_status=sum(r["original"]["answer"] in qa.STATUS for r in completed),
        old_disagreement=sum(r["original"]["answer"] in qa.STATUS
                             and r["original"]["answer"]!=r["original"]["category"] for r in completed))
    for model in qa.MODELS:
        for mode in qa.MODES:
            g = [r for r in rows if r["model"]==model and r["mode"]==mode]
            valid = [r for r in g if r["category"]]
            summary["conditions"][model+"-"+mode] = dict(
                count=len(g),valid=len(valid),
                answer_outcomes=Counter(r["answer_outcome"] for r in g),
                review_outcomes=Counter(r["review_outcome"] for r in g),
                answer_only_status=sum((r["text"] or "").strip() in qa.STATUS for r in g),
                same_status=sum(r["category"]==r["candidate"] for r in valid),
                old_same_status=sum(r["original"]["category"]==r["candidate"] for r in valid),
                matrix={k:Counter(r["category"] or "missing" for r in g if r["candidate"]==k) for k in qa.STATUS},
                wrist_cited=sum(r["wrist_cited"] for r in valid),
                changed_status=[r["query_id"] for r in valid if r["category"]!=r["original"]["category"]])
        one = {r["query_id"]:r for r in rows if r["model"]==model and r["mode"]=="head"}
        paired = [(one[r["query_id"]],r) for r in rows if r["model"]==model and r["mode"]=="both"
                  and r["has_wrist"] and r["category"] and one[r["query_id"]]["category"]]
        summary["paired"][model] = dict(count=len(paired),
            head_matches=sum(a["category"]==a["candidate"] for a,b in paired),
            both_matches=sum(b["category"]==b["candidate"] for a,b in paired),
            changes=[a["query_id"] for a,b in paired if a["category"]!=b["category"]])
    return summary


def report(rows):
    lines = ["# 自然文先行の追試","","候補はAIによる未確認の見解。分類と根拠は同じモデルの事後判定。"]
    for qid in dict.fromkeys(r["query_id"] for r in rows):
        group = [r for r in rows if r["query_id"]==qid]
        q = group[0]
        lines += ["",f"## {qid}　{q['at_ms']/1000:.3f} 秒　{q['question']}","",
                  f"AIの候補　{q['candidate']}　{q['candidate_text']}","",
                  "|条件|初回の分類と位置|追試の自然文|事後分類|事後の位置|事後の根拠ID|",
                  "|---|---|---|---|---|---|"]
        for r in group:
            v = r["original"]
            lines.append(f"|{r['model']}-{r['mode']}|{v['category']} {clean(v['position'])}|"
                         f"{clean(r['text'] or r['answer_outcome'])}|{r['category'] or r['review_outcome']}|"
                         f"{clean((r['review'] or {}).get('position',''))}|{', '.join(r['cited'])}|")
    return "\n".join(lines)+"\n"


def compare(name):
    folder = seq.location(name)
    rows = load(folder)
    summary = summarize(rows)
    summary.update(code=log.sha(Path(__file__)),run=name,journal_sha256=log.sha(folder/"tasks.jsonl"),
                   original_sha256=OLD_SHA,results_sha256=log.digest(rows))
    dest = BASE/name/log.digest(summary)[:16]
    dest.mkdir(parents=True,exist_ok=True)
    for key,content in {"summary.json":log.packed(summary)+b"\n","comparison.md":report(rows).encode(),
                        "outputs.jsonl":b"".join(log.packed(r)+b"\n" for r in rows)}.items():
        path = dest/key
        if path.exists():
            if path.read_bytes()!=content:
                raise ValueError("changed comparison")
        else:
            with path.open("xb") as file:
                file.write(content)
    return dest


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    print(compare(parser.parse_args().run))
