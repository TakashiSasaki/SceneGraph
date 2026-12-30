"""Import the CPU search report ZIP, limited to the checked output paths for this batch."""
from pathlib import Path
import argparse
import csv
import gzip
import io
import json
import re
import zipfile
from capture import ROOT,RECORDS,WORK,require,read,sha,put,safe

EXP=ROOT/"experiments/016"
FILES={"metrics.tsv","answers.json.gz","repeat.tsv","origins.json.gz","proof.json"}

def decode(blob):return json.loads(gzip.decompress(blob))
def tab(blob):return list(csv.DictReader(io.StringIO(blob.decode("utf-8")),delimiter="\t"))

def save_report(path,raw):
    if path.suffix!=".gz":
        put(path,raw)
        return
    # Validate the JSON text, retain the exact compressed bytes covered by proof.json.
    data=gzip.decompress(raw)
    safe(data)
    json.loads(data)
    if path.exists():
        require(path.read_bytes()==raw,"immutable compressed report "+str(path))
        return
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("xb") as f:f.write(raw)

def inputs(spec):
    ds=spec["dataset"]
    runs={}
    for rid,h in spec["detectors"].items():
        file=RECORDS/rid/"result.json"
        r=read(file)
        require(r["success"] and sha(file.read_bytes())==h and r["outputs"]["media_sha256"]==spec["media_sha256"],
                "unverified detector batch")
        for p in r["outputs"]["parts"]:
            proof=read(file.parent/f"archive-{p['number']:04d}.json")
            require(proof["archive"]==p["archive"],"inconsistent detector evidence")
            runs[Path(p["archive"]["name"]).stem]=proof["predictions"]
    clips={v["clip_id"] for v in read(EXP/(ds+"_sources.json"))["clips"]}
    return clips,runs

def check_report(data,ds,clip,runs):
    require(set(data)==FILES,"wrong report set")
    proof=json.loads(data["proof.json"])
    require((proof["dataset"],proof["clip"],proof["kind"])==(ds,clip,"D"),"clip mismatch")
    inputs=proof["inputs"]
    expected={"bridge.py","history.py",ds+"_frames.jsonl","frame_mix/lookup.py","frame_mix/plan/summary.json",
              "frame_one/assess.py","frame_one/split.py","queries/"+ds+".jsonl"}
    require(inputs.keys()==expected and all(sha((EXP/k).read_bytes())==h for k,h in inputs.items()),"source drift")
    require(proof["files"]=={k:sha(v) for k,v in data.items() if k!="proof.json"},"changed report")
    need={key for key in runs if key.startswith(f"fd-v1-{ds}-{clip}-")}
    other={"box-gap-v1","box-k2-v1"} if clip=="ego_7115c084e3af" else {ds+"-k2-v1"}
    require(need and set(proof["source"])==need|other and
            all(proof["source"][k]["predictions.jsonl"]==runs[k] for k in need),"mismatched predictions")
    metrics=tab(data["metrics.tsv"])
    repeats=tab(data["repeat.tsv"])
    answers=decode(data["answers.json.gz"])
    origins=decode(data["origins.json.gz"])
    design={(arm,method,mode) for arm in ("R2-D","R2-geo") for method in ("K0","K1","K1_equal","K2","K3","K4")
            for mode in (["independent"] if method=="K4" else ["independent","features"])}
    require(len(metrics)==len(answers)==len(design) and
            {(m["arm"],m["method"],m["association"]) for m in metrics}==design==
            {(m["arm"],m["method"],m["mode"]) for m in answers} and
            len(proof["queries"])==10 and all(len(m["answers"])==10 for m in answers),"incomplete search")
    require(set(origins)=={"False","True"} and set(origins["True"])<=set(origins["False"]) and
            all(int(m["frames"])==len(origins[str(m["method"]=="K4")]) for m in metrics
                if m["method"] in {"K3","K4"}),"bad frame reference")
    require(len(repeats)==2*len(origins["True"]) and
            {(m["arm"],m["frame"]) for m in repeats}==
            {(arm,f) for arm in ("R2-D","R2-geo") for f in origins["True"]},"missing K4 pair")
    return sha(data["proof.json"].rstrip(b"\n"))

