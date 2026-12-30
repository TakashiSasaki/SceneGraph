"""Prepare verified frame inputs once on a CPU; do not place weights, tokens or PC data here."""
import os
import shutil
import tarfile
import zipfile
import concurrent.futures

PATTERNS=[
    "/catalog/.gitattributes","/catalog/queue.tsv","/experiments/.gitattributes",
    "/experiments/001/results/dino-smoke/model.json","/experiments/003/config.json",
    "/experiments/014/preflight.json","/experiments/015/.gitattributes","/experiments/015/*.py",
    "/experiments/015/conditions.tsv","/experiments/016/.gitattributes","/experiments/016/*.py",
    "/experiments/016/conditions.tsv","/experiments/016/ego_attribution.json",
    "/experiments/016/*_sources.json","/experiments/016/*_frames.jsonl",
    "/experiments/016/inputs/tum.jsonl","/experiments/016/inputs/ego.jsonl",
    "/experiments/016/frame_inputs/","/experiments/016/frame_stage/plan/",
    "/experiments/016/frame_stage/*.py","/experiments/016/frame_stage/.gitattributes",
    "/experiments/016/frame_dino/plan/","/experiments/016/frame_dino/*.py",
    "/experiments/016/frame_dino/.gitattributes","/experiments/016/frame_one/*.py",
    "/experiments/016/objects_replica/record/reconstruct.py",
    "/reproduce/.gitattributes","/reproduce/*.py","/reproduce/assets.json",
]
AV_SHA="11b038fd6a842030fb7d2bc9bb43c1fe3fe57009f98fe7c9ac9a5c26e1c4c190"

def normalize(root):
    # Git does not impose CRLF on the 001 manifest, but the original lock includes its bytes.
    exp=root/"experiments/016"
    deps=json.loads((exp/"frame_dino/plan/lock.json").read_bytes())["dependencies"]
    for k,h in deps.items():
        p=exp/k
        if file_hash(p)!=h:
            require(k=="../001/results/dino-smoke/model.json","different pinned file "+k)
            raw=p.read_bytes().replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")
            require(digest(raw)==h,"unrecognized model metadata")
            p.write_bytes(raw)

def av_install(root,wheel):
    require(file_hash(wheel)==AV_SHA,"PyAV wheel mismatch")
    extra=root.parent/"python"
    cmd([sys.executable,"-m","pip","install","--no-index","--no-deps","--target",extra,wheel],root)
    return extra

def decoder_env(lib,extra):
    return {**os.environ,"LD_PRELOAD":str(lib),"PYTHONPATH":str(extra),"PYTHONDONTWRITEBYTECODE":"1",
            "OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","PYTHONUTF8":"1"}

def restore_videos(root,source):
    exp=root/"experiments/016"
    clips=json.loads((exp/(SPEC["dataset"]+"_sources.json")).read_bytes())["clips"]
    for c in clips:
        path=(exp/c["path"]).resolve()
        assert path.is_relative_to(root)
        path.parent.mkdir(parents=True,exist_ok=True)
        video=source/path.name
        require(video.stat().st_size==c["bytes"] and file_hash(video)==c["sha256"],path.name)
        shutil.copyfile(video,path)
    return clips

VERIFY=r"""
import sys,json,hashlib,zlib
from pathlib import Path
exp=Path.cwd()/"experiments/016"
sys.path[:0]=[str(exp/"frame_inputs"),str(exp)]
import replay_inputs as ri
import av
from PIL import Image
meta,rows=ri.catalog()
print("ENV",av.__version__,Image.__version__,zlib.ZLIB_RUNTIME_VERSION,flush=True)
assert av.__version__=="19.1.0"
done={}
ds=sys.argv[1]
for clip in json.loads((exp/(ds+"_sources.json")).read_bytes())["clips"]:
    cid=clip["clip_id"]
    inp=[r for r in rows if r["clip_id"]==cid]
    n=0
    for rec,buf in ri.packets(clip,inp,force=True,pixels=True):
        assert rec["frame_id"]==inp[n]["frame_id"] and hashlib.sha256(buf).hexdigest()==inp[n]["sha256"]
        n+=1
    assert n==len(inp)
    done[cid]=n
    print("VERIFIED",cid,n,flush=True)
assert sum(done.values())==dict(tum=8903,ego=7959)[ds]
print(json.dumps(done))
"""

def task(root,target,report):
    report["device"]="CPU"
    out=report["outputs"]
    normalize(root)
    cache=root/".local/evidence"
    dataset=SPEC["dataset"]
    names=["016-requery-media","k2-videos-"+dataset]
    exp=root/"experiments/016"
    clips=json.loads((exp/(dataset+"_sources.json")).read_bytes())["clips"]
    wanted={(exp/c["path"]).resolve().relative_to(root).as_posix():c for c in clips}
    sys.path.insert(0,str(root/"reproduce"))
    from restore import fetch
    print(dataset,"ASSETS",flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        build=pool.submit(codec,root.parent,out)
        wheels=root.parent/"wheels"
        wheels.mkdir()
        wheeljob=pool.submit(cmd,[sys.executable,"-m","pip","download","--only-binary=:all:",
                                 "--no-deps","--dest",wheels,"av==19.1.0"],root)
        cmd([sys.executable,"-S","-B","reproduce/restore.py","--cache",cache,"--download-only",*names],
            root,timeout=1500)
        for name in names:
            with zipfile.ZipFile(cache/(name+".zip")) as z:
                for fname,h,n in json.loads(z.read("index.json")):
                    if fname not in wanted:continue
                    c=wanted[fname]
                    require((c["sha256"],c["bytes"])==(h,n),"video metadata")
                    raw=z.read("sha256/"+h)
                    require(len(raw)==n and digest(raw)==h,"source hash")
                    with (target/Path(fname).name).open("xb") as fp:fp.write(raw)
        wheeljob.result()
        lib=Path(build.result())
    wheel,=wheels.glob("av-*.whl")
    extra=av_install(root,wheel)
    shutil.copyfile(wheel,target/wheel.name)
    shutil.copyfile(lib,target/"libz.so.1")
    restore_videos(root,target)
    print("DECODING",flush=True)
    with subprocess.Popen([sys.executable,"-B","-u","-c",VERIFY,dataset],cwd=root,
                          env=decoder_env(lib,extra),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
        log=[]
        for line in proc.stdout:
            print(line.rstrip(),flush=True)
            log.append(line)
        require(proc.wait()==0,"re-decode or SHA check failed")
    out["counts"]=json.loads(log[-1])
    require(sum(out['counts'].values())==dict(ego=7959,tum=8903)[dataset],"incomplete scan")
    out["files"]={f.name:file_hash(f) for f in sorted(target.iterdir()) if f.is_file() and f.name.endswith((".avi",".mp4",".so.1",".whl"))}
    require(len(out["files"])==len(clips)+2,"wrong input inventory")
    out["index_sha256"]=save(target/("verified-"+dataset+".json"),{"run_id":SPEC["run_id"],"files":out["files"]})
