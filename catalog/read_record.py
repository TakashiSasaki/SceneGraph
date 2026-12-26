"""Read one indexed 016 image result or answer from a local public ZIP, without extraction."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from record_proof import HERE, compact, require, sha, tab


def search(filename,identity):
    path = HERE/filename
    op = gzip.open if filename.endswith(".gz") else open
    with op(path,"rt",encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f,delimiter="\t") if all(r[k]==v for k,v in identity.items())]
    require(len(rows)==1, "expected one record in "+filename+" for "+str(identity))
    return rows[0]


def member(folder,package,file):
    meta, = (r for r in tab("archive_indices") if r["package"]==package)
    path = folder/(package+".zip")
    if not path.is_file():
        raise ValueError(f"Missing {path}. Download with python -B -X utf8 reproduce/restore.py --download-only {package}")
    with ZipFile(path) as z:
        index = z.read("index.json")
        require(sha(index)==meta["index_sha256"], "unexpected archive index")
        (digest,size), = ((h,n) for p,h,n in json.loads(index) if p==file)
        body = z.read("sha256/"+digest)
        require(len(body)==size and sha(body)==digest, "changed ZIP member")
        return body


def locate(run,method,image,answer=False):
    if answer:
        return search("record-queries.tsv",dict(run=run,method=method,query=image))
    return search("record-images.tsv.gz",dict(run=run,method=method,image_id=image))


def extract(folder,run,method,image,kind):
    answer = kind=="answer"
    entry = locate(run,method,image,answer)
    require(entry["status"]!="pending","pending at this snapshot, no record")
    if kind=="output":
        require(entry["attempt"]!="-","no selected attempt, see the upstream failure in the prediction")
        data = member(folder,entry["output_package"],entry["output_path"])
        require(sha(data)==entry["output_sha256"], "output digest mismatch")
        return json.loads(data)
    body = member(folder,entry["package"],entry["file"])
    row = json.loads(body.splitlines()[int(entry["line"])-1])
    require(sha(compact(row))==entry["answer_sha256" if answer else "record_sha256"], "line digest mismatch")
    if answer:
        require((row["question"]["query_id"],row["method"])==(image,method),"wrong question")
    else:
        require((row["id"],row["condition"])==(image,method),"wrong image")
    return row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind",choices=("prediction","output","answer"))
    cli.add_argument("run")
    cli.add_argument("method")
    cli.add_argument("id")
    cli.add_argument("--archives",type=Path,default=HERE.parent/".local/downloads")
    args = cli.parse_args()
    result = extract(args.archives,args.run,args.method,args.id,args.kind)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    try:
        main()
    except (KeyError,IndexError,OSError,ValueError) as exc:
        sys.exit(str(exc))
