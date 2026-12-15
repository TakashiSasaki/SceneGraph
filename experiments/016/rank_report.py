"""Paired post-hoc positive probe analysis with separate published absence labels."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import argparse
import requests
import numpy as np
from frames import HERE, digest, lines, load, save
from measure import QUERY,public_truth,ROOT

LABELS="validation-annotations-human-imagelabels.csv"
URL="https://storage.googleapis.com/openimages/v5/"+LABELS
HASH="c2bc8b312ee7ed01ac4c58a62c2432c7f6b83b320874cbb0644e2f51aed3faad"


def negatives(questions):
    data=ROOT/".local/data/openimages"
    file=data/LABELS
    if not file.exists():
        response=requests.get(URL,timeout=90)
        response.raise_for_status()
        file.write_bytes(response.content)
    if digest(file)!=HASH:
        raise ValueError("Open Images verification update")
    with (data/"classes.csv").open(encoding="utf8") as stream:
        vocab=dict(csv.reader(stream))
    ids={(v["segment"].removeprefix("still_"),QUERY[v["text"].removesuffix("はどこ")]):qid
         for qid,v in questions.items()}
    neg={}
    pos=set()
    with file.open(encoding="utf8") as stream:
        for i,r in enumerate(csv.DictReader(stream),2):
            ident=r["ImageID"],vocab.get(r["LabelName"])
            if ident in ids:
                qid=ids[ident]
                if r["Confidence"]=="0":
                    neg[qid]={"image":ident[0],"class":ident[1],"annotation_row":i,"source":r["Source"]}
                elif r["Confidence"]=="1":
                    pos.add(qid)
    if set(neg)&pos:
        raise ValueError("label conflict")
    return neg


def paired(a,b,q):
    if set(a)!=set(b):
        raise ValueError("different question sets")
    gains,lost=[],[]
    groups=defaultdict(list)
    for i in sorted(a):
        if a[i]!=b[i]:
            (gains if b[i] else lost).append(i)
        groups[q[i]["segment"]].append(int(b[i])-int(a[i]))
    rng=np.random.default_rng(20261215)
    x=rng.integers(0,len(groups),(10000,len(groups)))
    totals=np.array([sum(g) for g in groups.values()])[x].sum(axis=1)
    counts=np.array([len(g) for g in groups.values()])[x].sum(axis=1)
    return dict(positive_images=len(groups),delta=(len(gains)-len(lost))/len(a),gains=gains,losses=lost,
               interval95=np.quantile(totals/counts,[.025,.975]).tolist())


def summarize(folder):
    questions={q["query_id"]:q for q in lines(HERE/"queries/public.jsonl")}
    neg=negatives(questions)
    report=load(folder/"evaluation.json")
    scores=defaultdict(dict)
    paths={a["task_id"]:a for a in lines(folder/"artifacts.jsonl") if a["path"].endswith("ranks.jsonl")}
    for a in paths.values():
        file=folder/a["path"]
        if digest(file)!=a["sha256"]:
            raise ValueError("rank artifact changed")
        for row in lines(file):
            for kind,order in row["order"].items():
                key="/".join([row["condition"],row["level"],kind])
                scores[key][row["query_id"]]=order
    matches=defaultdict(dict)
    for r in report["rows"]:
        matches[r["key"]][r["question"]]=r["first_match"]
    summary={}
    vectors=defaultdict(dict)
    for key,metrics in report["summary"].items():
        if len(scores[key])!=len(questions) or set(matches[key])&set(neg):
            raise ValueError("missing ranks or positive/negative overlap")
        for k in (1,3):
            vectors[k][key]={qid:rank is not None and rank<=k for qid,rank in matches[key].items()}
        hits=[q for q in neg if scores[key][q]]
        summary[key]={**metrics,"negative_returned":len(hits),"negative_n":len(neg),"negative_ids":hits,
                      "by_label":dict(Counter(neg[i]["class"] for i in hits))}
    comparisons={}
    for key in sorted(summary):
        level=key.split("/")[1]
        baseline="R2-D/"+level+"/lexical"
        comparisons[key]={str(k):paired(vectors[k][baseline],vectors[k][key],questions) for k in (1,3)}
    return dict(run=folder.name,config_sha256=report["config_sha256"],script=digest(Path(__file__)),
                annotations=dict(url=URL,sha256=HASH,reference="https://storage.googleapis.com/openimages/web/download_v6.html"),
                negatives=neg,summary=summary,paired_vs_D_lexical=comparisons,
                scope="Exploratory single-image target position, not independent location accuracy. Published absence labels, not review of our predictions.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("out",type=Path)
    a=p.parse_args()
    data=summarize(HERE/"runs"/a.name)
    if a.out.exists():
        if load(a.out)!=data:
            raise ValueError("changed report")
        print("reproduced")
    else:
        save(a.out,data)
    for key,r in data["summary"].items():
        if "/I2/" in key and not key.startswith(("R2-cap","R2-geo")):
            print(key,r["top1"],r["top3"],r["negative_returned"],r["negative_n"],r["by_label"])
