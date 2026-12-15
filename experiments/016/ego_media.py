"""Fetch only selected redistribution-permitted Humaid EgoViz-120 source clips."""
from pathlib import Path
import argparse
import json
import os
import time
from frames import digest,save,load,HERE
import pyarrow.parquet as pq
import huggingface_hub as h

BUCKET="humaidtech/EgoViz-120"
LOCAL=HERE.parents[1]/".local/data/ego016"
CLIPS="""7115c084e3af17ba6cef28ed54e2f564
98db41049fc13f0f1f68f19ad5b9c502
f537360837b8cb68e528b6eac9b1804e
3c98e43f3b38f898a5ac6ec16df825fb
548ffd5a11108baae44ee948f136f408
5bfeca930b5b26f4bb664ea95c86a5c7
f050810aa8ba6efe47d67e5d1eb0894d
6f90e1a282fc3ee85d437f3bb22f940c""".split()


def fetch(key,path,size=None):
    if path.exists():
        if size is not None and path.stat().st_size!=size:
            raise ValueError("local size mismatch "+path.name)
        return
    tmp=path.with_suffix(path.suffix+".partial")
    for attempt in range(3):
        try:
            h.download_bucket_files(BUCKET,[(key,tmp)],raise_on_missing_files=True,token=False)
            if size is not None and tmp.stat().st_size!=size:
                raise IOError("incomplete download")
            os.replace(tmp,path)
            break
        except Exception:
            if attempt==2:
                raise
            time.sleep(3)


def metadata():
    LOCAL.mkdir(parents=True,exist_ok=True)
    for name in ("index.parquet","README.md"):
        fetch(name,LOCAL/name)
    index=pq.read_table(LOCAL/"index.parquet").to_pylist()
    return {r["chunk_id"]:r for r in index if r["chunk_id"] in CLIPS}


if __name__=="__main__":
    index=metadata()
    records=[]
    for cid in CLIPS:
        r=index[cid]
        path=LOCAL/(cid+".mcap")
        fetch(r["mcap_path"],path,r["mcap_bytes"])
        records.append(dict(chunk_id=cid,title=r["title"],group_id=r["group_id"],sequence_id=r["sequence_id"],
            path=r["mcap_path"],bytes=r["mcap_bytes"],frames=r["n_frames"],sha256=digest(path)))
        print(cid,r["mcap_bytes"],records[-1]["sha256"],flush=True)
    manifest=HERE/"ego_attribution.json"
    data=dict(credit="Humaid, EgoViz-120 (2026)",
        source="https://huggingface.co/datasets/humaidtech/EgoViz-120",bucket="hf://buckets/"+BUCKET,
        license="CC BY 4.0",license_url="https://creativecommons.org/licenses/by/4.0/",
        changes="Extracted only head left video stream and timestamps. No dashboard, action labels, or other sensors as prediction inputs.",
        index_sha256=digest(LOCAL/"index.parquet"),files=records)
    if not manifest.exists():
        save(manifest,data)
    elif load(manifest)!=data:
        raise ValueError("changed source or index")
