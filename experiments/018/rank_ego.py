"""CPU continuation for jobs 478-481. Inputs are the old R2 snapshot and the verified 477 delta."""
import re
PATTERNS += ["/experiments/016/encoder_assets.json","/experiments/016/queries/ego.jsonl",
             "/experiments/016/local_compare/*.py","/experiments/016/index_compare/*.py",
             "/experiments/016/k2_rank/*.py","/experiments/016/scope_grid/prefix/signals.py"]
JOBS=[
    "016/index_compare/compare_k4.py ego-all --save",
    "016/index_compare/compare_k4.py ego-all",
    "016/k2_rank/run_rank.py build ego-all-vlm-v1 --source ego-k2-v1 --require-full",
    "016/k2_rank/run_rank.py replay ego-all-vlm-v1 --original",
]

REPLAY_EGO=r"""
import sys,json,hashlib,zlib
from pathlib import Path
exp=Path.cwd()/"experiments/016"
sys.path[:0]=[str(exp/"frame_inputs"),str(exp)]
import av,frames,replay_inputs
from PIL import Image
print("DECODER",av.__version__,Image.__version__,zlib.ZLIB_RUNTIME_VERSION,flush=True)
assert av.__version__=="19.1.0"
expected=list(frames.lines(exp/"inputs/ego.jsonl"))
ids={r["frame_id"] for r in expected}
assert len(ids)==len(expected)==915
folder=exp.parents[1]/".local/data/ego016/K2"
assert not folder.exists()
folder.mkdir(parents=True)
# The saved EgoViz K2 PNGs use level 1 compression. Replay their exact encoding.
n=0
for r,(info,data) in zip(expected,replay_inputs.iter_inputs("ego","K2",force=True,pixels=True),strict=True):
    assert all(r[k]==info[k] for k in ("id","clip_id","frame_id","t_ms","sha256"))
    path=exp.parents[1]/r["path"]
    assert path.parent==folder and hashlib.sha256(data).hexdigest()==r["sha256"]
    with path.open("xb") as f:f.write(data)
    assert frames.digest(path)==r["sha256"]
    n+=1
assert n==915
print("REPLAY",n,flush=True)
"""

def verified_delta(root,detector,path,out):
    spec=SPEC["closed"]
    require(file_hash(detector)==spec["detector_zip"] and file_hash(path)==spec["archive"]["sha256"]
            and path.stat().st_size==spec["archive"]["bytes"],"journal ZIP digest")
    folder=root/"experiments/016/runs/ego-k2-v1"
    require(not folder.exists(),"existing run")
    def store(name,raw):
        dest=folder/name
        require(re.fullmatch("[a-zA-Z0-9_./-]+",name) and ".." not in name.split("/")
                and not name.startswith("/") and dest.resolve().is_relative_to(folder),"unsafe journal path")
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as f:f.write(raw)
    prefix=".local/k2-detectors-016/runs/ego-k2-v1/"
    with zipfile.ZipFile(detector) as z:
        raw_members={k[len(prefix):]:(h,n) for k,h,n in json.loads(z.read("index.json"))
                     if k.startswith(prefix+"raw/")}
        require(len(raw_members)==spec["prior_files"]==21045,"wrong number of detector files")
        data=json.dumps(raw_members,sort_keys=True,separators=(",",":")).encode()
        require(digest(data)==spec["prior_index_sha256"],"changed detector references")
        for name,(h,n) in raw_members.items():
            buf=z.read("sha256/"+h)
            require(len(buf)==n and digest(buf)==h,"detector bytes")
            store(name,buf)
    with zipfile.ZipFile(path) as z:
        require(len(z.namelist())==spec["files"],"missing response files")
        for name in z.namelist():store(name,z.read(name))
    require(file_hash(folder/"predictions.jsonl")==spec["prediction_sha256"] and
            read(folder/"manifest.json")["config_sha256"]==spec["config"] and
            read(folder/"summary.json")["first_open"] is None,"wrong 477 source")
    out["restoration"]={k:spec[k] for k in ("config","detector_zip","prediction_sha256","prior_files","files")}
    out["restoration"]["delta_sha256"]=spec["archive"]["sha256"]
    print("VERIFIED job 477",spec["files"]+spec["prior_files"],"files",flush=True)

def prepare_media(root,exp,out):
    from restore import fetch,BASE
    normalize(root)
    marker,=Path("/kaggle/input").rglob("verified-ego.json")
    require(file_hash(marker)==SPEC["media_sha256"],"media digest")
    info=read(marker)
    require(info["run_id"]==SPEC["media_run"],"media run")
    out["media_sha256"]=file_hash(marker)
    wheel,=marker.parent.glob("av-*.whl")
    extra=av_install(root,wheel)
    lib=root.parent/"libz.so.1"
    shutil.copyfile(marker.parent/lib.name,lib)
    require(file_hash(lib)==info["files"][lib.name],"different codec")
    clips=restore_videos(root,marker.parent)
    require(len(clips)==8,"unexpected source count")
    env=decoder_env(lib,extra)
    proc=subprocess.run([sys.executable,"-B","-u","-c",REPLAY_EGO],cwd=root,env=env,timeout=1800,
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(proc.stdout[-1200:],flush=True)
    require(proc.returncode==0 and "REPLAY 915" in proc.stdout,"exact frame replay")
    out.update(frames=915,decode_log=proc.stdout[-1200:])
    os.environ["PYTHONPATH"]=str(extra)
    src=read(root/"reproduce/assets.json")["files"]["k2-detector-ego"]
    old=root.parent/"k2-detector-ego.zip"
    fetch(f"{BASE}/{src['release']}/{old.name}",old,src["bytes"],src["sha256"])
    delta=SPEC["closed"]["archive"]
    path=root.parent/"ego-k2-v1-vlm.zip"
    require(delta["name"]==path.name,"archive name")
    fetch(f"{BASE}/evidence-018-pc-477/{path.name}",path,delta["bytes"],delta["sha256"])
    verified_delta(root,old,path,out)
