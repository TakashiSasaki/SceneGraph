"""Describe every changed where-answer against the uncompressed control, including box overlap."""
import argparse
from collections import Counter
from pathlib import Path
import photo_check as pc


def changes(answers, graphs):
    for variant,case in answers.items():
        if variant.endswith("/raw"):
            continue
        job,policy=variant.rsplit("/",1)
        source=answers[job+"/raw"]
        def response(x):
            row,=[a for a in x["answers"] if "full" in a]
            return row
        old,new=map(response,(source,case))
        pc.require(old["id"]==new["id"],"different query")
        fields=("full","guide","found","stable_full")
        def state(c,x):
            return dict(full=int(x["full"]),guide=int(x["guide"]),found=int(x["found"]),
                        stable_full=int(c["counts"]["stable_full"]))
        before,after=state(source,old),state(case,new)
        if before==after:
            continue
        g=graphs[job]
        nodes={n["id"]:n for n in g["nodes"]}
        row=dict(task=job,policy=policy,image=g["id"],question=old["id"])
        for field in fields:
            row[field+"_change"]=after[field]-before[field]
        for label,x in (("old",old),("new",new)):
            row[label+"_status"]=x["status"]
            row[label+"_path"]=",".join(x["reported"]) or "-"
            row[label+"_relations"]=",".join(x["relations"]) or "-"
        for k,which in enumerate(("child","parent")):
            a,b=[nodes[x["reported"][k]] if k<len(x["reported"]) else None for x in (old,new)]
            row[which+"_old"]=a["label"] if a else "-"
            row[which+"_new"]=b["label"] if b else "-"
            row[which+"_same"]=int(bool(a and b and a["id"]==b["id"]))
            row[which+"_iou"]=round(pc.metric.iou(a["bbox"],b["bbox"]),7) if a and b else "-"
        yield row


def run(save):
    proof=pc.read(pc.HERE/"proof.json")
    pc.require(proof["source"]==pc.sha(pc.HERE/"generation.json") and
               all(pc.sha(pc.HERE/k)==v for k,v in proof["hashes"].items()), "changed cases")
    pc.design()
    answers={r["task"]:r for r in pc.c.unpack(pc.HERE/"cases.jsonl.gz")}
    graphs={r["condition"]+"/"+r["id"]:r for r in pc.c.unpack(pc.e.RESULT)}
    pc.require(len(answers)==13824 and len(graphs)==3456, "input coverage")
    table=list(changes(answers,graphs))
    result=pc.c.as_tsv(table)
    pc.freeze(pc.HERE/"changes.tsv",result,save)
    audit=dict(cases=pc.sha(pc.HERE/"proof.json"),code=pc.sha(Path(__file__)),rows=len(table),
               table=pc.digest(result))
    pc.freeze(pc.HERE/"changes.json",pc.packed(audit)+b"\n",save)
    print(audit, Counter((x["image"],x["parent_old"],x["parent_new"],x["parent_iou"])
          for x in table if x["policy"]=="types" and x["full_change"]==1))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
