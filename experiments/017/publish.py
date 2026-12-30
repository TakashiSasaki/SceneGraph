"""Make a portable record from a private submission. Input names and account stay local."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from prepare import BASE, HERE, WORK


def ensure(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    if path.exists():
        old=path.read_bytes()
        # gzip headers can vary by Python and OS. Never replace an existing record.
        ensure(old==data or (path.suffix==".gz" and gzip.decompress(old)==gzip.decompress(data)),
               "existing different file "+path.name)
    else:
        with path.open("xb") as stream:
            stream.write(data)


def publish(run_id):
    run=WORK/run_id
    req,ack=read(run/"request.json"),read(run/"receipt.json")
    ensure(run.name==run_id==req["run_id"]==ack["run_id"] and run.resolve().parent==WORK.resolve(),"wrong run")
    dest=HERE/"records"/run_id
    dest.mkdir(parents=True,exist_ok=True)
    code=(run/"source.py").read_bytes()
    ensure(req["code_sha256"]==ack["source_sha256"]==sha(code),"source changed")
    for key in ["machine_shape","enable_internet","timeout_seconds"]:
        ensure(req[key]==ack[key],"setting "+key)
    ensure(req["base"]==BASE,"base revision")
    fields="run_id stage base machine_shape timeout_seconds enable_internet code_sha256 code_bytes".split()
    record={k:req[k] for k in fields}
    record.update(accepted=ack["updated_at"],submitted=ack["created_at"],version=ack["version_number"],
                  private=True,attached_notebooks=len(req.get("kernel_sources",[])))
    put(dest/"submission.json",(json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    meta=read(run/"kernel-metadata.json")
    ensure(meta["kernel"]==ack["notebook"]+"/"+str(record["version"]) and meta["is_private"]
           and meta["machine_shape"]==req["machine_shape"] and meta["enable_internet"]==req["enable_internet"],
           "wrong notebook or settings")
    fields=("docker_image","machine_shape","enable_gpu","enable_tpu","enable_internet",
            "is_private","language","kernel_type")
    portable={k:meta[k] for k in fields}
    put(dest/"environment.json",(json.dumps(portable,sort_keys=True,indent=2)+"\n").encode())
    if (run/"early-status.json").is_file():
        early=read(run/"early-status.json")
        ensure(set(early)=={"observed_at","scheduler_status","seconds_since_acknowledgement","source_match",
               "settings_match","metadata_verified","inputs_match_without_kernel_versions",
               "accelerator_flags_match"},"early fields")
        put(dest/"early-status.json",(json.dumps(early,sort_keys=True,indent=2)+"\n").encode())
    if (run/"later-metadata.json").is_file():
        later=read(run/"later-metadata.json")
        ensure(later["kernel"]==meta["kernel"] and not meta["docker_image"] and
               later["docker_image"] and all(later[k]==meta[k] for k in fields[1:]),"environment change")
        view={k:later[k] for k in fields}
        put(dest/"environment-later.json",(json.dumps(view,sort_keys=True,indent=2)+"\n").encode())
    # Store the exact submitted source only once per run, including any failed version.
    put(dest/"worker.py.gz",gzip.compress(code,mtime=0))
    terms=sorted(run.glob("terminal-*.json"))
    if not terms:
        print(run_id,"submission only")
        return
    entry=read(terms[-1])
    o=entry["observation"]
    ensure(o["terminal"] and o["source_match"] and o["settings_match"] and
           o["kernel"]==ack["notebook"]+"/"+str(record["version"]),"status mismatch")
    attrs="scheduler_status accelerator_flags_match metadata_verified inputs_match inputs_match_without_kernel_versions settings_match source_match observed_at".split()
    terminal={k:o[k] for k in attrs if k in o}
    terminal.update({k:entry[k] for k in ("sha256","bytes","verified") if k in entry})
    if entry["verified"]:
        remote=run/"remote"
        data=(remote/"result.json").read_bytes()
        ensure(sha(data)==entry["sha256"] and len(data)==entry["bytes"],"report changed")
        report=json.loads(data)
        ensure(report["run_id"]==run_id and report["success"] and report["base"]==BASE,"report mismatch")
        ensure(o["scheduler_status"]=="COMPLETE","scheduler")
        attached=req["stage"] in ("gpu","speed","cache")
        ensure(o["metadata_verified"] or (o.get("inputs_match_without_kernel_versions") and
                   attached and o["kernel_sources_without_version"]==[req["kernel_sources"][0].rsplit("/",1)[0]]),
               "verify mounted assets")
        out=report["outputs"]
        if attached:
            parents=[]
            for path in WORK.glob("sg017-assets-*/receipt.json"):
                parent=read(path)
                if req["kernel_sources"]==[parent["notebook"]+"/"+str(parent["version_number"])]:
                    parents.append(path.parent.name)
            ensure(len(parents)==1,"pin the verified input batch")
            parent=parents[0]
            source=dest.parent/parent
            ref=read(source/"result.json")["outputs"]
            payload=(source/"verified-assets.json").read_bytes()
            ensure(sha(payload)==ref["manifest_sha256"],"model manifest")
            expected={k:v["sha256"] for k,v in json.loads(payload).items()}
            expected["linux/llama-server"]=ref["binary_sha256"]
            pins=(remote/"pins.json").read_bytes()
            ensure(sha(pins)==out["pins_sha256"] and json.loads(pins)==expected,"input contents")
            terminal.update(input_record=parent,verified_file_hashes=len(expected))
            put(dest/"pins.json",pins)
        if req["stage"]=="gpu":
            for key in ("pairs","scores"):
                buf=(remote/(key+".json")).read_bytes()
                ensure(sha(buf)==out["evaluation"][key+"_sha256"],key)
                put(dest/(key+".json.gz"),gzip.compress(buf,mtime=0))
        if req["stage"] in ("speed","cache"):
            trace=(remote/"trace.json").read_bytes()
            responses=(remote/"responses.b64.gz").read_bytes()
            ensure(sha(trace)==out["trace_sha256"] and sha(responses)==out["responses_sha256"],"crossover")
            put(dest/"trace.json.gz",gzip.compress(trace,mtime=0))
            put(dest/"responses.b64.gz",responses)
        files=dict(out.get("files",{}))
        if "archive" in out:
            files[out["archive"]["name"]]=out["archive"]
        for name,info in files.items():
            ensure(name in ("dev8.zip","index.zip","rank.zip","evidence.zip"),"archive name")
            path=remote/name
            with path.open("rb") as stream:
                ensure(path.stat().st_size==info["size"] and
                       hashlib.file_digest(stream,"sha256").hexdigest()==info["sha256"],name)
        put(dest/"result.json",data)
        if req["stage"]=="cpu":
            for key in ["dev40-v1","test-v1"]:
                name=key+".json"
                payload=(remote/name).read_bytes()
                ensure(sha(payload)==report["outputs"][key]["sha256"] and
                       payload==(run/"local-test"/name).read_bytes(),"CPU output mismatch")
                put(dest/(name+".gz"),gzip.compress(payload,mtime=0))
    elif (run/"failure-proof.json").exists():
        proof=read(run/"failure-proof.json")
        data=(run/"remote/result.json").read_bytes()
        report=json.loads(data)
        ensure(sha(data)==proof["sha256"] and len(data)==proof["bytes"] and
               not report["success"] and report["run_id"]==run_id and report["base"]==BASE and
               proof["log_match"] and proof["sha256_checked"],"failure evidence")
        terminal.update(failure_verified=True,sha256=proof["sha256"],bytes=proof["bytes"])
        put(dest/"failure.json",data)
    put(dest/"terminal.json",(json.dumps(terminal,sort_keys=True,indent=2)+"\n").encode())
    print(run_id,terminal["scheduler_status"],entry["verified"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids",nargs="+")
    for rid in parser.parse_args().ids:
        publish(rid)
