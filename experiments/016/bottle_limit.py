"""Repeat the 328 paired requests changing only the output limit. Keep both runs immutable."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
from unittest.mock import patch
import bottle_check as b
import bottle_report as score
from bottle_check import HERE,require,sha,read,stream_rows,packed,write,digest
from render_search import stored

SHORT="bottle-check-v1"
LONG="bottle-check-512-v1"
BASE=HERE/"runs"/SHORT
DEST=HERE/"runs"/LONG
short_request=b.request
short_config=b.config


def request(*args):
    req=short_request(*args)
    require(req["settings"]["max_tokens"]==64,"different reference allowance")
    req["settings"]["max_tokens"]=512
    return req


def configuration():
    result=short_config()
    old=read(BASE/"manifest.json")
    require(old["config"]==result and digest(result)==old["config_sha256"],"changed source")
    result.update(control=old["config_sha256"],allowance=512,reference=SHORT)
    result["code"][Path(__file__).name]=sha(Path(__file__))
    result["code"]["bottle_report.py"]=sha(HERE/"bottle_report.py")
    return result


def selected(folder):
    data=read(HERE/"measurements"/(folder.name+".json"))
    require(data["sha256"]==read(folder/"manifest.json")["config_sha256"] and
            data["scorer"]==sha(HERE/"bottle_report.py"),"scorer or manifest differs")
    for k in data["details"]:
        a=k["versions"][-1]
        aid=a["attempt"]
        path=folder/"raw"/aid[:2]/aid
        req=read(path/"input.json")
        resp=read(path/"response.bin")
        item=resp["choices"][0]
        yield k["task"],dict(attempt=aid,status=a["status"],answer=a["answer"],decision=a["decision"],
                 duration=a["seconds"],limit=req["settings"].pop("max_tokens"),inputs=digest(req),
                 finished=item["finish_reason"],blank=not (item["message"].get("content") or "").strip(),
                 tokens=resp["usage"]["completion_tokens"],evidence=sha(path/"response.bin"))


def compare():
    a=dict(selected(BASE))
    bmap=dict(selected(DEST))
    require(len(a)==328 and a.keys()==bmap.keys(),"unpaired runs")
    totals=defaultdict(Counter)
    changes=[]
    for k in a:
        left,right=a[k],bmap[k]
        require(left["limit"]==64 and right["limit"]==512 and left["inputs"]==right["inputs"],
                "different image, prompt, schema or settings")
        changes.append(dict(task=k,before=left,after=right))
        for group in [k[0],k.split("/")[0]]:
            t=totals[group]
            t["n"]+=1
            for prefix,value in [("old",left),("new",right)]:
                t[prefix+"_"+value["status"]]+=1
                t[prefix+"_"+value["decision"]]+=1
                t[prefix+"_empty"]+=int(value["blank"])
                t[prefix+"_tokens"]+=value["tokens"]
            if left["status"]==right["status"]=="ok":
                t["both_ok"]+=1
                t["different_answer"]+=int(left["answer"]!=right["answer"])
            elif left["status"]=="truncated" and right["status"]=="ok":
                t["recovered"]+=1
                t["recovered_"+right["decision"]]+=1
    report=dict(before=SHORT,after=LONG,program=sha(Path(__file__)),counts=totals,paired=changes)
    stored(HERE/"measurements/bottle-limit-v1.json",packed(report)+b"\n")
    for m in "QG":
        print(m,dict(totals[m]))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["prepare","run","score"])
    args=p.parse_args()
    if args.action=="score":
        score.replay(BASE,True)
    with patch.object(b,"request",request),patch.object(b,"config",configuration):
        if args.action in {"prepare","run"}:
            DEST.mkdir(parents=True,exist_ok=True)
            b.run(DEST,["prepare"] if args.action=="prepare" else ["Q","G"])
        else:
            require(read(DEST/"manifest.json")["config"]==configuration(),"changed protocol")
            score.replay(DEST,True)
            compare()
