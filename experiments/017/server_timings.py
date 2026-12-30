"""Time the same 128 original requests from server-reported counters. Never invoke a model."""
import argparse
import base64
import gzip
import json
from contextlib import ExitStack
from pathlib import Path

from compare_dev8 import reference
from compare_loading import DIRECT, STAGED, timing
from verify import HERE, check, sha


def counters(reply,total):
    t=reply["timings"]
    first=reply["choices"][0]
    check(t["cache_n"]==0 and first["finish_reason"]=="stop" and
          int(t["predicted_n"])>0 and min(t["prompt_ms"],t["predicted_ms"])>=0,
          "cache, stop or timing")
    return dict(text=sha(first["message"]["content"].encode()),http_s=total,prompt=t["prompt_n"],
                generated=t["predicted_n"],prompt_s=t["prompt_ms"]/1000,decode_s=t["predicted_ms"]/1000)


def total(rows):
    a={key:sum(x[key] for x in rows) for key in ("http_s","prompt","generated","prompt_s","decode_s")}
    a.update(residual_s=a["http_s"]-a["prompt_s"]-a["decode_s"],n=len(rows),
             tokens_per_s=a["generated"]/a["decode_s"] if a["decode_s"] else None)
    return a


def measure(get,folder):
    _,_,positions=timing(folder)
    b=gzip.decompress((folder/"responses.b64.gz").read_bytes()).splitlines()
    trace=json.loads(gzip.decompress((folder/"trace.json.gz").read_bytes()))
    rows=[]
    for t,line in zip(trace["rows"],b,strict=True):
        if t["mode"]=="warmup":
            continue
        r=positions[t["mode"],t["block"],t["position"],t["model"]]
        aid=t["attempt"]
        path=f"raw/{aid[:2]}/{aid}/"
        orig=json.loads(get(path+"output.json"))["result"]
        raw=get(path+"response.bin")
        check(sha(raw)==orig["response_sha256"] and orig["payload_sha256"]==t["payload"] and
              orig["seconds"]==r["pc_http_s"],"PC bytes changed")
        a=counters(json.loads(raw),orig["seconds"])
        c=counters(json.loads(base64.b64decode(line,validate=True)),t["http_s"])
        check(a["text"]==r["pc_text"] and c["text"]==r["kaggle_text"],"wrong output")
        rows.append(dict(model=t["model"],mode=t["mode"],pc=a,kaggle=c,
                         same_text=a["text"]==c["text"],same_counts=(a["generated"],a["prompt"])==
                         (c["generated"],c["prompt"])))
    out={}
    for mode in ("serial","parallel"):
        data=[r for r in rows if r["mode"]==mode]
        check(len(data)==128,"coverage")
        out[mode]={}
        for name in ("Q","G","QG"):
            selected=[r for r in data if r["model"] in name]
            group=out[mode][name]={}
            for k,subset in (("all",selected),("same_counts_and_text",[r for r in selected if
                                               r["same_text"] and r["same_counts"]])):
                pc=total([r["pc"] for r in subset])
                kg=total([r["kaggle"] for r in subset])
                group[k]=dict(pc=pc,kaggle=kg,decode_ratio=kg["decode_s"]/pc["decode_s"],
                              prompt_ratio=kg["prompt_s"]/pc["prompt_s"],
                              http_ratio=kg["http_s"]/pc["http_s"],
                              pc_faster_decode=sum(r["pc"]["decode_s"]<r["kaggle"]["decode_s"] for r in subset))
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives",type=Path,required=True)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    with ExitStack() as stack:
        get=reference(args.archives,stack)
        result={key:measure(get,HERE/"records"/key) for key in (DIRECT,STAGED)}
    path=HERE/"records/server-timings.json"
    if args.write and not path.exists():
        with path.open("xb") as f:
            f.write((json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
    check(result==json.loads(path.read_bytes()),"server timing changed")
    for run,data in result.items():
        print(run)
        print(json.dumps(data["serial"]["QG"],indent=2))


if __name__=="__main__":
    main()
