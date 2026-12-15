"""Compare text on identical JPEG inputs. Allow no late correction or answer-derived prompts."""
from collections import defaultdict,Counter
import argparse
import unicodedata
import json
import re
from pathlib import Path
import text_orientation as t

def norm(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())


def metrics(value,expected):
    actual,goal=norm(value),norm(expected)
    enclosed=re.search(r"(?<!\w)"+re.escape(goal)+r"(?!\w)",actual) is not None
    return dict(raw_exact=value.strip()==expected,exact=actual==goal,word=enclosed,
                abstain=actual in ("","[?]"))


def score(name,ocr_only):
    if not re.fullmatch("[a-zA-Z0-9_-]+",name):
        raise ValueError("unsafe name")
    base=t.HERE/"runs"/name
    manifest=t.read(base/"manifest.json")
    cfg=manifest["config"]
    inputs,truth=t.references()
    if cfg["media"]!=inputs or t.digest(cfg)!=manifest["config_sha256"] or t.sha(Path(t.__file__))!=cfg["code"]["text_orientation.py"]:
        raise ValueError("configuration mismatch")
    tasks={r["task_id"]:r for r in t.stream_rows(base/"tasks.jsonl")}
    arts={a["artifact_id"]:a for a in t.stream_rows(base/"artifacts.jsonl")}
    all_rows=[]
    methods=["O"] if ocr_only else t.CONDITIONS
    for r in inputs:
        label=truth[r["id"]]
        for z,a in t.STEPS:
            key=t.digest(t.sample(r,z,a))
            if t.sha(base/"images"/(key+".jpg"))!=key:
                raise ValueError("different crop")
            for m in methods:
                tid=t.tag(m,r["id"],z,a)
                task=tasks[tid]
                value=""
                output=None
                if task["state"]=="finished":
                    for eid in task["output_artifact_ids"]:
                        log=arts[eid]
                        if t.sha(base/log["path"])!=log["sha256"]:
                            raise ValueError("changed output")
                    output=arts[task["response_artifact_id"]]["path"]
                    source=base/output
                    req=t.read(source.with_name("input.json"))
                    if req["image_sha256"]!=key or task["request_sha256"]!=t.digest([manifest["config_sha256"],req]):
                        raise ValueError("image mismatch")
                    result=t.read(source)
                    if result["outcome"]!=task["outcome"]:
                        raise ValueError("outcome mismatch")
                    if result["outcome"]=="ok":
                        value=result["result"]["text"]
                        if m!="O":
                            raw=t.read(source.with_name("response.bin"))
                            if raw["choices"][0]["message"]["content"]!=value:
                                raise ValueError("inconsistent raw text")
                elif task["state"]!="upstream_failed":
                    raise ValueError("not finished")
                all_rows.append(dict(task=tid,method=m,id=r["id"],size=z,angle=a,
                      source=label,actual=value,output=output,state=task.get("outcome",task["state"]),
                      **metrics(value,label["label"])))
    summary={}
    for m in methods:
        sets={}
        for z,a in t.STEPS:
            batch=[r for r in all_rows if r["method"]==m and r["size"]==z and r["angle"]==a]
            hits=sorted(r["id"] for r in batch if r["exact"])
            sets[z,a]=set(hits)
            summary[f"{m}/{z}/{a}"]=dict(n=len(batch),hits=hits,exact=len(hits),word=sum(r["word"] for r in batch),
                   raw=sum(r["raw_exact"] for r in batch),abstain=sum(r["abstain"] for r in batch),
                   outcomes=Counter(r["state"] for r in batch))
        rotated=sets[2,90]|sets[2,270]
        summary[m+"/any"]=dict(oracle_union=sorted(set().union(*sets.values())),
           rotation_only=sorted(rotated-sets[1,0]-sets[2,0]),upscale_gain=sorted(sets[2,0]-sets[1,0]),
           upscale_loss=sorted(sets[1,0]-sets[2,0]))
        print(m,"exact",*[len(x) for x in sets.values()],"oracle",len(summary[m+"/any"]["oracle_union"]))
    data=dict(run_id=name,manifest=t.sha(base/"manifest.json"),code=t.sha(Path(__file__)),
      scope="Text on nine AI-selected oracle regions. Union is an upper bound. No localization assessment.",
      summary=summary,rows=all_rows)
    target=t.HERE/"measurements"/(name+("-O" if ocr_only else "-all")+".json")
    if not target.exists():
        t.write(target,data)
    if t.read(target)!=data:
        raise ValueError("changed result")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--ocr-only",action="store_true")
    args=parser.parse_args()
    score(args.run,args.ocr_only)
