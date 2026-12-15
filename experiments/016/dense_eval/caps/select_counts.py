"""Apply frozen count caps using only the already recorded proposals and the direct replies."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
DIRECT=HERE.parent/"direct/reports/dense-direct-v1"
SOURCE=HERE.parent/"detector/records"
SCOPE=tuple(f"{style}-b{t}-nms50-clip1px-all" for style in ["single","joint"] for t in (30,20))
METHODS=("none","C-Q","C-G","B-Q","B-G")
LABELS=("bottle","box","can","pouch")


def need(ok,note):
    if not ok:
        raise ValueError(note)


def pack(row):
    return json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")


def gz(seq):
    return gzip.compress(b"".join(pack(r)+b"\n" for r in seq),mtime=0)


def sha(b):
    return sha256(b).hexdigest()


def checked(path,signature):
    raw=path.read_bytes()
    need(sha(raw)==signature,str(path))
    return raw


def store(name,data,save):
    path=HERE/"results"/name
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    checked(path,sha(data))
    return sha(data)


def inputs():
    meta=json.loads(checked(DIRECT/"summary.json","aedb39ff95ceaecb3cc4a309f4cab7e2e2df4f061fe3150aa8c1764efc92e750"))
    encoded=checked(DIRECT/"observations.jsonl",meta["hashes"]["observations.jsonl"])
    direct={(r["id"],r["condition"]):r for r in map(json.loads,encoded.splitlines())}
    manifest=json.loads(checked(SOURCE/"proof.json","32d6d03b9dfcf69fbfe0b3f54616848b22a2c6fc1d91cd4be4951012b27d8764"))
    archive=checked(SOURCE/"records.jsonl.gz",manifest["files"]["records.jsonl.gz"])
    records=[r for r in map(json.loads,gzip.decompress(archive).splitlines()) if r["condition"] in SCOPE]
    images={r["id"] for r in records}
    need(len(records)==len(direct)==128 and len(images)==32 and
         set(direct)=={(k,m) for k in images for m in METHODS[1:]} and
         {(r["id"],r["condition"]) for r in records}=={(k,m) for k in images for m in SCOPE},"coverage")
    return records,direct


def select(row,method,answer):
    need(method in METHODS and ((method=="none")== (answer is None)),"method")
    if answer:
        need((answer["id"],answer["condition"],answer["source_sha256"])==
             (row["id"],method,row["sha256"]),"wrong input")
    if row["status"]!="ok" or (answer and answer["outcome"]!="ok"):
        return "upstream_failed",[]
    seq=row["nodes"]
    if not answer:
        return "ok",seq
    cap=answer["count"]
    need(type(cap)==int and cap>=0,"count")
    ordered=sorted(seq,key=lambda n:-n["score"])
    if method.startswith("C-"):
        return "ok",ordered[:cap]
    caps=answer["class_counts"]
    need(set(caps)==set(LABELS) and all(type(n)==int and n>=0 for n in caps.values()) and
         sum(caps.values())==cap,"class counts")
    seen=Counter()
    result=[]
    for node in ordered:
        key=node["label"]
        if seen[key]<caps[key]:
            seen[key]+=1
            result.append(node)
    return "ok",result


def run(save=False):
    records,direct=inputs()
    out=[]
    for row in records:
        for m in METHODS:
            ans=direct[row["id"],m] if m!="none" else None
            status,nodes=select(row,m,ans)
            out.append(dict(id=row["id"],condition=row["condition"],method=m,status=status,nodes=nodes,
                       source=sha(pack(row)),count_task=ans["task_id"] if ans else None,
                       count_evidence=sha(pack(ans)) if ans else None))
    result=store("chosen.jsonl.gz",gz(out),save)
    print(len(out),result)
    return out,direct


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    run(**vars(p.parse_args()))
