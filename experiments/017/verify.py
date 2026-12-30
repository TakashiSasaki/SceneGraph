"""Check the portable 017 receipts using only the standard library, without executing archived code."""
import argparse
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE="11aa2981e1d88035c622c7130c95bafbed791b61"


def check(cond,reason):
    if not cond:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def static(data,reference,expected):
    scores={(k,r["id"]):r for k,group in reference["selected"]["rows"].items() for r in group}
    keys=set()
    for row in data:
        key=(row["condition"],row["image"])
        check(key not in keys and key in scores,"unexpected or repeated score")
        keys.add(key)
        for k in ("endpoints","both","hit","reverse","e"):
            check(row[k]==scores[key][k],"score differs "+str((key,k)))
    check(len(keys)==expected and keys==scores.keys(),"coverage")
    return len(keys)


def verify_cpu(folder,output):
    n=0
    for label,expected in [("dev40-v1",1440),("test-v1",2160)]:
        data=gzip.decompress((folder/(label+".json.gz")).read_bytes())
        out=output[label]
        check(sha(data)==out["sha256"] and out["matched"]==expected,"score file")
        ref=read(HERE.parent/"015/measurements"/(label+".json"))
        p=HERE.parents[1]/"reproduce/graphs"/(label+".jsonl.gz")
        check(sha(p.read_bytes())==out["source_sha256"],"wrong graphs")
        n+=static(json.loads(data),ref,expected)
    counts=output["nested"]["counts"]
    check([counts[k] for k in ("n","ok","hits")]==[432,44,0] and
          n+counts["n"]==output["matched"]==4032,"CPU coverage")
    print("  verified static rows",n,"nested report",counts["n"])


def verify(folder):
    s=read(folder/"submission.json")
    env=read(folder/"environment.json")
    check(s["run_id"]==folder.name and s["base"]==BASE,"submission")
    check(env["is_private"] and s["private"] and env["machine_shape"]==s["machine_shape"] and
          env["enable_internet"]==s["enable_internet"],"environment")
    buf=gzip.decompress((folder/"worker.py.gz").read_bytes())
    check(sha(buf)==s["code_sha256"] and len(buf)==s["code_bytes"],"source hash")
    if not (folder/"terminal.json").is_file():
        check(not (folder/"result.json").exists(),"result without status")
        return "submitted"
    terminal=read(folder/"terminal.json")
    check(terminal["source_match"] and terminal["settings_match"] and terminal["accelerator_flags_match"],
          "Kaggle settings")
    if not terminal["verified"]:
        check(not (folder/"result.json").exists(),"unverified result")
        if terminal.get("failure_verified"):
            b=(folder/"failure.json").read_bytes()
            failed=json.loads(b)
            check(not failed["success"] and failed["run_id"]==folder.name and
                  failed["base"]==BASE and sha(b)==terminal["sha256"] and len(b)==terminal["bytes"],
                  "wrong failure record")
            return "failed (record verified)"
        return "unverified"
    raw=(folder/"result.json").read_bytes()
    check(terminal["scheduler_status"]=="COMPLETE" and sha(raw)==terminal["sha256"]
          and len(raw)==terminal["bytes"],"result hash")
    report=json.loads(raw)
    check(report["run_id"]==folder.name and report["base"]==BASE and report["success"]
          and report["machine_shape"]==s["machine_shape"],"report")
    elapsed=(datetime.fromisoformat(report["finished_utc"])-datetime.fromisoformat(report["started_utc"])).total_seconds()
    check(elapsed>=0 and abs(elapsed-report["elapsed_s"])<1,"runtime")
    out=report["outputs"]
    if s["stage"]!="gpu":
        check(report["device"]=="cpu" and terminal["metadata_verified"] and not env["enable_gpu"],"CPU")
    if s["stage"]=="cpu":
        verify_cpu(folder,out)
    elif s["stage"]=="assets":
        check(out["count"]==len(out["times"])==14 and out["bytes"]==10816179518 and
              out["version_exit"]==0 and "13056" in out["version"],"assets")
    else:
        raise ValueError("missing stage verification")
    return "verified"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--complete",action="store_true",help="require a verified result for each study stage")
    args=p.parse_args()
    stages=set()
    for folder in sorted((HERE/"records").glob("sg017-*")):
        status=verify(folder)
        print(folder.name,status)
        if status=="verified":
            stages.add(read(folder/"submission.json")["stage"])
    check("cpu" in stages,"no CPU reference")
    if args.complete:
        check(stages=={"cpu","assets","gpu","rank"},"missing verified results")


if __name__=="__main__":
    main()
