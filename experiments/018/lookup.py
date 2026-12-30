"""CPU-only DINO search. Read verified per-clip archives, save results and independently replay them."""
PATTERNS += ["/experiments/016/queries/*.jsonl","/experiments/016/frame_mix/plan/",
             "/experiments/016/frame_mix/reports/control/D/","/experiments/016/measurements/box-temporal-full-v1.json",
             "/experiments/016/frame_mix/*.py","/experiments/016/frame_mix/.gitattributes",
             "/experiments/016/local_compare/*.py","/experiments/016/local_compare/.gitattributes"]
BOX="ego_7115c084e3af"

def query_jobs(root,ds):
    exp=root/"experiments/016"
    with (root/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        jobs={r["command"]:r for r in csv.DictReader(f,delimiter="\t")}
    work=[]
    for c in json.loads((exp/(ds+"_sources.json")).read_bytes())["clips"]:
        clip=c["clip_id"]
        pair=[]
        for save in [True,False]:
            command=f"016/frame_mix/lookup.py {ds} {clip} D"+(" --save" if save else "")
            row=jobs[command]
            require(file_hash(root/row["script"])==row["script_sha256"],"lookup code mismatch")
            pair.append((int(row["number"]),command))
        require(pair[0][0]+1==pair[1][0],"unregistered replay")
        work.append((clip,pair))
    require(len(work)==dict(tum=6,ego=8)[ds],"incomplete registration")
    return work

def release_parents(root,ds,*,control_only=False):
    # Use the released K2 detector-only snapshot, including its original logs.
    # The full live VLM run has different append-only logs and must stay independent.
    names=[] if control_only else [("k2-detector-"+ds,".local/k2-detectors-016/runs/"+ds+"-k2-v1/",ds+"-k2-v1")]
    if ds=="ego":
        names.extend(("016-inventory","experiments/016/runs/"+run+"/",run)
                     for run in ("box-gap-v1","box-k2-v1"))
    cache=root/".local/evidence"
    keys=sorted({row[0] for row in names})
    cmd([sys.executable,"-B","-S","reproduce/restore.py","--download-only","--cache",cache,*keys],
        root,timeout=1800)
    registry=json.loads((root/"reproduce/assets.json").read_bytes())["files"]
    known={"tum-k2-v1":27267,"ego-k2-v1":21057,"box-k2-v1":1393,"box-gap-v1":11742}
    proof={}
    for key,prefix,name in names:
        p=cache/(key+".zip")
        require(file_hash(p)==registry[key]["sha256"],"changed K2 snapshot")
        dest=root/"experiments/016/runs"/name
        count=0
        with zipfile.ZipFile(p) as z:
            for path,h,n in json.loads(z.read("index.json")):
                if not path.startswith(prefix):continue
                rel=path[len(prefix):]
                out=(dest/rel).resolve()
                require(out.is_relative_to(dest) and not out.exists() and "\\" not in rel,"invalid K2 entry")
                data=z.read("sha256/"+h)
                require(digest(data)==h and len(data)==n,"bad K2 payload")
                out.parent.mkdir(parents=True,exist_ok=True)
                with out.open("xb") as f:f.write(data)
                count+=1
        require(count==known[name],"unexpected snapshot count")
        proof[name]={"sha256":registry[key]["sha256"],"release":key,"files":count}
        print("K2",name,count,flush=True)
    return proof

def imports(root,mount,ds):
    allowed={}
    with (root/"experiments/016/frame_dino/plan/runs.tsv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            if r["dataset"]==ds and r["action"]=="run":
                allowed[Path(r["path"]).name+".zip"]=r
    found={}
    sources=list(mount.rglob("result.json"))
    for rid,h in SPEC["detectors"].items():
        p,=[a for a in sources if file_hash(a)==h]
        x=json.loads(p.read_bytes())
        require(x["success"] and x["run_id"]==rid and x["base"]==SPEC["base"] and
                x["outputs"]["media_sha256"]==SPEC["media_sha256"],"wrong inference stage")
        for record in x["outputs"]["parts"]:
            a=record["archive"]
            name=a["name"]
            require(name in allowed and name not in found and record["verify_exit"]==0 and
                    record["frames"]==int(allowed[name]["frames"]),"wrong clip set")
            found[name]=(p.parent/name,a)
    require(found.keys()==allowed.keys(),"missing clips")
    return found

def extract(path,expected,root):
    dest=root/"experiments/016/frame_dino/runs"/path.stem
    require(not dest.exists() and path.stat().st_size==expected["bytes"] and
            file_hash(path)==expected["sha256"],"changed DINO archive")
    with zipfile.ZipFile(path) as z:
        for e in z.infolist():
            out=(dest/e.filename).resolve()
            require(out.is_relative_to(dest) and not out.exists() and "\\" not in e.filename and
                    not e.is_dir(),"invalid detector file")
            out.parent.mkdir(parents=True,exist_ok=True)
            with z.open(e) as inp,out.open("xb") as f:shutil.copyfileobj(inp,f)
    return dest

def one(root,clip,jobs,env):
    exp=root/"experiments/016"
    log=[]
    for n,command in jobs:
        t=time.perf_counter()
        when=utc()
        path,*args=command.split()
        p=subprocess.run([sys.executable,"-B","-u",str(root/"experiments"/path),*args],cwd=root,
                         env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=5400)
        s=time.perf_counter()-t
        print(n,p.returncode,round(s,3),p.stdout.decode("utf8","replace")[-900:],flush=True)
        require(p.returncode==0,"lookup failed "+str(n))
        log.append(dict(number=n,command=command,started=when,finished=utc(),seconds=s,exit=p.returncode,
                        stdout=p.stdout.decode("utf8")))
    require(log[0]["stdout"]==log[1]["stdout"],"different replay")
    folder=exp/"frame_mix/reports"/clip/"D"
    proof=json.loads((folder/"proof.json").read_bytes())
    require(all(file_hash(folder/k)==v for k,v in proof["files"].items()),"wrong lookup file")
    return clip,log,folder

def control(root,env):
    p=subprocess.run([sys.executable,"-B","experiments/016/frame_mix/lookup.py","ego",BOX,"D","--control"],
                     cwd=root,env=env,stdout=subprocess.PIPE,text=True,encoding="utf8",timeout=1800,check=True)
    print("CONTROL",p.stdout.strip(),flush=True)
    return p.stdout.strip()

def compare_control(original,current):
    import gzip
    proof="proof.json"
    required={"answers.json.gz","origins.json.gz","metrics.tsv"}
    pins=[json.loads(group[proof]) for group in (original,current)]
    details={}
    for pin,group in zip(pins,(original,current)):
        require(group.keys()==required|{proof} and pin["files"]=={k:digest(group[k]) for k in required},
                "invalid control files")
    require(digest(original[proof].strip())=="7d472481f57d66e8aabb820554aaf1835f0c61a7b724aa07235959e2c6ca159e",
            "not the registered PC control")
    require({k:v for k,v in pins[0].items() if k!="files"}=={k:v for k,v in pins[1].items() if k!="files"},
            "control sources, questions or programs changed")
    for name in sorted(required):
        old,new=original[name],current[name]
        uncompress=gzip.decompress if name.endswith(".gz") else bytes
        left,right=uncompress(old),uncompress(new)
        print("CONTROL_BYTES",name,len(old),len(new),old==new,left==right,flush=True)
        require(left==right,"changed decompressed control "+name)
        details[name]=dict(pc_sha256=digest(old),worker_sha256=digest(new),payload_sha256=digest(left),
                           pc_bytes=len(old),worker_bytes=len(new),payload_bytes=len(left),
                           identical_bytes=old==new,identical_payload=True)
    return details

def native_control(root,env,target,out):
    # Both directories are inside this worker's disposable, isolated checkout.
    parent=root/"experiments/016/frame_mix/reports/control"
    folder=parent/"D"
    archived=parent/"pc-original"
    require(folder.resolve()==folder and folder.is_dir() and not archived.exists(),"unexpected control path")
    folder.rename(archived)
    p=subprocess.run([sys.executable,"-B","experiments/016/frame_mix/lookup.py","ego",BOX,"D",
                      "--control","--save"],cwd=root,env=env,stdout=subprocess.PIPE,text=True,
                     encoding="utf8",timeout=1800,check=True)
    out["control"]=control(root,env)
    require(p.stdout.strip()==out["control"],"different native control replay")
    def read_all(f):return {x.name:x.read_bytes() for x in f.iterdir()}
    current=read_all(folder)
    require(set(current)=={"answers.json.gz","origins.json.gz","metrics.tsv","proof.json"},"control contents")
    dest=target/"box-control.zip"
    with zipfile.ZipFile(dest,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for name,raw in current.items():z.writestr(name,raw)
    out["control_archive"]=dict(name=dest.name,sha256=file_hash(dest),bytes=dest.stat().st_size)
    out["control_comparison"]=compare_control(read_all(archived),current)

def task(root,target,report):
    report["device"]="CPU"
    out=report["outputs"]
    ds=SPEC["dataset"]
    normalize(root)
    jobs=query_jobs(root,ds)
    mount=Path("/kaggle/input")
    marker,=mount.rglob("verified-"+ds+".json")
    require(file_hash(marker)==SPEC["media_sha256"],"wrong media marker")
    verified=json.loads(marker.read_bytes())
    require(verified["run_id"]==SPEC["media_run"],"wrong media version")
    wheel,=marker.parent.glob("av-*.whl")
    extra=av_install(root,wheel)
    lib=root.parent/"libz.so.1"
    shutil.copyfile(marker.parent/lib.name,lib)
    require(file_hash(lib)==verified["files"][lib.name],"wrong codec")
    env=decoder_env(lib,extra)
    env["CUDA_VISIBLE_DEVICES"]=""
    blobs=imports(root,mount,ds)
    out["sources"]=release_parents(root,ds)
    out["media_sha256"]=SPEC["media_sha256"]
    if ds=="ego":
        native_control(root,env,target,out)
    print("LOOKUP",ds,len(jobs),len(blobs),flush=True)
    def study(item):
        clip,commands=item
        paths=[extract(p,a,root) for n,(p,a) in blobs.items() if n.startswith("fd-v1-"+ds+"-"+clip+"-")]
        require(len(paths)==(1 if clip==BOX else 3),"wrong clip inputs")
        return one(root,clip,commands,env)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(study,jobs))
    file=target/("lookup-"+ds+".zip")
    records=[]
    with zipfile.ZipFile(file,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for clip,rows,folder in results:
            for p in sorted(folder.iterdir()):
                require(p.name in {"metrics.tsv","repeat.tsv","origins.json.gz","answers.json.gz","proof.json"},
                        "unexpected lookup file")
                z.write(p,p.relative_to(root).as_posix())
            records.extend(rows)
    out["phases"]=records
    out["archive"]=dict(name=file.name,bytes=file.stat().st_size,sha256=file_hash(file))
    # Compact graph-only copies let analysts work without expanding the raw detector archives.
    graphs=target/("graphs-"+ds+".zip")
    runs={}
    exp=root/"experiments/016"
    with zipfile.ZipFile(graphs,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for clip,_,folder in results:
            for run,files in json.loads((folder/"proof.json").read_bytes())["source"].items():
                h=files["predictions.jsonl"]
                if run in runs:
                    require(h==runs[run],"inconsistent shared graphs")
                    continue
                p=exp/("frame_dino/runs" if run.startswith("fd-v1-") else "runs")/run/"predictions.jsonl"
                require(p.resolve().is_relative_to(exp) and Path(run).name==run and file_hash(p)==h,"bad graph input")
                z.write(p,run+".jsonl")
                runs[run]=h
    require(len(runs)==dict(tum=19,ego=25)[ds],"wrong graph count")
    out["graphs"]=dict(name=graphs.name,bytes=graphs.stat().st_size,sha256=file_hash(graphs),runs=len(runs))
    print("LOOKUP COMPLETE",len(records),out["archive"],flush=True)
