"""Local CPU demonstration using temporary journals and real cropped bytes. Never submits inference."""
from contextlib import ExitStack,contextmanager,nullcontext,redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from PIL import Image
import numpy as np
import check
import crops
import policy
import run as worker
from run import staged as s

HERE = Path(__file__).resolve().parent
WORDS = "shelf box basket bottle bag pen book cabinet drawer cup cable charger".split()


class Simulated:
    environment = {"cpu_fixture":True}

    def __init__(self,stop=None):
        self.n = 0
        self.stop = stop

    def predict(self,data,query,path):
        self.n += 1
        if self.n==self.stop:
            raise KeyboardInterrupt("interrupted after crop")
        with Image.open(io.BytesIO(data)) as im:
            w,h = im.size
        np.savez_compressed(path,input_ids=np.frombuffer(query.encode(),dtype=np.uint8))
        return dict(rows=[],image_sha256=crops.digest(data),query=query,width=w,height=h)


def first(dataset):
    source = next(policy.ledger_rows(policy.EXP/"inputs"/(dataset+".jsonl")))
    data = (policy.pre_d.ROOT/source["path"]).read_bytes()
    crops.require(crops.digest(data)==source["sha256"],"sample changed")
    return source,data


class Trial:
    def __init__(self,base,source,data,n=12):
        base = Path(base).resolve()
        crops.require(base.is_relative_to(HERE) and base!=HERE,"scratch area required")
        self.base = base
        self.folder = base/"runs"/"test"
        self.name = self.folder.name
        self.src = dict(source,path="image.png")
        (base/"image.png").write_bytes(data)
        with Image.open(io.BytesIO(data)) as im:
            w,h = im.size
            self.image = im.convert("RGB")
        self.words = dict(rects=[[0,0,w,h],[0,0,w//2,h//2],[w//4,h//4,3*w//4,3*h//4]],
                          names=WORDS[:n],incomplete=[])
        modes = ["r5-global","r5-local"]
        cfg = dict(model="Q",modes=modes,sources=[self.src],conditions=[s.condition("Q",m) for m in modes],
                   steps=s.steps(modes),tiles=False,box=.20,batch=12,max_depth=2,mock=False)
        s.register(self.folder,cfg)
        j = s.Journal(self.folder,s.digest(cfg))
        frame = s.Frame(j,cfg,self.src,data)
        f = frame.reduce("r5-words","vocabulary",[],self.words)
        frame.reduce("proposed","checkpoint",[f],dict(stage="propose"))
        self.cfg = cfg
        self.marker = dict(run=self.name,scope="mock",original={"config":s.digest(cfg)},policy_sha256="mock")

    @contextmanager
    def scope(self,model):
        def locked(path):
            crops.require(path.resolve().is_relative_to(self.base),"outside scratch")
            return nullcontext()
        with ExitStack() as stack:
            for target,key,value in [
                    (s,"ROOT",self.base),(s,"HERE",self.base),(s,"lock",locked),
                    (s,"runtime_hashes",lambda:{}),
                    (s.base,"monitor",lambda *args:nullcontext()),
                    (s.base,"Detector",lambda:model),
                    (policy,"HERE",self.base/"side"),
                    (policy,"settings",lambda name:(self.folder,self.cfg,self.marker))]:
                stack.enter_context(patch.object(target,key,value))
            stack.enter_context(redirect_stdout(io.StringIO()))
            yield

    def run(self,linked=True,stop=None):
        model = Simulated(stop)
        with self.scope(model):
            if linked:
                worker.run_d(self.name)
            else:
                with worker.stage_v2.inventory_mode():
                    s.execute(self.name,"D")
        return model.n

    def project(self):
        index,_ = policy.audit(self.folder,self.marker)
        cluster = policy.pre_d.cluster_size()
        c = check.Projection(index,cluster)
        bill,_ = c.frame(self.image,self.words,set(),lambda text:5,{5:dict(mean=36864,high=36864)},cluster)
        return c.apply(bill)

    def results(self):
        j = s.Journal(self.folder,s.digest(self.cfg))
        checks = {}
        for tid,t in sorted(j.tasks.items()):
            if tid.startswith("dino/"):
                crops.require(t["state"]=="finished" and t["outcome"]=="ok","mock query failed")
                refs = [j.artifacts[k] for k in t["output_artifact_ids"]]
                checks[tid] = dict(request=t["request_sha256"],result=s.digest(j.result(tid)),
                    artifacts={Path(v["path"]).name:v["sha256"] for v in refs if v["kind"]=="raw"})
        return checks

    def measure(self):
        index,pending = policy.audit(self.folder,self.marker)
        crops.require(not pending,"incomplete mock attempts")
        paths = list((self.folder/"raw").glob("*/*/crop.jpg"))
        unique = {(p.stat().st_dev,p.stat().st_ino):p for p in paths}
        stats = index.summary(policy.pre_d.cluster_size())
        crops.require(len(paths)==stats["files"] and len(unique)==stats["distinct_files"],"incorrect sharing")
        stats["allocated_data_bytes"] = sum(allocation(p) for p in unique.values())
        npz = list((self.folder/"raw").glob("*/*/raw.npz"))
        crops.require(all(p.stat().st_nlink==1 for p in npz),"raw files must not share storage")
        stats["npz_files"] = len(npz)
        return stats


def allocation(path):
    if os.name=="nt":
        import ctypes as c
        import msvcrt
        class Standard(c.Structure):
            _fields_ = [("allocation",c.c_int64),("end",c.c_int64),("links",c.c_uint32),
                        ("pending",c.c_ubyte),("directory",c.c_ubyte)]
        fn = c.WinDLL("kernel32",use_last_error=True).GetFileInformationByHandleEx
        fn.argtypes = [c.c_void_p,c.c_int,c.c_void_p,c.c_uint32]
        fn.restype = c.c_int
        values = Standard()
        with path.open("rb") as f:
            if not fn(msvcrt.get_osfhandle(f.fileno()),1,c.byref(values),c.sizeof(values)):
                raise c.WinError(c.get_last_error())
        st = path.stat()
        crops.require((values.end,values.links,values.directory)==(st.st_size,st.st_nlink,0),
                      "unexpected file size or link count")
        return values.allocation
    return path.stat().st_blocks*512


def demonstration(dataset):
    source,data = first(dataset)
    with tempfile.TemporaryDirectory(dir=HERE) as a,tempfile.TemporaryDirectory(dir=HERE) as b:
        baseline = Trial(a,source,data)
        linked = Trial(b,source,data)
        projection = linked.project()
        calls = baseline.run(False)
        crops.require(calls==linked.run()==36,"request count drift")
        raw = baseline.results()
        crops.require(raw==linked.results() and len(raw)==36,"different mock requests or bytes")
        original,actual = baseline.measure(),linked.measure()
        crops.require((actual["files"],actual["distinct_files"])==(24,2),"expected 24 paths and 2 files")
        crops.require(projection["shared_rounded"]==actual["rounded_with_sharing"] and
                      projection["original_rounded"]==original["rounded_with_sharing"],"projection drift")
        crops.require(linked.run()==0 and raw==linked.results(),"replay resubmitted requests")
        return dict(source=source["frame_id"],sha256=source["sha256"],request_count=calls,
                    equivalence_digest=s.digest(raw),projection=projection,baseline=original,linked=actual,
                    allocation_saved=original["allocated_data_bytes"]-actual["allocated_data_bytes"])


def sensitivity():
    previous = policy.EXP/"resources_check/snapshot.json"
    snap = json.loads(previous.read_bytes())
    scenarios = {}
    for name,row in snap["scenarios"].items():
        a = row["assumptions"]
        count = a["extra_regions"]*(a["names"]-1)
        savings = sum(x["counts"]["inputs"]*count*snap["crop_jpeg"][x["dataset"]]["mean_rounded"][a["probe"]]
                      for x in snap["r5"].values())/2**30
        base = row["detail"]["r5"]["estimated_gib"]
        scenarios[name] = dict(original_r5_gib=base,original_total_gib=row["estimated_gib"],
            saved_gib=round(savings,5),shared_r5_gib=round(base-savings,5),
            shared_total_gib=round(row["estimated_gib"]-savings,5),
            shared_headroom_gib=round(row["headroom_gib"]+savings,3))
    return dict(source_canonical_sha256=crops.digest(crops.encoded(snap)),
                captured=snap["captured"],scenarios=scenarios)


if __name__=="__main__":
    print(json.dumps(dict(mode="CPU simulation only",words=WORDS,sensitivity=sensitivity(),
                          trials=[demonstration(x) for x in ("tum","ego")]),indent=2,sort_keys=True))
