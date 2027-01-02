"""Count experiment jobs once and show saved partial frame pairs separately. Offline, read-only."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def ledger(queue, completed):
    """Use job numbers, not execution counts, checkpoint counts or the last job number."""
    q = {int(x["number"]): x for x in queue}
    check(len(q) == len(queue) == 1854 and set(q) == set(range(1, 1855)), "unexpected queue")
    done = {n for n, x in q.items() if x["state"] == "完了記録あり"}
    check(done == set(range(1, 473)), "unexpected baseline")
    for x in completed:
        n = int(x["number"])
        check(n in q and n not in done and x["command"] == q[n]["command"], "duplicate or changed job")
        done.add(n)
    return {n: v for n, v in q.items() if n not in done}


def task(command):
    script, mode, *_ = command.split()
    if script == "016/stage_v2.py" and mode in ("propose", "verify"):
        return "r5_vlm"
    if script == "016/r5_storage/run.py" and mode == "D":
        return "r5_detector"
    if script == "016/local_compare/run.py":
        return {"execute": "local", "report": "report"}[mode]
    if script == "016/k2_rank/run_rank.py":
        return "ranking"
    for prefix, family in (("frame_one/run_one", "direct"), ("frame_stage/run_stage", "staged"),
                           ("frame_mix/run_mix", "mixed")):
        if script == "016/" + prefix + ".py":
            return {"run": family, "verify": "verify"}[mode]
    return {"016/frame_one/assess.py": "assess", "016/r5_storage/check.py": "capacity",
            "016/frame_mix/lookup.py": "lookup", "016/stage_lookup/lookup.py": "lookup",
            "016/stage_lookup/frame_cases.py": "lookup"}[script]


INFERENCE = ("direct", "staged", "mixed", "local", "r5_vlm", "r5_detector")


def partial(plan, times, pending):
    """An accumulated response count is never an additional count of completed frames."""
    saved = Counter()
    maximum = Counter()
    full = set()
    for row in times:
        n = int(row["number"])
        addition = int(row["new_frame_pairs"])
        check(n in plan and int(row["planned_frames"]) == plan[n] and addition >= 0, "wrong frame plan")
        saved[n] += addition
        maximum[n] = max(maximum[n], int(row["records_to_date"]) // 2)
        if row["full"] == "True":
            check(n not in full and int(row["records_to_date"]) == 2 * plan[n], "completion mismatch")
            full.add(n)
    check(full == plan.keys() - pending.keys(), "ledger and staged completion disagree")
    for n, total in plan.items():
        check(saved[n] == maximum[n] <= total and (saved[n] == total) == (n in full), "inconsistent resume")
    return {n: saved[n] for n in plan if n in pending and saved[n]}


def summary(pending, frames, mix, times):
    direct = {int(r["direct"]): int(r["frames"]) for r in frames if int(r["direct"]) > 482}
    staged = {int(r["staged"]): int(r["frames"]) for r in frames}
    mixed = {"016/frame_mix/run_mix.py run " + " ".join(r[k] for k in ("dataset", "clip", "part", "model")):
             int(r["images"]) for r in mix if r["part"] != "k2"}
    check((len(direct), len(staged), len(mixed)) == (80, 112, 84), "unregistered workload")
    saved = partial(staged, times, pending)
    counts = Counter()
    groups = Counter()
    slots = Counter()
    for n, row in pending.items():
        key = task(row["command"])
        counts[key] += 1
        groups[row["group"]] += 1
        if key == "direct":
            slots[key] += direct[n]
        elif key == "staged":
            slots[key] += staged[n] - saved.get(n, 0)
        elif key == "mixed":
            slots[key] += mixed[row["command"]]
    generation = sum(counts[k] for k in INFERENCE)
    return dict(total=1854, completed=1854 - len(pending), remaining=len(pending),
                inference=generation, other=len(pending) - generation, jobs=dict(counts), groups=dict(groups),
                frame_slots=dict(slots), saved_pairs_in_open_jobs=saved)


def load():
    pending = ledger(rows(ROOT / "catalog/queue.tsv"), rows(HERE / "completed.tsv"))
    info = summary(pending, rows(HERE / "paired/frame-jobs.tsv"),
                   rows(HERE.parent / "016/frame_mix/plan/blocks.tsv"), rows(HERE / "stage-times.tsv"))
    return pending, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true")
    group.add_argument("--list", action="store_true", help="list remaining jobs, including ongoing work")
    args = parser.parse_args()
    pending, info = load()
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    elif args.list:
        print("number", "task", "group", "command", sep="\t")
        for n, r in sorted(pending.items()):
            print(n, task(r["command"]), r["group"], r["command"], sep="\t")
    else:
        print(f'完了 {info["completed"]:,} / {info["total"]:,}　残り {info["remaining"]:,} 工程（実行中を含む）')
        print(f'推論を含む可能性のある工程 {info["inference"]:,}　採点・照合・検索など {info["other"]:,}')
        for name, total in sorted(info["groups"].items(), key=lambda p: -p[1]):
            print(f"{total:5}  {name}")
        print("未完の段階認識で保存済みの画像（全景・局所が確定）",
              sum(info["saved_pairs_in_open_jobs"].values()))
        print("工程数は所要時間や正解数とは別に数えます。")


if __name__ == "__main__":
    main()
