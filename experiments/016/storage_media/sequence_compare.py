"""Read a completed QA journal and compare with previously frozen, unverified AI notes."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import sequence_qa as qa
from sequence_qa import log

REFERENCE_SHA = "84cbb24c2c234903f6c5363a91c03991e734377e6d2a6d8833cdfaa7d40eb8f7"
NOTICE = "AIの未確認候補との比較。所在や位置の正解率は測っていません。"
OUTPUT = qa.HERE/".local"/"comparisons"


def references(prompts):
    file = qa.HERE/"cases.jsonl"
    if log.sha(file)!=REFERENCE_SHA:
        raise ValueError("reference drift")
    refs = list(log.stream_rows(file))
    if len(refs)!=len(prompts):
        raise ValueError("reference count")
    for q,ref in zip(prompts,refs,strict=True):
        if (any(ref[k]!=v for k,v in q.items()) or ref["physical_ground_truth"] is not False
                or ref["review_status"]!="AI_needs_review" or ref["provisional_status"] not in qa.STATUS):
            raise ValueError("reference provenance")
    return refs


def row(model,mode,ref,mapping,task,data):
    allowed = {v["frame_id"] for v in mapping.values()}
    expected = set(ref["head_evidence"])
    if mode=="both":
        expected.update(ref["optional_wrist_evidence"])
    if not expected<=allowed:
        raise ValueError("reference outside input")
    info = dict(query_id=ref["query_id"],at_ms=ref["at_ms"],question=ref["text"],model=model,mode=mode,
                candidate=ref["provisional_status"],candidate_text=ref["provisional_answer"],
                candidate_frames=sorted(expected),presented=sorted(allowed),
                wrist_available=any(v["camera_id"]!="head" for v in mapping.values()),
                task_id=task["task_id"],state=task["state"],outcome=task["outcome"],
                attempt=task["selected_attempt_id"],model_answer=None,category=None,
                cited=[],wrist_cited=False,candidate_overlap=[],flags=[],
                physical_ground_truth=False,review_status="AI_needs_review")
    if data is None:
        return info
    qa.validate(data,mapping)
    cited = [mapping[k] for k in data["evidence_frames"]]
    ids = [v["frame_id"] for v in cited]
    category = data["category"]
    flags = []
    if category!="unknown" and not cited:
        flags.append("no_evidence_id")
    if category!="unknown" and not data["position"].strip():
        flags.append("no_position")
    if category=="unknown" and data["position"].strip():
        flags.append("position_with_unknown")
    if ref["provisional_status"]=="unknown" and category!="unknown":
        flags.append("unknown_to_"+category)
    info.update(model_answer=data,category=category,cited=ids,
                wrist_cited=any(v["camera_id"]!="head" for v in cited),
                candidate_overlap=sorted(expected.intersection(ids)),flags=flags)
    return info


def collect(folder):
    cfg = log.read(folder/"config.json")
    if log.digest(cfg)!=log.digest(qa.config()):
        raise ValueError("configuration drift")
    tasks = {}
    for n,t in enumerate(log.stream_rows(folder/"tasks.jsonl"),1):
        if n!=t["event_seq"] or t["config_sha256"]!=log.digest(cfg):
            raise ValueError("journal chain")
        tasks[t["task_id"]] = t
    if len(tasks)!=60 or any(t["state"] not in ("finished","reused") for t in tasks.values()):
        raise ValueError("unfinished journal")
    artifacts = {r["artifact_id"]:r for r in log.stream_rows(folder/"artifacts.jsonl")}
    prompts,frames = qa.load_inputs()
    images = qa.sheets(prompts,frames)
    rows = []
    for ref in references(prompts):
        for model in qa.MODELS:
            for mode in qa.MODES:
                qid = ref["query_id"]
                task = tasks[f"SEQ-{model}-{mode}/{qid}"]
                raw,mapping = images[qid,mode]
                spec = qa.make_request(model,{"at_ms":ref["at_ms"],"text":ref["text"]},raw,mapping)
                if (mapping!=task["meta"]["codes"] or log.digest(raw)!=task["meta"]["panel_sha256"]
                        or log.digest(spec)!=task["meta"]["spec_sha256"]
                        or log.digest([log.digest(cfg),spec])!=task["request_sha256"]):
                    raise ValueError("changed request "+task["task_id"])
                for key in task["output_artifact_ids"]:
                    a = artifacts[key]
                    if log.sha(folder/a["path"])!=a["sha256"]:
                        raise ValueError("output drift "+key)
                art = artifacts[task["response_artifact_id"]]
                reply = log.read(folder/art["path"])
                if (reply["request_sha256"]!=task["request_sha256"] or reply["outcome"]!=task["outcome"]
                        or art["attempt_id"]!=task["selected_attempt_id"]):
                    raise ValueError("wrong response")
                data = reply["result"]["data"] if task["outcome"]=="ok" else None
                rows.append(row(model,mode,ref,mapping,task,data))
    return rows


def summarize(rows):
    out = {"notice":NOTICE,"physical_ground_truth":False,"review_status":"AI_needs_review",
           "conditions":{},"paired":{}}
    for model in qa.MODELS:
        by_mode = {}
        for mode in qa.MODES:
            group = [r for r in rows if r["model"]==model and r["mode"]==mode]
            by_mode[mode] = {r["query_id"]:r for r in group}
            if len(by_mode[mode])!=len(group):
                raise ValueError("duplicate answers")
            valid = [r for r in group if r["category"]]
            matrix = {k:Counter((r["category"] or "missing") for r in group if r["candidate"]==k)
                      for k in qa.STATUS}
            out["conditions"][model+"-"+mode] = dict(expected=len(group),valid=len(valid),
                outcomes=Counter(r["outcome"] for r in group),reused=sum(r["state"]=="reused" for r in group),
                same_status=sum(r["category"]==r["candidate"] for r in valid),matrix=matrix,
                cited_at_least_one_candidate=sum(bool(r["candidate_overlap"]) for r in valid),
                wrist_available=sum(r["wrist_available"] for r in valid),
                wrist_cited=sum(r["wrist_cited"] for r in valid),flags=Counter(k for r in valid for k in r["flags"]))
        if by_mode["head"].keys()!=by_mode["both"].keys():
            raise ValueError("unmatched questions")
        pairs = [(a,by_mode["both"][key]) for key,a in by_mode["head"].items()]
        changed = [(a,b) for a,b in pairs if b["wrist_available"]]
        valid = [(a,b) for a,b in changed if a["category"] and b["category"]]
        out["paired"][model] = dict(total=len(pairs),identical_inputs=len(pairs)-len(changed),
            distinct_inputs=len(changed),valid=len(valid),
            changed_status=sum(a["category"]!=b["category"] for a,b in valid),
            to_candidate=[a["query_id"] for a,b in valid if a["category"]!=a["candidate"]==b["category"]],
            away_from_candidate=[a["query_id"] for a,b in valid if a["category"]==a["candidate"]!=b["category"]],
            wrist_cited=sum(b["wrist_cited"] for a,b in valid),
            transitions=Counter(a["category"]+" -> "+b["category"] for a,b in valid))
    return out


def clean(text):
    return (" ".join(text.split()).replace("|","&#124;").replace("<","&lt;").replace(">","&gt;")
            .replace("[","&#91;").replace("]","&#93;"))


def markdown(stats,rows):
    lines = ["# 収納質問に対する視点別の比較","",NOTICE,"",
             "「直視・推定・不明」は質問の答えをどの程度確認できたかを示す。分類が一致しても、場所・個体・数量が合うとは限らない。",
             "「不明→直視」は、慎重に判断を保留した候補に対してモデルが直視したと答えた要確認事例。「不明→推定」と分けて示す。",
             "根拠の重なりは、候補に列挙した提示済みの画像のどれか一枚でも引用した件数。位置や理由の適切さは別途確認する。","",
             "|条件|有効 / 全件|再利用|直視一致|推定一致|不明一致|不明→直視|不明→推定|根拠の重なり|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k,r in stats["conditions"].items():
        v,i,u = (r["matrix"][s] for s in qa.STATUS)
        lines.append(f"|{k}|{r['valid']} / {r['expected']}|{r['reused']}|{v['visible']}/5|{i['inferred']}/5|"
                     f"{u['unknown']}/5|{u['visible']}|{u['inferred']}|{r['cited_at_least_one_candidate']}|")
    lines += ["","## 手首映像を追加したときの変化","",
              "同一画像の組と、片方でも有効な回答を得られなかった組を外した。","",
              "|モデル|同一入力|有効 / 入力が異なる組|分類変更|候補と一致へ|候補と不一致へ|手首を引用|",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for k,v in stats["paired"].items():
        lines.append(f"|{k}|{v['identical_inputs']}|{v['valid']} / {v['distinct_inputs']}|{v['changed_status']}|"
                     f"{len(v['to_candidate'])}|{len(v['away_from_candidate'])}|{v['wrist_cited']}|")
    for qid in dict.fromkeys(r["query_id"] for r in rows):
        items = [r for r in rows if r["query_id"]==qid]
        q = items[0]
        lines += ["",f"## {qid}　{q['at_ms']/1000:.3f} 秒　{q['question']}","",
                  f"要確認の候補　{q['candidate']}　{q['candidate_text']}","",
                  "|条件|分類|場所|理由|根拠の実コマID|確認点|","|---|---|---|---|---|---|"]
        for r in items:
            a = r["model_answer"] or {}
            lines.append(f"|{r['model']}-{r['mode']}|{r['category'] or r['outcome']}|{clean(a.get('position',''))}|"
                         f"{clean(a.get('answer',''))}|{', '.join(r['cited'])}|{', '.join(r['flags'])}|")
    return "\n".join(lines)+"\n"


def compare(run):
    folder = qa.location(run)
    rows = collect(folder)
    stats = summarize(rows)
    stats.update(run=run,reference_sha256=REFERENCE_SHA,journal_sha256=log.sha(folder/"tasks.jsonl"),
                 code=log.sha(Path(__file__)),results_sha256=log.digest(rows))
    target = OUTPUT/run/log.digest(stats)[:16]
    target.mkdir(parents=True,exist_ok=True)
    files = {"summary.json":log.packed(stats)+b"\n",
             "outputs.jsonl":b"".join(log.packed(r)+b"\n" for r in rows),
             "comparison.md":markdown(stats,rows).encode()}
    for name,content in files.items():
        path = target/name
        if path.exists():
            if path.read_bytes()!=content:
                raise ValueError("report drift")
        else:
            with path.open("xb") as f:
                f.write(content)
    return target


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    print(compare(parser.parse_args().run))
