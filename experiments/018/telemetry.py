"""Export bounded GPU samples and join them to sealed PC direct response pairs. No model access."""
import argparse
from collections import Counter,defaultdict
import csv
from datetime import datetime
import gzip
import io
import json
import re
from statistics import median
from capture import HERE,require,sha,read,packed,put
from direct import LIVE,DEST,manifest,lines,examine,ids,EGO

def date(t):return datetime.fromisoformat(t)

def capture_server(name,source=EGO):
    folder=source.live/"servers"/name
    start,ready,props=[read(folder/k) for k in ("start.json","ready.json","props.json")]
    cmd=start["cmd"]
    require(cmd[5:13]==["-ngl","99","--reasoning","off","-c","8192","-np","1"] and
            props["default_generation_settings"]["n_ctx"]==8192 and props["total_slots"]==1,
            "unexpected server setup")
    info=dict(server=name,started=start["utc"],ready=ready["utc"],startup_s=ready["seconds"],
              gpu_layers_requested=99,context=8192,slots=1,reasoning="off",
              hashes={p.name:sha(p.read_bytes()) for p in (folder/"start.json",folder/"ready.json",folder/"props.json")})
    put(source.dest/("server-"+name+".json"),packed(info))

def get_samples(model):
    for x in lines(LIVE/"gpu.jsonl"):
        if x["stage"]!=model:continue
        require(x["fields"]==["MiB","percent","C"] and x["run_id"]=="ego-k2-v1","unexpected sampler")
        yield dict(utc=x["utc"],stage=model,values=x.get("values"))

def gather(model,capture):
    files=sorted(DEST.glob(model+"-*.jsonl.gz"))
    if not files:return
    sources=manifest(gzip.decompress((DEST/"manifest.json.gz").read_bytes()))
    planned=Counter(v["clip_id"] for v in sources)
    wanted=ids(sources,model)
    data=defaultdict(list)
    known={}
    samples=[]
    live=list(get_samples(model)) if capture else []
    lower=None
    i=0
    for path in files:
        _,s,t=path.name.split(".")[0].split("-")
        require(i+2==2*int(s),"missing responses")
        with gzip.open(path,"rb") as f:
            for line in f:
                row=json.loads(line)
                src=sources[i//2]
                metrics=examine(row,src,wanted[i])
                name=wanted[i].split("/")[0]
                server=None
                for item in row["trials"][-1]["artifacts"]:
                    if item["metadata"]["path"].endswith("/output.json"):
                        server=(json.loads(item["text"])["result"] or {}).get("server")
                start=row["trials"][0]["start"]["utc"]
                end=row["task"]["utc"]
                require(date(start)<=date(end),"negative duration")
                if server:
                    require(re.fullmatch(model+r"-[0-9a-f]{12}",server),"server identity")
                    if server not in known:
                        if capture:capture_server(server)
                        meta=read(DEST/("server-"+server+".json"))
                        require(meta["server"]==server and date(meta["started"])<=date(meta["ready"])<=date(start)
                                and meta["context"]==8192 and meta["slots"]==1 and meta["startup_s"]>0,
                                "wrong startup metadata")
                        known[server]=meta
                data[src["clip_id"]].append((name,metrics,start,end,server))
                i+=1
        require(i==2*int(t),"missing task")
        sample=DEST/("gpu-"+path.name)
        if lower is None:lower=min(date(m["started"]) for m in known.values())
        upper=date(end)
        if capture:
            raw=b"".join(packed(x) for x in live if lower<date(x["utc"])<=upper)
            put(sample,raw,True)
        for line in gzip.decompress(sample.read_bytes()).splitlines():
            x=json.loads(line)
            tstamp=date(x["utc"])
            require(x["stage"]==model and lower<tstamp<=upper and
                    (not samples or samples[-1][0]<tstamp),"out-of-order GPU sample")
            v=None if x["values"] is None else list(map(int,x["values"].split(",")))
            require(v is None or len(v)==3 and v[0]>=0 and 0<=v[1]<=100,"unrecognized GPU data")
            samples.append((tstamp,v))
        lower=upper
    require(samples and known,"no device observations")
    seen=set()
    for clip,group in list(data.items())+[("TOTAL",[entry for rows in data.values() for entry in rows])]:
        begin,finish=group[0][2],group[-1][3]
        a,b=date(begin),date(finish)
        window=[v for t,v in samples if a<=t<=b]
        valid=[v for v in window if v is not None]
        require(valid and len(group)%2==0,"no samples or odd task count")
        util=[v[1] for v in valid]
        servers={v[4] for v in group if v[4]}
        loaded=servers if clip=="TOTAL" else servers-seen
        seen.update(servers)
        metrics=dict(model=model,clip=clip,pairs=len(group)//2,planned=planned.get(clip,len(sources)),
                     first_request_utc=begin,last_record_utc=finish,elapsed_s=round((b-a).total_seconds(),3),
                     servers_seen=len(servers),loads=len(loaded),
                     startup_s=round(sum(known[s]["startup_s"] for s in loaded),3),
                     samples=len(valid),missing_values=len(window)-len(valid),mean_gpu_pct=round(sum(util)/len(util),3),
                     median_gpu_pct=median(util),gpu_below_10_pct=sum(v<10 for v in util),peak_MiB=max(v[0] for v in valid),
                     peak_C=max(v[2] for v in valid))
        for k in ("R0","R1"):
            totals=Counter()
            for name,entry,_,_,_ in group:
                if name==k+"-"+model:totals.update(entry)
            require(totals["calls"]==metrics["pairs"],"pair mismatch")
            fields=("attempts","ok","invalid","truncated","http_error","other","at_max","periodic",
                    "tokens","seconds","decode","cap_seconds")
            totals["other"]=totals["calls"]-sum(totals[v] for v in ("ok","invalid","truncated","http_error"))
            require(totals["other"]>=0 and totals["at_max"]<=totals["calls"],"outcome mismatch")
            if k=="R1":
                require(totals["empty"]+totals["nonempty"]==totals["ok"],"missing graph")
                fields+=("raw_empty","empty","nonempty","edges_without_nodes","blank_label","duplicate_id","unknown_kind")
            for field in fields:
                metrics[k+"_"+field]=round(totals[field],3)
        yield metrics

def table(write=False,capture=False):
    rows=[r for model in ("Q","G") for r in gather(model,capture)]
    if not rows:return
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    p=HERE/"pc-clips.tsv"
    if write:p.write_bytes(out.getvalue().encode())
    require(p.read_bytes()==out.getvalue().encode(),"stale pc-clips.tsv")
    return rows

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capture",action="store_true",help="maintainer: import only up to the last sealed pair")
    args=cli.parse_args()
    for r in table(args.capture,args.capture) or []:
        if r["clip"]=="TOTAL":print(r)
