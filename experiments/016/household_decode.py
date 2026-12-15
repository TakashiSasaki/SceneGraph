"""Recover text cutoffs omitted by the single-entry export, on the CPU with the original processor."""
import argparse
from importlib.metadata import version
from types import SimpleNamespace
from collections import Counter,defaultdict
from household_run import sources as frames
from pathlib import Path
from unittest.mock import patch
import numpy as np
import household_phrase as trial
from household_phrase import HERE, DEST, require, sha, packed, preserve, read, digest, stages
from detector import WEIGHTS
import torch
from transformers import AutoProcessor

original=stages.read_group


def decode(proc,path,out,qi):
    if out["query"].count(".")>1:
        return original(path,out,qi),None
    require(sha(path)==out["raw_sha256"],"raw changed")
    with np.load(path,allow_pickle=False) as z:
        ids=torch.from_numpy(z["input_ids"]).unsqueeze(0)
        output=SimpleNamespace(logits=torch.from_numpy(z["logits"]).unsqueeze(0),
                               pred_boxes=torch.from_numpy(z["pred_boxes"]).unsqueeze(0))
    rows=[dict(row,decoded=dict(row["decoded"])) for row in out["rows"]]
    for threshold in (.25,.15,.35):
        native=proc.post_process_grounded_object_detection(output,ids,threshold=.20,text_threshold=threshold,
                    target_sizes=[(out["height"],out["width"])])[0]
        for row,word,confidence,rect in zip(rows,native["text_labels"],native["scores"].tolist(),
                                             native["boxes"].tolist(),strict=True):
            require(abs(row["score"]-confidence)<1e-6 and
                    max(abs(x-y) for x,y in zip(row["xyxy"],rect,strict=True))<2e-4,"different prediction")
            if str(threshold) in row["decoded"]:
                require(word==row["decoded"][str(threshold)],"different original text")
            row["decoded"][str(threshold)]=word
    data=original(path,dict(out,rows=rows),qi)
    detail=dict(raw=sha(path),image=out["image_sha256"],prompt=out["query"],
                labels=[dict(i=r["index"],decoded=r["decoded"]) for r in rows])
    return data,detail


def run(score):
    torch.set_num_threads(1)
    processor=AutoProcessor.from_pretrained(WEIGHTS,local_files_only=True)
    initial=read(HERE/"measurements/household-phrase-plan.json")
    recorded=dict(variants=trial.METHODS,configs=trial.CONFIG,prompts=trial.PROMPTS,
                  code={p.name:sha(p) for p in trial.SCRIPTS})
    require(initial==recorded,"different original protocol")
    sources=[]
    def adapter(path,out,qi):
        result,label=decode(processor,path,out,qi)
        if label is not None:
            sources.append(label)
        return result
    plan=dict(code=sha(Path(__file__)),base=digest(recorded),versions={k:version(k) for k in
              ["torch","numpy","transformers","tokenizers"]},inputs={p.name:sha(p) for p in
              sorted(WEIGHTS.iterdir()) if p.suffix in (".json",".txt")})
    preserve(DEST/"decode-plan-v2.json",packed(plan)+b"\n")
    with patch.object(stages,"read_group",adapter):
        trial.run(score)
    expected=Counter((f["sha256"],p) for f in frames() for g in ("onekind","oneproduct") for p in trial.PROMPTS[g])
    actual=defaultdict(list)
    for item in sources:
        actual[(item["image"],item["prompt"])].append(item)
    require(Counter({k:len(v) for k,v in actual.items()})==expected and len(sources)==816,"single term coverage")
    repeat=[v for v in actual.values() if len(v)>1]
    require(len(repeat)==144 and all(len(v)==2 for v in repeat),"wrong overlaps")
    duplicates=dict(pairs=len(repeat),different_labels=sum(v[0]["labels"]!=v[1]["labels"] for v in repeat),
                    distinct=len(actual))
    blob=b"".join(packed(s)+b"\n" for s in sources)
    preserve(DEST/"decode.jsonl",blob)
    preserve(HERE/"measurements/household-phrase-decode.json",packed(dict(plan=plan,hash=digest(blob),
             single_inputs=len(sources),repeat=duplicates,rows=sum(len(r["labels"]) for r in sources)))+b"\n")
    print(len(sources),digest(blob))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    run(p.parse_args().step=="score")
