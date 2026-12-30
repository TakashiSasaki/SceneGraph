"""Reconcile the fixed 128-request sample with the released PC run, including original answers."""
import argparse
import base64
from collections import Counter
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
from statistics import median

from compare_dev8 import entries, reference
from verify import HERE, read, check, sha, verify

MODES=("serial","parallel")


def chosen(records):
    """Implement the sampling rule independently, excluding all duration/answer fields."""
    ids=[r["image"] for r in records if (r["stage"],r["kind"])==("Q","objects")]
    check(len(ids)==len(set(ids))==8,"image order")
    out={}
    for i,image in enumerate(ids):
        pair={}
        for r in records:
            if r["image"]!=image or r["kind"]!="P":
                continue
            key=r["task"].split("/",4)[-1]
            pair.setdefault(r["payload"],{}).setdefault(key,{})[r["stage"][-1]]=r
        for j,h in enumerate(sorted(pair)[:8+int(i==0)]):
            selected=pair[h][min(pair[h])]
            check(set(selected)==set("QG"),"missing original pair")
            for m in "QG":
                out[-1 if j==8 else i,j,m]=selected[m]
    check(len(out)==130,"number of PC reference calls")
    return out


def join(calls,trace,responses):
    result=[]
    for r,b64 in zip(trace["rows"],responses,strict=True):
        pc=calls[r["block"],r["position"],r["model"]]
        check(all(pc[k]==r[k] for k in ("image","task","payload","attempt")),"wrong PC request")
        raw=base64.b64decode(b64,validate=True)
        check(sha(raw)==r["response"],"answer changed")
        text=json.loads(raw)["choices"][0]["message"]["content"] if r["outcome"]=="ok" else None
        stats=r["usage"] or {}
        result.append(dict(block=r["block"],position=r["position"],mode=r["mode"],model=r["model"],
            image=r["image"],task=r["task"],attempt=r["attempt"],payload=r["payload"],
            pc_http_s=pc["http_s"],kaggle_http_s=r["http_s"],
            pc_outcome=pc["outcome"],kaggle_outcome=r["outcome"],
            pc_finish=pc["finish"],kaggle_finish=r["finish"],
            pc_tokens=[pc["prompt_tokens"],pc["completion_tokens"]],
            kaggle_tokens=[stats.get("prompt_tokens"),stats.get("completion_tokens")],
            pc_text=pc["answer"],kaggle_text=sha(text.encode()) if text is not None else None))
    return result


def totals(rows):
    same=[r for r in rows if r["pc_text"] and r["pc_text"]==r["kaggle_text"]]
    equal=[r for r in rows if None not in r["pc_tokens"] and r["pc_tokens"]==r["kaggle_tokens"]]
    def seconds(items):
        a=sum(r["pc_http_s"] for r in items)
        b=sum(r["kaggle_http_s"] for r in items)
        return dict(n=len(items),pc_s=a,kaggle_s=b,ratio=b/a if a else None)
    return dict(all=seconds(rows),same_text=seconds(same),equal_token_counts=seconds(equal),
                pc_outcomes=dict(Counter(r["pc_outcome"] for r in rows)),
                kaggle_outcomes=dict(Counter(r["kaggle_outcome"] for r in rows)),
                pc_completion_tokens=sum(r["pc_tokens"][1] or 0 for r in rows),
                kaggle_completion_tokens=sum(r["kaggle_tokens"][1] or 0 for r in rows))


def summarize(trace,rows):
    b={(r["block"],r["mode"]):r for r in trace["blocks"]}
    groups={mode:{key:[r for r in rows if r["mode"]==mode and r["model"] in key]
                  for key in ("Q","G","QG")} for mode in MODES}
    time={mode:sum(b[i,mode]["seconds"] for i in range(8)) for mode in MODES}
    http={mode:{k:totals(v) for k,v in group.items()} for mode,group in groups.items()}
    diff=[]
    for i in range(8):
        s,p=(b[i,m]["seconds"] for m in MODES)
        trial=[r for r in groups["serial"]["QG"] if r["block"]==i]
        diff.append(dict(block=i,image=trial[0]["image"],first=MODES[i%2],
                         serial_s=s,parallel_s=p,overlap_s=b[i,"parallel"]["overlap_s"],
                         serial_over_parallel=s/p,pc_http_s=sum(r["pc_http_s"] for r in trial)))
    first={r["attempt"]:r for r in groups["serial"]["QG"]}
    second={r["attempt"]:r for r in groups["parallel"]["QG"]}
    check(len(first)==128 and first.keys()==second.keys(),"not paired")
    pc=http["serial"]["QG"]["all"]["pc_s"]
    return dict(seconds=time,http=http,blocks=diff,
        serial_over_parallel=time["serial"]/time["parallel"],
        relative_reduction=1-time["parallel"]/time["serial"],
        parallel_over_pc_http=time["parallel"]/pc,
        blocks_faster=sum(t["serial_over_parallel"]>1 for t in diff),
        median_block_ratio=median(t["serial_over_parallel"] for t in diff),
        same_output_between_modes=sum(a["kaggle_text"] is not None and
            a["kaggle_text"]==second[k]["kaggle_text"] for k,a in first.items()),
        same_tokens_between_modes=sum(None not in a["kaggle_tokens"] and
            a["kaggle_tokens"]==second[k]["kaggle_tokens"] for k,a in first.items()))


def compare(archives,folder):
    check(verify(folder)=="verified","verify the worker first")
    trace=json.loads(gzip.decompress((folder/"trace.json.gz").read_bytes()))
    responses=gzip.decompress((folder/"responses.b64.gz").read_bytes()).splitlines()
    with ExitStack() as stack:
        pc,_=entries(reference(archives,stack),"dev8-v1")
        rows=join(chosen(pc),trace,responses)
    return summarize(trace,rows),rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,required=True)
    parser.add_argument("--run",required=True)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    folder=HERE/"records"/args.run
    report,rows=compare(args.archives,folder)
    for name,obj in (("timing.json",report),("calls.json.gz",rows)):
        path=folder/name
        data=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(gzip.compress(data,mtime=0) if name.endswith(".gz") else data)
        check((gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes())==data,name)
    print(json.dumps({k:v for k,v in report.items() if k not in ("blocks","http")},indent=2))
    print(json.dumps(report["http"]["serial"]["QG"],indent=2))


if __name__=="__main__":
    main()
