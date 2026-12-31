"""Build paired frame outcomes for all completed intervals of the 021 jobs, including 018 parents."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import sys

import make
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
from capture import RECORDS, read, require

STATES=("both_ok","global_only","local_only","neither_ok")


def pairs(rows,model):
    conditions={f"R1-{model}-staged-{mode}":mode for mode in ("global","local")}
    frames=defaultdict(dict)
    for g in rows:
        slot=frames[g["id"]]
        require(g["condition"] in conditions and g["task_id"]==g["condition"]+"/"+g["id"],"graph identity")
        mode=conditions[g["condition"]]
        require(mode not in slot and g["outcome"] in {"ok","incomplete"},"duplicate or unknown outcome")
        slot[mode]=g["outcome"]
    done={}
    for ident,outcomes in frames.items():
        if len(outcomes)!=2:continue
        index=2*int(outcomes["global"]!="ok")+int(outcomes["local"]!="ok")
        done[ident]=STATES[index]
    require(len(frames)-len(done)<=1,"multiple partial images")
    return done


def interval(t,prior):
    rid=t["run"]
    n=int(t["number"])
    p=RECORDS/rid
    s=read(p/f"stage-{n:04d}.json")
    a=s["archive"]
    with gzip.open(p/f"graphs-{n:04d}.jsonl.gz","rb") as f:graphs=list(map(json.loads,f))
    with gzip.open(p/f"calls-{n:04d}.tsv.gz","rt",encoding="utf8") as f:
        calls=Counter(row["frame"] for row in csv.DictReader(f,delimiter="\t"))
    completed=pairs(graphs,t["model"])
    require(len(completed)==s["status"]["finished_frames"] and
            len(graphs)==s["audit"]["records"]==int(t["records_to_date"]) and
            sum(r["outcome"]=="ok" for r in graphs)==int(t["ok_to_date"]),"wrong cumulative counts")
    old,archive,count=prior.get(n,({},None,0))
    require(all(completed.get(k)==v for k,v in old.items()) and s.get("continued_from")==archive
            and sum(calls.values())==count+int(t["new_calls"]),"discontinuous history")
    first=Counter(v for k,v in completed.items() if k not in old)
    total=Counter(completed.values())
    require(sum(first.values())==int(t["new_frame_pairs"]),"frame delta")
    tail=set(calls)-completed.keys()
    require(len(tail)<=1 and not (tail and s["audit"]["all_complete"]),"unfinished frame")
    frame=next(iter(tail),"-")
    prior[n]=completed,a["sha256"],sum(calls.values())
    return dict(number=n,run=rid,platform="Colab" if rid.startswith("sg021-") else "Kaggle",
                model=t["model"],part=s["args"][2],planned=int(t["planned_frames"]),
                added=int(t["new_frame_pairs"]),**{"new_"+k:first[k] for k in STATES},
                sealed=len(completed),**{k:total[k] for k in STATES},
                calls=sum(calls.values()),partial_frame=frame,calls_in_partial=calls[frame],
                partial_graphs=len(graphs)-2*len(completed),
                archive_url="https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-"+rid[2:]+"/"+a["name"])


def table(write=False):
    with (HERE.parent/"018/stage-times.tsv").open(encoding="utf8") as f:
        stages=[t for t in csv.DictReader(f,delimiter="\t") if int(t["number"]) in make.SCHEDULE]
    prior={}
    rows=[interval(t,prior) for t in sorted(stages,key=lambda t:(int(t["number"]),t["started"]))]
    require(set(prior)==set(make.SCHEDULE),"missing history")
    buf=io.StringIO()
    writer=csv.DictWriter(buf,list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    dest=HERE/"continuations.tsv"
    data=buf.getvalue().encode()
    if write:dest.write_bytes(data)
    require(dest.read_bytes()==data,"stale paired outcomes")
    return rows


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    latest={r["number"]:r for r in table(cli.parse_args().write)}
    for n,r in latest.items():
        print(n,r["run"],r["sealed"],"/",r["planned"],{k:r[k] for k in STATES},r["calls_in_partial"])
