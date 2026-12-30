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
        ensure(path.read_bytes()==data,"existing different file "+path.name)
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
    portable={k:meta[k] for k in ("docker_image","machine_shape","enable_gpu","enable_tpu",
                                 "enable_internet","is_private","language","kernel_type")}
    put(dest/"environment.json",(json.dumps(portable,sort_keys=True,indent=2)+"\n").encode())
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
        ensure(o["metadata_verified"] or (o.get("inputs_match_without_kernel_versions") and
                   req["stage"]=="gpu" and report["outputs"]["pins_sha256"]==sha((remote/"pins.json").read_bytes())),
               "verify mounted assets")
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
