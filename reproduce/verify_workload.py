"""Verify the published workload estimate using only the frozen accounting snapshot and standard library."""
import argparse
import csv
import hashlib
from itertools import product
from pathlib import Path
import sys

from restore import require, ROOT, sha

SRC = ROOT/"experiments/016/resources_check"
sys.path.insert(0,str(SRC))
import forecast
from measure import read

SNAP = ROOT/"reproduce/inventory/budget-20261226-1302.json"


def grids():
    reg = ROOT/"experiments/016/scope_grid/registration"

    def table(file):
        with (reg/file).open(encoding="utf8",newline="") as f:
            return list(csv.DictReader(f,delimiter="\t"))

    design,rows = table("design.tsv"),table("units.tsv")
    matrix = set(product("QG","01","012",("0.20","0.30"),("r1","r5"),("global","local")))
    matrix = {args for args in matrix if args[4]=="r5" or args[3]=="0.20"}
    actual = {(r["model"],r["tiles"],r["max_depth"],r["box"],*r["mode"].split("-")) for r in design}
    require(len(design)==len(matrix)==72 and matrix==actual and len({r["run_id"] for r in design})==24,
            "different nesting design")
    keys = list(design[0])
    require(all(r["frames"]=="6" for r in design) and len(rows)==432,"frame count")
    expected = {(tuple(r[k] for k in keys),f"r22_{i:08d}") for i in range(6) for r in design}
    require(expected=={(tuple(r[k] for k in keys),r["image"]) for r in rows}
            and all(r["task_id"]==r["condition"]+"/"+r["image"] for r in rows),"different design rows")
    print("Nested layout: 24 R1 + 48 R5 = 72 conditions on 6 views, 432 planned outputs")
    one = read(ROOT/"experiments/016/frame_one/registration/summary.json")
    n = dict(K0=566,K1=1638,K1_equal=1638,K2=2100,K3=16862,K4=2100)
    methods = ("one-global","staged-global","staged-local")
    require(one["counts"]=={f"development/record/{k}/R1/{m}-{v}/-/-":n[k]
                            for k,m,v in product(n,"QG",methods)},"different video plan")
    require(sum(n.values())*6==one["logical"]==149424 and
            (n["K3"]+n["K4"])*6==one["unique_records"]==113772,"video input sharing")
    print("14 videos: 6 samplers x 6 recognizers,",one["logical"],"logical,",one["unique_records"],"unique")


def audit(path):
    s = read(path)
    q = s["queue"]
    plan = (ROOT/"experiments/development-01.txt").read_bytes().replace(b"\r\n",b"\n")
    require(hashlib.sha256(plan).hexdigest()==q["plan_digest"],"queue plan changed")
    require(set(s["code"])=={"forecast.py","capacity.py","pre_d.py","measure.py"} and
            all(sha(SRC/k)==v for k,v in s["code"].items()),"accounting code changed")
    require(sum(q["by_script"].values())==q["pending"]<=q["rows"] and not s["warnings"],"queue count")
    print(s["captured"],q["rows"]-q["pending"],"of",q["rows"],"steps finished at capture time")
    data = {tuple(k.split("/")):v for k,v in s["r1_remaining"].items()}
    counts = s["inputs"]["physical_records"]
    for field in ("inputs","planned_records","remaining"):
        require(sum(v[field] for v in data.values())==counts[field],"wrong "+field)
    require(sum(v["registered"] for v in s["r5"].values())==8400 and
            s["inputs"]["logical"]==149424 and counts["planned_records"]==113772,"different design")
    print("R1 remaining input-model pairs",counts["remaining"],"of",counts["inputs"])
    for name,case in forecast.CASES.items():
        row = s["scenarios"][name]
        require(case==tuple(row["assumptions"][k] for k in ("extra_regions","names","batches","probe")),
                "changed assumptions")
        _,parts = forecast.frame_costs(case,data,s["r5"],s["crop_jpeg"],s["reference"])
        require(parts==row["detail"],"detail differs")
        for field in ("estimated_gib","estimated_worker_days"):
            subtotal = s["other_subtotal"][field]
            require(abs(sum(o[field] for o in s["other"].values())-subtotal)<.0001,"subtotal")
            require(abs(sum(v[field] for v in parts.values())+subtotal-row[field])<.00003,"estimate")
        free = (s["disk"]["free_bytes"]-s["disk"]["reserve_bytes"])/2**30
        require(abs(free-row["estimated_gib"]-row["headroom_gib"])<.00051,"disk margin")
        stage = parts["stage"]
        print(name,stage["work"]["inventory"],"inventory calls,",stage["work"]["judgement"],"judgments;",
              round(stage["estimated_worker_days"],2),"stage days;",
              round(row["estimated_worker_days"],2),"priced days,",round(row["estimated_gib"],2),"GiB")
    missing = {k:v["remaining"] for k,v in s["unknown_examples"].items() if v["remaining"]!=0}
    print("Additional work not priced (examples only)",missing)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",nargs="?",type=Path,default=SNAP)
    args = p.parse_args()
    grids()
    audit(args.snapshot)
