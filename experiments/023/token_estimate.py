"""Estimate prefix token counts by re-encoding visible text, never by assuming chars= tokens."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess

import replay as source
from replay import HERE, RECORDS, put, read, require, sha, table, tsv, quant

BINARY_VERSION=b"d7e1e799b"


def encode(binary,model,texts):
    info=subprocess.run([str(binary),"--version"],capture_output=True,check=True,timeout=20)
    require(BINARY_VERSION in info.stderr+info.stdout,"use the recorded tokenizer revision")
    with model.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    pin=read(RECORDS/source.K1/"pins.json")["models/gemma-4-E4B-it-Q4_K_M.gguf"]
    require(actual==pin,"different Gemma weights")
    require(all("<eos>" not in t and "\0" not in t and t for t in texts),"delimiter collision")
    cmd=[str(binary),"-m",str(model),"--ids","--no-bos","--stdin","--offline","-ngl","0","-t","1"]
    def tokenize(items):
        payload="<eos>"+"<eos>".join(items)+"<eos>"
        result=subprocess.run(cmd,input=payload.encode("utf8"),capture_output=True,check=True,timeout=120)
        ids=json.loads(result.stdout)
        require(ids[0]==ids[-1]==1 and ids.count(1)==len(items)+1,"expected Gemma EOS separators")
        cuts=[i for i,t in enumerate(ids) if t==1]
        return [j-i-1 for i,j in zip(cuts,cuts[1:])]
    lengths=tokenize(texts)
    for i in [0,len(texts)//2,len(texts)-1]:
        require(tokenize([texts[i]])==[lengths[i]],"batch boundary")
    return lengths


def approximate(binary,model,download):
    labels=table(gzip.decompress((HERE/"labels.tsv.gz").read_bytes()))
    rows=[]
    texts=[]
    for tag,r,raw in source.inputs(download):
        if tag!="G-main":break
        if not int(r["repeat_period_at_limit"]):continue
        text=json.loads(raw)["choices"][0]["message"]["content"]
        label,=[x for x in labels[:1177] if x["attempt"]==r["attempt"]]
        require(sha(raw)==r["response_sha256"] and len(text)==int(label["chars"]),
                "response")
        require(int(r["generated_tokens"])==4096,"coverage")
        row=dict(attempt=r["attempt"],recorded=4096)
        for key,at in [("full",len(text)),("warn",int(label["at512"])),("strong",int(label["at3072"]))]:
            row[key]=len(texts) if at else -1
            if at:texts.append(text[:at])
        rows.append(row)
    require(len(rows)==320,"target subset")
    lengths=encode(binary,model,texts)
    for row in rows:
        for key in ("full","warn","strong"):
            row[key]=lengths[row[key]] if row[key]>=0 else 0
    return tsv(rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer",type=Path)
    parser.add_argument("--model",type=Path)
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    path=HERE/"token-estimates.tsv"
    if args.tokenizer and args.model:
        raw=approximate(args.tokenizer,args.model,args.download)
        if args.write:put(path,raw)
        require(raw==path.read_bytes(),"token estimate mismatch")
    else:require(not (args.write or args.model or args.tokenizer or args.download),"specify both paths")
    data=table(path.read_bytes())
    require(len(data)==len({r["attempt"] for r in data})==320,"sample coverage")
    for key in ("full","warn","strong"):
        vals=[int(r[key]) for r in data if int(r[key])]
        print(key,len(vals),"median",median(vals),"p90",quant(vals,90),"min",min(vals),"max",max(vals))
    delta=[int(r["full"])-int(r["recorded"]) for r in data]
    print("full minus recorded",Counter(delta).most_common(8),"max absolute",max(map(abs,delta)))
