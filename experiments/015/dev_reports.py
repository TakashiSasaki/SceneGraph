"""Only publish complete development snapshots. Recompute every time without overwriting old evidence."""
import argparse
from sg_log import HERE, packed, sha
import evaluate_core
import evaluate_detector
import evaluate_extras
import core_tables


def publish(path, data, save):
    if save and not path.exists():
        with path.open("xb") as stream:
            stream.write(data)
    if path.read_bytes()!=data:
        raise ValueError("saved report changed: "+path.name)
    print(path.name,sha(path),flush=True)


def replay(name, part, save):
    folder=HERE/"runs"/name
    expected={"dev8-v1":8, "dev40-v1":40}[name]
    phase=name.split("-")[0]
    pins={p:sha(folder/p) for p in ("manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl","checks.jsonl")}
    routine={"core":evaluate_core,"detector":evaluate_detector,"extras":evaluate_extras}[part]
    report=routine.evaluate(folder)
    if report["run_id"]!=name or report["phase"]!=phase:
        raise ValueError("different population")
    if part=="detector":
        if len(set(report["images"]))!=expected or len(report["images"])!=expected:
            raise ValueError("detector cohort")
    elif not report["complete"] or report["planned_images"]!=expected:
        raise ValueError("unfinished "+part)
    if part=="core":
        core_tables.matrix(report)
    if part=="extras" and len(set(report["t02_ids"]))!=8:
        raise ValueError("T02 subset")
    if not all(sha(folder/p)==v for p,v in pins.items()):
        raise ValueError("run changed while evaluating")
    suffix="" if part=="core" else "-"+part
    publish(HERE/"measurements"/(name+suffix+".json"),packed(report)+b"\n",save)
    if part=="core":
        core_tables.run(name,save)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("name",choices=["dev8-v1","dev40-v1"])
    parser.add_argument("part",choices=["core","detector","extras"])
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    if args.name=="dev8-v1" and (args.save or args.part=="extras"):
        parser.error("dev8 only for read-only detector and core verification")
    replay(args.name,args.part,args.save)
