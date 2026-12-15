"""Reconstruct original model outputs without reading any provisional answers."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
HISTORY=HERE.parent/"storage_history"
sys.path.insert(0,str(HISTORY))
import replay
from replay import MEDIA,NS,log


def require(test,message):
    if not test:
        raise ValueError(message)


def lines(data):
    return b"".join(log.packed(x)+b"\n" for x in data)


def load_models():
    frames,prompts=replay.load()
    records,_,counts=replay.qa_tables(frames,prompts)
    seal=log.read(HISTORY/"reports/checks.json")
    frozen=log.digest(lines(records))
    require(frozen==seal["before_scenario"][".local/vlm_traces.jsonl"]
            ==log.sha(HISTORY/".local/vlm_traces.jsonl") and counts["tasks"]==180,"QA drift")
    rows=[]
    for x in records:
        if x["stage"]=="FIRST":
            continue
        ok=x["outcome"]=="ok"
        cited=x["cited"] if ok else []
        require(set(cited)<=set(x["presented"]) and len(set(cited))==len(cited)<=6,"citation scope")
        rows.append({**{k:x[k] for k in ("run","attempt","task","model","mode","q","stage","state","outcome",
                                         "presented","panel","known_ns","request","parent")},
                     "cited":cited, "category":x["category"] if ok else None})
    require(len(rows)==120 and len({x["task"] for x in rows})==120,"missing source")
    return frames,prompts,rows,frozen


def load_fixtures(frames,prompts):
    sys.path.insert(0,str(MEDIA))
    import scenario
    from sequence_compare import references
    refs={x["query_id"]:x for x in references(list(prompts.values()))}
    _,events,snapshots=scenario.run(frames,prompts)
    seal=log.read(HISTORY/"reports/checks.json")
    for name,records in (("scenario_events.jsonl",events),("scenario_queries.jsonl",snapshots)):
        require(log.digest(lines(records))==seal["artifacts"][name]==log.sha(HISTORY/"reports"/name),"AI drift")
    return events,{q["query_id"]:q for q in snapshots},refs
