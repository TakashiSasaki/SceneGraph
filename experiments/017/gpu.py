"""Run the 36 registered core conditions on dev8. Original prompts and scoring only."""
import contextlib
import gc
import re
import shlex
import signal
import zipfile

IMAGES = ("154bf3c92a7c6d27","ec724ef6386c46fd","a9e4e1c802bcaee5","30bb036c85129c7d",
          "0be6fd5c4b8b2f0c","44c70f423305ccde","9d7b2b69e8859bc9","1d7929b66a611ea8")
PATTERNS = ASSET_PATTERNS+[
    "/experiments/003/config.json","/experiments/014/preflight.json",
    "/experiments/015/*.py","/experiments/015/*.md","/experiments/015/conditions.tsv",
    "/experiments/015/dataset/dev8.jsonl","/experiments/015/dataset/dev40.jsonl",
    "/experiments/015/dataset/evaluation/dev40-annotations.jsonl",
    "/experiments/015/measurements/dev8-v1.json",
]+["/experiments/003/images/"+k+".jpg" for k in IMAGES]


def load_json(p):
    return json.loads(p.read_bytes())


def bind_inputs(root,source):
    expected=assets(root)
    require(load_json(source/"verified-assets.json")==expected,"wrong model inventory")
    pins={}
    for key,row in expected.items():
        p=source/key
        require(p.is_file() and p.stat().st_size==row["size"] and file_hash(p)==row["sha256"],"asset mismatch "+key)
        pins[key]=row["sha256"]
        if not key.startswith("runtime/"):
            link=root/".local/weights"/key
            link.parent.mkdir(parents=True,exist_ok=True)
            link.symlink_to(p)
    return pins


def adapt(root,server,pins):
    sys.path.insert(0,str(root/"experiments/015"))
    import run_core as core, vision as v
    v.BINARY=core.BINARY=server
    require([r["id"] for r in core.select("dev8")]==list(IMAGES),"dev8 identity")
    for row in v.WEIGHTS:
        key=next(k for k in pins if k.split("/")[-1]==Path(row["path"].replace("\\","/")).name)
        require(pins[key]==row["expected"],"wrong VLM weight")
        row["path"]=str(root/".local/weights"/key)
    # The original verifier requires a .exe and Windows DLLs. Verify the
    # authenticated Linux archives and resolved weights in this worker instead.
    def check_inputs():
        for row in v.WEIGHTS:
            require(Path(row["path"]).is_file(),"model link")
        require(file_hash(server)==pins["linux/llama-server"],"Linux binary changed")
        return dict(pins)
    core.check_model_files=check_inputs
    return core,v


def compare_scores(root,folder,target,out):
    import evaluate_core as e
    result=e.evaluate(folder)
    ref=load_json(root/"experiments/015/measurements/dev8-v1.json")
    require(result["complete"] and result["planned_images"]==8 and result["planned_graphs"]==288
            and result["pending_graphs"]==0,"graph coverage")
    require(result["annotation_sha256"]==ref["annotation_sha256"] and
            result["aliases_sha256"]==ref["aliases_sha256"],"reference changed")
    rows=[]
    fields=("hit","both","endpoints","reverse","e","normal_empty","missing")
    for name,group in sorted(result["selected"]["rows"].items()):
        old={r["id"]:r for r in ref["selected"]["rows"][name]}
        require(len(group)==8 and set(old)==set(IMAGES),"score IDs")
        for r in group:
            prev=old[r["id"]]
            rows.append(dict(condition=name,image=r["id"],source={k:prev[k] for k in fields},
                             kaggle={k:r[k] for k in fields}))
    require(len(set((r["condition"],r["image"]) for r in rows))==len(rows)==288,"score count")
    out["evaluation"]=dict(graphs=len(rows),per_field_match={k:sum(
        r["source"][k]==r["kaggle"][k] for r in rows) for k in fields},
        all_fields_match=sum(r["source"]==r["kaggle"] for r in rows),
        scores_sha256=save(target/"scores.json",result),pairs_sha256=save(target/"pairs.json",rows))


def pack_trial(folder,target,out):
    archive=target/"dev8.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name!="writer.lock":
                z.write(p,p.relative_to(folder).as_posix())
    out["archive"]=dict(name=archive.name,size=archive.stat().st_size,sha256=file_hash(archive))
    if (folder/"summary.json").exists():
        out["summary"]=load_json(folder/"summary.json")


