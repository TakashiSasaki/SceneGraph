"""Read only restored evidence. No GPU calls or writes to archived runs."""
import argparse
import json
from pathlib import Path, PureWindowsPath
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
GRID = EXP / "016/scope_grid"
# Historical command lines are evidence, never executable locations on a new host.
HISTORIC_SERVER = PureWindowsPath("C:/SceneGraph/.local/runtime/b13056/llama-server.exe")


def core(run):
    sys.path.insert(0,str(EXP/"015"))
    import evaluate_core as e
    report = e.evaluate(e.HERE/"runs"/run)
    saved = e.read(e.HERE/"measurements"/(run+".json"))
    if report != saved:
        keys = [k for k in report.keys()|saved.keys() if report.get(k)!=saved.get(k)]
        raise ValueError("report differs: " + str(keys))
    print(run, "full report matched", report["planned_graphs"], "graphs",
          report["event_seq"], "task events", flush=True)


def raw(run):
    sys.path.insert(0,str(EXP/"015/isolation"))
    import replay as original
    with patch.object(original.v,"BINARY",HISTORIC_SERVER):
        if run=="smoke-v1":
            trial = original.Trial(original.EXP/"runs"/run)
            result = original.Replay(trial).run()
            folder = original.HERE/"reports"/(run+"-"+str(trial.seq))
        else:
            sys.path.insert(0,str(EXP/"015/readiness"))
            import isolate
            result, details = isolate.verify_run(run)
            folder = isolate.HERE/"reports"/(run+"-"+str(details["events"]))
    for filename, payload in result.items():
        if (folder/filename).read_bytes()!=payload:
            raise ValueError("different replay: "+filename)
    summary = json.loads(result["summary.json"])
    print(run,"matched",summary["graph_count"],"graphs,",summary["unique_checked"],
          "checked tasks, evidence",summary["evidence_sha256"],flush=True)


def nested(names, *, objects=False):
    sys.path.insert(0,str(GRID))
    import score
    configs = score.register()
    targets = []
    for key in names:
        if key in ("grid-sample","grid-all","grid-Q","grid-G"):
            from restore import catalog
            runs = [n for n in catalog()["groups"][key] if n in score.BY_ID]
            if not runs:
                raise ValueError("empty run group "+key)
            targets.extend(runs)
        else:
            targets.append(key)
    with patch.object(score.s.v,"BINARY",HISTORIC_SERVER):
        for name in dict.fromkeys(targets):
            if name not in score.BY_ID or not (score.REPORTS/name/"receipt.json").is_file():
                raise ValueError("not a scored grid run: "+name)
            if objects:
                # The object audit first replays the same raw trial and compares
                # its score. Do not perform a second full replay here.
                import checkpoint
                if not (checkpoint.ROOT/name/"proof.json").is_file():
                    raise ValueError("missing object report, see sparse-grid-diagnostics.txt: "+name)
                checkpoint.run(score.BY_ID[name],configs,False)
            else:
                score.run(score.BY_ID[name],configs,False)


def storage_base():
    sys.path.insert(0,str(EXP/"016/still_storage"))
    import replay_base
    import vision
    with patch.object(vision,"BINARY",HISTORIC_SERVER):
        replay_base.main("all",False)


def storage_transfer():
    sys.path.insert(0,str(EXP/"016/still_storage"))
    import audit_routes
    import vision
    with patch.object(vision,"BINARY",HISTORIC_SERVER):
        audit_routes.report(False)


def storage_subject():
    sys.path.insert(0,str(EXP/"016/still_storage/subject_order"))
    import score
    import vision
    with patch.object(vision,"BINARY",HISTORIC_SERVER):
        files = score.evaluate(*score.replay(False),False)
        for name,blob in files.items():
            score.save_or_check(score.REPORTS/name,blob,False)
        print("subject-order matched",json.loads(files["receipt.json"])["responses"],"responses")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    storage = {"storage-base": storage_base, "storage-transfer": storage_transfer,
               "storage-subject": storage_subject}
    parser.add_argument("mode", choices=["015", "015-raw", "016", "016-objects", *storage],
                        help="016-objects also replays and checks per-object matches")
    parser.add_argument("runs",nargs="*")
    args = parser.parse_args()
    if args.mode in storage:
        if args.runs:
            parser.error("storage comparison covers all 24 images")
        storage[args.mode]()
        return
    if not args.runs:
        parser.error("specify a run or a grid group")
    if args.mode in ("016", "016-objects"):
        nested(args.runs, objects=args.mode=="016-objects")
    else:
        for name in args.runs:
            if name not in {"smoke-v1","dev8-v1","dev40-v1","test-v1"}:
                parser.error("invalid still run")
            if args.mode=="015":
                core(name)
            else:
                raw(name)


if __name__ == "__main__":
    main()
