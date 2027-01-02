"""Verify the original PC requests against Colab replies and split elapsed GPU-server times."""
import argparse
import base64
from contextlib import ExitStack
import csv
from datetime import datetime
import gzip
import io
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

from make_speed import build, HERE, PREV
sys.path.insert(0,str(PREV))
from compare_dev8 import reference, entries
from compare_speed import chosen
from server_timings import counters, total
from verify import check, sha

BASELINE="sg017-speed-20261230-a2"
PC=HERE/"pc.json.gz"
ROOT=HERE.parents[1]
FILES=("trace.json","responses.b64.gz","result.json","pins.json","worker.log","direct.json")
SHA=re.compile("[a-f0-9]{64}")


def frozen(p,blob,write):
    if write and not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open("xb") as f:f.write(blob)
    check(p.read_bytes()==blob,"changed file "+str(p))


def encoded(x):
    return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def read(p):return json.loads(p.read_bytes())


def pc_sample(archives):
    with ExitStack() as ctx:
        src=reference(archives,ctx)
        data,_=entries(src,"dev8-v1")
        check(direct_pc()==direct_pc(data),"joint PC records differ from dev8")
        for srv in {r["server"] for r in data if r["kind"]=="joint"}:
            check(json.loads(src("servers/"+srv+"/props.json"))["build_info"]=="b13056-d7e1e799b","joint build")
        selected=chosen(data)
        rows=[]
        servers={}
        weights={k:v for k,v in json.loads(src("manifest.json"))["config"]["weights"].items() if k.endswith(".gguf")}
        for (block,position,m),d in sorted(selected.items()):
            aid=d["attempt"]
            path=f"raw/{aid[:2]}/{aid}/"
            orig=json.loads(src(path+"output.json"))["result"]
            raw=src(path+"response.bin")
            check(sha(raw)==orig["response_sha256"] and orig["payload_sha256"]==d["payload"] and
                  orig["seconds"]==d["http_s"] and orig["http_status"]==200,"PC response")
            metrics=counters(json.loads(raw),orig["seconds"])
            check(metrics["text"]==d["answer"] and d["outcome"]=="ok","PC answer")
            folder="servers/"+orig["server"]+"/"
            startup=json.loads(src(folder+"ready.json"))
            build_id=json.loads(src(folder+"props.json"))["build_info"]
            server=dict(server=orig["server"],build=build_id,startup=startup)
            check(servers.setdefault(m,server)==server,"PC server changed")
            rows.append(dict(model=m,block=block,position=position,image=d["image"],attempt=aid,task=d["task"],
                             request=d["request"],payload=d["payload"],response=sha(raw),
                             first_on_server=d["first_on_server"],end=d["end"],pc=metrics))
    return dict(rows=rows,servers=servers,weights=weights)


def compare_pc(sample):
    folder=PREV/"records"/BASELINE
    old=read(PREV/"records/server-timings.json")[BASELINE]["serial"]
    original=json.loads(gzip.decompress((folder/"calls.json.gz").read_bytes()))
    known={a["attempt"]:a for a in original if a["mode"]!="parallel"}
    rows=sample["rows"]
    check(len(known)==len(rows)==len({r["attempt"] for r in rows})==130,"sample size")
    check(all(not r["first_on_server"] and r["pc"]["prompt"]>0 and
              min(r["pc"]["prompt_s"],r["pc"]["decode_s"],r["pc"]["http_s"])>0
              for r in rows if r["block"]>=0),"unexpected cold or missing PC call")
    for r in rows:
        ref=known[r["attempt"]]
        m=r["pc"]
        check((m["http_s"],m["prompt"],m["generated"],m["text"])==
              (ref["pc_http_s"],*ref["pc_tokens"],ref["pc_text"]) and
              all(r[k]==ref[k] for k in ("image","task","model","payload","block","position")),
              "new PC sample differs from experiment 017")
    for models in ("Q","G","QG"):
        main=[r["pc"] for r in rows if r["model"] in models and r["block"]>=0]
        for k,v in total(main).items():
            check(math.isclose(v,old[models]["all"]["pc"][k],rel_tol=1e-9,abs_tol=1e-9),"bad PC timing "+k)
    check(set(sample["servers"])==set("QG") and len(sample["weights"])==4,"PC models")


