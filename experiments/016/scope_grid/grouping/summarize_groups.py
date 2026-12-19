"""Aggregate only fully rechecked blocks. Count shared inputs once per layout."""
import argparse
from collections import Counter,defaultdict
import csv
from io import StringIO
from pathlib import Path
from register_groups import HERE,PLAN,publish,s,require,arrange,plan
from evaluate_groups import baseline
from grid_pairs import tsv,decode

COLS=("calls main helpers n box_both box_shown box_any box_gain box_loss "
      "typed_both typed_shown typed_any typed_gain typed_loss").split()


def audit(block):
    folder=HERE/"reports"/block
    proof=s.read(folder/"proof.json")
    require(proof["block"]==block and proof["design"]==s.sha(PLAN)
            and proof["inputs"]==baseline(block)[2],"source changed")
    for name in ("cases.jsonl.gz","summary.tsv","groups.jsonl.gz"):
        require(s.sha(folder/name)==proof["hashes"][name],"changed "+name)
    def key(row):
        return row["run"],row["mode"],row["order"],row["extra"]
    calls=defaultdict(Counter)
    for r in decode((folder/"groups.jsonl.gz").read_bytes()):
        calls[key(r)].update(calls=len(r["groups"]),main=sum(len(g) for g,a in r["groups"]),
                             helpers=sum(len(a) for g,a in r["groups"]),photos=1)
    values=defaultdict(Counter)
    seen=set()
    for r in decode((folder/"cases.jsonl.gz").read_bytes()):
        unique=(key(r),r["image"],r["child"])
        require(unique not in seen,"duplicate reference")
        seen.add(unique)
        for cat in ("all",r["group"]):
            sums=values[(*key(r),cat)]
            sums.update(r["counts"])
            sums["n"]+=1
    require(len(values)==120 and len(seen)==1980 and len(calls)==30,"incomplete block")
    parsed=list(csv.DictReader(StringIO((folder/"summary.tsv").read_text("utf8")),delimiter="\t"))
    for r in parsed:
        k=r["run_id"],r["mode"],r["order"],r["extra"]
        v=values[(*k,r["group"])]
        ref=calls[k[:2]+("registered","same")]
        require(calls[k]["photos"]==6 and calls[k]["calls"]==ref["calls"] and calls[k]["main"]==ref["main"]
                and (r["extra"]!="same" or calls[k]["helpers"]<=ref["helpers"]),"changed budget")
        for stem in ("box","typed"):
            base=values[(*k[:2],"registered","same",r["group"])]
            require(v[stem+"_both"]==base[stem+"_both"] and
                    v[stem]-base[stem]==v[stem+"_gain"]-v[stem+"_loss"],"unpaired score")
        require(all(int(r[name])==calls[k].get(name,v[name.removesuffix("_shown")]) for name in COLS),
                "case counts disagree")
    require(len(parsed)==len({(r["mode"],r["box"],r["order"],r["extra"],r["group"]) for r in parsed})==120,
            "missing rows")
    return parsed,s.sha(folder/"proof.json")


def combine(model,n,save=False):
    plan()
    groups=defaultdict(Counter)
    inputs={}
    for i in range(n):
        name=f"{model}-t{i//3}-d{i%3}"
        rows,inputs[name]=audit(name)
        for row in rows:
            family="solo" if row["mode"]=="r1" else row["box"]
            groups[family,row["group"],row["order"],row["extra"]].update({k:int(row[k]) for k in COLS})
    output=[]
    for (family,cat,order,extra),counts in groups.items():
        require(counts["n"]==n*dict(all=66,item=20,box=40,other=6)[cat],"denominator")
        output.append(dict(model=model,blocks=n,family=family,group=cat,order=order,extra=extra,**counts))
    require(len(output)==120,"missing variants")
    p=HERE/"summary"/f"{model}-{n:02d}"
    data=tsv(output)
    publish(p/"summary.tsv",data,save)
    proof=dict(inputs=inputs,code=s.sha(Path(__file__)),summary=s.digest(data))
    publish(p/"proof.json",s.packed(proof)+b"\n",save)
    print(model,n,len(output),s.digest(proof))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("model",choices=["Q","G"])
    cli.add_argument("blocks",type=int,choices=range(1,7))
    cli.add_argument("--save",action="store_true")
    a=cli.parse_args()
    combine(a.model,a.blocks,a.save)