def verify_control(path,out,install=False):
    ref=EXP/"frame_mix/reports/control/D"
    meta=out["control_archive"]
    require(meta["name"]=="box-control.zip","wrong native control archive")
    local=path/meta["name"]
    raw=((WORK/path.name/"remote"/meta["name"]) if install else local).read_bytes()
    require(len(raw)==meta["bytes"] and sha(raw)==meta["sha256"],"changed control archive")
    expected={"answers.json.gz","origins.json.gz","metrics.tsv"}
    prior=read(ref/"proof.json")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(sorted(z.namelist())==sorted(expected|{"proof.json"}),"unexpected control files")
        report=json.loads(z.read("proof.json"))
        require(dict(report,files=prior["files"])==prior and report["files"].keys()==expected and
                out["control"].endswith(sha(z.read("proof.json").strip())),"different lookup protocol")
        safe(z.read("proof.json"))
        for name in expected:
            old=(ref/name).read_bytes()
            new=z.read(name)
            decode=gzip.decompress if name.endswith(".gz") else bytes
            decoded=decode(new)
            safe(decoded)
            require(decode(old)==decoded and sha(old)==prior["files"][name] and sha(new)==report["files"][name],
                    "control payload changed")
            require(out["control_comparison"][name]==dict(pc_sha256=sha(old),worker_sha256=sha(new),
                    pc_bytes=len(old),worker_bytes=len(new),payload_sha256=sha(decoded),payload_bytes=len(decoded),
                    identical_bytes=old==new,identical_payload=True),"control comparison changed")
    if install and not local.exists():
        with local.open("xb") as f:f.write(raw)
    require(local.read_bytes()==raw,"different control snapshot")

def collect(path,spec,r,queue,install=False):
    ds=spec["dataset"]
    if ds=="ego":verify_control(path,r["outputs"],install)
    clips,runs=inputs(spec)
    archive=r["outputs"]["archive"]
    folders={c:EXP/"frame_mix/reports"/c/"D" for c in clips}
    if install:
        require(archive["name"]==f"lookup-{ds}.zip","archive name")
        p=WORK/path.name/"remote"/archive["name"]
        require(p.stat().st_size==archive["bytes"] and sha(p.read_bytes())==archive["sha256"],"unverified report")
        expected={(f/n).relative_to(ROOT).as_posix() for f in folders.values() for n in FILES}
        with zipfile.ZipFile(p) as z:
            require(set(z.namelist())==expected and len(z.namelist())==len(expected),"unexpected report path")
            for clip,f in folders.items():
                require(f.resolve()==f,"redirected destination")
                data={n:z.read((f/n).relative_to(ROOT).as_posix()) for n in FILES}
                check_report(data,ds,clip,runs)
                for name,raw in data.items():save_report(f/name,raw)
    phases=r["outputs"]["phases"]
    require(len(phases)==2*len(clips),"incomplete set of phases")
    expected_graphs={}
    for clip,f in sorted(folders.items()):
        proof=check_report({n:(f/n).read_bytes() for n in FILES},ds,clip,runs)
        for run,h in read(f/"proof.json")["source"].items():
            require(re.fullmatch(r"[a-z0-9_-]+",run),"graph name")
            require(expected_graphs.setdefault(run,h["predictions.jsonl"])==h["predictions.jsonl"],
                    "changed shared graph")
        pair=[x for x in phases if x["command"].split()[2]==clip]
        prefix=f"016/frame_mix/lookup.py {ds} {clip} D"
        require([x["command"] for x in pair]==[prefix+" --save",prefix] and
                pair[0]["stdout"]==pair[1]["stdout"] and pair[0]["stdout"].strip().endswith(proof),
                "different lookup replay")
        for j in pair:
            require(j["exit"]==0 and queue[j["number"]]["command"]==j["command"],"job mismatch")
            yield j["number"],path.name,j["seconds"],path/"result.json"
    meta=r["outputs"]["graphs"]
    dest=RECORDS/"graphs"/ds
    require(meta["name"]==f"graphs-{ds}.zip" and
            meta["runs"]==len(expected_graphs)==dict(ego=25,tum=19)[ds],"graph coverage")
    if install:
        graphs=WORK/path.name/"remote"/meta["name"]
        require(graphs.stat().st_size==meta["bytes"] and sha(graphs.read_bytes())==meta["sha256"],"wrong graph ZIP")
        with zipfile.ZipFile(graphs) as z:
            require(sorted(z.namelist())==sorted(n+".jsonl" for n in expected_graphs),"wrong graph paths")
            for name,h in expected_graphs.items():
                data=z.read(name+".jsonl")
                require(sha(data)==h and data.endswith(b"\n"),"graph mismatch")
                put(dest/(name+".jsonl.gz"),data,True)
    for name,h in expected_graphs.items():
        require(sha(gzip.decompress((dest/(name+".jsonl.gz")).read_bytes()))==h,"changed graph file "+name)

if __name__=="__main__":
    from verify import queue
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    rid=parser.parse_args().run_id
    require(re.fullmatch(r"sg018-[a-z0-9-]+",rid),"run name")
    path=RECORDS/rid
    obj=read(path/"result.json")
    require(obj["success"] and sha((path/"result.json").read_bytes())==read(path/"outcome.json")["sha256"],
            "wrong receipt")
    print("Imported jobs",[v[0] for v in collect(path,read(path/"submission.json")["spec"],obj,queue(),True)])
