"""CPU replay of the 016 staged call graph. Never invoke a worker, server or OCR recognizer."""
from collections import Counter
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from unittest.mock import patch

os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1",OPENBLAS_NUM_THREADS="1")
HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import staged as s
import ocr
from PIL import Image
from local_compare.records import Archive,Source,ROOT,lines,read,digest,packed,sha,require,stream_rows
# The render scorer and isolation replay have different modules named "audit".
sys.path.insert(0,str(EXP/"render3d_eval"))
import variants
import audit as render
sys.modules.pop("audit")
from isolation.replay import check_server,check_query,payload_sha

WRAPPER = EXP/"stage_v2.py"


def run_name(dataset,model):
    require(dataset in ("render","tum") and model in ("Q","G"),"unknown stage suite")
    return ("render-stage-" if dataset=="render" else "tum-staged-")+model+"-v2"


@contextmanager
def render_names():
    # Confine the alternative allowlist to this call. Preserve every original validation.
    names = {run_name("render",m):m for m in "QG"}
    with patch.dict(variants.FAMILIES,{"staged":names}):
        yield list(names)


def ocr_input(image,spec):
    angle = spec["angle"]
    im = image
    if angle:
        im = im.transpose(Image.Transpose.ROTATE_90 if angle==90 else Image.Transpose.ROTATE_270)
    if spec["scale"]>1:
        scale = max(1,min(spec["scale"],3600/max(im.size)))
        im = im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    return im


def verify_ocr(image,spec,output,folder):
    im = ocr_input(image,spec)
    tsv = (folder/"raw.tsv").read_bytes().decode("utf8")
    require(output["original"]==list(image.size) and output["size"]==list(im.size) and
            output["normalized"]==ocr.norm(output["text"]) and output["processed_sha256"]==digest(im.tobytes()) and
            output["words"]==ocr.words(tsv,*im.size,spec["angle"]),"OCR words or transform changed")


def verify_visual(arc,tid,req,data,out,folder,status,extract):
    require(out["payload_sha256"]==payload_sha(req,data) and out.get("_outcome","ok")==status,
            "wrong payload or outcome "+tid)
    if out["http_status"]!=200:
        require(status=="http_error","response status "+tid)
        return
    response = read(folder/"response.bin")
    raw = response["choices"][0]
    server = out["server"]
    base = (arc.folder/"servers"/server).resolve()
    require(base.parent==arc.folder/"servers","server path")
    check_server(req["model"],server,read(base/"start.json")["cmd"],read(base/"props.json"),response["model"])
    require(raw["finish_reason"]==out["finish_reason"] and raw["message"]["content"]==out["text"] and
            (raw["finish_reason"]!="stop")== (status=="truncated") and response.get("usage")==out.get("usage"),
            "response metadata "+tid)
    if status=="truncated":
        return
    try:
        decoded = extract(out["data"])
    except (TypeError,KeyError,IndexError,AttributeError,ValueError):
        require(status=="invalid","unexplained invalid "+tid)
        return
    require(status=="ok" and all(out[k]==v for k,v in decoded.items()),"visual decode "+tid)
    if req["stage"]=="objects":
        require("nodes" not in out,"v1 object normalizer leaked into v2")
        # Only a counterfactual on the same valid v2 JSON. It never changes the graph.
        try:
            s.v.normalize(req["model"],out["data"],False)
        except (TypeError,KeyError,IndexError,AttributeError,ValueError) as exc:
            return dict(would_reject_015=True,reason=str(exc),items=len(decoded["items"]))
        return dict(would_reject_015=False,items=len(decoded["items"]))


