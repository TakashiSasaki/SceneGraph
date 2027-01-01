"""Separate repeated full-image requests from actual changes of crop in the paired K2 sample."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import re
import zipfile

from matched_limits import HERE, RECORDS, SNAPSHOT, render, read_rows, inputs, paired, process, require
from stage_repeat import fingerprints

DETAIL=HERE/"matched-requests.tsv"
SUMMARY=HERE/"matched-request-counts.tsv"
HEX=re.compile("[a-f0-9]{64}")


def keys():
    for ds,models in SNAPSHOT.items():
        sources={m:inputs(RECORDS/rid,n,m) for m,(n,rid) in models.items()}
        confirmed=defaultdict(set)
        for r in paired(sources):confirmed[r["model"]].add(r["frame"])
        for model,(n,rid) in models.items():
            selected=[]
            for frame in sorted(confirmed[model]):
                group=defaultdict(dict)
                _,calls=sources[model][frame]
                for c in calls:
                    if not c["task"].startswith("r1-"):continue
                    side,stage,block,f=c["task"].split("/")
                    require(c["number"]=="1" and side in ("r1-global","r1-local") and f==frame
                            and stage==c["stage"] and stage in ("relationships","review"),"different view task")
                    require(side not in group[stage,block],"duplicate view")
                    group[stage,block][side]=c
                require(group,"no graph request in this snapshot")
                for (stage,block),arms in sorted(group.items()):
                    meta=dict(dataset=ds,run=rid,number=n,model=model,frame=frame,stage=stage,block=block)
                    selected.append((meta,arms.get("r1-global"),arms.get("r1-local")))
            yield rid,n,selected


def extract(offline):
    rows=[]
    for rid,n,selected in keys():
        path=process(rid,n,offline=offline)
        with zipfile.ZipFile(path) as z:
            def view(c):
                a=c["attempt"]
                p=f"raw/{a[:2]}/{a}/"
                spec=json.loads(z.read(p+"input.json"))
                digest=fingerprints(z,c,{})
                return spec,digest
            for meta,glob,local in selected:
                row=dict(meta)
                for name,c in (("global",glob),("local",local)):
                    row[name+"_attempt"]=c["attempt"] if c else "-"
                    if c:
                        s,r=view(c)
                        row[name+"_rect"]=",".join(map(str,s["rect"]))
                        row[name+"_image"]=s["image_sha256"]
                        row[name+"_prompt"]=hashlib.sha256(s["prompt"].encode()).hexdigest()
                        row[name+"_text"]=r["text"] or "-"
                    else:
                        for key in ("rect","image","prompt","text"):row[name+"_"+key]="-"
                rows.append(row)
    return rows


def category(row,g,l):
    for name,c in (("global",g),("local",l)):
        k=name+"_"
        require(row[k+"attempt"]==(c["attempt"] if c else "-"),"view attempt")
        if c:
            require(HEX.fullmatch(row[k+"image"]) and HEX.fullmatch(row[k+"prompt"])
                    and re.fullmatch(r"\d+,\d+,\d+,\d+",row[k+"rect"])
                    and (row[k+"text"]=="-" or HEX.fullmatch(row[k+"text"])),"view hash or rectangle")
        else:
            require(all(row[k+v]=="-" for v in ("rect","image","prompt","text")),"unexpected extra view")
    if not (g and l):return "global_only" if g else "local_only"
    def same(field):return row["global_"+field]==row["local_"+field]
    require(g["attempt"]!=l["attempt"] and
            (g["request_sha256"]==l["request_sha256"])==(same("image") and same("prompt") and same("rect")),
            "view request identity")
    if not same("rect"):
        require(not same("image"),"different crop with same image in snapshot")
        return "different_crop"
    require(same("image"),"different image with same rectangle")
    if not same("prompt"):
        require(row["stage"]=="review","unexpected first-pass prompt difference")
        return "different_prompt"
    return "same_input"


def summarize(rows):
    groups=[]
    it=iter(rows)
    for rid,n,selected in keys():
        count=Counter()
        by_frame=defaultdict(set)
        elapsed=0.
        for meta,g,l in selected:
            r=next(it,None)
            require(r and all(str(r[k])==str(v) for k,v in meta.items()),"unmatched frame or stage")
            what=category(r,g,l)
            count[what]+=1
            by_frame[meta["frame"]].add(what)
            if what=="same_input":
                count["text_equal"]+=r["global_text"]!="-" and r["global_text"]==r["local_text"]
                count["both_invalid"]+=g["outcome"]==l["outcome"]=="invalid"
                elapsed+=float(l["duration_s"])
        totals=dict(groups=len(selected),pairs=count["different_crop"]+count["different_prompt"]+count["same_input"],
                    global_only=count["global_only"],local_only=count["local_only"],
                    different_crop=count["different_crop"],different_prompt=count["different_prompt"],
                    same_input=count["same_input"],same_input_text_equal=count["text_equal"],
                    same_input_both_invalid=count["both_invalid"],same_input_local_s=round(elapsed,4))
        groups.append(dict(dataset=meta["dataset"],number=n,run=rid,model=meta["model"],frames=len(by_frame),
                           frames_all_same=sum(x=={"same_input"} for x in by_frame.values()),
                           frames_with_crop=sum("different_crop" in x for x in by_frame.values()),**totals))
    require(next(it,None) is None,"unexpected extra pair")
    return groups


def check(data,write=False):
    result=summarize(read_rows(data))
    for path,expected in ((DETAIL,data),(SUMMARY,render(result))):
        if write and not path.exists():
            with path.open("xb") as f:f.write(expected)
        require(path.read_bytes()==expected,"different matched view evidence")
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--git",action="store_true",help="verify the Git comparison and recount, without raw files")
    cli.add_argument("--offline",action="store_true",help="read previously downloaded archives")
    cli.add_argument("--write",action="store_true",help="only create tables if missing")
    a=cli.parse_args()
    require(not a.git or not (a.write or a.offline),"choose raw or Git")
    counts=check(DETAIL.read_bytes() if a.git else render(extract(a.offline)),a.write)
    print(render(counts).decode(),end="")
