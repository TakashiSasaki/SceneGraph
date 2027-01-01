"""Check early repetition alarms on frozen cloud and PC records; never sends inference."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import re
from statistics import median
import sys
from urllib.request import urlopen
import zipfile

from watch import LIMITS, period, replay

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
import local_prefix
from capture import RECORDS, WORK, read, sha, require, put
from direct import repeat

K1="sg021-tum-g-20270101-j2"
SOURCES=(
    ("G-main",944,"sg018-stage-tum-20261231-a4",K1),
    ("Q-main",1363,"sg018-stage-tum-20261231-a3","sg021-tum-q-20270101-g1"),
    ("G-next",944,K1,"sg021-tum-g-20270101-k2"),
)
LAST=14768
EXPECTED={"G-main":1177,"G-next":115,"Q-main":1418,"G-PC":2328,"Q-PC":12440}


def table(data):
    return list(csv.DictReader(io.StringIO(data.decode()),delimiter="\t"))


def rows(run,job):
    root=RECORDS/run
    receipt=read(root/f"archive-{job:04d}.json")
    data=gzip.decompress((root/f"calls-{job:04d}.tsv.gz").read_bytes())
    require(sha(data)==receipt["calls_sha256"],"calls hash")
    rr=table(data)
    require(len(rr)==receipt["calls"],"call count")
    return receipt["archive"],rr


def get_archive(job,run,info,download):
    path=WORK/run/"remote"/info["name"]
    if path.is_file():
        data=path.read_bytes()
    elif download:
        require(re.fullmatch("fs-v1-tum-freiburg1_desk-(?:k2-G|shuffle-Q).zip",info["name"]),"name")
        url="https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-"+run[2:]+"/"+info["name"]
        ref,=[x for x in table((HERE.parent/"021/continuations.tsv").read_bytes())
              if int(x["number"])==job and x["run"]==run]
        require(url==ref["archive_url"],"release URL")
        with urlopen(url,timeout=90) as f:data=f.read(info["bytes"]+1)
    else:raise FileNotFoundError(f"{path} missing; --download uses the public release in memory")
    require(len(data)==info["bytes"] and sha(data)==info["sha256"],"archive integrity")
    return zipfile.ZipFile(io.BytesIO(data))


def inputs(download):
    for sample,n,prev,run in SOURCES:
        _,base=rows(prev,n)
        info,all_calls=rows(run,n)
        require(all_calls[:len(base)]==base,"modified predecessor")
        with get_archive(n,run,info,download) as z:
            for r in all_calls[len(base):]:
                attempt=r["attempt"]
                require(r["model"]==sample[0] and re.fullmatch("[a-f0-9]{32}",attempt),"identity")
                path=f"raw/{attempt[:2]}/{attempt}/response.bin"
                yield sample,r,z.read(path) if r["response_sha256"]!="-" else None
    first=1
    manifest=local_prefix.load(RECORDS/local_prefix.PLANS[613],"manifest.json")
    for path in sorted((RECORDS/"pc-613/prefix").glob("*.jsonl.gz")):
        if first>LAST:break
        data=gzip.decompress(path.read_bytes())
        verified=local_prefix.verify(data,manifest,first)
        for r,line in zip(verified,data.splitlines()[1:],strict=True):
            record=json.loads(line)
            raw=record["files"].get("response.bin")
            require(r["attempt"]==record["end"]["attempt_id"],"PC order")
            yield r["model"]+"-PC",r,raw.encode() if raw is not None else None
            first+=1
    require(first==LAST+1,"PC coverage")


def record(sample,r,raw):
    text=""
    tokens=int(r["generated_tokens"] or 0)
    if raw is not None:
        require(sha(raw)==r["response_sha256"],"raw HTTP hash")
        obj=json.loads(raw)
        choice,=obj["choices"]
        text=choice["message"]["content"]
        require(isinstance(text,str) and tokens==obj["usage"]["completion_tokens"]
                and choice["finish_reason"]==r["finish"],"response metadata")
    else:require(not tokens and r["outcome"]=="failed","missing text")
    hits=replay(text)
    end_period=repeat(text)
    require(end_period==period(text),"terminal detector mismatch")
    cap=tokens==4096
    if cap:require(end_period==int(r["repeat_period_at_limit"]),"wrong baseline")
    row=dict(sample=sample,attempt=r["attempt"],task=r["task"],outcome=r["outcome"],
             tokens=tokens,chars=len(text),cap_period=end_period if cap else 0,
             text_sha=sha(text.encode()) if text else "-",response_sha=r["response_sha256"])
    for minimum in LIMITS:
        h=hits.get(minimum)
        row[f"at{minimum}"]=h.at if h else 0
        row[f"period{minimum}"]=h.period if h else 0
    return row


def tsv(data):
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    return out.getvalue().encode()


def quant(values,fraction):
    if not values:return "-"
    return round(sorted(values)[max(0,(len(values)*fraction+99)//100-1)],4)


def summary(records):
    require(Counter(r["sample"] for r in records)==EXPECTED,"sample counts")
    require(len(set(r["attempt"] for r in records))==len(records),"duplicate attempts")
    groups=[]
    for name in EXPECTED:
        sample=[r for r in records if r["sample"]==name]
        for label,subset in (
            ("cap_periodic",[r for r in sample if int(r["cap_period"])]),
            ("cap_all",[r for r in sample if int(r["tokens"])==4096]),
            ("truncated_under_cap",[r for r in sample if r["outcome"]=="truncated" and int(r["tokens"])<4096]),
            ("invalid",[r for r in sample if r["outcome"]=="invalid"]),
            ("ok",[r for r in sample if r["outcome"]=="ok"]),
            ("no_response",[r for r in sample if not int(r["chars"])]),
        ):
            if name=="G-main" and label=="cap_periodic":require(len(subset)==320,"reference count")
            for m in LIMITS:
                warned=[(int(r[f"at{m}"]),int(r["chars"])) for r in subset if int(r[f"at{m}"])]
                early=[(a,b) for a,b in warned if a<b]
                positions=[a for a,b in early]
                fractions=[100*(b-a)/b for a,b in early]
                groups.append(dict(sample=name,group=label,minimum=m,requests=len(subset),flags=len(warned),
                                   early=len(early),early_by_half=sum(2*a<=b for a,b in early),
                                   median_at=median(positions) if positions else "-",
                                   p90_at=quant(positions,90),median_left_pct=round(median(fractions),4) if fractions else "-",
                                   p10_left_pct=quant(fractions,10)))
    return groups


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--offline",action="store_true",help="replay from local verified ZIPs")
    mode.add_argument("--download",action="store_true",help="permit in-memory downloads of missing public ZIPs")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    require(not args.write or args.offline or args.download,"writing requires original HTTP responses")
    path=HERE/"warnings.tsv.gz"
    if args.offline or args.download:
        data=tsv([record(*parts) for parts in inputs(args.download)])
        if args.write:put(path,data,compress=True)
        require(gzip.decompress(path.read_bytes())==data,"per-request results changed")
    else:data=gzip.decompress(path.read_bytes())
    groups=summary(table(data))
    stats=tsv(groups)
    target=HERE/"summary.tsv"
    if args.write:put(target,stats)
    require(target.read_bytes()==stats,"summary mismatch")
    print(tsv([r for r in groups if r["minimum"]==512 and r["requests"]>0]).decode().strip())