def direct_pc(records=None):
    """Original 015 joint decisions, taken from the portable 017 audit with no timing filters."""
    if records is None:
        source=PREV/"records/sg017-gpu-20261230-a1/calls.json.gz"
        records=json.loads(gzip.decompress(source.read_bytes()))["pc"]
    selected=[x for x in records if x["kind"]=="joint"]
    ordered=[x["image"] for x in selected if x["stage"]=="Q"]
    lookup={(x["image"],x["stage"]):x for x in selected}
    check(len(lookup)==len(selected)==16 and len(set(ordered))==8,"joint PC coverage")
    rows=[]
    for i,image in enumerate(ordered):
        for m in ("GQ" if (i//2)%2 else "QG"):
            r=lookup[image,m]
            check(not r["first_on_server"] and r["outcome"]=="ok" and r["finish"]=="stop"
                  and r["cache"]==0 and r["task"]==m+"/joint/"+image,"direct PC call")
            pc=dict(text=r["answer"],http_s=r["http_s"],prompt=r["prompt_tokens"],
                    generated=r["completion_tokens"],prompt_s=r["prompt_ms"]/1000,decode_s=r["decode_ms"]/1000)
            check(min(v for k,v in pc.items() if k!="text")>0 and SHA.fullmatch(pc["text"]),"PC joint counters")
            rows.append(dict(model=m,block=i,image=image,task=r["task"],attempt=r["attempt"],
                             payload=r["payload"],pc=pc))
    return rows


def join_direct(rows,direct_seconds):
    results=[]
    previous=0
    for a,r in zip(direct_pc(),rows,strict=True):
        check(all(r[k]==a[k] for k in ("model","attempt","payload","image","task")),"direct identity")
        check(previous<=r["begin_s"]<r["end_s"]<=direct_seconds and
              0<r["http_s"]<=r["end_s"]-r["begin_s"]+.01,"direct overlap")
        previous=r["end_s"]
        raw=base64.b64decode(r["raw"],validate=True)
        check(sha(raw)==r["response"] and r["outcome"] in ("ok","invalid")
              and r["finish"]=="stop","direct response")
        msg=json.loads(raw)
        col=counters(msg,r["http_s"])
        check(col["decode_s"]>0 and r["usage"]==msg["usage"] and col["generated"]==r["usage"]["completion_tokens"]
              and col["prompt"]==r["usage"]["prompt_tokens"],"direct token counts")
        results.append(dict(**a,colab=col,colab_response=r["response"],mode="direct",outcome=r["outcome"],
                            same_counts=all(col[k]==a["pc"][k] for k in ("generated","prompt")),
                            same_text=col["text"]==a["pc"]["text"]))
    check(len(results)==16,"direct coverage")
    return results


def join(pc,trace,compressed):
    lookup={(r["block"],r["position"],r["model"]):r for r in pc["rows"]}
    files=gzip.decompress(compressed).splitlines()
    blocks=trace["blocks"]
    check([b["block"] for b in blocks]==list(range(-1,8)) and len(trace["rows"])==len(files)==130,"coverage")
    previous=-1
    order=[]
    for b in blocks:
        i=b["block"]
        check(b["mode"]==("warmup" if i<0 else "serial") and b["overlap_s"]==0 and
              b["order"]==("GQ" if i>=0 and (i//2)%2 else "QG") and
              previous<=b["begin_s"]<b["end_s"] and
              abs(b["end_s"]-b["begin_s"]-b["seconds"])<1e-6,"not sequential")
        previous=b["end_s"]
        order.extend((i,j,m) for m in b["order"] for j in ([8] if i<0 else range(8)))
    check(order==[(r["block"],r["position"],r["model"]) for r in trace["rows"]],"execution order")
    answer=[]
    previous=-1
    for r,arm in zip(trace["rows"],files,strict=True):
        key=r["block"],r["position"],r["model"]
        check(key in lookup,"duplicate request")
        a=lookup.pop(key)
        check(all(r[k]==a[k] for k in ("attempt","payload","image","task")),"different request")
        b=blocks[r["block"]+1]
        check(r["mode"]==b["mode"] and max(previous,b["begin_s"])<=r["begin_s"]<r["end_s"]<=b["end_s"]
              and 0<r["http_s"]<=r["end_s"]-r["begin_s"]+.01,"call timing")
        previous=r["end_s"]
        binary=base64.b64decode(arm,validate=True)
        check(sha(binary)==r["response"] and r["outcome"]=="ok" and r["finish"]=="stop","Colab response")
        msg=json.loads(binary)
        col=counters(msg,r["http_s"])
        check(r["usage"]==msg["usage"] and col["generated"]==r["usage"]["completion_tokens"] and
              col["prompt"]==r["usage"]["prompt_tokens"] and col["decode_s"]>0,"usage mismatch")
        base=a["pc"]
        answer.append(dict(**a,colab=col,colab_response=sha(binary),mode=r["mode"],
                           same_counts=all(col[k]==base[k] for k in ("generated","prompt")),
                           same_text=col["text"]==base["text"]))
    check(not lookup,"unmatched PC sample")
    return answer


def metrics(rows,task="serial"):
    groups=[]
    for m in ("Q","G","QG"):
        sample=[r for r in rows if r["mode"]==task and r["model"] in m]
        check(len(sample)=={"serial":64,"direct":8}[task]*len(m),"wrong model count")
        for mode in ("all","same_counts_and_text"):
            items=[r for r in sample if mode=="all" or (r["same_counts"] and r["same_text"])]
            if not items and mode=="same_counts_and_text":continue
            check(items,"empty benchmark")
            a=total([r["pc"] for r in items])
            b=total([r["colab"] for r in items])
            rec=dict(model=m,subset=mode,n=len(items),same_counts=sum(x["same_counts"] for x in items),
                     same_text=sum(x["same_text"] for x in items),
                     pc_faster=sum(x["pc"]["http_s"]<x["colab"]["http_s"] for x in items),
                     pc_total_s=a["http_s"],colab_total_s=b["http_s"],pc_speed_ratio=b["http_s"]/a["http_s"],
                     pc_mean_s=a["http_s"]/len(items),colab_mean_s=b["http_s"]/len(items))
            for k,z in (("pc",a),("colab",b)):
                rec[k+"_median_s"]=median(r[k]["http_s"] for r in items)
                for name in ("prompt","prompt_s","generated","decode_s","tokens_per_s","residual_s"):
                    rec[k+"_"+name]=z[name]
            for key in ("prompt_s","decode_s","residual_s"):
                rec["difference_"+key]=b[key]-a[key]
            groups.append(rec)
    return groups


def per_image(rows):
    """Group repeats of each source photograph before comparing the two systems."""
    results=[]
    for mode,n in (("serial",8),("direct",1)):
        for m in ("Q","G","QG"):
            data=[r for r in rows if r["mode"]==mode and r["model"] in m]
            images=sorted(set(r["image"] for r in data))
            check(len(images)==8,"missing photo")
            for image in images:
                subset=[r for r in data if r["image"]==image]
                check(len(subset)==n*len(m),"missing request for photo")
                s,t=[sum(r[k]["http_s"] for r in subset) for k in ("pc","colab")]
                a,b=[sum(r[k]["http_s"] for r in data if r["image"]!=image) for k in ("pc","colab")]
                results.append(dict(task=mode,model=m,image=image,n=len(subset),pc_s=s,colab_s=t,
                                    pc_speed_ratio=t/s,pc_speed_ratio_without_this_image=b/a))
    return results


def tsv(items):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(items[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for x in items:writer.writerow({k:round(v,6) if isinstance(v,float) else v for k,v in x.items()})
    return out.getvalue().encode()


def stamp(t):
    result=datetime.fromisoformat(t.replace(" UTC","+00:00"))
    check(result.tzinfo is not None,"missing zone")
    return result


def measurements(rid,plan,pc,data):
    """Check all worker data without assuming the runner keeps an MCP transfer receipt."""
    log=data["worker.log"].decode()
    check([s for s in log.splitlines() if s.startswith("RESULT ")]==
          [f'RESULT {rid} {sha(data["result.json"])} success True bytes {len(data["result.json"])}'],"end marker")
    report=json.loads(data["result.json"])
    check(report["success"] and report["run_id"]==rid and report["base"]==plan["base"] and
          len(report["device"])==1 and plan["machine_shape"] in ("T4","L4") and
          plan["machine_shape"] in report["device"][0].split() and
          report["machine_shape"]==plan["machine_shape"],"Colab hardware")
    start,end=map(stamp,(report["started_utc"],report["finished_utc"]))
    check(0<report["elapsed_s"]<plan["timeout_seconds"] and start<end and
          abs((end-start).total_seconds()-report["elapsed_s"])<2,"time or limit")
    out=report["outputs"]
    prior=read(PREV/"records"/BASELINE/"result.json")["outputs"]
    check(out["archives"]==prior["archives"] and
          out["pins_sha256"]==prior["pins_sha256"]==sha(data["pins.json"]) and
          out["trace_sha256"]==sha(data["trace.json"]) and
          out["responses_sha256"]==sha(data["responses.b64.gz"]),"weights, requests or response archive")
    pins=json.loads(data["pins.json"])
    check({k:v for k,v in pins.items() if k.endswith(".gguf")}==pc["weights"] and
          pins["linux/llama-server"]==plan["server_sha256"],"different GGUF or runtime")
    check({v["model"] for v in out["servers"]}==set("QG") and len(out["servers"])==2,"server count")
    for s in out["servers"]:
        m=s["model"]
        check(s["loaded"]==s["total"]=={"Q":37,"G":43}[m] and s["gpu"]==0 and
              s["build"]==pc["servers"][m]["build"]=="b13056-d7e1e799b" and s["startup"]["seconds"]>0,
              "model not entirely on assigned GPU or changed build")
    check((out["blocks"],out["calls"],out["outcomes"])==(9,130,{"ok":130}),"missing work")
    trace=json.loads(data["trace.json"])
    samples=join(pc,trace,data["responses.b64.gz"])
    for mode in ("serial","warmup"):
        elapsed=sum(x["seconds"] for x in trace["blocks"] if x["mode"]==mode)
        check(math.isclose(elapsed,out["timing"][mode],abs_tol=1e-6),"block elapsed time")
    check(out["direct_sha256"]==sha(data["direct.json"]) and out["direct_count"]==16
          and 0<out["direct_seconds"]<=report["elapsed_s"],"direct archive")
    check(0<out["download_s"]<report["elapsed_s"] and out["timing"]["serial"]+out["timing"]["warmup"]
          +out["direct_seconds"]+out["download_s"]+out["request_preparation_s"]+out["model_verification_s"]
          +report["checkout_s"]<report["elapsed_s"],"unaccounted runtime duration")
    direct=join_direct(json.loads(data["direct.json"]),out["direct_seconds"])
    return samples,direct,start,end


def replay(folder,pc):
    """Read-only verification for a new investigator's files. Never creates a published record."""
    data={k:(folder/k).read_bytes() for k in FILES}
    rid=json.loads(data["result.json"])["run_id"]
    _,plan=build(rid)
    samples,direct,_,_=measurements(rid,plan,pc,data)
    return rid,metrics(samples),metrics(direct,"direct")


def audit(rid,pc,capture=False):
    dest=HERE/"records"/rid
    code,plan=build(rid)
    if capture:
        work=ROOT/".local/022"/rid
        check((work/"source.py").read_bytes()==code and read(work/"request.json")==plan,"source changed")
        receipt=read(work/"receipt.json")
        data={k:(work/"remote"/k).read_bytes() for k in FILES}
    else:
        receipt=read(dest/"receipt.json")
        data={k:(dest/k).read_bytes() for k in FILES}
    check(receipt["request"]==plan and receipt["job_id"]==receipt["runtime_id"]==rid and
          receipt["exclusive"] is True and receipt["exit_code"]==0 and receipt["accelerator"]=="T4" and
          receipt["uploaded_sha256"]==sha(code) and receipt["uploaded_bytes"]==len(code),"submission")
    check(receipt["recovered"]=={k:dict(sha256=sha(v),bytes=len(v)) for k,v in data.items()},"transfer")
    cmd=("cd /content && echo '"+sha(code)+"  "+rid+".py' | sha256sum -c - && "
         "PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 timeout -k 45s "+
         str(plan["timeout_seconds"])+"s python3 -u -B "+rid+".py")
    check(receipt["command"]==cmd,"command")
    samples,direct,start,end=measurements(rid,plan,pc,data)
    req,alloc,launch,recovery=[stamp(receipt[k+"_utc"]) for k in ("requested","allocated","launched","recovered")]
    check(req<=alloc<=launch and alloc<=start<=end<=recovery and (start-launch).total_seconds()>-1,
          "inconsistent transfer times")
    result=metrics(samples)
    direct_summary=metrics(direct,"direct")
    for k,v in data.items():frozen(dest/k,v,capture)
    frozen(dest/"receipt.json",encoded(receipt),capture)
    frozen(dest/"source.py.gz",gzip.compress(code,mtime=0) if capture else (dest/"source.py.gz").read_bytes(),capture)
    check(gzip.decompress((dest/"source.py.gz").read_bytes())==code,"worker source")
    summary=tsv(result)
    frozen(dest/"comparison.tsv",summary,capture)
    frozen(dest/"direct-comparison.tsv",tsv(direct_summary),capture)
    frozen(dest/"per-image.tsv",tsv(per_image(samples+direct)),capture)
    pairs=[]
    for r in samples+direct:
        pairs.append(dict(model=r["model"],image=r["image"],task=r["task"],attempt=r["attempt"],
                          payload=r["payload"],mode=r["mode"],colab_outcome=r.get("outcome","ok"),same_text=r["same_text"],
                          same_counts=r["same_counts"],**{p+"_"+k:v for p in ("pc","colab")
                          for k,v in r[p].items()}))
    frozen(dest/"pairs.tsv",tsv(pairs),capture)
    return result,direct_summary


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archives",type=Path,help="verify the PC sample from all three original dev8-v1 ZIPs")
    modes=cli.add_mutually_exclusive_group()
    modes.add_argument("--replay",type=Path,help="read six worker files without a submission receipt")
    modes.add_argument("--capture",metavar="RUN",help="verify and record a local Colab run")
    modes.add_argument("--pc-only",action="store_true")
    args=cli.parse_args()
    pc=json.loads(gzip.decompress(PC.read_bytes()))
    compare_pc(pc)
    if args.archives:check(pc==pc_sample(args.archives),"PC raw evidence mismatch")
    direct_pc()
    print("PC 128 object-pair requests, two preparation calls and 16 full-image graphs verified")
    if args.replay:
        rid,links,direct=replay(args.replay,pc)
        print("Independent replay (transport and allocation not audited)",rid)
        for label,values in (("pair",links),("joint",direct)):
            print(label,tsv(values).decode(),sep="\n")
    elif not args.pc_only:
        ids=[args.capture] if args.capture else [p.parent.name for p in sorted((HERE/"records").glob("sg022-*/receipt.json"))]
        check(ids,"no Colab evidence")
        for rid in ids:
            links,direct=audit(rid,pc,bool(args.capture))
            for title,result in (("pair",links),("joint",direct)):
                for x in result:
                    print(rid,title,x["model"],x["subset"],x["n"],round(x["pc_total_s"],3),
                          round(x["colab_total_s"],3),round(x["pc_speed_ratio"],3))
