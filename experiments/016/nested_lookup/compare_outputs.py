"""Expand audited search results into paired, per-photo input and retrieval evidence."""
from collections import Counter
import argparse
import csv
import gzip
from hashlib import sha256
import io
import json
import rank


def build():
    rank.run("all","score",False)
    folder=rank.HERE/"reports/all-v1"
    run=rank.MEDIA/"runs"/rank.nested_run.NAME
    t={o["task_id"]:o for o in rank.stream_rows(run/"tasks.jsonl")}
    a={o["artifact_id"]:o for o in rank.stream_rows(run/"artifacts.jsonl")}
    def load(name):
        with gzip.open(folder/(name+".jsonl.gz"),"rt",encoding="utf-8") as file:
            return list(map(json.loads,file))
    methods=rank.base.CONDITIONS
    obs=load("observations")
    readings={}
    for o in obs:
        task=t[o["task_id"]]
        source=task.get("response_artifact_id")
        result={}
        if source:
            art=a[source]
            raw=(run/art["path"]).read_bytes()
            rank.require(art["sha256"]==sha256(raw).hexdigest(),"changed response")
            result=json.loads(raw)["result"]
        else:
            rank.require(o["outcome"]=="upstream_failed","no response ID")
        bad_nodes=result.get("data",{}).get("nodes",[]) if o["outcome"]=="invalid" else []
        readings[o["task_id"]]=dict(task=o["task_id"],state=o["outcome"],
           blank_labels=sum(not n["label"].strip() for n in bad_nodes),
           repeated_ids=len(bad_nodes)-len({n["id"] for n in bad_nodes}),
           parents=",".join(task["parent_task_ids"]),source=a[source]["path"] if source else "",
           payload=result.get("payload_sha256",""),tokens=result.get("usage",{}).get("completion_tokens",""),
           issue=str(result.get("error","")),generated=rank.digest(result["text"]) if "text" in result else "",
           nodes=len(o["nodes"]),edges=len(o["edges"]),
           graph=rank.digest([o["nodes"],o["edges"]]) if o["outcome"]=="ok" and not o["condition"].startswith("R0") else "")
    rank.require(len(readings)==len(obs)==480,"coverage")
    combos=[]
    for f in rank.nested_run.checked():
        for m in "QG":
            for left,right in (("R1","R3"),("R3","R4"),("R6-noD","R6-withD"),
                               ("R4","R6-withD"),("R1","R6-noD")):
                x,y=[readings[f"{k}-{m}/"+f["id"]] for k in (left,right)]
                same={k:(int(x[k]==y[k]) if x[k] and y[k] else "") for k in ("payload","generated","graph")}
                combos.append(dict(frame=f["id"],model=m,base=left,other=right,
                     base_state=x["state"],other_state=y["state"],base_nodes=x["nodes"],other_nodes=y["nodes"],**same))
    summary=json.loads((folder/"summary.json").read_bytes())
    cases=load("cases")
    totals=[]
    for key in methods:
        rows=[r for r in readings.values() if r["task"].split("/")[0]==key]
        states=Counter(r["state"] for r in rows)
        rank.require(states==summary["outcomes"][key] and len(rows)==30,"method outcomes")
        for rule in rank.POLICIES:
            for status in ("visible","parent_only","unknown"):
                group=f"library/{key}/{rule}/text/{status}"
                hits=summary["metrics"][group]
                sub=[s for s in cases if s["group"]==group]
                rank.require(len(sub)==hits["n"] and all(sum(s["flags"][k] for s in sub)==n
                             for k,n in hits.items()),"wrong case counts")
                totals.append(dict(method=key,rule=rule,status=status,ok=states["ok"],
                    with_nodes=sum(bool(r["nodes"]) for r in rows),nodes=sum(r["nodes"] for r in rows),
                    edges=sum(r["edges"] for r in rows),truncated=states["truncated"],invalid=states["invalid"],
                    upstream=states["upstream_failed"],**{k:hits.get(k,"") for k in
                    ("n","returned","top1","top3","tied","best_tie","all_tied_relevant")},
                    any_rank="" if status=="unknown" else sum(s["rank"] is not None for s in sub)))
    return {"outputs":list(readings.values()),"pairs":combos,"retrieval":totals}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--save",action="store_true")
    save=cli.parse_args().save
    for name,items in build().items():
        data=io.StringIO()
        writer=csv.DictWriter(data,list(items[0]),delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(items)
        out=rank.HERE/"reports/all-v1"/(name+".tsv")
        raw=data.getvalue().encode("utf-8")
        if save and not out.exists():
            with out.open("xb") as f:
                f.write(raw)
        rank.require(out.read_bytes()==raw,"changed output "+name)
        print(name,len(items),sha256(raw).hexdigest())