def task(root,target,report):
    import torch
    count=torch.cuda.device_count()
    names=[torch.cuda.get_device_name(i) for i in range(count)]
    require(torch.cuda.is_available() and names and all("T4" in n for n in names),"T4 required")
    report["device"]=names
    report["driver"]=cmd(["nvidia-smi","--query-gpu=name,driver_version,memory.total","--format=csv"],root)
    report["cuda"]=torch.version.cuda
    print("GPU",report["driver"],flush=True)
    markers=list(Path("/kaggle/input").rglob("verified-assets.json"))
    require(len(markers)==1,"expected the verified private preparation output")
    source=markers[0].parent
    t=time.perf_counter()
    pins=bind_inputs(root,source)
    server,env=unpack(source,root.parent)
    pins["linux/llama-server"]=file_hash(server)
    out=report["outputs"]
    out["pins_sha256"]=save(target/"pins.json",pins)
    out["model_verification_s"]=time.perf_counter()-t
    # Limit the release libraries and verbose placement diagnostics to the server.
    launcher=server.parent/"sg-server"
    launcher.write_text("#!/bin/sh\nexport LD_LIBRARY_PATH="+shlex.quote(env["LD_LIBRARY_PATH"])+
                        "\nexec "+shlex.quote(str(server))+' -lv 4 "$@"\n',encoding="utf8")
    launcher.chmod(0o755)
    core,v=adapt(root,server,pins)
    v.BINARY=core.BINARY=launcher
    run_name=SPEC["run_id"]
    folder=core.HERE/"runs"/run_name
    before=os.environ.copy()
    history=out["stages"]=[]
    original=v.Server
    def expire(signum,frame):
        raise TimeoutError("stopping early to seal the partial run")
    signal.signal(signal.SIGALRM,expire)
    signal.alarm(SPEC["timeout_seconds"]-900)
    def phase(name):
        r=dict(stage=name,started_utc=utc())
        history.append(r)
        start=time.perf_counter()
        args=sys.argv
        try:
            sys.argv=["run_core.py",run_name,"dev8",name]
            core.main()
            r["ok"]=True
        finally:
            sys.argv=args
            r.update(seconds=time.perf_counter()-start,finished_utc=utc())
            print("PHASE",r,flush=True)
    try:
        os.environ.update(HF_HUB_OFFLINE="1",TOKENIZERS_PARALLELISM="false")
        phase("D")
        summary=load_json(folder/"summary.json")
        require(summary["outcomes"].get("ok",0)>=88,"detector requests")
        gc.collect()
        torch.cuda.empty_cache()
        with contextlib.ExitStack() as stack:
            # Keep both servers resident on distinct GPUs when available.
            # Serialize the journal writer, never share an active request.
            active={}
            @contextlib.contextmanager
            def obtain(m,f):
                require(f==folder,"server ownership")
                if m in active:
                    yield active[m]
                    return
                manager=stack if count>=2 else contextlib.ExitStack()
                try:
                    env_copy=os.environ.copy()
                    try:
                        os.environ["CUDA_VISIBLE_DEVICES"]=str(int(m=="G" and count>=2))
                        obj=manager.enter_context(original(m,f).running())
                    finally:
                        if "CUDA_VISIBLE_DEVICES" in env_copy:
                            os.environ["CUDA_VISIBLE_DEVICES"]=env_copy["CUDA_VISIBLE_DEVICES"]
                        else:
                            os.environ.pop("CUDA_VISIBLE_DEVICES",None)
                    log=(obj.folder/"server.log").read_text(encoding="utf8",errors="replace")
                    placement=re.search(r"offloaded\s+(\d+)/(\d+)\s+layers",log)
                    if not placement or "CUDA" not in log:
                        print("CHECK SERVER",log[-1600:],flush=True)
                        raise ValueError("check CUDA model placement")
                    loaded,total=map(int,placement.groups())
                    require(loaded>0,"no layers offloaded")
                    out.setdefault("servers",[]).append(dict(model=m,loaded=loaded,total=total,
                        gpu=int(m=="G" and count>=2),startup=load_json(obj.folder/"ready.json")))
                    if count>=2:
                        active[m]=obj
                    yield obj
                finally:
                    if count<2:
                        manager.close()
            class Lease:
                def __init__(self,m,f):
                    self.args=(m,f)
                def running(self):
                    return obtain(*self.args)
            v.Server=core.Server=Lease
            for name in ("Q","G","linksQ","linksG","assemble"):
                phase(name)
        compare_scores(root,folder,target,out)
    finally:
        signal.alarm(0)
        for k in ("HF_HUB_OFFLINE","TOKENIZERS_PARALLELISM"):
            if k in before:
                os.environ[k]=before[k]
            else:
                os.environ.pop(k,None)
        if folder.is_dir():
            pack_trial(folder,target,out)
    require(out["summary"]["first_open"] is None and
            out["summary"]["attempts"]==out["summary"]["attempt_ends"],"unresolved tasks")
