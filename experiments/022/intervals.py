"""Account for cold starts separately from worker, server and per-attempt time."""
import argparse
import csv
from datetime import datetime
import json
from statistics import median

from contextlib import ExitStack
from pathlib import Path
from zipfile import ZipFile

from compare import HERE, check, frozen, tsv, SHA, sha
from long_runs import BASE, INPUTS, compute, read


def table(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def pc_first(archives=None):
    records=[]
    saved=HERE/"first-pc.tsv"
    known=table(saved) if saved.exists() else []
    for n in (477,482):
        folder=BASE/f"pc-{n}"/"closed"
        receipt=json.loads((folder/"receipt.json").read_bytes())
        calls=read(folder/"calls.tsv.gz")
        with ExitStack() as stack:
            archive=receipt["archive"]
            if archives:
                path=archives/f"pc-{n}"/archive["name"]
                check(path.stat().st_size==archive["bytes"] and sha(path.read_bytes())==archive["sha256"],"PC archive")
                z=stack.enter_context(ZipFile(path))
            for role,s in sorted(receipt["servers"].items()):
                r=min((r for r in calls if r["server"]==s["server"]),key=lambda r:r["start_utc"])
                aid=r["attempt"]
                run=f"pc-{n}-{role}"
                if archives:
                    home=f"raw/{aid[:2]}/{aid}/"
                    obj=json.loads(z.read(home+"output.json"))["result"]
                    raw=z.read(home+"response.bin")
                    digest=sha(raw)
                    timings=json.loads(raw)["timings"]
                    check(obj["server"]==s["server"] and digest==obj["response_sha256"] and
                          timings["prompt_n"]==int(r["prompt_tokens"]) and
                          timings["predicted_n"]==int(r["generated_tokens"]) and
                          timings["predicted_ms"]==float(r["predicted_ms"]),"PC first reply")
                    seconds=timings["prompt_ms"]/1000
                else:
                    item,=[x for x in known if x["run"]==run]
                    seconds=float(item["first_prompt_s"])
                    digest=item["response_sha256"]
                check(0<seconds<=float(r["seconds"]) and SHA.fullmatch(digest),"PC first prompt duration")
                records.append(dict(run=run,attempt=aid,server=s["server"],first_prompt_s=seconds,
                                    response_sha256=digest))
    return records


def intervals(initial):
    prompts={x["run"]:x["first_prompt_s"] for x in initial}
    result=[]
    times=table(BASE.parent/"stage-times.tsv")
    starts=table(HERE.parent/"021/first-requests.tsv")
    for m in ("Q","G"):
        for n in (477,482):
            folder=BASE/f"pc-{n}"/"closed"
            receipt=json.loads((folder/"receipt.json").read_bytes())
            calls=read(folder/"calls.tsv.gz")
            for role in (m,"verify"+m):
                server=receipt["servers"][role]
                subset=[r for r in calls if r["server"]==server["server"]]
                t1,t2=[datetime.fromisoformat(server[k]) for k in ("start","end")]
                check(all(t1<=datetime.fromisoformat(r["start_utc"])<=datetime.fromisoformat(r["end_utc"])<=t2
                          for r in subset),"PC server span")
                result.append(dict(model=m,device="PC",run=f"pc-{n}-{role}",reuse="local",calls=len(subset),
                                   server_run_s=(t2-t1).total_seconds(),startup_s=server["startup_s"],
                                   attempt_s=sum(float(x["seconds"]) for x in subset),
                                   decode_s=sum(float(x["predicted_ms"]) for x in subset)/1000,
                                   tokens=sum(int(x["generated_tokens"]) for x in subset),
                                   first_prompt_s=prompts[f"pc-{n}-{role}"],worker_s="-"))
        num,_,last=INPUTS[m]
        for row in times:
            rid=row["run"]
            if int(row["number"])!=num or not rid.startswith("sg021-"):
                continue
            check(row["model"]==m and row["device"]=="Tesla T4","Colab model or device")
            first,=[x for x in starts if x["run"]==rid]
            worker=json.loads((BASE/rid/"result.json").read_bytes())
            check(worker["run_id"]==rid and worker["success"] and worker["elapsed_s"]>=float(row["run_s"])
                  and abs(float(first["load_s"])-float(row["load_s"]))<.001,"Colab span")
            result.append(dict(model=m,device="Colab",run=rid,reuse=first["reuse"],calls=int(row["new_calls"]),
                               server_run_s=float(row["run_s"]),startup_s=float(row["load_s"]),
                               attempt_s=float(row["new_request_s"]),decode_s=float(row["new_generation_s"]),
                               tokens=int(row["new_tokens"]),first_prompt_s=first["prompt_s"],
                               worker_s=worker["elapsed_s"]))
            if rid==last:break
        else:raise ValueError("end of fixed interval not found")
    check(all(0<r["decode_s"]<=r["attempt_s"] and r["attempt_s"]+r["startup_s"]<=r["server_run_s"]+.01
              for r in result),"inconsistent timings")
    return result


def summary(rows):
    result=[]
    for ref in compute():
        if ref["subset"]!="all":continue
        m,d=ref["model"],ref["platform"]
        sample=[r for r in rows if r["model"]==m and r["device"]==d]
        def total(k):return sum(r[k] for r in sample)
        check(len(sample)==(4 if d=="PC" else {"Q":8,"G":11}[m]),"changed runs")
        for a,b in (("calls","calls"),("tokens","output_tokens"),("decode_s","decode_s"),("attempt_s","attempt_s")):
            check(abs(total(a)-ref[b])<.01,"changed totals for "+a)
        for group in ["all"]+sorted({r["reuse"] for r in sample} if d=="Colab" else set()):
            subset=[r for r in sample if group=="all" or r["reuse"]==group]
            output=sum(r["tokens"] for r in subset)
            elapsed=sum(r["server_run_s"] for r in subset)
            startup=sum(r["startup_s"] for r in subset)
            prompts=[float(r["first_prompt_s"]) for r in subset if r["first_prompt_s"]!=""]
            workers=sum(r["worker_s"] for r in subset) if d=="Colab" else None
            result.append(dict(model=m,device=d,reuse=group,segments=len(subset),server_s=elapsed,
                               startup_s=startup,startup_percent=100*startup/elapsed,
                               median_startup_s=median(r["startup_s"] for r in subset),
                               timed_first_prompts=len(prompts),
                               median_first_prompt_s=median(prompts) if prompts else "",
                               output_tokens=output,server_tokens_per_s=output/elapsed,
                               worker_s=workers or "-",worker_tokens_per_s=output/workers if workers else "-"))
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--archives",type=Path,help="root with pc-477/ and pc-482/ release ZIPs")
    options=cli.parse_args()
    save=options.write
    initial=pc_first(options.archives)
    frozen(HERE/"first-pc.tsv",tsv(initial),save)
    rows=intervals(initial)
    totals=tsv(summary(rows))
    frozen(HERE/"intervals.tsv",tsv(rows),save)
    frozen(HERE/"overhead.tsv",totals,save)
    print(totals.decode().strip())
