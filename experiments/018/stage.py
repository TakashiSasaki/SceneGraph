"""Run independently registered staged R1 jobs on Kaggle, with a wall-time reserve for replay."""
import re,shlex
PATTERNS+=ASSET_PATTERNS+["/experiments/016/local_compare/*.py",
                            "/experiments/016/local_compare/.gitattributes"]

def staged_jobs(root):
    exp=root/"experiments/016"
    with (root/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        q={int(r["number"]):r for r in csv.DictReader(f,delimiter="\t")}
    with (exp/"frame_stage/plan/runs.tsv").open(encoding="utf-8-sig",newline="") as f:
        runs={(r["dataset"],r["clip_id"],r["part"],r["model"]):r for r in csv.DictReader(f,delimiter="\t")}
    jobs=[]
    for n in SPEC["jobs"]:
        j=q[n];k=q[n+1]
        args=j["command"].split()[2:]
        require(len(args)==4 and args[0]==SPEC["dataset"] and tuple(args) in runs,"not a planned video")
        for row,mode in ((j,"run"),(k,"verify")):
            require(row["command"]==" ".join(["016/frame_stage/run_stage.py",mode,*args]) and
                    file_hash(root/row["script"])==row["script_sha256"],"bad stage command")
        r=runs[tuple(args)]
        require(int(r["planned_records"])==2*int(r["frames"]),"registration count")
        jobs.append(dict(number=n,verify=n+1,args=args,name=r["run"],frames=int(r["frames"]),order=r["ordered_ids"]))
    require(0<len(jobs)<=20 and len({r["name"] for r in jobs})==len(jobs),"bad stage selection")
    return jobs

def resume_jobs(root,jobs,mount):
    available={}
    assigned={j["number"] for j in jobs}
    for rid,h in SPEC["resume"].items():
        report,=[p for p in mount.rglob("result.json") if file_hash(p)==h]
        obj=json.loads(report.read_bytes())
        require(obj["run_id"]==rid and obj["base"]==SPEC["base"] and obj["success"]
                and obj["outputs"]["media_sha256"]==SPEC["media_sha256"],"wrong predecessor")
        for j in obj["outputs"]["staged"]:
            if j["number"] not in assigned:continue
            require(not j["all_complete"] and j["number"] not in available,"completed or duplicate job")
            arc=j["archive"]
            require(Path(arc["name"]).name==arc["name"],"archive name")
            available[j["number"]]=(report.parent/arc["name"],arc,j["records"]//2)
    require(set(available)==set(SPEC["continuations"]) & assigned,"unresolved partial run")
    for j in jobs:
        if j["number"] not in available:continue
        path,a,count=available[j["number"]]
        require(path.name==j["name"]+".zip" and path.stat().st_size==a["bytes"] and
                file_hash(path)==a["sha256"],"changed partial run")
        dest=root/"experiments/016/frame_stage/runs"/j["name"]
        require(not dest.exists(),"duplicate resume")
        with zipfile.ZipFile(path) as z:
            for e in z.infolist():
                p=(dest/e.filename).resolve()
                require(p.is_relative_to(dest) and not p.exists() and not e.is_dir() and
                        "\\" not in e.filename,"bad path in continuation")
                p.parent.mkdir(exist_ok=True,parents=True)
                with z.open(e) as f,p.open("xb") as w:shutil.copyfileobj(f,w)
        j["continued_from"]=a["sha256"]
        j["previous_frames"]=count

def task(root,target,report):
    start=time.monotonic()
    normalize(root)
    raw=cmd(["nvidia-smi","--query-gpu=index,name,uuid,memory.total,driver_version","--format=csv,noheader"],root)
    cards=[[v.strip() for v in line.split(",")] for line in raw.splitlines()]
    names=[c[1] for c in cards]
    require(1<=len(cards)<=2 and allowed_cards(names),"unexpected accelerator")
    print("HARDWARE",names,flush=True)
    out=report["outputs"]
    report["device"]=names
    out["devices"]=[dict(index=i,name=n,memory=m,driver=d) for i,n,_,m,d in cards]
    out["preferred"]=GPU_ORDER[0]
    out["fallback"]=any(gpu_family(n)!=KAGGLE_GPU[SPEC["machine_shape"]] for n in names)
    jobs=staged_jobs(root)
    mount=Path("/kaggle/input")
    media,=mount.rglob("verified-"+SPEC["dataset"]+".json")
    require(file_hash(media)==SPEC["media_sha256"],"unverified input videos")
    info=json.loads(media.read_bytes())
    require(info["run_id"]==SPEC["media_run"],"media mismatched")
    out["media_sha256"]=file_hash(media)
    wheel,=media.parent.glob("av-*.whl")
    extra=av_install(root,wheel)
    lib=root.parent/"libz.so.1"
    shutil.copyfile(media.parent/lib.name,lib)
    require(file_hash(lib)==info["files"][lib.name],"codec mismatch")
    marker,=mount.rglob("verified-assets.json")
    require(file_hash(marker)==SPEC["assets_sha256"],"resource identity")
    pins=bind_inputs(root,marker.parent)
    server,env=unpack(marker.parent,root.parent)
    pins["linux/llama-server"]=file_hash(server)
    require(pins["linux/llama-server"]==SPEC["server_sha256"],"unexpected binary")
    out["pins_sha256"]=save(target/"pins.json",pins)
    launcher=server.parent/"sg-server"
    launcher.write_text("#!/bin/sh\nexport LD_LIBRARY_PATH="+shlex.quote(env["LD_LIBRARY_PATH"])+
                         "\nexec "+shlex.quote(str(server))+' -lv 4 "$@"\n',encoding="utf8")
    launcher.chmod(0o755)
    source=root.parent/"stage_lane.py"
    source.write_text(LANE,encoding="utf8")
    out["lane_sha256"]=file_hash(source)
    chunks=[jobs] if len(cards)==1 else [[j for j in jobs if j["args"][-1]==model] for model in ("Q","G")]
    if any(not v for v in chunks):chunks=[jobs[i::2] for i in range(2)]
    chunks=[v for v in chunks if v]
    out["lanes"]=[[j["number"] for j in v] for v in chunks]
    print("LANES",out["lanes"],flush=True)
    soft=start+SPEC["work_s"]
    hard=soft+SPEC["reserve_s"]
    children=[]
    try:
        for (i,name,uuid,_,_),chunk in zip(cards,chunks):
            wd=root.parent/("stage-"+i)
            shutil.copytree(root/"experiments",wd/"experiments")
            restore_videos(wd,media.parent)
            (wd/".local").mkdir(parents=True,exist_ok=True)
            (wd/".local/weights").symlink_to(root/".local/weights",target_is_directory=True)
            resume_jobs(wd,chunk,mount)
            childenv=decoder_env(lib,extra)
            childenv.update(CUDA_VISIBLE_DEVICES=uuid,HF_HUB_OFFLINE="1",TOKENIZERS_PARALLELISM="false")
            config=dict(index=i,device=name,jobs=chunk,soft=soft,hard=hard,launcher=str(launcher),server=str(server),
                        target=str(target),pins=pins)
            args=[sys.executable,"-B","-u",str(source),json.dumps(config)]
            children.append((i,subprocess.Popen(args,cwd=wd,env=childenv,start_new_session=True)))
        out["prepare_s"]=time.monotonic()-start
        for _,p in children:p.wait(timeout=max(1,int(hard+600-time.monotonic())))
    finally:
        import signal
        for _,p in children:
            if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
        for _,p in children:
            try:p.wait(timeout=20)
            except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
        out["exit"]={i:p.returncode for i,p in children}
        out["staged"]=[]
        for path in sorted(target.glob("stage-*.json")):
            j=json.loads(path.read_bytes())
            keep=("number","verify","gpu","run_s","verify_s","frames","previous_frames","archive")
            row={k:j[k] for k in keep if k in j}
            row.update(receipt_sha256=file_hash(path))
            row.update({k:j["audit"][k] for k in ("frames_replayed","records","all_complete","tasks_replayed")})
            out["staged"].append(row)
    require(len(children)==len(chunks) and all(v==0 for v in out["exit"].values()),"worker failure")
    require(all(any(j["gpu"]==i for j in out["staged"]) for i in out["exit"]),"empty worker")
    require(len(set(j["number"] for j in out["staged"]))==len(out["staged"]),"duplicate output")
    out["counts"]={"full_jobs":sum(j["all_complete"] for j in out["staged"]),
                   "new_frames":sum(j["records"]//2-j.get("previous_frames",0) for j in out["staged"])}
    print("COUNTS",out["counts"],flush=True)
