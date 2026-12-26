"""Extract dispatch events and index bytes from the listed public artifacts for offline checking."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from capture import HERE, ROOT

DEST=HERE/"src"/"queue-proof.json.gz"


def require(value,reason):
    if not value:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def capture(archives):
    assets=json.loads((ROOT/"reproduce/assets.json").read_bytes())["files"]
    with (HERE/"src"/"archive_indices.tsv").open(encoding="utf8",newline="") as f:
        indices={r["package"]:r for r in csv.DictReader(f,delimiter="\t")}
    data={}
    for key,spec in sorted(assets.items()):
        if not key.startswith("dispatch-"):
            continue
        p=archives/(key+".zip")
        with p.open("rb") as fp:
            require(hashlib.file_digest(fp,"sha256").hexdigest()==spec["sha256"]==
                    indices[key]["archive_sha256"],"different ZIP "+key)
        with ZipFile(p) as z:
            index=z.read("index.json")
            require(sha(index)==indices[key]["index_sha256"],"changed index")
            files=json.loads(index)
            require(len(files)==spec["files"],"wrong number of files")
            (entry,)=[row for row in files if row[0].endswith("/events.jsonl")]
            events=z.read("sha256/"+entry[1])
            for name,digest,n in files:
                raw=z.read("sha256/"+digest)
                require(len(raw)==n and sha(raw)==digest,"changed file "+name)
        data[key]={"index":index.decode("utf8"),"events":events.decode("utf8")}
    require(data,"no dispatch archives")
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives",type=Path,required=True)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    raw=capture(args.archives)
    if args.write:
        with DEST.open("wb") as stream,gzip.GzipFile("",mode="wb",fileobj=stream,mtime=0) as file:
            file.write(raw)
    require(gzip.decompress(DEST.read_bytes())==raw,"different queue proof")
    print("verified",len(json.loads(raw)),"sets of queue events and companion logs")
