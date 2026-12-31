"""Rescue finished model requests while a single Colab frame is still being processed.

A rescue ZIP is never a run, frame checkpoint, or valid input to a continuation.
The normal exit receipt and verified cumulative ZIP remain authoritative.
"""
import hashlib
import json
from pathlib import Path
import re
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def expect(ok,message):
    if not ok:raise ValueError(message)


def pack(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()


def prior(base,expected):
    expect(base.is_file() and not base.is_symlink() and digest(base.read_bytes())==expected,"parent digest")
    with zipfile.ZipFile(base) as z:
        m=json.loads(z.read("manifest.json"))
        journal=z.read("attempts.jsonl")
    expect(m["run_id"]==base.stem or base.name.startswith("sg021-base-"),"parent run")
    expect(digest(pack(m["config"]))==m["config_sha256"] and journal.endswith(b"\n"),"parent records")
    return m,journal


def prefix(row,run):
    aid=row["attempt_id"]
    expect(re.fullmatch("[a-f0-9]{32}",aid) and row["run_id"]==run and row["event"]=="end"
           and row["log_ref"]==f"raw/{aid[:2]}/{aid}","attempt reference")
    return row["log_ref"]+"/"


def capture(root,base,expected,job,out):
    """Read one prefix of the append-only log. No signal or write to the worker."""
    m,before=prior(base,expected)
    expect(root.name==m["run_id"] and root.resolve()==root and (root/"manifest.json").is_file()
           and json.loads((root/"manifest.json").read_bytes())==m,"working directory")
    expect(re.fullmatch("sg021-[a-z0-9-]{5,44}",job) and out.is_dir() and out.name==job
           and out.resolve()==out and not out.is_relative_to(root),"separate snapshot folder")
    data=(root/"attempts.jsonl").read_bytes()
    expect(data.startswith(before),"parent was changed")
    selected=[]
    files={}
    def source(k):
        p=root/k
        expect(p.resolve()==p and p.is_file(),"not a regular source")
        return p.read_bytes()
    # A concurrent writer may be halfway through the last line, or through a call.
    for line in data[len(before):].split(b"\n")[:-1]:
        a=json.loads(line)
        if a.get("event")!="end":continue
        k=prefix(a,root.name)
        req=source(k+"input.json")
        if "operator" in json.loads(req):continue
        answer=source(k+"output.json")
        selected.append(line+b"\n")
        expect(k+"input.json" not in files,"duplicate end")
        files[k+"input.json"]=req
        files[k+"output.json"]=answer
        if "response_sha256" in (json.loads(answer)["result"] or {}):
            files[k+"response.bin"]=source(k+"response.bin")
    if not selected:return None
    files["ends.jsonl"]=b"".join(selected)
    files["origin.json"]=pack(dict(job=job,parent=expected,config=m["config_sha256"],calls=len(selected)))
    path=out/f"live-{len(selected):06d}.zip"
    if not path.exists():
        with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():z.writestr(name,data)
    else:
        with zipfile.ZipFile(path) as z:
            expect(set(z.namelist())==files.keys() and all(z.read(k)==v for k,v in files.items()),"changed snapshot")
    return path.name,path.stat().st_size,digest(path.read_bytes())


def check(path,sha,base,parent,job,final=None,final_hash=None):
    """Independently re-read the transferred bytes, optionally matching the sealed ZIP."""
    from collections import Counter
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"018"))
    from direct import repeat
    m,previous=prior(base,parent)
    expect(digest(path.read_bytes())==sha,"transfer digest")
    count=Counter()
    with zipfile.ZipFile(path) as z:
        rows=z.read("ends.jsonl").splitlines(keepends=True)
        expect(len(rows)>0 and json.loads(z.read("origin.json"))==dict(job=job,parent=parent,
               config=m["config_sha256"],calls=len(rows)),"snapshot identity")
        used={"origin.json","ends.jsonl"}
        for line in rows:
            a=json.loads(line)
            k=prefix(a,m["run_id"])
            expect(k+"input.json" not in used and line.endswith(b"\n"),"duplicate or partial attempt")
            req=json.loads(z.read(k+"input.json"))
            answer=json.loads(z.read(k+"output.json"))
            used.update([k+"input.json",k+"output.json"])
            expect("operator" not in req and a["request_sha256"]==answer["request_sha256"]==
                   digest(pack([m["config_sha256"],req])) and a["outcome"]==answer["outcome"] and
                   a["duration_s"]==answer["duration_s"],"changed request, duration or outcome")
            data=answer["result"] or {}
            if "response_sha256" in data:
                used.add(k+"response.bin")
                expect(digest(z.read(k+"response.bin"))==data["response_sha256"],"response bytes")
            count[a["outcome"]]+=1
            if (data.get("usage") or {}).get("completion_tokens")==4096:
                count["at_cap"]+=1
                count["periodic_at_cap"]+=int(repeat(data.get("text") or "")>0)
        expect(len(used)==len(z.namelist()) and used==set(z.namelist()),"extra files")
        if final:
            expect(final_hash and digest(final.read_bytes())==final_hash,"final digest")
            with zipfile.ZipFile(final) as end:
                journal=end.read("attempts.jsonl")
                expect(journal.startswith(previous),"final predecessor mismatch")
                finished=[]
                for line in journal[len(previous):].splitlines(keepends=True):
                    event=json.loads(line)
                    if event["event"]!="end":continue
                    k=prefix(event,m["run_id"])
                    if "operator" not in json.loads(end.read(k+"input.json")):finished.append(line)
                    if len(finished)==len(rows):break
                expect(finished==rows and all(z.read(k)==end.read(k) for k in used
                       if k.startswith("raw/")),"snapshot disagrees with final")
    return dict(calls=len(rows),verified_against_final=bool(final),counts=dict(count))
