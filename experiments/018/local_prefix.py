"""Seal completed model attempts while a PC global/local comparison is still in progress."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
import re
import zipfile

from capture import RECORDS,ROOT,packed,require,sha
from direct import pack,save
from local_plan import PLANS,load
from pc_archive import validate_path
from stage_archive import private_check,timing


def complete_lines(path):
    # Never try to decode the possibly partial last line of an active append-only journal.
    if not path.exists():return
    with path.open("rb") as f:
        for line in f:
            if line.endswith(b"\n"):yield json.loads(line)


def ended(folder,man):
    ends=[a for a in complete_lines(folder/"attempts.jsonl") if a["event"]=="end"]
    tasks={t["task_id"]:t for t in complete_lines(folder/"tasks.jsonl")}
    selected=[]
    for a in ends:
        t=tasks[a["task_id"]]
        require(t["run_id"]==a["run_id"]==man["run_id"] and t["config_sha256"]==man["config_sha256"],
                "different execution")
        if t["stage"]=="relationships":
            selected.append(a)
    return selected


def filename(a):
    aid=a["attempt_id"]
    require(re.fullmatch("[0-9a-f]{32}",aid) and a["log_ref"]=="raw/"+aid[:2]+"/"+aid,"unsafe attempt")
    return a["log_ref"]+"/"


def seal(folder,man,selected,first):
    require(first>=1 and selected and (folder/"manifest.json").read_bytes()==man,"different run or empty interval")
    wanted={r["attempt_id"] for r in selected}
    refs={a["artifact_id"]:a for a in complete_lines(folder/"artifacts.jsonl") if a["attempt_id"] in wanted}
    data=[]
    for a in selected:
        prefix=filename(a)
        files={}
        for k in a["output_artifact_ids"]:
            ref=refs[k]
            key=ref["path"].removeprefix(prefix)
            require(ref["path"]==prefix+key and key in ("crop.jpg","crop.json","input.json","output.json","response.bin")
                    and ref["attempt_id"]==a["attempt_id"] and ref["task_id"]==a["task_id"]
                    and k==sha(pack([a["attempt_id"],ref["path"]])),"unexpected model artifact")
            if key.startswith("crop."):continue
            path=folder/ref["path"]
            validate_path(path,folder)
            raw=path.read_bytes()
            require(sha(raw)==ref["sha256"] and len(raw)==ref["size"] and key not in files,"changed model artifact")
            private_check(raw,key)
            files[key]=raw.decode("utf8")
        data.append(packed(dict(end=a,files=files)))
    body=b"".join(data)
    return packed(dict(manifest=sha(man),first=first,through=first+len(selected)-1,body=sha(body)))+body


class AttemptFiles:
    """Adapt this interval to the timing checks used on the final archive."""
    def __init__(self,attempts,files):
        self.attempts=attempts
        self.files=files

    def open(self,name):
        require(name=="attempts.jsonl","unexpected ledger")
        return io.BytesIO(b"".join(map(packed,self.attempts)))

    def read(self,name):return self.files[name]


def verify(data,man,first,archive=None):
    header,body=data.split(b"\n",1)
    h=json.loads(header)
    require(h["manifest"]==sha(man) and h["body"]==sha(body) and h["first"]==first,"wrong interval")
    meta=json.loads(man)
    cfg=meta["config"]
    require(meta["config_sha256"]==sha(pack(cfg)),"unverified plan")
    allowed=set(cfg["conditions"])
    frames={r["id"] for r in cfg["sources"]}
    tasks={}
    attempts=[]
    files={}
    for row in map(json.loads,body.splitlines()):
        a=row["end"]
        prefix=filename(a)
        tid=a["task_id"]
        c,_,unit=tid.split("/")
        require(a["run_id"]==meta["run_id"] and a["event"]=="end" and c in allowed and unit in frames,
                "wrong recorded model attempt")
        tasks[tid]=dict(stage="relationships",unit_id=unit,config_sha256=meta["config_sha256"])
        attempts.append(a)
        payload=row["files"]
        req=json.loads(payload["input.json"])
        out=json.loads(payload["output.json"])
        require(req["model"]==c.split("-")[1] and req["stage"]=="relationships" and
                out["duration_s"]==a["duration_s"] and "operator" not in req,"recorded request mismatch")
        expected={"input.json","output.json"}
        if "response_sha256" in (out["result"] or {}):expected.add("response.bin")
        require(set(payload)==expected,"unexpected payload")
        for key,value in payload.items():
            name=prefix+key
            raw=value.encode("utf8")
            if archive:require(archive.read(name)==raw,"closed payload differs")
            files[name]=raw
    require(len(attempts)==h["through"]-first+1,"wrong interval length")
    _,calls=timing(AttemptFiles(attempts,files),tasks)
    require(len(calls)==len(attempts),"missing timing")
    return calls


def compare(calls,tsv):
    final=list(csv.DictReader(io.StringIO(tsv.decode()),delimiter="\t"))
    require(len(calls)<=len(final) and all({k:"" if v is None else str(v) for k,v in a.items()}==b
            for a,b in zip(calls,final)),"prefix differs from final timing")


def audit(n,capture=False,archive=None):
    man=load(RECORDS/PLANS[n],"manifest.json")
    meta=json.loads(man)
    folder=ROOT/"experiments/016/runs"/meta["run_id"]
    storage=RECORDS/f"pc-{n}"
    dest=storage/"prefix"
    calls=[]
    for path in sorted(dest.glob("*.jsonl.gz")):
        start=len(calls)+1
        calls.extend(verify(gzip.decompress(path.read_bytes()),man,start,archive))
        require(path.name==f"{start:06d}-{len(calls):06d}.jsonl.gz","wrong interval name")
    if capture:
        require(not archive and not (storage/"closed/receipt.json").exists(),"already closed")
        all_calls=ended(folder,meta)
        require([r["attempt_id"] for r in all_calls[:len(calls)]]==[r["attempt"] for r in calls],
                "live prefix has changed")
        while len(calls)<len(all_calls):
            start=len(calls)+1
            data=seal(folder,man,all_calls[len(calls):len(calls)+500],start)
            interval=verify(data,man,start)
            calls.extend(interval)
            save(dest/f"{start:06d}-{len(calls):06d}.jsonl.gz",data)
    require(len({r["attempt"] for r in calls})==len(calls),"repeated attempt")
    if (storage/"closed/receipt.json").exists():
        compare(calls,load(storage/"closed","calls.tsv"))
    return calls


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,choices=tuple(PLANS))
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--capture",action="store_true",help="maintainer only, copy completed calls")
    group.add_argument("--archive",help="compare every stored file with the downloaded complete run")
    a=cli.parse_args()
    if a.archive:
        with zipfile.ZipFile(a.archive) as z:rows=audit(a.number,archive=z)
    else:rows=audit(a.number,a.capture)
    print(a.number,"sealed attempts",len(rows),dict(Counter((r["model"],r["outcome"]) for r in rows)))
