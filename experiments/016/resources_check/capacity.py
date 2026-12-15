"""Read-only resource review and disk trend alert for experiment 016. Never advances the queue."""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
from collections import Counter
from datetime import datetime
import json
import math
from pathlib import Path
import shutil
import time

import forecast
from measure import (EXP, ROOT, GIB, WARNINGS, calibrate, check, crop_detector, digest, lines, matrix, packed,
                     progress, read, study_inputs)
import pre_d

HERE = Path(__file__).resolve().parent


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def queue():
    """Use dispatch.py's aliases and content keys as data. Do not import dispatch or run a script."""
    base = EXP.parent
    src = (base/"dispatch.py").read_text("utf8")
    commands = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n,ast.Assign)
                    and isinstance(n.targets[0],ast.Name) and n.targets[0].id=="PROGRAMS")
    plan = (base/"development-01.txt").read_bytes()
    jobs = [r.split() for r in plan.decode("utf8").splitlines() if r.strip() and not r.lstrip().startswith("#")]
    done,last = set(),{}
    for e,_ in lines(ROOT/".local/scenegraph-jobs/development-01/events.jsonl"):
        if e["event"]=="done":
            done.add(e["key"])
        last=e
    scripts = {}
    pending = []
    for args in jobs:
        name = commands.get(args[0],args[0])
        script = (base/name).resolve()
        check(script.is_relative_to(base) and script.suffix==".py","foreign script")
        if name not in scripts:
            scripts[name] = digest(script.read_bytes())
        if digest(packed([args,scripts[name]])) not in done:
            pending.append(" ".join(args))
    return dict(plan_digest=digest(plan),rows=len(jobs),pending=len(pending),first=pending[:12],
                recent={k:last.get(k) for k in ("utc","job","event")},
                r5_remaining=[q for q in pending if "-k2-r5-" in q],
                by_script=dict(Counter(row.split()[0] for row in pending)))


def report(free,reserve):
    WARNINGS.clear()
    captured = now()
    cluster = pre_d.cluster_size()
    frames,bench,inputs = study_inputs(cluster)
    refs = calibrate(cluster)
    prices,probes = pre_d.npz_cost(cluster)
    cropped = crop_detector(cluster)
    records,totals,stages,extra = progress(matrix())
    r5 = forecast.r5_work(frames)
    common,parts = forecast.other_work(frames,extra,refs)
    waiting = forecast.unpriced()
    work = queue()
    scenarios = {}
    for name,case in forecast.CASES.items():
        bill,split = forecast.frame_costs(case,records,r5,bench,refs)
        bill.update(common)
        scenarios[name]=dict(assumptions=dict(zip(("extra_regions","names","batches","probe"),case)),
                             detail=split,**forecast.amounts(bill),
                             headroom_gib=round((free-reserve-bill["bytes"])/GIB,3))
    inputs.update(physical_records=totals,
                  logical=read(EXP/"frame_one/registration/summary.json")["logical"],
                  shared_box_extra_r1_tasks=len(extra))
    return dict(captured=captured,end=now(),disk=dict(free_bytes=free,reserve_bytes=reserve,cluster=cluster),
                code={n:digest((HERE/n).read_bytes()) for n in ("capacity.py","measure.py","forecast.py","pre_d.py")},
                queue=work,inputs=inputs,reference=refs,crop_jpeg=bench,r5=r5,r1_stage_observed=stages,
                npz=dict(rounded=prices,sources=probes,dev40_crops=cropped),
                r1_remaining={"/".join(k):dict(v) for k,v in records.items()},
                other=parts,other_subtotal=forecast.amounts(common),unknown_examples=waiting,
                scenarios=scenarios,warnings=list(WARNINGS))


def state(free,reserve,seconds=0,first=None,lead_hours=24):
    remaining = free-reserve
    rate = (first-free)*3600/seconds if first is not None and seconds>=60 and first>free else None
    hours = remaining/rate if rate and remaining>0 else None
    status = "below_reserve" if remaining<=0 else (
             "trend_warning" if hours is not None and hours<=lead_hours else "above_reserve")
    return dict(status=status,free_gib=round(free/GIB,3),room_gib=round(remaining/GIB,3),
                drain_gib_per_hour=round(rate/GIB,4) if rate else None,
                hours_to_reserve=round(hours,2) if hours is not None else None)


def display(data):
    d = data["disk"]
    print(data["captured"],"空き %.2f GiB、予備 %.2f GiB、割当単位 %d B" %
          (d["free_bytes"]/GIB,d["reserve_bytes"]/GIB,d["cluster"]))
    print("空き容量判定",data["check"]["status"])
    q = data["queue"]
    print("現在の予定表で完了記録なし",q["pending"],"/",q["rows"],"先頭",q["first"][:1])
    print("R1 最終記録の登録と終端",data["inputs"]["physical_records"])
    print("切り出し時のraw.npz実測件数",sum(x["n"] for x in data["npz"]["dev40_crops"].values()))
    print("R5 実登録済みの4実行")
    for run,r in data["r5"].items():
        print(run,r["counts"])
    print("完了分の試行秒と保存量からの例示。予定全体の所要時間や上限ではありません。")
    for k,v in data["scenarios"].items():
        print(k," %.2f GiB  作業秒換算 %.2f 日  予備を除く差 %.2f GiB" %
              (v["estimated_gib"],v["estimated_worker_days"],v["headroom_gib"]))
    print("未見積もり工程あり。R5の語列挙後は pre_d.py で個別に確認してください。")
    for w in data["warnings"]:
        print("注意",w)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",action="store_true",help="emit full machine-readable diagnostic to stdout")
    parser.add_argument("--reserve-gib",type=float,default=20)
    parser.add_argument("--lead-hours",type=float,default=24)
    parser.add_argument("--watch",type=float,metavar="SECONDS",help="poll free space only, until interrupted")
    parser.add_argument("--fail-on-risk",action="store_true",help="exit 2 below reserve or on an observed drain alert")
    a = parser.parse_args()
    if (not math.isfinite(a.reserve_gib) or a.reserve_gib<0 or not math.isfinite(a.lead_hours) or a.lead_hours<0
        or a.watch is not None and (not math.isfinite(a.watch) or a.watch<1)):
        parser.error("invalid reserve, horizon or interval")
    reserve = math.ceil(a.reserve_gib*GIB)
    start = time.monotonic()
    first = shutil.disk_usage(ROOT).free
    if a.watch is None:
        data = report(first,reserve)
        data["check"] = state(first,reserve)
        if a.json:
            print(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2))
        else:
            display(data)
        return 2 if first<=reserve and a.fail_on_risk else 0
    while True:
        status = state(shutil.disk_usage(ROOT).free,reserve,time.monotonic()-start,first,a.lead_hours)
        if a.json:
            print(json.dumps(dict(when=now(),**status)),flush=True)
        else:
            print(now(),status,flush=True)
        if a.fail_on_risk and status["status"]!="above_reserve":
            return 2
        time.sleep(a.watch)


if __name__=="__main__":
    sys.exit(main())
