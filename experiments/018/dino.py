"""Frame DINO jobs. Select independent recordings and audit each against the frozen plan."""
def partition_jobs(root):
    exp=root/"experiments/016"
    with (root/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        queue={r["command"]:r for r in csv.DictReader(f,delimiter="\t")}
    jobs=[]
    with (exp/"frame_dino/plan/runs.tsv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            if r["dataset"]!=SPEC["dataset"] or r["part"] not in SPEC["parts"] or r["action"]!="run":continue
            args=[r["dataset"],r["clip"],r["part"]]
            rows=[queue[" ".join(["016/frame_dino/run_dino.py",mode,*args])] for mode in ("run","verify")]
            for job in rows:
                require(file_hash(root/job["script"])==job["script_sha256"],"queue recipe")
            number,verify=[int(job["number"]) for job in rows]
            require(verify==number+1 and number>476,"out of order")
            jobs.append(dict(number=number,verify=verify,args=args,frames=int(r["frames"])))
    totals={"tum":{"shuffle":(6,1185),"equal":(6,797),"rest":(6,6921)},
            "ego":{"shuffle":(8,915),"equal":(7,566),"rest":(7,5968)}}[SPEC["dataset"]]
    require(len({j["number"] for j in jobs})==len(jobs),"duplicate partition")
    for block in SPEC["parts"]:
        subset=[j for j in jobs if j["args"][-1]==block]
        require((len(subset),sum(j["frames"] for j in subset))==totals[block],"wrong total "+block)
    return jobs

def balance(jobs,k):
    lanes=[[] for _ in range(k)]
    for item in sorted(jobs,key=lambda j:(-j["frames"],j["number"])):
        min(lanes,key=lambda a:sum(j["frames"] for j in a)).append(item)
    for work in lanes:work.sort(key=lambda j:j["frames"])
    return lanes

def task(root,target,report):
    before=time.perf_counter()
    normalize(root)
    hardware=cmd(["nvidia-smi","--query-gpu=index,name,uuid,memory.total,driver_version","--format=csv,noheader"],root)
    cards=[[s.strip() for s in line.split(",")] for line in hardware.splitlines()]
    names=[c[1] for c in cards]
    report["device"]=names
    print("HARDWARE",names,flush=True)
    require(1<=len(cards)<=4 and allowed_cards(names),"expected T4, L4 or A100")
    out=report["outputs"]
    out["devices"]=[dict(index=i,name=n,memory=m,driver=d) for i,n,_,m,d in cards]
    out["preferred"]=GPU_ORDER[0]
    out["fallback"]=any(gpu_family(n)!=KAGGLE_GPU[SPEC["machine_shape"]] for n in names)
    jobs=partition_jobs(root)
    marker,=Path("/kaggle/input").rglob("verified-"+SPEC["dataset"]+".json")
    src=marker.parent
    require(file_hash(marker)==SPEC["media_sha256"],"unverified input version")
    verified=json.loads(marker.read_bytes())
    require(verified["run_id"]==SPEC["media_run"] and
            len(verified["files"])==dict(tum=8,ego=10)[SPEC["dataset"]],"wrong inventory")
    for name,h in verified["files"].items():
        require(Path(name).name==name and file_hash(src/name)==h,"wrong input "+name)
    out["media_sha256"]=file_hash(marker)
    wheel,=src.glob("av-*.whl")
    extra=av_install(root,wheel)
    lib=root.parent/"libz.so.1"
    shutil.copyfile(src/lib.name,lib)
    require(file_hash(lib)==verified["files"][lib.name],"video codec")
    asset,=Path("/kaggle/input").rglob("verified-assets.json")
    rows=json.loads((root/"experiments/001/results/dino-smoke/model.json").read_bytes())["files"]
    weights=root.parent/"grounding-dino-tiny"
    weights.mkdir()
    out["weights"]={}
    for rec in rows:
        name=rec["name"]
        require(Path(name).name==name,"weight path")
        p=asset.parent/"grounding-dino-tiny"/name
        q=weights/name
        shutil.copyfile(p,q)
        require(file_hash(q)==rec["sha256"],"unverified weight "+name)
        out["weights"][name]=rec["sha256"]
    require(len(out["weights"])==8,"wrong weight count")
    lane_source=root.parent/"dino_lane.py"
    lane_source.write_text(LANE,encoding="utf8")
    out["lane_sha256"]=file_hash(lane_source)
    chunks=balance(jobs,min(2,len(cards)))
    out["slots"]=[[j["number"] for j in chunk] for chunk in chunks]
    children=[]
    try:
        for (i,n,uuid,_,_),chunk in zip(cards,chunks):
            wd=root.parent/("worker-"+i)
            shutil.copytree(root/"experiments",wd/"experiments")
            restore_videos(wd,src)
            dest=wd/".local/weights"
            dest.mkdir(exist_ok=True,parents=True)
            (dest/"grounding-dino-tiny").symlink_to(weights,target_is_directory=True)
            env=decoder_env(lib,extra)
            kernels=wd/".local/kernel-cache"
            kernels.mkdir()
            env.update(CUDA_VISIBLE_DEVICES=uuid,TOKENIZERS_PARALLELISM="false",HF_HUB_OFFLINE="1",
                       PYTORCH_KERNEL_CACHE_PATH=str(kernels))
            args=[sys.executable,"-u","-B",str(lane_source),i,json.dumps(chunk),str(target)]
            print("START LANE",i,[j["number"] for j in chunk],flush=True)
            children.append((i,subprocess.Popen(args,cwd=wd,env=env)))
        out["prepare_s"]=time.perf_counter()-before
        stop=before+SPEC["timeout_seconds"]-600
        for i,child in children:
            child.wait(timeout=max(1,int(stop-time.perf_counter())))
    finally:
        for _,p in children:
            if p.poll() is None:p.terminate()
        for _,p in children:
            try:p.wait(timeout=15)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        out["exit"]={i:p.returncode for i,p in children}
        out["parts"]=[]
        for path in sorted(target.glob("job-*.json")):
            j=json.loads(path.read_bytes())
            a=j["audit"]
            out["parts"].append(dict(number=j["number"],verify=j["verify"],gpu=j["gpu"],run_s=j["run_s"],
                    verify_s=j["verify_s"],verify_exit=j["verify_exit"],receipt_sha256=file_hash(path),
                    archive=j["archive"],frames=a.get("frames"),records=a.get("records"),queries=a.get("queries"),
                    arrays=a.get("arrays"),failed=a.get("failed_queries",0),nodes=a.get("nodes"),edges=a.get("geometry")))
    require(len(children)==len(chunks) and all(x==0 for x in out["exit"].values()),"worker failure")
    require(sorted(j["number"] for j in out["parts"])==sorted(j["number"] for j in jobs),"missing part")
    out["counts"]={k:sum(j[k] for j in out["parts"]) for k in ("frames","records","queries","arrays","failed","nodes","edges")}
    print("COUNTS",out["counts"],flush=True)
