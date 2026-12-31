"""Pair fresh K2/K4 stage calls by task, never by processing order. No generation."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import re
import zipfile

from capture import RECORDS,read,sha,require,put
from stage_archive import process

HEX=re.compile(r"[a-f0-9]{64}")
VALUES=("input","payload","text","finish","tokens","outcome","http_response")


def runs(n):
    out={}
    for prefix in ("sg018-","sg021-"):
        for f in sorted(RECORDS.glob(prefix+"*/stage-%04d.json"%n)):
            if not f.with_name("archive-%04d.json"%n).is_file():continue
            x=read(f)
            require(x["number"]==n and x["run_exit"]==x["verify_exit"]==0,"unverified stage")
            out[f.parent.name]=x
    return out


def pick(n,rid=None):
    history=runs(n)
    if rid is None:
        rid,=[k for k,r in history.items() if r["audit"]["all_complete"]]
    job=history[rid]
    servers={}
    for k,r in history.items():
        require(r["args"]==job["args"] and r["order"]==job["order"] and r["server_folder"] not in servers,
                "ambiguous source server")
        servers[r["server_folder"]]=k
    return rid,job,servers


def path_for(rid,n):
    return RECORDS/rid/f"repeat-{n:04d}.tsv.gz"


def frame_ids(rid,n):
    with gzip.open(RECORDS/rid/f"graphs-{n:04d}.jsonl.gz","rt",encoding="utf8") as f:
        rows={}
        for g in map(json.loads,f):
            key=g["id"],g["condition"]
            require(key not in rows,"duplicate frame")
            rows[key]=g["frame_id"],g["sha256"],g["t_ms"]
    return rows


def select(base,shuffle,k2=None,k4=None):
    left=pick(base,k2)
    right=pick(shuffle,k4)
    ds,clip,part,model=left[1]["args"]
    require(part=="k2" and right[1]["args"]==[ds,clip,"shuffle",model] and left[1]["audit"]["all_complete"],
            "different registered arms")
    old=frame_ids(left[0],base)
    new=frame_ids(right[0],shuffle)
    require(new and all(old.get(k)==v for k,v in new.items()),"different source images")
    if right[1]["audit"]["all_complete"]:require(old==new,"unpaired complete set")
    return left,right


def calls(rid,n):
    result={}
    with gzip.open(RECORDS/rid/f"calls-{n:04d}.tsv.gz","rt",encoding="utf8") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            key=r["frame"],r["stage"],r["task"],r["number"]
            require(key not in result,"duplicate attempt ordinal")
            result[key]=r
    return result


def fingerprints(z,call,servers):
    a=call["attempt"]
    require(re.fullmatch("[0-9a-f]{32}",a),"attempt identity")
    prefix="raw/"+a[:2]+"/"+a+"/"
    request=z.read(prefix+"input.json")
    answer=json.loads(z.read(prefix+"output.json"))
    data=answer["result"] or {}
    require(answer["request_sha256"]==call["request_sha256"] and answer["outcome"]==call["outcome"] and
            call["response_sha256"]==data.get("response_sha256","-"),"different response")
    text_hash=None
    response=data.get("response_sha256")
    if response:
        raw=z.read(prefix+"response.bin")
        require(sha(raw)==response,"different HTTP bytes")
        if "text" in data:
            content=json.loads(raw)["choices"][0]["message"]["content"]
            require(content==data["text"],"different message text")
            text_hash=sha(content.encode("utf8"))
    return dict(run=servers.get(call["server"],"-"),attempt=a,input=sha(request),
                payload=data.get("payload_sha256"),text=text_hash,finish=data.get("finish_reason"),
                tokens=(data.get("usage") or {}).get("completion_tokens"),
                outcome=answer["outcome"],http_response=response)


def pair(key,left,right):
    x=dict(zip(("frame","stage","task","ordinal"),key))
    x["present"]="both" if left and right else "k2" if left else "k4"
    for tag,r in (("k2",left),("k4",right)):
        for name in ("run","attempt",*VALUES):
            value=r.get(name) if r else None
            x[tag+"_"+name]=str(value) if value is not None else "-"
    for k in VALUES:
        a,b=x["k2_"+k],x["k4_"+k]
        x["same_"+k]="-" if "-" in (a,b) else str(int(a==b))
    return x


def tsv(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=rows[0],delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def check(detail,inputs,servers):
    rows=list(csv.DictReader(io.StringIO(detail.decode()),delimiter="\t"))
    expected=set(inputs[0])|set(inputs[1])
    for row in rows:
        key=tuple(row[k] for k in ("frame","stage","task","ordinal"))
        require(key in expected,"duplicate or foreign task")
        expected.remove(key)
        values=[]
        for tag,table,origins in zip(("k2","k4"),inputs,servers,strict=True):
            call=table.get(key)
            if not call:
                values.append(None)
                continue
            item={k:row[tag+"_"+k] for k in ("run","attempt",*VALUES)}
            require(item["attempt"]==call["attempt"] and item["run"]==origins.get(call["server"],"-")
                    and item["outcome"]==call["outcome"] and item["tokens"]==(call["generated_tokens"] or "-")
                    and item["finish"]==call["finish"] and item["http_response"]==call["response_sha256"]
                    and HEX.fullmatch(item["input"]) and all(item[k]=="-" or HEX.fullmatch(item[k])
                        for k in ("payload","text","http_response")),"changed provenance")
            values.append(item)
        require(row==pair(key,*values),"different agreement indicator")
    require(not expected,"unrecorded tasks")
    return rows


def summarize(rows):
    counts=Counter(r["present"] for r in rows)
    for k in VALUES:
        counts[k+"_compared"]=sum(r["same_"+k]!="-" for r in rows)
        counts[k+"_same"]=sum(r["same_"+k]=="1" for r in rows)
    return dict(counts)


def compare(base,shuffle,offline=False,write=False,k2=None,k4=None,cache=None):
    sources=select(base,shuffle,k2,k4)
    require(not write or all(v[1]["audit"]["all_complete"] for v in sources),"no partial publication")
    indices=[]
    hashes=[]
    for n,(rid,_,servers) in zip((base,shuffle),sources,strict=True):
        entries=calls(rid,n)
        indices.append(entries)
        path=process(rid,n,cache,offline)
        with zipfile.ZipFile(path) as z:
            hashes.append({key:fingerprints(z,x,servers) for key,x in entries.items()})
    old,new=hashes
    records=tsv([pair(k,old.get(k),new.get(k)) for k in sorted(set(old)|set(new))])
    rows=check(records,indices,[v[2] for v in sources])
    dest=path_for(sources[1][0],shuffle)
    if write:put(dest,records,True)
    if dest.exists():require(gzip.decompress(dest.read_bytes())==records,"published table differs")
    print(base,shuffle,summarize(rows))
    return rows


def verify():
    for f in RECORDS.glob("sg*/repeat-????.tsv.gz"):
        n=int(f.name[7:11])
        ds,clip,part,model=read(f.with_name(f"stage-{n:04d}.json"))["args"]
        require(part=="shuffle","not a repeated run")
        from stage_assess import inventory
        _,r=inventory()[ds,clip,"k2",model]
        base=r["number"]
        x,y=select(base,n)
        require(f.parent.name==y[0],"wrong repeat source")
        check(gzip.decompress(f.read_bytes()),[calls(x[0],base),calls(y[0],n)],[x[2],y[2]])


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base",type=int)
    cli.add_argument("shuffle",type=int)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--k2-run")
    cli.add_argument("--k4-run",help="specific completed or in-progress archive for a provisional comparison")
    cli.add_argument("--cache",type=Path)
    a=cli.parse_args()
    compare(a.base,a.shuffle,a.offline,a.record,a.k2_run,a.k4_run,a.cache)
