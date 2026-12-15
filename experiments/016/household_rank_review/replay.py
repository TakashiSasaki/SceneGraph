"""Independent solo/I2 rank reconstruction. No inference and no access to the reference table."""
from collections import Counter, defaultdict
import gzip
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
sys.path.insert(0,str(EXP/"local_compare"))
import household_run as h
from records import Archive, digest, read, require, sha, stream_rows

NAME="household-rank-solo-v1"
RANK=EXP/"runs"/NAME
FILTER=EXP/".local"/(NAME+"-filters")
MEASURE=EXP/"measurements"
CONDITIONS={"common":["R1-Q","R1-G","R2-D","R2-geo","R2-low"],"oneproduct":["R2-D","R2-low"]}
GATES=("any","photo","both")
METHODS=("siglip","fusion")
ORDERS=("score","recent")
KINDS=("can","box","box","can","bottle","can","box","box","can","banana","pitcher","bottle",
       "bowl","mug","drill","block","scissors","marker","clamp","clamp","brick")


def rows(path):
    with gzip.open(path,"rb") as f:
        for line in f:
            yield json.loads(line)


def evidence(regions,cfg):
    sources = read(RANK/"sources.json")
    require(digest(sources)==cfg["evidence"] and digest(regions)==cfg["regions"],"regions or sources")
    grouped=defaultdict(list)
    for i,n in enumerate(regions):
        grouped[n["condition"],n["fid"]].append(i)
    checked=set()
    counts=0
    for group,methods in CONDITIONS.items():
        frames,plan=h.plan(group)
        archive=Archive(EXP/"runs"/h.name(group))
        require(archive.fp==cfg["sources"][group] and archive.cfg["sources"]==frames and
                archive.cfg["queries"]==plan["queries"] and archive.cfg["selection"]=="fixed_"+digest(plan)[:20]
                and digest(archive.sources)==cfg["images"],"changed input list")
        for m in methods:
            cond=group+"/"+m
            for frame in frames:
                fid=frame["frame_id"]
                task=m+"/"+frame["id"]
                row=archive.row(task)
                require(sources[cond+"/"+fid]==dict(outcome=row["outcome"],source=row["source_ref"]),
                        "source status")
                if m.startswith("R1-"):
                    require(not archive.tasks[task]["parent_task_ids"] and
                            archive.evidence(task)[0]==h.r.graph_request(m[-1],archive.raw(frame["id"])),
                            "not a direct graph")
                else:
                    prompts=plan["queries"]
                    parents=[f"D/{frame['id']}/{k}" for k in range(len(prompts))]
                    require(archive.tasks[task]["parent_task_ids"]==parents,"D parent")
                    for parent,q in zip(parents,prompts,strict=True):
                        req=archive.evidence(parent)[0]
                        require(req["query"]==q and req["image_sha256"]==frame["sha256"],"D query")
                counts+=1
                for i,n in zip(grouped[cond,fid],sorted(row["nodes"],key=lambda n:n["id"]),strict=True):
                    r=regions[i]
                    require(r["bbox"]==n["bbox"] and r["name"]==n["label"] and r["printed"]==n.get("text","")
                            and r["image_sha256"]==frame["sha256"] and r["key"]==n["id"] and r["id"]==frame["id"]
                            and r["t"]==frame["t_ms"] and r["clip"]==frame["clip_id"] and r["ref"]==row["source_ref"]
                            and r["score"]==(n.get("score") or 0.) and
                            r["I2"]==" ".join(x for x in (n["label"],n.get("color"),n.get("text")) if x),
                            "candidate changed")
                    checked.add(i)
        archive.check_pin()
    require(checked==set(range(len(regions))) and counts==len(sources)==168,"missing observations")
    return sources


