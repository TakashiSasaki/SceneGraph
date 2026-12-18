"""CPU render separate matched views; never write to the original cohort."""
import argparse
import os
from pathlib import Path
import subprocess

from changes import HERE, cases
from generate import HERE as SOURCE, ROOT, EXP, BLENDER, lock, sha, packed, read, require, save, digest, verify, utc
from overhead import PARENT, PLAN

FOLDER = EXP / ".local/revisit-v1"
DESIGN = HERE / "registration.json"


def verify_plan(save_new=False):
    original = read(PARENT / "plan.json")
    require(digest(original)==PLAN, "base manifest mismatch")
    scripts = [SOURCE / file for file in ("layout.py", "generate.py", "draw.py")] + [BLENDER]
    require(all(sha(f)==original["program"][f.name] for f in scripts), "different renderer")
    todo = list(cases())
    require(len(todo) == len(set(m["frame_id"] for m,s in todo)) == 160, "wrong count")
    require(all(digest(s)==original["inputs"][m["source_t0"]] for m,s in todo if m["visit"]=="baseline"),
            "new T0 geometry")
    files = scripts + [HERE/"changes.py", Path(__file__), HERE/"PLAN.md"]
    plan = dict(parent=PLAN, files={f.name:sha(f) for f in files}, split="synthetic_development",
                frames=[dict(**m,spec_sha256=digest(s)) for m,s in todo])
    if save_new:
        with DESIGN.open("xb") as out:
            out.write(packed(plan)+b"\n")
    require(DESIGN.read_bytes()==packed(plan)+b"\n", "changed design")
    return todo


def one(meta, spec, render):
    old = meta["visit"] == "baseline"
    key = meta["source_t0"] if old else meta["id"]
    folder = PARENT if old else FOLDER
    base = folder / (key+".json")
    receipt = folder / (key+".receipt.json")
    if old or not render:
        require(receipt.exists() and (folder/(key+".mask.png")).exists(), "missing original " + key)
    require(digest(read(base))==digest(spec), "changed input "+key)
    prior = read(receipt) if old else meta
    m = ({k:prior[k] for k in ("id","frame_id","clip_id","scene","variant","phase","view","t_ms")}
         if old else meta)
    result = verify(folder, m, spec)
    if not receipt.exists() and render and not old:
        save(receipt, result)
    require(read(receipt)==result, "receipt changed " + key)
    require(result["t_ms"]==meta["t_ms"] and result["view"]==meta["view"]
            and result["scene"]==meta["scene"] and result["variant"]==meta["variant"], "wrong visit")
    return dict(result, **meta)


def run(todo, render=False):
    if render:
        save(FOLDER/"plan.json",read(DESIGN))
        for meta,spec in todo:
            if meta["visit"] != "baseline":
                save(FOLDER/(meta["id"]+".json"),spec)
    require(read(DESIGN)==read(FOLDER/"plan.json"),"wrong job")
    results = {}
    pending = []
    for m,s in todo:
        if m["visit"]=="baseline" or (FOLDER/(m["id"]+".receipt.json")).exists():
            results[m["id"]] = one(m,s,False)
        else:
            pending.append((m,s))
    require(render or not pending,"missing outputs")
    print("verified",len(results),"to render",len(pending),flush=True)
    for j in range(0,len(pending),4):
        batch = pending[j:j+4]
        command = [str(BLENDER),"--background","--factory-startup","--disable-autoexec",
                   "--python-exit-code","2","--python",str(SOURCE/"draw.py"),"--"]
        command.extend(str(FOLDER/(m["id"]+".json")) for m,s in batch)
        with (FOLDER/"render.log").open("ab") as log:
            log.write(packed(dict(utc=utc(),ids=[m["id"] for m,s in batch]))+b"\n")
            log.flush()
            subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,
                env=dict(os.environ,CUDA_VISIBLE_DEVICES="-1",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1"),
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)|getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0))
        for m,s in batch:
            results[m["id"]] = one(m,s,True)
        print(len(results),"/160",batch[-1][0]["id"],utc(),flush=True)
    ordered = [results[m["id"]] for m,s in todo]
    distinct = len({x["sha256"] for x in ordered})
    files = {"receipts.jsonl":ordered,
             "inputs.jsonl":[{k:r[k] for k in ("id","frame_id","clip_id","path","sha256","t_ms")}
                             | dict(time_s=r["t_ms"]/1000) for r in ordered]}
    for name, values in files.items():
        file = FOLDER/name
        data = b"".join(packed(r)+b"\n" for r in values)
        if render and not file.exists():
            with file.open("xb") as out:
                out.write(data)
        require(file.read_bytes()==data,"wrong output "+name)
    proof = dict(design=sha(DESIGN), files={name:sha(FOLDER/name) for name in files},
                 total=len(ordered), distinct_images=distinct, reused=48, rendered=112)
    if render:
        save(FOLDER/"complete.json",proof)
    require(read(FOLDER/"complete.json")==proof,"changed receipt")
    print("checked",digest(proof))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("plan","run","verify"))
    action = parser.parse_args().action
    todo = verify_plan(action=="plan")
    print(len(todo),sha(DESIGN),flush=True)
    if action=="run":
        FOLDER.mkdir(parents=True,exist_ok=True)
        with lock(FOLDER/"writer.lock"):
            run(todo,True)
    elif action=="verify":
        run(todo)
