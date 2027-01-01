"""Snapshot of throughput on dissimilar production jobs. Only compare.py matches requests."""
import argparse
import csv
import gzip
import math
from pathlib import Path

from compare import HERE, check, frozen, tsv

BASE=HERE.parent/"018"/"records"
INPUTS={
    "Q":(1363,"sg018-stage-tum-20261231-a3","sg021-tum-q-20270101-g1"),
    "G":(944,"sg018-stage-tum-20261231-a4","sg021-tum-g-20270101-f2"),
}


def read(path):
    with gzip.open(BASE/path,"rt",encoding="utf8") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def summary(rows,m,platform,subset):
    key="duration_s" if platform=="Colab" else "seconds"
    seconds=sum(float(x[key]) for x in rows)
    good=[x for x in rows if x["generated_tokens"] and x["predicted_ms"] and float(x["predicted_ms"])>0]
    seconds_decode=sum(float(x["predicted_ms"]) for x in good)/1000
    n=sum(int(x["generated_tokens"]) for x in good)
    check(all(int(x["generated_tokens"] or 0)==0 for x in rows if not x["predicted_ms"] or
              float(x["predicted_ms"])<=0),"missing positive-token timings")
    check(n and 0<seconds_decode<seconds and math.isfinite(seconds),"time range")
    return dict(model=m,platform=platform,subset=subset,calls=len(rows),timed=len(good),
                output_tokens=n,decode_s=seconds_decode,decode_tokens_per_s=n/seconds_decode,
                attempt_s=seconds,mean_attempt_s=seconds/len(rows))


def compute():
    pc=[x for job in (477,482) for x in read(Path(f"pc-{job}/closed/calls.tsv.gz"))]
    results=[]
    for m,(number,parent,last) in INPUTS.items():
        path=f"calls-{number:04d}.tsv.gz"
        earlier,whole=[read(Path(run)/path) for run in (parent,last)]
        check(earlier and whole[:len(earlier)]==earlier,"Kaggle prefix changed")
        colab=whole[len(earlier):]
        local=[x for x in pc if x["server"].startswith(m)]
        check(all(x["model"]==m for x in colab),"model")
        for device,rows in (("PC",local),("Colab",colab)):
            check(len({x["attempt"] for x in rows})==len(rows),"duplicate")
            results.append(summary(rows,m,device,"all"))
            limited=[x for x in rows if x["generated_tokens"]=="4096"]
            results.append(summary(limited,m,device,"4096"))
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    output=tsv(compute())
    frozen(HERE/"long-runs.tsv",output,parser.parse_args().write)
    print(output.decode().strip())