class Sealed:
    def __init__(self,cfg,seal):
        self.cfg=cfg
        self.fp=digest(cfg)
        self.tasks={}
        for k,r in enumerate(stream_rows(RANK/"tasks.jsonl"),1):
            require(r["config_sha256"]==self.fp and r["run_id"]==NAME and r["event_seq"]==k,"rank task")
            self.tasks[r["task_id"]]=r
        self.art={a["artifact_id"]:a for a in stream_rows(RANK/"artifacts.jsonl")}
        self.ends={a["attempt_id"]:a for a in stream_rows(RANK/"attempts.jsonl") if a["event"]=="end"}
        self.used=set()
        self.seal=seal

    def verify(self,task,request,file):
        t=self.tasks[task]
        aid=t["selected_attempt_id"]
        a=self.ends[aid]
        require(t["state"] in ("finished","reused") and a["task_id"]==t.get("reused_from",task)
                and t["outcome"]==a["outcome"]=="ok"
                and a["request_sha256"]==t["request_sha256"]==digest([self.fp,request])
                and a["output_artifact_ids"]==t["output_artifact_ids"],"attempt")
        folder=RANK/"raw"/aid[:2]/aid
        names=set()
        for k in t["output_artifact_ids"]:
            x=self.art[k]
            p=(RANK/x["path"]).resolve()
            require(x["attempt_id"]==aid and x["task_id"]==a["task_id"] and p.parent==folder
                    and digest([aid,x["path"]])==k and sha(p)==x["sha256"],"bad rank artifact")
            names.add(p.name)
        out=read(folder/"output.json")
        path=folder/file
        require({"input.json","output.json",file}<=names and read(folder/"input.json")==request
                and out["request_sha256"]==t["request_sha256"] and out["result"]["sha256"]==sha(path),
                "inconsistent output")
        if task.startswith("rank/"):
            b=self.seal["files"][task]
            require(aid==b["attempt"] and path==RANK/b["path"] and b["sha256"]==sha(path),"seal")
        self.used.add(task)
        return path

    def similarities(self,regions,questions):
        inputs=read(RANK/"vectors.json")
        jp=[q[k].removeprefix("どの映像で、").removesuffix("が写っていますか？")
            for q in questions for k in ("text","alternate")]
        require(digest(inputs)==self.cfg["inputs"] and
                inputs["captions"]==["a photo of a "+p+"." for p in h.PRODUCTS] and
                inputs["e5"][:42]==["query: "+s for s in jp],"query vocabulary")
        crops={}
        for n in regions:
            item={k:n[k] for k in ("id","image_sha256","bbox")}
            crops[digest(item)]=item
        require(list(crops.values())==inputs["images"] and
                inputs["e5"][42:]==["passage: "+s for s in sorted({n[k] for k in ("I2","I4") for n in regions})],
                "different embedding inputs")
        arrays={}
        for kind,items in inputs.items():
            repo="intfloat/multilingual-e5-small" if kind=="e5" else "google/siglip-base-patch16-224"
            batches=[]
            step=self.cfg["batch"]
            for start in range(0,len(items),step):
                req=dict(items=items[start:start+step],kind=kind,repo=repo)
                data=np.load(self.verify(f"encode/{kind}/{start}",req,"embeddings.npy"),allow_pickle=False)
                require(len(data)==len(req["items"]) and data.dtype==np.float32 and np.isfinite(data).all()
                        and np.allclose(np.linalg.norm(data,axis=1),1,atol=1.e-4),"stored vectors")
                batches.append(data)
            arrays[kind]=np.concatenate(batches)
        images={k:i for i,k in enumerate(crops)}
        docs={s:i for i,s in enumerate(inputs["e5"])}
        visual=arrays["images"][[images[digest({k:n[k] for k in ("id","image_sha256","bbox")})] for n in regions]]
        text=arrays["e5"][[docs["passage: "+n["I2"]] for n in regions]]
        return text@arrays["e5"][:42].T,visual@arrays["captions"].T


def word_score(r,q):
    def norm(s):
        return " "+" ".join(re.findall("[a-z0-9]+",unicodedata.normalize("NFKC",s).casefold()))+" "
    label=norm(r["name"])
    both=norm(r["name"]+" "+r["printed"])
    term,kind=h.PRODUCTS[q-1],KINDS[q-1]
    if norm(term) in both and not (term=="large clamp" and " extra large clamp " in both):
        return 2
    return int(norm(kind) in label or any(k==kind and norm(p) in label for p,k in zip(h.PRODUCTS,KINDS,strict=True)))


def pick(values):
    peak=max(values)
    return values.index(peak)+1 if values.count(peak)==1 else None