class Ledger:
    """A read-only stand-in for Journal. Request generators must reproduce every stored call exactly."""
    def __init__(self,arc):
        self.arc,self.tasks,self.done = arc,{},set()
        self.events = []
        self.frame = None
        self.extract = None

    def plan(self,tid,condition,stage,unit,parents=(),inputs=(),meta=None):
        t = self.arc.tasks[tid]
        expected = dict(condition_id=condition,stage=stage,unit_id=unit,parent_task_ids=list(parents),
                        input_artifact_ids=list(inputs),meta=meta or {})
        require(all(t[k]==v for k,v in expected.items()) and t["state"] in ("finished","reused") and
                all(p in self.done for p in t["meta"]["dependencies"]),"invalid dependency "+tid)
        self.tasks[tid] = t

    def result(self,tid):
        require(tid in self.done,"premature lookup")
        return self.arc.evidence(tid)[1] if self.tasks[tid]["outcome"]=="ok" else None

    def execute(self,tid,request,function=None,cacheable=True):
        # Never execute function. For reducers Frame already computed the exact output digest in request.
        require(tid not in self.done,"duplicate task "+tid)
        t = self.tasks[tid]
        req,out,ref,duration = self.arc.evidence(tid)
        require(req==request and t["state"]==("reused" if "reused_from" in t else "finished") and
                (cacheable or not t.get("cacheable")),"request or cache drift "+tid)
        stage,status = t["stage"],t["outcome"]
        folder = (self.arc.folder/ref).parent
        rect = t["meta"].get("rect",self.frame.full)
        x,y,r,b = rect
        require(0<=x<r<=self.frame.size[0] and 0<=y<b<=self.frame.size[1],"invalid crop")
        audit = None
        if status in ("interrupted","failed"):
            require(not out,"failed task returned data")
        elif "output_sha256" in req:
            require(digest(out)==req["output_sha256"] and out.get("_outcome","ok")==status,
                    "reducer output drift "+tid)
        elif stage=="ocr":
            require(status=="ok","unexpected OCR status")
            verify_ocr(self.frame.image,req["ocr"],out,folder)
        else:
            data = self.frame.crop(rect)
            require(req["image_sha256"]==digest(data),"wrong pixels "+tid)
            if rect!=self.frame.full and t["state"]!="reused":
                require((folder/"crop.jpg").read_bytes()==data,"wrong crop "+tid)
            if stage=="grounding":
                require(status=="ok","detector status")
                check_query(tid,req,out,folder/"raw.npz",(r-x,b-y))
            else:
                require(self.extract is not None,"unknown visual stage")
                audit = verify_visual(self.arc,tid,req,data,out,folder,status,self.extract)
        self.done.add(tid)
        files = [self.arc.art[k] for k in t["output_artifact_ids"]]
        raw = {Path(a["path"]).name:a["sha256"] for a in files}
        self.events.append(dict(run=self.arc.name,task=tid,id=t["unit_id"],stage=stage,source_ref=ref,
            legacy_check=audit,error=out.get("error"),
            state=t["state"],outcome=status,dependencies=t["meta"]["dependencies"],attempt=t["selected_attempt_id"],
            reused_from=t.get("reused_from"),seconds=duration if t["state"]!="reused" else None,
            request=t["request_sha256"],files=raw,rect=rect,query=req.get("query"),
            hit_limit=bool(out.get("hit_limit")),shown_hints=req.get("shown_hints"),
            input_sha256=req.get("image_sha256",req.get("image")),tokens=(out.get("usage") or {}).get("completion_tokens"),
            rows=len(out.get("rows",[])),items=len(out.get("items",[])),nodes=len(out.get("nodes",[])),
            issues=len(out.get("issues",[])),edges=len(out.get("edges",[])),incomplete=out.get("incomplete",[])))
        return self.result(tid)


class Replay(s.Frame):
    def call(self,key,stage,rect,req,parents,extract):
        self.j.extract = extract
        try:
            return super().call(key,stage,rect,req,parents,extract)
        finally:
            self.j.extract = None


def replay(arc):
    j = Ledger(arc)
    for step in ("propose","detect","verify"):
        for f in arc.cfg["sources"]:
            j.frame = Replay(j,arc.cfg,f,arc.raw(f["id"]))
            getattr(j.frame,step)()
    require(j.done==set(j.tasks)==set(arc.tasks),"unexplained extra or missing tasks")
    require(all(e.get("reused_from") is None or e["reused_from"] in j.done for e in j.events),
            "different cached task")
    arc.check_pin()
    return j.events


def open_staged(dataset,model,pilot):
    name = run_name(dataset,model)
    folder = EXP/"runs"/name
    status = read(folder/"record_status.json")
    require(status["pending_records"]==0 and status["exported_records"]==status["planned_records"]==36,
            "finish verify first "+name)
    arc = Archive(folder)
    cfg = arc.cfg
    expected = {s.condition(model,k)+"/"+f["id"] for f in pilot["sources"] for k in s.MODES}
    manifest = read(folder/"manifest.json")
    require(manifest["program"]=="staged" and manifest["split"]=="exploratory" and manifest["experiment"]=="016"
            and not cfg["mock"] and cfg["model"]==model and cfg["weights"]==pilot["assets"]
            and cfg["sources"]==pilot["sources"] and cfg["modes"]==list(s.MODES)
            and cfg["conditions"]==[s.condition(model,k) for k in s.MODES] and set(arc.pred)==expected and
            cfg["steps"]==list(s.ORDER) and cfg["tiles"] is False and cfg["box"]==.2 and cfg["batch"]==12
            and cfg["max_depth"]==2 and cfg["limit"] is None and cfg["ocr_specs"]==dict(ocr.configs()),
            "different suite "+name)
    require(cfg["dataset"]==pilot["dataset"] and cfg["selection"]==(
            "pilot_"+sha(EXP/"render_variants.py")[:16] if dataset=="render" else "pilot"),"selection changed")
    scripts = set(s.SCRIPTS)|{WRAPPER}
    require(set(cfg["code"])=={p.name for p in scripts},"unexpected recipe files")
    for path in scripts:
        require(cfg["code"][path.name]==sha(path)==sha(folder/"recipe"/path.name),"recipe drift "+path.name)
    requests = list(stream_rows(folder/"requests.jsonl"))
    require(len(requests)==len(expected) and all(r["task_id"]==r["condition"]+"/"+r["unit_id"]
            and r["run_id"]==name for r in requests) and {r["task_id"] for r in requests}==expected,"plan drift")
    require(Counter(x["outcome"] for x in arc.pred.values())==status["outcomes"],"status drift")
    checkpoints = list(stream_rows(folder/"checks.jsonl"))
    for stage in s.ORDER:
        require([x["event"] for x in checkpoints if x["stage"]==stage][-1:]==["end"],"no stage end "+stage)
    return arc
