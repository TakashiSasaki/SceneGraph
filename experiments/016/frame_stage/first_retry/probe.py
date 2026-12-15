"""A small paired intervention on inventory names, kept outside the original stage results."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_stage as a
from run_stage import read,sha,digest,require,s,stage_v2

ORIGINAL = a.RUNS/"fs-v1-ego-ego_7115c084e3af-k2-G"
RUN = HERE/".local/repetition-g-v1"
TO_TEST = ("0","0.2.0","0.3.2","1","0.2.1","0.3.0")
VARIANTS = ("original","brief","penalty","both")
APPEND = (" Use just one English noun or noun phrase of one to three words per label."
          " Do not list aliases, describe positions in the label, or repeat words in the label.")


def put(path,data,save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.read_bytes()==data,"changed artifact "+str(path))


def options(spec,key):
    require(key in VARIANTS and spec["stage"]=="objects" and spec["model"]=="G","probe family")
    settings = spec["settings"]
    require(settings["max_tokens"]==4096 and settings["repeat_penalty"]==1.0 and
            not settings["cache_prompt"] and settings["temperature"]==0,"generation settings")
    prompt = spec["prompt"]+(APPEND if key in ("brief","both") else "")
    return dict(spec,prompt=prompt,settings=dict(settings,repeat_penalty=1.1 if key in ("penalty","both") else 1.0))


def original_frame():
    m = read(ORIGINAL/"manifest.json")
    cfg = m["config"]
    src = cfg["sources"][0]
    require(m["run_id"]==ORIGINAL.name and digest(cfg)==m["config_sha256"] and
            cfg["model"]=="G" and src["id"]=="ego_7115c084e3af_00000000","wrong source model or frame")
    path = (s.ROOT/src["path"]).resolve()
    require(path.is_relative_to(s.ROOT/".local/data/ego016"),"unexpected image")
    return s.Frame(None,cfg,src,path.read_bytes())


def material(frame):
    f = frame.ident
    fp = digest(frame.cfg)
    wanted = {f"objects/{k}/{f}":k for k in TO_TEST}
    tasks = {}
    for x in s.stream_rows(ORIGINAL/"tasks.jsonl"):
        if x["task_id"] in wanted:
            tasks[wanted[x["task_id"]]] = x
        if x["task_id"]==f"R1-G-staged-local/{f}" and x["state"]=="finished":
            break
    require(set(tasks)==set(TO_TEST),"original tasks incomplete")
    for i,k in enumerate(TO_TEST):
        row = tasks[k]
        require(row["config_sha256"]==fp and row["state"]=="finished" and
                row["outcome"]==("truncated" if i<3 else "ok"),"wrong control "+k)
        aid = row["selected_attempt_id"]
        folder = ORIGINAL/"raw"/aid[:2]/aid
        spec = read(folder/"input.json")
        rect = row["meta"]["rect"]
        data = frame.crop(rect)
        cap = spec["schema"]["properties"]["nodes"]["maxItems"]
        expected = dict(s.visual_request("G","objects",data,cap),rect=rect,stage="objects")
        require(digest(expected)==digest(spec) and digest([fp,spec])==row["request_sha256"],"base request")
        output = read(folder/"output.json")
        require(output["request_sha256"]==row["request_sha256"] and output["outcome"]==row["outcome"]
                and sha(folder/"response.bin")==output["result"]["response_sha256"],"base response")
        yield k,spec,aid,sha(folder/"output.json"),data


def config(save=False):
    frame = original_frame()
    cfg = frame.cfg
    require(cfg["code"]=={p.name:sha(p) for p in s.SCRIPTS},"source stage drift")
    tasks = []
    baseline = []
    blobs = {}
    for k,spec,aid,h,data in material(frame):
        blobs[k] = data
        baseline.append(dict(unit=k,attempt=aid,output=h,spec=spec))
        for key in VARIANTS[1:]:
            tasks.append(dict(task_id=f"{key}/{k}/{frame.ident}",unit=k,condition=key,spec=options(spec,key)))
    require(len(tasks)==18 and len({digest(t["spec"]) for t in tasks})==18,"probe size")
    params = dict(run=RUN.name,model="G",frame=frame.src,source=sha(ORIGINAL/"manifest.json"),
                  weights=digest(cfg["weights"]),packages=cfg["packages"],scripts=cfg["code"],
                  entry=sha(Path(__file__)),plan=sha(HERE/"PLAN.md"),baseline=baseline,tasks=digest(tasks))
    put(HERE/"registration/config.json",s.packed(params)+b"\n",save)
    put(HERE/"registration/tasks.jsonl",b"".join(s.packed(t)+b"\n" for t in tasks),save)
    print("registered",len(tasks),digest(params),flush=True)
    return params,tasks,blobs,frame.size


def inquiry(server,path,spec,data,size):
    raw = server.call(path,spec,data,"objects")
    if "_outcome" not in raw:
        try:
            cap = spec["schema"]["properties"]["nodes"]["maxItems"]
            raw.update(s.normalize_items(raw["data"],"objects","G",spec["rect"],size,cap))
        except (TypeError,KeyError,IndexError,AttributeError,ValueError) as exc:
            raw.update(_outcome="invalid",error=str(exc))
    return raw


def run(cfg,tasks,blobs,size):
    with s.lock(s.ROOT/".local/scenegraph.gpu.lock"),s.lock(RUN/"writer.lock"):
        runtime = a.runtime(False)
        require(digest(runtime["weights"])==cfg["weights"] and runtime["code"]==cfg["scripts"]
                and runtime["packages"]==cfg["packages"],"assets changed")
        fp = digest(cfg)
        put(RUN/"manifest.json",s.packed(dict(run_id=RUN.name,config=cfg,config_sha256=fp))+b"\n",True)
        for p in [*s.SCRIPTS,Path(__file__),HERE/"PLAN.md"]:
            put(RUN/"recipe"/p.name,p.read_bytes(),True)
        j = s.Journal(RUN,fp)
        for t in tasks:
            j.plan(t["task_id"],t["condition"],"objects",t["unit"],inputs=[t["spec"]["image_sha256"]])
        require(len(j.tasks)==18,"extra tasks")
        if any(x["state"]!="finished" for x in j.tasks.values()):
            j.append("checks",event="start",argv=sys.argv)
            with s.base.monitor(j,"G"),s.v.Server("G",RUN).running() as server:
                require(isinstance(server,stage_v2.InventoryServer),"wrong validator")
                for t in tasks:
                    j.execute(t["task_id"],t["spec"],lambda path:inquiry(
                        server,path,t["spec"],blobs[t["unit"]],size),cacheable=False)
                    print(t["task_id"],j.tasks[t["task_id"]]["outcome"],flush=True)
            j.append("checks",event="end")
        print(j.snapshot())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["freeze","check","G"])
    arg = cli.parse_args()
    with a.recipe():
        inputs = config(arg.action=="freeze")
        if arg.action=="G":
            run(*inputs)
