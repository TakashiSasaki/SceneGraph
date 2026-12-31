"""Seal completed R0/R1 pairs in jobs 477 and 482. Never read a currently generating response."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from pathlib import Path
import argparse
import gzip
import json
import re
from capture import RECORDS,ROOT,safe,sha,require

LIVE=ROOT/"experiments/016/runs/ego-k2-v1"
DEST=RECORDS/"pc-477"
CFG="ce266c2546f3055aed88e62dd4ede96ad35813ae6e0af5eb5dc14b365ece93f0"

@dataclass(frozen=True)
class Run:
    number: int
    live: Path
    frames: int
    config: str

    @property
    def dest(self):return RECORDS/f"pc-{self.number}"

EGO=Run(477,LIVE,915,CFG)
GAP=Run(482,LIVE.parent/"box-gap-v1",510,
        "018dc0726fb6687b4d5250b2859046d921a2645b6c8db0b68ba57cbf7913d7d3")

def pack(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
def read(path):return json.loads(path.read_bytes())

def label_issues(result):
    """Split the compound error from 016/recognition.py without editing or rescuing the graph."""
    if result.get("error")!="duplicate id or malformed label":return Counter()
    nodes=result["data"]["nodes"]
    return Counter(blank_label=any(not n["label"].strip() for n in nodes),
                   duplicate_id=len(nodes)!=len({n["id"] for n in nodes}),
                   unknown_kind=any(n["kind"] not in {"area","furniture","container","item","unknown"}
                                    for n in nodes))

def lines(p):
    with p.open("rb") as f:
        for line in f:
            if line.endswith(b"\n"):yield json.loads(line)

def save(path,content):
    # Both llama servers return the fixed model file as a JSON field inside a JSON string.
    scan=content
    for model in (r"C:\SceneGraph\.local\weights\qwen-4b\Qwen3VL-4B-Instruct-Q4_K_M.gguf",
                  r"C:\LocalLLM\models\gemma-4-E4B-it-Q4_K_M.gguf"):
        scan=scan.replace(pack(pack(model).decode())[1:-1],b"")
    safe(scan)
    if path.exists():
        require(gzip.decompress(path.read_bytes())==content,"different earlier checkpoint")
        return
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("xb") as f:f.write(gzip.compress(content,compresslevel=6,mtime=0))

def manifest(raw,source=EGO):
    m=json.loads(raw)
    require(m["config_sha256"]==source.config==sha(pack(m["config"])) and
            m["run_id"]==source.live.name and len(m["config"]["sources"])==source.frames,"source configuration")
    return m["config"]["sources"]

def ids(rows,model):
    return [f"R{k}-{model}/"+r["id"] for r in rows for k in range(2)]

def repeat(s):
    for p in range(1,min(256,len(s)//4)+1):
        n=max(512,p*4)
        if len(s)>=n and s[-n+p:]==s[-n:-p]:return p
    return 0

def examine(row,src,task,source=EGO):
    final=row["task"]
    require(final["task_id"]==task and final["state"]=="finished" and final["config_sha256"]==source.config and
            final["run_id"]==source.live.name and final["input_artifact_ids"]==[src["sha256"]],"wrong task")
    end=None
    inputs=[]
    for i,trial in enumerate(row["trials"],1):
        start=trial["start"]
        end=trial["end"]
        aid=end["attempt_id"]
        require(start["event"]=="start" and end["event"]=="end" and start["attempt_no"]==i==end["attempt_no"]
                and start["task_id"]==end["task_id"]==task and start["attempt_id"]==aid and
                re.fullmatch("[a-f0-9]{32}",aid) and end["log_ref"]=="raw/"+aid[:2]+"/"+aid,"attempt chain")
        data={}
        for key,entry in zip(end["output_artifact_ids"],trial["artifacts"],strict=True):
            meta=entry["metadata"]
            raw=entry["text"].encode()
            name=meta["path"].split("/")[-1]
            require(meta["artifact_id"]==key==sha(pack([aid,meta["path"]])) and meta["attempt_id"]==aid
                    and meta["path"]==end["log_ref"]+"/"+name and meta["task_id"]==task and
                    sha(raw)==meta["sha256"] and len(raw)==meta["size"],"bad sealed bytes")
            require(name in ("input.json","output.json","response.bin") and name not in data,"extra artifact")
            data[name]=json.loads(raw)
        req=data["input.json"]
        key=sha(pack([source.config,req]))
        settings=req["settings"]
        require(req["image_sha256"]==src["sha256"] and settings["max_tokens"]==4096 and
                settings["cache_prompt"] is False and
                key==start["request_sha256"]==end["request_sha256"]==data["output.json"]["request_sha256"]==
                final["request_sha256"] and data["output.json"]["outcome"]==end["outcome"] and
                data["output.json"]["duration_s"]==end["duration_s"],"request or result mismatch")
        inputs.append(key)
    require(end and end["attempt_id"]==final["selected_attempt_id"] and end["outcome"]==final["outcome"]
            and end["output_artifact_ids"]==final["output_artifact_ids"],"wrong selection")
    obs=Counter(calls=1,seconds=end["duration_s"],attempts=len(inputs))
    obs[final["outcome"]]+=1
    if task.startswith("R1-") and end["outcome"]=="invalid":
        obs.update(label_issues(data["output.json"]["result"] or {}))
    if "response.bin" in data:
        payload=data["response.bin"]
        token=payload["timings"]["predicted_n"]
        choice,=payload["choices"]
        require(token==payload["usage"]["completion_tokens"] and
                (choice["finish_reason"]=="length")==(end["outcome"]=="truncated"),"token count mismatch")
        obs["tokens"]+=token
        obs["decode"]+=payload["timings"]["predicted_ms"]/1000
        content=choice["message"]["content"]
        if task.startswith("R1-") and end["outcome"]=="ok":
            result=data["output.json"]["result"]
            obs["empty"]+=not result["nodes"]
            obs["nonempty"]+=bool(result["nodes"])
            obs["raw_empty"]+=not result["data"]["nodes"]
        if token==4096:
            obs["at_max"]+=1
            obs["periodic"]+=bool(repeat(content))
            obs["cap_seconds"]+=end["duration_s"]
            if task.startswith("R1-"):
                obs["edges_without_nodes"]+=bool(re.search(r'"edges"\s*:\s*\[',content)
                                                  and not re.search(r'"nodes"\s*:\s*\[',content))
    return obs

def checkpoint(model,through,source=EGO):
    live=source.live
    m=(live/"manifest.json").read_bytes()
    rows=manifest(m,source)
    require(1<=through<=len(rows),"unknown cutoff")
    old=len(verified(model,quiet=True,source=source)[0])
    require(old<through,"new cutoff must advance")
    tasks=ids(rows[old:through],model)
    requested=set(tasks)
    finalized={a["task_id"]:a for a in lines(live/"tasks.jsonl") if a["task_id"] in requested and a["state"]=="finished"}
    require(set(finalized)==requested,"incomplete pairs")
    starts={}
    trials=defaultdict(list)
    for v in lines(live/"attempts.jsonl"):
        if v["task_id"] not in requested:continue
        if v["event"]=="start":starts[v["attempt_id"]]=v
        else:trials[v["task_id"]].append(dict(start=starts.pop(v["attempt_id"]),end=v))
    require(not starts,"open attempt")
    info={a["artifact_id"]:a for a in lines(live/"artifacts.jsonl") if a["task_id"] in requested}
    content=[]
    servers=set()
    for pos,task in enumerate(tasks):
        for attempt in trials[task]:
            files=[]
            for k in attempt["end"]["output_artifact_ids"]:
                meta=info[k]
                p=(live/meta["path"]).resolve()
                require(p.is_relative_to(live/"raw") and p.name in ("input.json","output.json","response.bin"),
                        "unknown raw file")
                files.append(dict(metadata=meta,text=p.read_bytes().decode()))
            attempt["artifacts"]=files
        item=dict(task=finalized[task],trials=trials[task])
        examine(item,rows[old+pos//2],task,source)
        for a in item["trials"][-1]["artifacts"]:
            if a["metadata"]["kind"]=="response":
                name=(json.loads(a["text"])["result"] or {}).get("server")
                if name:
                    require(re.fullmatch(model+"-[a-f0-9]{12}",name),"wrong server")
                    servers.add(name)
        content.append(pack(item)+b"\n")
    from telemetry import capture_server
    for name in sorted(servers):
        capture_server(name,source)
    save(source.dest/"manifest.json.gz",m)
    save(source.dest/f"{model}-{old+1:04d}-{through:04d}.jsonl.gz",b"".join(content))

def verified(model,quiet=False,source=EGO):
    files=sorted(source.dest.glob(f"{model}-*.jsonl.gz"))
    obs=defaultdict(Counter)
    if not files:return [],obs
    rows=manifest(gzip.decompress((source.dest/"manifest.json.gz").read_bytes()),source)
    want=ids(rows,model)
    n=0
    for path in files:
        _,s,t=path.name.split(".")[0].split("-")
        require(int(s)*2==n+2 and n//2<int(t)<=len(rows),"gap or overlap")
        with gzip.open(path,"rb") as f:
            for line in f:
                require(line.endswith(b"\n"),"incomplete row")
                key=want[n]
                obs[key.split("/")[0]].update(examine(json.loads(line),rows[n//2],key,source))
                n+=1
        require(n==int(t)*2,"wrong final count")
    if not quiet:
        for key,result in obs.items():print(key,{k:round(v,3) for k,v in result.items()})
    return rows[:n//2],obs

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--through",type=int,help="maintainers only: append up to this many complete paired frames")
    p.add_argument("--model",choices=("Q","G"),default="Q")
    p.add_argument("--number",type=int,choices=(477,482),default=477)
    a=p.parse_args()
    run={477:EGO,482:GAP}[a.number]
    if a.through is not None:checkpoint(a.model,a.through,run)
    verified(a.model,source=run)
