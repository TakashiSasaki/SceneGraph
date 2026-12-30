"""A counterbalanced dual T4 crossover on *fixed* original object-pair requests."""
import base64
import threading

PACKAGES=["dev8-v1-"+k for k in ("raw","records","crops")]
PATTERNS=PATTERNS+["/reproduce/assets.json","/reproduce/.gitattributes"]
PREFIX="experiments/015/runs/dev8-v1/"


def read_requests(cache):
    """Select on message hash alone, before any time or outcome comparison."""
    with contextlib.ExitStack() as stack:
        index={}
        for name in PACKAGES:
            z=stack.enter_context(zipfile.ZipFile(cache/(name+".zip")))
            for full,key,n in json.loads(z.read("index.json")):
                path=full.removeprefix(PREFIX)
                require(path!=full and path not in index,"file list")
                index[path]=(z,key,n)
        def read(path):
            z,key,n=index[path]
            data=z.read("sha256/"+key)
            require(len(data)==n and digest(data)==key,path)
            return data
        pool={k:{} for k in IMAGES}
        for line in read("attempts.jsonl").splitlines():
            row=json.loads(line)
            if row["event"]!="end" or not row["task_id"].startswith(("link/Q/P/","link/G/P/")):
                continue
            _,model,_,image,tag=row["task_id"].split("/",4)
            pair=pool[image].setdefault(tag,{})
            require(model not in pair and row["run_id"]=="dev8-v1","retries")
            path=row["log_ref"]
            out=json.loads(read(path+"/output.json"))
            pair[model]=(row,out["result"]["payload_sha256"])
        require(sum(map(len,pool.values()))==2108,"original pair count")
        selected=[]
        for i,(image,group) in enumerate(pool.items()):
            unique={}
            for tag,entry in sorted(group.items()):
                require(entry["Q"][1]==entry["G"][1],"unmatched pair")
                unique.setdefault(entry["Q"][1],entry)
            for j,(key,entry) in enumerate(sorted(unique.items())[:8+(i==0)]):
                data={}
                for m,(row,payload) in entry.items():
                    path=row["log_ref"]
                    spec=json.loads(read(path+"/input.json"))
                    crop=read(path+"/crop.jpg")
                    require(digest(crop)==spec["image_sha256"] and not spec["settings"]["cache_prompt"],
                            "crop/settings")
                    data[m]=dict(image=image,model=m,position=j,task=row["task_id"],
                                 attempt=row["attempt_id"],payload=payload,spec=spec,crop=crop)
                selected.append(data)
        require(len(selected)==65,"sample size")
        warm=selected.pop(8)
        return warm,selected


