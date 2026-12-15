"""CPU-only reproducible history study. No mutation of prior indexes or journals."""
from __future__ import annotations

import argparse
from pathlib import Path

import replay
from replay import HERE,log


def jsonbytes(rows):
    return b"".join(log.packed(r)+b"\n" for r in rows)


def experiments():
    frames,prompts = replay.load()
    graphs,graph_checks,nodes = replay.dino_comparison(frames,prompts)
    vlm,tasks,timing,controls = replay.qa_replay(frames,prompts)
    predictions = dict(type="stored_model_outputs_only",physical_ground_truth=False,
                       frozen_inputs=replay.FIXED,qa_journals=replay.STUDIES,dino=graphs,qa=vlm)
    historical = []
    for check in graph_checks:
        q = prompts[check["query_id"]]
        records = replay.current_records([e for e in nodes if e["condition"]==check["condition"]
                       and e["segment"]==q["segment"] and e["seen_ns"]<=q["at_ms"]*replay.NS])
        if log.digest(records)!=check["track_state_sha256"]:
            raise ValueError("wrong track state")
        historical.append(dict(query_id=check["query_id"],condition=check["condition"],tracks=records))
    # Hash the entire model-only stage before the scenario module or notes are opened.
    files = {"models.json":log.packed(predictions)+b"\n","dino_cutoffs.jsonl":jsonbytes(graph_checks),
             "vlm_cutoffs.jsonl":jsonbytes(timing),"controls.jsonl":jsonbytes(controls),
             ".local/dino_events.jsonl":jsonbytes(nodes),".local/vlm_traces.jsonl":jsonbytes(tasks),
             ".local/track_snapshots.jsonl":jsonbytes(historical)}
    measured = {k:log.digest(v) for k,v in files.items()}
    import scenario
    artificial,events,snapshots = scenario.run(frames,prompts)
    files.update({"scenario.json":log.packed(artificial)+b"\n","scenario_events.jsonl":jsonbytes(events),
                  "scenario_queries.jsonl":jsonbytes(snapshots)})
    versions = [Path(__file__),Path(replay.__file__),Path(scenario.__file__),HERE/"annotations.tsv",
                replay.BASE/"bridge.py",replay.BASE/"history.py",replay.MEDIA/"sequence_qa.py",
                replay.MEDIA/"sequence_followup.py",replay.MEDIA/"observations.jsonl",
                Path(log.__file__)]
    record = dict(inputs={p.relative_to(replay.BASE.parent).as_posix():log.sha(p) for p in versions},
                  before_scenario=measured,artifacts={k:log.digest(v) for k,v in files.items()})
    files["checks.json"] = log.packed(record)+b"\n"
    return files,graphs,vlm,artificial


def save(files,verify):
    for key,content in files.items():
        path = HERE/key if key.startswith(".local/") else HERE/"reports"/key
        if path.exists():
            if path.read_bytes()!=content:
                raise ValueError("existing result differs "+key)
        elif not verify:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as out:
                out.write(content)
        else:
            raise ValueError("missing report "+key)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="recompute all comparisons without writing")
    args = parser.parse_args()
    outputs,dino,models,scenario_counts = experiments()
    save(outputs,args.verify)
    print("DINO",dino["predictions"],"model panels",models["panels_equal"])
    print("Rejected injections",sum(models["controls"].values()),"artifacts",len(outputs))
    print("AI scenario fixtures",scenario_counts["events"],"queries",scenario_counts["questions"])
