"""Replay a fixed first-frame inventory at three depths without changing the original journal."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
import sys
from types import SimpleNamespace
from scipy.optimize import linear_sum_assignment
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_stage as a
from run_stage import s,require,read,sha,digest
CLIP = "ego_7115c084e3af"
IDENT = CLIP+"_00000000"


def selected(path,ident):
    rows = {}
    for x in s.stream_rows(path/"tasks.jsonl"):
        if x["unit_id"]!=ident:
            continue
        if x["state"]=="finished":
            rows[x["task_id"]] = x
            if x["task_id"]=="proposed/"+ident:
                return rows
    raise ValueError("proposal has not been completed")


class Saved(s.Frame):
    def __init__(self,folder,cfg,img,depth):
        src = cfg["sources"][0]
        require(src["id"]==IDENT and cfg["max_depth"]==2 and not cfg["tiles"]
                and set(cfg["modes"])=={"r1-global","r1-local"},"wrong run")
        super().__init__(SimpleNamespace(tasks={}),dict(cfg,max_depth=depth),src,img)
        self.folder = folder
        self.saved = selected(folder,self.ident)
        self.original = digest(cfg)
        self.used = []
        self.values = {}

    def evidence(self,tid):
        row = self.saved[tid]
        aid = row["selected_attempt_id"]
        path = self.folder/"raw"/aid[:2]/aid
        spec,body = read(path/"input.json"),read(path/"output.json")
        require(row["config_sha256"]==self.original and row["run_id"]==self.folder.name and
                row["request_sha256"]==body["request_sha256"]==digest([self.original,spec]) and
                row["outcome"]==body["outcome"],"source integrity")
        return row,spec,body,path

    def call(self,key,stage,rect,req,parents,extract):
        tid = self.task(key)
        row,spec,body,path = self.evidence(tid)
        result = body["result"]
        require(digest(spec)==digest(dict(req,rect=rect,stage=stage)) and row["meta"]["rect"]==rect and
                digest(self.crop(rect))==spec["image_sha256"] and row["outcome"] in ("ok","truncated") and
                all(x in self.j.tasks for x in parents),"request cannot be replayed")
        wire = read(path/"response.bin")
        c = wire["choices"][0]
        require(sha(path/"response.bin")==result["response_sha256"] and
                c["message"]["content"]==result["text"] and c["finish_reason"]==result["finish_reason"] and
                wire["usage"]==result["usage"],"response mismatch")
        if row["outcome"]=="ok":
            import json
            raw = json.loads(result["text"])
            items = extract(raw)
            require(raw==result["data"] and c["finish_reason"]=="stop" and
                    all(items[k]==result[k] for k in items),"decoder")
            self.values[tid] = items
        else:
            require(c["finish_reason"]!="stop" and not result.get("items"),"partial result leaked")
            self.values[tid] = None
        self.j.tasks[tid] = row
        self.used.append(dict(task=tid,attempt=row["selected_attempt_id"],response=result["response_sha256"],
                              rect=rect,outcome=row["outcome"],seconds=body["duration_s"],
                              tokens=wire["usage"]["completion_tokens"]))
        return tid

    def result(self,tid):
        return self.values[tid]

    def reduce(self,key,stage,parents,output):
        tid = self.task(key)
        require(all(t in self.j.tasks for t in parents),"missing dependency")
        if self.cfg["max_depth"]==2:
            row,spec,body,_ = self.evidence(tid)
            require(row["outcome"]=="ok" and body["result"]==output and spec["output_sha256"]==digest(output)
                    and row["meta"]["dependencies"]==list(parents),"stored reduction differs")
        self.j.tasks[tid] = dict(outcome="ok")
        self.values[tid] = output
        return tid

    def snapshot(self):
        self.propose()
        if self.cfg["max_depth"]==2:
            require(set(self.saved)==set(self.j.tasks),"unconsumed proposal")
        return dict(model=self.model,depth=self.cfg["max_depth"],id=self.ident,
                    inputs=self.used,areas=self.values[self.task("areas")],pool=self.values[self.task("r1-pool")])


def iou(a,b):
    x,y,X,Y = a
    u,v,U,V = b
    w = max(0,min(X,U)-max(x,u))*max(0,min(Y,V)-max(y,v))
    return w/((X-x)*(Y-y)+(U-u)*(V-v)-w)


def pair(left,right):
    scores = np.zeros((len(left),len(right)))
    for i,x in enumerate(left):
        for j,y in enumerate(right):
            if x["label"].strip().casefold()==y["label"].strip().casefold():
                value = iou(x["bbox"],y["bbox"])
                if value>=.50:
                    scores[i,j] = 1+min(scores.shape)+value
    match = [(i,j) for i,j in zip(*linear_sum_assignment(scores,maximize=True)) if scores[i,j]>0]
    x,y = {i for i,_ in match},{j for _,j in match}
    return dict(kept=[[left[i]["id"],right[j]["id"]] for i,j in match],
                added=[n["id"] for j,n in enumerate(right) if j not in y],
                lost=[n["id"] for i,n in enumerate(left) if i not in x])


def generate():
    snapshots,rows = [],[]
    for m in ("Q","G"):
        folder = a.RUNS/a.run_name("ego",CLIP,"k2",m)
        man = read(folder/"manifest.json")
        cfg = man["config"]
        require(cfg["model"]==m and man["config_sha256"]==digest(cfg) and
                cfg["code"]=={p.name:sha(p) for p in s.SCRIPTS},"model or recipe")
        image = (s.ROOT/cfg["sources"][0]["path"]).read_bytes()
        previous = []
        for dep in (0,1,2):
            result = Saved(folder,cfg,image,dep).snapshot()
            calls,pool = result["inputs"],result["pool"]
            nodes = pool["nodes"]
            delta = pair(previous,nodes)
            snapshots.append(dict(**result,relative_to_prior=delta if dep else None))
            rows.append(dict(model=m,depth=dep,requests=len(calls),
                             truncated=sum(r["outcome"]=="truncated" for r in calls),
                             tokens=sum(r["tokens"] for r in calls),seconds=round(sum(r["seconds"] for r in calls),3),
                             unresolved=len(pool["incomplete"]),raw=pool["pre_merge"],candidates=len(nodes),
                             over64=sum(len(n["label"])>64 for n in nodes),
                             added=len(delta["added"]) if dep else "-",lost=len(delta["lost"]) if dep else "-"))
            previous = nodes
    tables = io.StringIO()
    writer = csv.DictWriter(tables,fieldnames=list(rows[0]),lineterminator="\n",delimiter="\t")
    writer.writeheader()
    writer.writerows(rows)
    return {"summary.tsv":tables.getvalue().encode(),
            "trace.jsonl":b"".join(s.packed(row)+b"\n" for row in snapshots)}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    opts = cli.parse_args()
    with a.recipe():
        files = generate()
    for k,blob in files.items():
        path = HERE/k
        if opts.save and not path.exists():
            with path.open("xb") as f:
                f.write(blob)
        require(path.read_bytes()==blob,"changed result")
    print(files["summary.tsv"].decode())
