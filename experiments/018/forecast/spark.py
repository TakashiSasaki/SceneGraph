"""Sensitivity to Spark throughput in Gemma R1 generation. Input logs and calibration are frozen."""
from pathlib import Path
import argparse
import csv
import json
import math

ROOT=Path(__file__).resolve().parent

def table(name):
    with (ROOT/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def forecast(tps=63.3,kaggle=24.0):
    if not math.isfinite(tps) or tps<=0 or not 0<=kaggle<=168:
        raise ValueError("check generation throughput and effective GPU hours per week")
    data=json.loads((ROOT/"calibration.json").read_bytes())
    hours=table("engineering-hours.tsv")
    if [int(r["number"]) for r in hours]!=list(range(477,1855)):
        raise ValueError("unexpected job list")
    observations=[r for r in table("calls.tsv") if r["mode"]=="staged" and r["model"]=="G"]
    generated=sum(float(r["generation_s"]) for r in observations)
    gross=sum(float(r["seconds"]) for r in observations)
    tokens=sum(int(r["tokens"]) for r in observations)
    if not 0<generated<=gross:raise ValueError("bad generation totals")
    uptime=data["uptime"]
    print(f"Gemma staged: {len(observations)} calls, PC {tokens/generated:.3f} tok/s, generation {generated/gross:.2%}")
    print(f"Spark {tps:g} tok/s assumed on this subset only. Kaggle adds {kaggle:g} effective PC GPU h/week.")
    print("case\tPC days\tSpark days\tPC + Spark\tPC + Spark + Kaggle\tPC + 2x GPU\tGemma h\tSpark speed")
    for case in ("short","base","clip","busy"):
        def h(row):return float(row[case+"_h"])
        cpu=sum(h(r) for r in hours if r["resource"]=="CPU")
        gpu=sum(h(r) for r in hours if r["resource"]=="GPU")
        gemma=sum(h(r) for r in hours if r["kind"]=="stage" and r["command"].endswith(" G"))
        if not (0<gemma<gpu and cpu>0 and abs(gpu+cpu-sum(c[case] for c in data["category"].values()))<.002):
            raise ValueError("calibration mismatch")
        spark_gpu=gpu+gemma*(tokens/tps-generated)/gross
        ratio=gpu/spark_gpu
        def days(devices,weekly=0):
            return cpu/(24*uptime)+gpu/(devices*24*uptime+weekly/7)
        print(case,*(f"{v:.1f}" for v in [days(1),days(ratio),days(1+ratio),days(1+ratio,kaggle),
                                           days(3),gemma]),f"{ratio:.3f}",sep="\t")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tokens-per-second",type=float,default=63.3)
    p.add_argument("--kaggle-effective-hours",type=float,default=24.)
    a=p.parse_args()
    forecast(a.tokens_per_second,a.kaggle_effective_hours)