def rankings(ids,nodes,query,text,photo):
    def by(scores):
        return sorted(ids,key=lambda i:(-float(scores[i]),i))
    literal={i:word_score(nodes[i],query) for i in ids}
    orders=dict(lexical=sorted((i for i in ids if literal[i]),key=lambda i:(-literal[i],-nodes[i]["score"],i)),
                e5=by(text),siglip=by(photo))
    votes=Counter()
    for seq in orders.values():
        for k,i in enumerate(seq,61):
            votes[i]+=1/k
    orders["fusion"]=by(votes)
    return orders,[[i,literal[i],float(text[i]),float(photo[i]),votes[i]] for i in ids]


def key(d):
    return (d["c"],d["model"],d["gate"],d["sort"],d["clip"],d["query"])


def relevant(d):
    return d["index"]=="I2" and d["alias"]==0 and d["gate"] in GATES and d["model"] in METHODS


def filtered(order,winners,query,gate,sort,nodes):
    accepted=[i for i in order if gate=="any" or (winners[i][1]==query
                                                and (gate=="photo" or winners[i][0]==query))]
    if sort=="recent":
        accepted.sort(key=lambda i:-nodes[i]["t"])
    return accepted


def replay():
    m=read(RANK/"manifest.json")
    seal=read(RANK/"frozen.json")
    cfg=m["config"]
    require(m["config_sha256"]==seal["config"]==digest(cfg) and cfg["conditions"]==CONDITIONS and
            cfg["name"]=="solo" and m["split"]=="development" and m["run_id"]==NAME,"wrong experiment")
    for f in (EXP/"household_rank.py",EXP/"rerank.py",EXP/"household_tracks"/"associate.py"):
        require(cfg["code"][f.name]==sha(f),"rank source changed")
    protocol=read(MEASURE/"household-questions.json")
    qlist=protocol["questions"]
    require(cfg["questions"]==protocol and protocol["catalog"]==sha(EXP/"household_run.py")
            and protocol["program"]==sha(EXP/"household_search.py") and
            [q["id"] for q in qlist]==list(range(1,22)),"questions")
    regs=read(RANK/"regions.json")
    src=evidence(regs,cfg)
    verification=Sealed(cfg,seal)
    text,photo=verification.similarities(regs,qlist)
    winners=[(pick(t[::2].tolist()),pick(v.tolist())) for t,v in zip(text,photo,strict=True)]
    parents=[t["response_artifact_id"] for t in verification.tasks.values() if t["stage"]=="vector"]
    answers={}
    for tid,b in seal["files"].items():
        cond,clip=b["condition"],b["clip"]
        ids=[i for i,n in enumerate(regs) if n["condition"]==cond and n["clip"]==clip]
        require(tid=="rank/"+cond+"/"+clip and ids==b["ids"],"mixed pool")
        path=verification.verify(tid,dict(ids=ids,vectors=parents),"scores.jsonl.gz")
        for r in rows(path):
            if r["level"]!="I2" or r["alternate"]!=0:
                continue
            q=r["query"]
            orders,scores=rankings(ids,regs,q,text[:,2*q-2],photo[:,q-1])
            require(orders==r["order"] and scores==r["scores"],"changed similarity or order "+tid)
            for method in METHODS:
                for gate in GATES:
                    for mode in ORDERS:
                        k=cond,method,gate,mode,clip,q
                        selected=filtered(orders[method],winners,q,gate,mode,regs)
                        require(k not in answers,"duplicate scope")
                        answers[k]=dict(offered=len(selected),top=selected[:3])
    require(verification.used==verification.tasks.keys() and len(answers)==5292,"ranking scope")
    receipt=read(FILTER/"seal.json")
    prediction=FILTER/"predictions.jsonl.gz"
    require(receipt["code"]==sha(EXP/"household_select.py") and receipt["parent"]==sha(RANK/"frozen.json")
            and receipt["ranks"]==sha(prediction),"filter seal")
    matched=set()
    for n,d in enumerate(rows(prediction),1):
        if relevant(d):
            k=key(d)
            require(k not in matched and answers[k]==dict(offered=d["offered"],top=d["top"]),"selection drift")
            matched.add(k)
    require(matched==answers.keys() and n==receipt["rows"],"missing selection")
    return regs,src,qlist,answers,winners,receipt
