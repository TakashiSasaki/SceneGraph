"""Label-only streaming replay. Split input independently of the 16-character decision points."""
import argparse
import gzip
import json
from collections import Counter
from statistics import median

import replay as base
from replay import require, sha, put, HERE, table, tsv, quant
from label_watch import LEVELS, LabelWatch, observe


def later(download,subsequent=False):
    n=944
    prev="sg021-tum-g-20270101-"+("l2" if subsequent else "k2")
    for suffix in (["m1","m2"] if subsequent else ["l1","l2"]):
        run="sg021-tum-g-20270101-"+suffix
        _,before=base.rows(prev,n)
        info,rr=base.rows(run,n)
        require(rr[:len(before)]==before,"different continuation")
        with base.get_archive(n,run,info,download) as z:
            for r in rr[len(before):]:
                a=r["attempt"]
                raw=z.read(f"raw/{a[:2]}/{a}/response.bin") if r["response_sha256"]!="-" else None
                yield "G-"+suffix,r,raw
        prev=run
    if not subsequent:return
    first=16048
    manifest=base.local_prefix.load(base.RECORDS/base.local_prefix.PLANS[613],"manifest.json")
    for path in sorted((base.RECORDS/"pc-613/prefix").glob("*.jsonl.gz")):
        if int(path.name.split("-")[0])<first:continue
        if first>17286:break
        data=gzip.decompress(path.read_bytes())
        calls=base.local_prefix.verify(data,manifest,first)
        for r,line in zip(calls,data.splitlines()[1:],strict=True):
            record=json.loads(line)
            require(r["attempt"]==record["end"]["attempt_id"] and r["model"]=="G","PC identity")
            content=record["files"].get("response.bin")
            yield "G-PC-new",r,content.encode() if content is not None else None
            first+=1
    require(first==17287,"PC sample boundary")


def stream(text):
    for i in range(0,len(text),37):
        yield {"choices":[{"index":0,"delta":{"content":text[i:i+37]}}]}
    yield {"choices":[{"index":0,"delta":{},"finish_reason":"end_of_replay"}]}


def measure(sample,r,raw,source):
    require(r["attempt"]==source["attempt"] and r["outcome"]==source["outcome"]
            and sample==source["sample"],"response identity")
    text=""
    if raw is not None:
        require(sha(raw)==source["response_sha"],"changed response")
        text=json.loads(raw)["choices"][0]["message"]["content"]
        require(sha(text.encode())==source["text_sha"],"different text")
    events=[]
    copied="".join(ch["choices"][0]["delta"].get("content","")
                   for ch in observe(stream(text),events.append))
    require(copied==text,"observer changed text")
    out={key:source[key] for key in ("sample","attempt","outcome","tokens","cap_period","chars")}
    require(len(text)==int(out["chars"]),"length")
    for m in LEVELS:
        hit=[a for a in events if a["minimum"]==m]
        if hit:
            h,=hit
            at=h["at"]
            require(any(x.minimum==m for x in LabelWatch().feed(text[:at]))
                    and not any(x.minimum==m for x in LabelWatch().feed(text[:at-1])),"lookahead")
            out[f"at{m}"]=at
            out[f"period{m}"]=h["period"]
        else:
            out[f"at{m}"]=out[f"period{m}"]=0
    return out


def report(rr):
    require(len({r["attempt"] for r in rr})==len(rr),"duplicated attempt")
    result=[]
    for s in sorted({r["sample"] for r in rr}):
        part=[r for r in rr if r["sample"]==s]
        for group,rows in [
                ("all",part),("cap_periodic",[r for r in part if int(r["cap_period"])]),
                ("cap_all",[r for r in part if int(r["tokens"])==4096]),
                ("truncated_under_cap",[r for r in part if r["outcome"]=="truncated" and int(r["tokens"])<4096]),
                ("invalid",[r for r in part if r["outcome"]=="invalid"]),
                ("ok",[r for r in part if r["outcome"]=="ok"]),
                ("no_response",[r for r in part if not int(r["chars"])])]:
            for m in LEVELS:
                alarms=[int(r[f"at{m}"]) for r in rows if int(r[f"at{m}"])]
                early=[(int(r[f"at{m}"]),int(r["chars"])) for r in rows if 0<int(r[f"at{m}"])<int(r["chars"])]
                pos=[a for a,_ in early]
                remain=[100*(n-a)/n for a,n in early]
                result.append(dict(sample=s,group=group,minimum=m,requests=len(rows),
                    flags=len(alarms),early=len(early),early_by_half=sum(2*a<=n for a,n in early),
                    median_at=median(pos) if pos else "-",p90_at=quant(pos,90),
                    median_left_pct=round(median(remain),4) if remain else "-",
                    p10_left_pct=quant(remain,10)))
    return result


def main(args):
    prefix="subsequent" if args.subsequent else "later" if args.later else "labels"
    target=HERE/(prefix+".tsv.gz")
    summary=HERE/(prefix+"-summary.tsv")
    if args.offline or args.download:
        if args.later or args.subsequent:
            data=[measure(s,r,b,base.record(s,r,b)) for s,r,b in later(args.download,args.subsequent)]
        else:
            rr=table(gzip.decompress((HERE/"warnings.tsv.gz").read_bytes()))
            data=[measure(s,r,b,x) for (s,r,b),x in zip(base.inputs(args.download),rr,strict=True)]
        raw=tsv(data)
        if args.write:put(target,raw,compress=True)
        require(raw==gzip.decompress(target.read_bytes()),"different label warnings")
    else:
        require(not args.write,"require original responses")
        raw=gzip.decompress(target.read_bytes())
    measured=table(raw)
    expected=base.EXPECTED
    if args.later:expected={"G-l1":53,"G-l2":68}
    if args.subsequent:expected={"G-m1":102,"G-m2":54,"G-PC-new":1239}
    require(Counter(r["sample"] for r in measured)==expected,"coverage")
    result=report(measured)
    if args.write:put(summary,tsv(result))
    require(summary.read_bytes()==tsv(result),"changed label summary")
    print(tsv([r for r in result if r["requests"] and r["group"] in ("cap_periodic","cap_all","ok")]).decode().strip())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--offline",action="store_true")
    mode.add_argument("--download",action="store_true")
    parser.add_argument("--write",action="store_true")
    cohort=parser.add_mutually_exclusive_group()
    cohort.add_argument("--later",action="store_true",help="separate l1/l2 follow-up")
    cohort.add_argument("--subsequent",action="store_true",help="subsequent m1/m2 and PC 16048-17286")
    main(parser.parse_args())
