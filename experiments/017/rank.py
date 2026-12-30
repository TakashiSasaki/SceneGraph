"""Continue development-01 jobs 473..476 without changing the workstation queue."""
import concurrent.futures
import tarfile
import zipfile

PATTERNS = [
    "/catalog/.gitattributes","/catalog/queue.tsv","/catalog/journals.tsv","/catalog/packages.tsv",
    "/experiments/003/config.json","/experiments/014/preflight.json",
    "/experiments/015/*.py","/experiments/015/conditions.tsv",
    "/experiments/016/.gitattributes","/experiments/016/*.py","/experiments/016/encoder_assets.json",
    "/experiments/016/tum_sources.json","/experiments/016/tum_frames.jsonl",
    "/experiments/016/inputs/tum.jsonl","/experiments/016/queries/tum.jsonl",
    "/experiments/016/local_compare/*.py","/experiments/016/index_compare/*.py",
    "/experiments/016/k2_rank/*.py","/experiments/016/scope_grid/prefix/signals.py",
    "/reproduce/.gitattributes","/reproduce/*.py","/reproduce/assets.json",
    "/reproduce/inventory/direct-replies/tum/closed/",
    "/reproduce/inventory/direct-replies/tum/paired/through-6/eligibility.tsv",
]+["/reproduce/inventory/direct-replies/tum/**/freiburg*/"+n for n in
   ("tasks.tsv","timing.tsv","responses.jsonl.gz")]
JOBS = [
    "016/index_compare/compare_k4.py tum-all --save",
    "016/index_compare/compare_k4.py tum-all",
    "016/k2_rank/run_rank.py build tum-all-vlm-v1 --source tum-k2-v1 --require-full",
    "016/k2_rank/run_rank.py replay tum-all-vlm-v1 --original",
]
ZIPS=["016-requery-media","k2-videos-tum","k2-detector-tum"]
ZNG_SHA="f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1"


def codec(work,out):
    """Use the original Pillow 13.0 PNG compressor in an isolated decoding process."""
    from restore import fetch
    archive=work/"zlib-ng.tar.gz"
    fetch("https://codeload.github.com/zlib-ng/zlib-ng/tar.gz/refs/tags/2.3.3",
          archive,2447397,ZNG_SHA)
    with tarfile.open(archive,"r:gz") as f:
        f.extractall(work,filter="data")
    src=work/"zlib-ng-2.3.3"
    build=work/"z-build"
    cmd(["cmake","-S",src,"-B",build,"-DCMAKE_BUILD_TYPE=Release","-DZLIB_COMPAT=ON",
         "-DZLIB_ENABLE_TESTS=OFF","-DZLIBNG_ENABLE_TESTS=OFF","-DWITH_GTEST=OFF",
         "-DBUILD_SHARED_LIBS=ON"],work)
    cmd(["cmake","--build",build,"--parallel","3"],work)
    lib=build/"libz.so.1"
    out["zlib_ng"]=dict(version="2.3.3",source_sha256=ZNG_SHA,library_sha256=file_hash(lib))
    return str(lib)


DECODER = """
import sys,os,zlib,hashlib
from pathlib import Path
root=Path.cwd()
exp=root/"experiments/016"
sys.path[:0]=[sys.argv[1],str(exp)]
import av,frames
from PIL import Image,features
print("DECODER",av.__version__,Image.__version__,features.version("zlib"),zlib.ZLIB_RUNTIME_VERSION,flush=True)
catalog=list(frames.lines(exp/"inputs/tum.jsonl"))
ids={r["frame_id"] for r in catalog}
allrows=list(frames.lines(exp/"tum_frames.jsonl"))
ref={r["frame_id"]:r for r in allrows}
clips=frames.load(exp/"tum_sources.json")["clips"]
first=catalog[0]
i,t,im,meta=next(frames.decode(exp,clips[0]))
assert hashlib.sha256(im.tobytes()).hexdigest()==ref[first["frame_id"]]["rgb_sha256"]
p=root/".local/probe.png"
im.save(p,format="PNG")
print("PROBE",frames.digest(p),first["sha256"],flush=True)
if frames.digest(p)!=first["sha256"]:
    raise ValueError("compressor mismatch before full decode")
count=frames.replay(exp/"tum_sources.json",allrows,ids,root/".local/data/tum016/K2")
print("REPLAY",count,flush=True)
"""


def read(path):
    return json.loads(path.read_bytes())


