"""Compare the two completed T4 workers, preserving time outside the inference blocks."""
import argparse
import base64
from datetime import datetime
import gzip
import json
import math
from pathlib import Path

from compare_speed import summarize
from verify import HERE, read, verify, check, sha

DIRECT="sg017-speed-20261230-a2"
STAGED="sg017-cache-20261230-a1"


def timing(folder):
    check(verify(folder)=="verified","unverified speed run")
    submit=read(folder/"submission.json")
    report=read(folder/"result.json")
    out=report["outputs"]
    env=read(folder/("environment-later.json" if (folder/"environment-later.json").exists() else "environment.json"))
    trace=json.loads(gzip.decompress((folder/"trace.json.gz").read_bytes()))
    rows=json.loads(gzip.decompress((folder/"calls.json.gz").read_bytes()))
    lines=gzip.decompress((folder/"responses.b64.gz").read_bytes()).splitlines()
    warmup={}
    position={}
    for row,t,encoded in zip(rows,trace["rows"],lines,strict=True):
        data=json.loads(base64.b64decode(encoded,validate=True))
        check(all(t[k]==row[k] for k in ("mode","block","model","task","position","image","attempt","payload")),
              "timing key mismatch")
        content=data["choices"][0]["message"]["content"]
        check(sha(content.encode())==row["kaggle_text"] and row["kaggle_http_s"]==t["http_s"] and
              row["kaggle_tokens"]==[data["usage"][k] for k in ("prompt_tokens","completion_tokens")] and
              row["kaggle_outcome"]==t["outcome"] and row["kaggle_finish"]==t["finish"],"derived timings")
        if row["mode"]=="warmup":
            warmup[row["model"]]=dict(http_s=t["http_s"],prompt_s=data["timings"]["prompt_ms"]/1000,
                                       generation_s=data["timings"]["predicted_ms"]/1000)
        key=(row["mode"],row["block"],row["position"],row["model"])
        check(key not in position,"duplicate timing row")
        position[key]=row
    paired=summarize(trace,rows)
    check(paired==read(folder/"timing.json"),"inconsistent timing report")
    phases=out["timing"]
    active=report["elapsed_s"]
    delay=(datetime.fromisoformat(report["started_utc"])-datetime.fromisoformat(submit["accepted"])).total_seconds()
    load={s["model"]:s["startup"]["seconds"] for s in out["servers"]}
    pc=paired["http"]["serial"]["QG"]["all"]["pc_s"]
    gap=pc-phases["parallel"]
    outside=active-phases["serial"]-phases["parallel"]
    ready=(datetime.fromisoformat(out["servers"][-1]["startup"]["utc"])-
           datetime.fromisoformat(report["started_utc"])).total_seconds()
    result=dict(run=folder.name,receipt_to_start_s=delay,script_s=active,from_receipt_s=active+delay,
                checkout_s=report["checkout_s"],asset_verification_s=out["model_verification_s"],
                input_s=out["request_preparation_s"],load_s=load,load_total_s=sum(load.values()),
                start_to_both_ready_s=ready,first=warmup,first_pair_s=phases["warmup"],
                start_to_first_pair_approx_s=ready+phases["warmup"],
                non_measurement_s=outside,pc_http_s=pc,serial_s=phases["serial"],parallel_s=phases["parallel"],
                serial_speedup=paired["serial_over_parallel"],parallel_savings_vs_pc_http_s=gap,
                estimated_blocks_of_128_to_offset_overhead=math.floor(outside/gap)+1 if gap>0 else None,
                estimated_blocks_with_wait=math.floor((delay+outside)/gap)+1 if gap>0 else None)
    invariant=dict(models=read(folder/"pins.json"),archives=out["archives"],docker=env["docker_image"],
                   python=report["python"],versions=report["versions"],devices=report["device"],
                   driver=report["driver"],cpu=report["cpu"])
    return result,invariant,position


def compare():
    direct,a,left=timing(HERE/"records"/DIRECT)
    staged,b,right=timing(HERE/"records"/STAGED)
    check(left.keys()==right.keys() and a["models"]==b["models"] and
          a["archives"]==b["archives"],"different benchmark")
    for k,r in left.items():
        check(all(r[name]==right[k][name] for name in ("attempt","task","payload","image","pc_http_s",
              "pc_tokens","pc_text","pc_outcome","pc_finish")),"different input or PC metadata")
    return dict(direct=direct,staged=staged,
                comparable={k:a[k]==b[k] for k in a},
                same_text={m:sum(r["kaggle_text"]==right[k]["kaggle_text"] for k,r in left.items()
                                 if k[0]==m) for m in ("warmup","serial","parallel")})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    path=HERE/"records"/"loading.json"
    data=compare()
    if args.write and not path.exists():
        with path.open("xb") as f:
            f.write((json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
    check(data==read(path),"comparison changed")
    print(json.dumps(data,indent=2))


if __name__=="__main__":
    main()