def measure(work,target,v,servers,warm,selected,out):
    trace=[]
    attempts=[]
    blocks=[]
    t0=time.perf_counter()
    def one(m,item,mode,block,go):
        go.wait()
        first=time.perf_counter()-t0
        calls=[]
        for pair in item:
            req=pair[m]
            folder=work/(mode+"-"+m+"-"+req["attempt"])
            folder.mkdir()
            start=time.perf_counter()-t0
            res=servers[m].call(folder,req["spec"],req["crop"],"P")
            end=time.perf_counter()-t0
            binary=(folder/"response.bin").read_bytes()
            require(digest(binary)==res["response_sha256"] and
                    res["payload_sha256"]==req["payload"],"replay mismatch")
            row={k:req[k] for k in ("image","model","position","task","attempt","payload")}
            row.update(mode=mode,block=block,begin_s=start,end_s=end,http_s=res["seconds"],
                       response=res["response_sha256"],outcome=res.get("_outcome","ok"),
                       finish=res.get("finish_reason"),usage=res.get("usage"))
            calls.append((row,binary))
        return dict(begin_s=first,end_s=time.perf_counter()-t0),calls
    def run(pool,mode,i,items,order):
        go=threading.Event()
        jobs={}
        if mode=="parallel":
            jobs={m:pool.submit(one,m,items,mode,i,go) for m in order}
        start=time.perf_counter()-t0
        go.set()
        res={m:jobs[m].result() if jobs else one(m,items,mode,i,go) for m in order}
        end=time.perf_counter()-t0
        spans={m:data[0] for m,data in res.items()}
        overlap=max(0.,min(s["end_s"] for s in spans.values())-max(s["begin_s"] for s in spans.values()))
        r=dict(mode=mode,block=i,order=order,begin_s=start,end_s=end,seconds=end-start,
               spans=spans,overlap_s=overlap)
        blocks.append(r)
        for m,(_,rows) in res.items():
            for record,binary in rows:
                trace.append(record)
                attempts.append(binary)
        print("BLOCK",i,mode,len(items)*2,round(end-start,4),round(overlap,4),flush=True)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            run(pool,"warmup",-1,[warm],"QG")
            for i in range(8):
                modes=["serial","parallel"]
                order="GQ" if (i//2)%2 else "QG"
                for mode in modes[::(-1 if i%2 else 1)]:
                    run(pool,mode,i,selected[i*8:i*8+8],order)
    finally:
        out.update(trace_sha256=save(target/"trace.json",dict(blocks=blocks,rows=trace)),
                   blocks=len(blocks),calls=len(trace),outcomes=dict(collections.Counter(r["outcome"] for r in trace)))
        data=gzip.compress(b"\n".join(base64.b64encode(b) for b in attempts)+b"\n",mtime=0)
        (target/"responses.b64.gz").write_bytes(data)
        out["responses_sha256"]=digest(data)
        out["timing"]={m:sum(b["seconds"] for b in blocks if b["mode"]==m)
                       for m in ("warmup","serial","parallel")}
    require(len(blocks)==17 and len(trace)==258,"coverage")


def task(root,target,report):
    import torch
    count=torch.cuda.device_count()
    names=[torch.cuda.get_device_name(i) for i in range(count)]
    report["device"]=names
    require(count==2 and all("T4" in n for n in names),"two T4s required")
    report["driver"]=cmd(["nvidia-smi","--query-gpu=name,driver_version,memory.total","--format=csv"],root)
    report["cuda"]=torch.version.cuda
    print("GPU",report["driver"],flush=True)
    marker,=Path("/kaggle/input").rglob("verified-assets.json")
    t=time.perf_counter()
    pins=(cached_inputs(root,marker.parent,report["outputs"]) if SPEC["stage"]=="cache"
          else bind_inputs(root,marker.parent))
    server,env=unpack(marker.parent,root.parent)
    pins["linux/llama-server"]=file_hash(server)
    out=report["outputs"]
    out["pins_sha256"]=save(target/"pins.json",pins)
    out["model_verification_s"]=time.perf_counter()-t
    t=time.perf_counter()
    cache=root/".local/evidence"
    cmd([sys.executable,"-B","-S","reproduce/restore.py","--download-only","--cache",cache,*PACKAGES],
        root,timeout=360)
    out["archives"]={k:file_hash(cache/(k+".zip")) for k in PACKAGES}
    warm,selected=read_requests(cache)
    out["request_preparation_s"]=time.perf_counter()-t
    launcher=server.parent/"sg-server"
    launcher.write_text("#!/bin/sh\nexport LD_LIBRARY_PATH="+shlex.quote(env["LD_LIBRARY_PATH"])+
                        "\nexec "+shlex.quote(str(server))+' -lv 4 "$@"\n',encoding="utf8")
    launcher.chmod(0o755)
    core,v=adapt(root,launcher,pins)
    with contextlib.ExitStack() as stack:
        servers={}
        out["servers"]=[]
        for index,m in enumerate("QG"):
            old=os.environ.get("CUDA_VISIBLE_DEVICES")
            try:
                os.environ["CUDA_VISIBLE_DEVICES"]=str(index)
                obj=stack.enter_context(v.Server(m,root.parent).running())
                servers[m]=obj
            finally:
                if old is not None:
                    os.environ["CUDA_VISIBLE_DEVICES"]=old
                else:
                    os.environ.pop("CUDA_VISIBLE_DEVICES",None)
            log=(obj.folder/"server.log").read_text(encoding="utf8",errors="replace")
            loaded,total=map(int,re.search(r"offloaded\s+(\d+)/(\d+)\s+layers",log).groups())
            require(loaded>0 and "CUDA" in log,"model placement")
            out["servers"].append(dict(model=m,gpu=index,loaded=loaded,total=total,
                    startup=load_json(obj.folder/"ready.json")))
        print("READY",len(selected),flush=True)
        measure(root.parent,target,v,servers,warm,selected,out)