def prepare_media(root,exp,out):
    from restore import fetch
    cache=root/".local/evidence"
    clips=read(exp/"tum_sources.json")["clips"]
    videos={(exp/c["path"]).resolve().relative_to(root).as_posix():(c["sha256"],c["bytes"]) for c in clips}
    require(len(videos)==6,"video sources")
    print("PREPARE release archives",flush=True)
    cmd([sys.executable,"-B","-S","reproduce/restore.py","--download-only","--cache",cache,*ZIPS],
        root,timeout=1200)
    out["archives"]={k:file_hash(cache/(k+".zip")) for k in ZIPS}
    for name in ZIPS[:2]:
        with zipfile.ZipFile(cache/(name+".zip")) as z:
            for path,h,n in json.loads(z.read("index.json")):
                if path not in videos:
                    continue
                require(videos[path]==(h,n),path)
                b=z.read("sha256/"+h)
                require(len(b)==n and digest(b)==h,path)
                dest=root/path
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.open("xb").write(b)
    require(all((root/p).is_file() for p in videos),"video count")
    api=root.parent/"av-wheel.txt"
    api.write_text("av==19.1.0 --hash=sha256:11b038fd6a842030fb7d2bc9bb43c1fe3fe57009f98fe7c9ac9a5c26e1c4c190\n")
    extra=root.parent/"python"
    cmd([sys.executable,"-m","pip","install","--require-hashes","--only-binary=:all:",
         "--no-deps","--target",extra,"-r",api],root)
    sys.path.insert(0,str(extra))
    import av
    import frames
    require(av.__version__=="19.1.0","decoder version")
    out["decoder"]=av.__version__
    catalog=list(frames.lines(exp/"inputs/tum.jsonl"))
    ids={r["frame_id"] for r in catalog}
    require(len(ids)==len(catalog)==1185,"K2 input coverage")
    print("PREPARE replay 6 clips",flush=True)
    lib=codec(root.parent,out)
    proc=subprocess.run([sys.executable,"-B","-u","-c",DECODER,str(extra)],cwd=root,
        env={**os.environ,"LD_PRELOAD":lib},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
        text=True,timeout=1200)
    print(proc.stdout[-1200:],flush=True)
    out["decode_log"]=proc.stdout[-1200:]
    require(proc.returncode==0 and "REPLAY 1185" in proc.stdout,"exact PNG replay")
    out["frames"]=len(ids)
    for row in catalog:
        require(file_hash(root/row["path"])==row["sha256"],"frame bytes "+row["id"])
    print("VERIFIED 1185 frames and timestamps",flush=True)
    restored=cmd([sys.executable,"-B","-S","reproduce/tum_closeout.py","--archives",cache,
                  "--restore",exp/"runs/tum-k2-v1"],root,timeout=1800)
    require("raw files checked 53424 of 53424" in restored,"incomplete restoration")
    print(restored,flush=True)
    out["restoration"]=restored.splitlines()[-3:]


def models_for_rank(root,exp,out):
    from restore import fetch
    entries=[]
    for model in read(exp/"encoder_assets.json"):
        for f in model["files"]:
            path=root/f["path"]
            url="https://huggingface.co/"+model["repo"]+"/resolve/"+model["revision"]+"/"+path.name
            entries.append((url,path,f["size"],f["sha256"]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        fut=[pool.submit(fetch,*e) for e in entries]
        for f in fut:
            f.result()
    out["encoder_files"]=len(entries)
    print("VERIFIED",len(entries),"encoder files",flush=True)


def execute(root,exp,k,command,out):
    pieces=command.split()
    argv=[sys.executable,"-B","-u",str(root/"experiments"/pieces[0]),*pieces[1:]]
    phase=dict(number=k,command=command,started=utc())
    out["phases"].append(phase)
    start=time.perf_counter()
    print("JOB",k,command,flush=True)
    try:
        proc=subprocess.run(argv,cwd=root,timeout=6600)
        phase["exit"]=proc.returncode
        require(proc.returncode==0,"job "+str(k))
    finally:
        phase["seconds"]=time.perf_counter()-start
        phase["finished"]=utc()
        print("PHASE",phase,flush=True)


def task(root,target,report):
    exp=root/"experiments/016"
    report["device"]="cpu"
    os.environ.update(CUDA_VISIBLE_DEVICES="",PYTHONDONTWRITEBYTECODE="1",
                      OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1")
    sys.path[:0]=[str(root/"reproduce"),str(exp)]
    out=report["outputs"]
    out["phases"]=[]
    with (root/"catalog/queue.tsv").open(encoding="utf8") as f:
        jobs={int(r["number"]):r for r in csv.DictReader(f,delimiter="\t")}
    for i,s in enumerate(JOBS,473):
        require(jobs[i]["command"]==s and file_hash(root/jobs[i]["script"])==jobs[i]["script_sha256"],
                "not the registered script "+str(i))
    index=exp/"index_compare/reports/tum-all-v1"
    rank=exp/"k2_rank/reports/tum-all-vlm-v1"
    raw=exp/"k2_rank/.local/runs/tum-all-vlm-v1"
    require(not any(p.exists() for p in [index,rank,raw]),"output exists")
    try:
        prepare_media(root,exp,out)
        for i,s in enumerate(JOBS,473):
            if i==475:
                models_for_rank(root,exp,out)
            execute(root,exp,i,s,out)
            if i==474:
                spec=read(index/"summary.json")["spec"]
                require(spec["images"]==1185 and spec["partitions"]==336 and spec["rows"]==12000,
                        "index and query coverage")
                out["index"]={k:spec[k] for k in ("images","partitions","rows","index_sha256")}
            if i==476:
                r=read(rank/"receipt.json")
                require(r["rows"]==1920 and r["tasks"]==r["attempts"],"rank coverage")
                out["rank"]={k:r[k] for k in ("config_sha256","rows","tasks","attempts","seconds_including_load")}
    finally:
        for label,folder in [("index",index),("rank",rank),("evidence",raw)]:
            if not folder.is_dir():
                continue
            dst=target/(label+".zip")
            with zipfile.ZipFile(dst,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for f in sorted(folder.rglob("*")):
                    if f.is_file() and f.name!="writer.lock":
                        z.write(f,f.relative_to(root).as_posix())
            out.setdefault("files",{})[dst.name]=dict(size=dst.stat().st_size,sha256=file_hash(dst))
        save(target/"phases.json",out)
