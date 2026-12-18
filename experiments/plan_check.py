"""Reconcile frozen plans, completed evidence and scheduled work without running a job."""
from collections import Counter
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import sys

from live import EXP, JOBS, QUEUE, rows, d

sys.path.insert(0, str(EXP / "016/coverage_plan/snapshot06"))
import audit06

STILL = EXP / "015"
VIDEO = EXP / "016"
GRID = VIDEO / "scope_grid"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def table(content):
    if isinstance(content, Path):
        content = content.read_bytes()
    return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig")), delimiter="\t"))


def compare_ids(src, dst, a, b):
    keys = [r[a] for r in src]
    require(len(set(keys)) == len(keys) and Counter(keys) == Counter(r[b] for r in dst),
            f"ID mismatch or duplicates in {a}/{b}")


def still():
    registry = table(STILL / "conditions.tsv")
    require(Counter(x["models"] for x in registry) ==
            {"Q": 7, "G": 7, "Q+G": 6, "Q+D": 5, "G+D": 5, "Q+G+D": 6}, "model groups")
    families = {x["condition_id"]: x["models"] for x in registry}
    reports = STILL / "replication/reports"
    for phase, n in (("dev40", 40), ("test", 60)):
        data = table(reports / phase / "conditions.tsv")
        for view in ("first", "selected"):
            sub = [x for x in data if x["view"] == view and x["scope"] == "all"]
            compare_ids(registry, sub, "condition_id", "condition")
            require(all(int(x["count"]) == n and x["models"] == families[x["condition"]]
                        and x["phase"] == phase for x in sub), phase)
            fail, empty = (sum(int(x[k]) for x in sub) for k in ("failed", "empty"))
            print(f"015 {phase} {view}   {len(sub)}方式×{n}枚   失敗 {fail}   空 {empty}")
    folder = reports / "checked-v3"
    proof = json.loads((folder / "receipt.json").read_bytes())
    for name in ("status.tsv", "image_tasks.tsv"):
        require(d.sha(folder / name) == proof["files"][name], name)
    data = table(folder / "status.tsv")
    counts = Counter(x["status"] for x in data)
    require(len(data) == len({x["key"] for x in data}) == proof["trial_rows"] == 717
            and counts == proof["by_status"] and not proof["unassigned"], "015 ledger")
    print("015 追加対照を含む台帳", len(data), dict(counts))


def section(jobs, sub):
    positions = [i for i, v in enumerate(jobs) if v == sub[0]]
    require(len(positions) == 1 and jobs[positions[0]:positions[0] + len(sub)] == sub,
            "registered queue missing or out of order")
    return positions[0], positions[0] + len(sub)


def durations(events):
    start, result = {}, {}
    for x in events:
        key = x["key"]
        if x["event"] == "start":
            start[key] = x
        elif x["event"] == "done" and key in start:
            old = start.pop(key)
            if old["pid"] == x["pid"] and old["job"] == x["job"] and x["exit"] == 0:
                delta = datetime.fromisoformat(x["utc"]) - datetime.fromisoformat(old["utc"])
                require(delta.total_seconds() >= 0, "negative elapsed time")
                result[key] = delta.total_seconds()
        elif x["event"] == "error":
            start.pop(key, None)
    return result


def schedule():
    jobs = d.read_plan(QUEUE)
    grid = d.read_plan(GRID / "registration/queue.txt")
    a, b = section(jobs, grid)
    relay = [["015/field_order/send_order.py", "relay"],
             ["015/field_order/results.py", "relay", "--save"],
             ["015/field_order/results.py", "relay"]]
    c, end = section(jobs, relay)
    require(b <= c and len(grid) == 81, "static queue")
    events = list(rows(JOBS / "events.jsonl"))
    costs = durations(events)
    done = {x["key"] for x in events if x["event"] == "done" and x["exit"] == 0}
    scripts = {name: d.sha(d.target(name)) for name in {x[0] for x in jobs}}
    keys = [d.digest([x, scripts[x[0]]]) for x in jobs]
    for label, i, j in (("C02", a, b), ("relay", c, end), ("後続", end, len(jobs))):
        used = sum(key in done for key in keys[i:j])
        count = str(used) if events else "不明"
        print(f"工程 {i+1}〜{j} {label}   終了 {count}/{j-i}")
    if events:
        missing = [i for i, key in enumerate(keys) if key not in done]
        print(f"全工程 {len(jobs)-len(missing)}/{len(jobs)}   終了記録のない先頭",
              " ".join(jobs[missing[0]]) if missing else "なし")
    subset = [(jobs[i], costs.get(keys[i])) for i in range(a, b)]
    return subset


def block_time(subset, runs):
    matched = [cost for job, cost in subset if set(job) & runs]
    if matched and None not in matched:
        return f"{sum(matched)/3600:.2f}h"
    return "記録不足"


def grid_blocks(root):
    order = [f"{m}-t{t}-d{z}" for m in "QG" for t in range(2) for z in range(3)]
    found = [s for s in order if (root / "pairs" / s / "proof.json").exists()]
    require(found and found == order[:len(found)], "no paired blocks or gap in proof sequence")
    return found


def development(subset):
    blocks = grid_blocks(GRID)
    report = audit06.collect(len(blocks))
    ledger = table(report["ledger.tsv"])
    register = table(VIDEO / "conditions.tsv")
    compare_ids(register, ledger, "condition_id", "condition_id")
    orig = {x["condition_id"]: x for x in register}
    require(all(orig[r["condition_id"]].items() <= r.items() for r in ledger), "016 split/variant")
    for split in ("development", "independent"):
        labels = Counter(x["判定06"] for x in ledger if x["split"] == split)
        print("016", split, labels.total(), dict(labels))
    summary = table(report["blocks.tsv"])
    require([x["block"] for x in summary] == blocks, "C02 block IDs")
    for row in summary:
        block = row["block"]
        folder = GRID / "pairs" / block
        runs = {x["run_id"] for x in table(folder / "conditions.tsv")}
        cost = table(folder / "cost.tsv")
        calls = sum(int(x["calls"]) for x in cost if x["stage"] == "relationships")
        print(f"{block}  完成 {row['ok']}/{row['graphs']}  直接 {row['hits']}  2段 {row['paths']}"
              f"  関係判定 {calls}  対象工程 {block_time(subset, runs)}")
    total = [sum(int(x[k]) for x in summary) for k in ("graphs", "ok", "tasks")]
    print(f"C02  両しきい値照合 {6*len(blocks)}/72条件  採点 {total[0]}/432  完成 {total[1]}"
          f"  工程記録 {total[2]}  照合元 {len(table(report['sources.tsv']))}ファイル")


if __name__ == "__main__":
    still()
    development(schedule())
