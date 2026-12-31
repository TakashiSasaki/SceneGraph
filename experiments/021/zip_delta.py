"""Transfer a cumulative ZIP using byte ranges already held by both endpoints.
Results are checked against the job's independently obtained full-file digest.
This transport never changes the original ZIP or the model calculation.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import zipfile
import zlib

MAX=256*1024**2


def require(valid,msg):
    if not valid:raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path,expected):
    require(path.is_file() and 0<path.stat().st_size<=MAX,"file size")
    raw=path.read_bytes()
    require(sha(raw)==expected,"input digest")
    return raw


def save(path,payload):
    if path.exists():require(read(path,sha(payload))==payload,"different file")
    else:
        with path.open("xb") as f:f.write(payload)


def parts(raw):
    # Copy only compressed file data. Timestamps, header offsets, names and the
    # central directory always come from the new archive, even for equal payloads.
    stream=io.BytesIO(raw)
    with zipfile.ZipFile(stream) as z:
        for i in z.infolist():
            pos=i.header_offset
            require(raw[pos:pos+4]==b"PK\x03\x04","local ZIP header")
            name,extra=struct.unpack_from("<HH",raw,pos+26)
            pos+=30+name+extra
            end=pos+i.compress_size
            require(0<=pos<=end<=z.start_dir,"ZIP bounds")
            if end-pos>=40:yield i.filename,pos,end


def same_prefix(prev,view,i,j,a,b):
    """Length of an identical prefix of two compressed member payloads."""
    hi=min(j-i,b-a)
    if prev[i:i+hi]==view[a:a+hi]:return hi
    if hi<1024 or prev[i:i+40]!=view[a:a+40]:return 0
    # An appended journal usually changes the last deflate block, even when
    # its earlier blocks are byte-identical. Never rely on that assumption.
    lo=40
    while lo<hi:
        m=(lo+hi+1)//2
        if prev[i+lo:i+m]==view[a+lo:a+m]:lo=m
        else:hi=m-1
    return lo


def encode(base,data):
    idx={name:(a,b) for name,a,b in parts(base)}
    view=memoryview(data)
    prev=memoryview(base)
    out=bytearray()
    cursor=0
    for name,a,b in parts(data):
        if name not in idx:continue
        i,j=idx[name]
        length=same_prefix(prev,view,i,j,a,b)
        if not length:continue
        require(a>=cursor,"overlapping ranges")
        out+=struct.pack("<III",a-cursor,i,length)
        out+=view[cursor:a]
        cursor=a+length
    out+=struct.pack("<III",len(data)-cursor,0,0)
    out+=view[cursor:]
    return zlib.compress(out,4)


def decode(base,delta,size,digest):
    require(type(size) is int and 0<size<=MAX and re.fullmatch(r"[a-f0-9]{64}",digest),"expectations")
    d=zlib.decompressobj()
    raw=d.decompress(delta,size+13)
    require(d.eof and not d.unused_data and not d.unconsumed_tail,"incomplete or excess delta")
    view=memoryview(raw)
    prev=memoryview(base)
    dest=bytearray()
    k=0
    while True:
        require(k+12<=len(raw),"missing range")
        n,i,length=struct.unpack_from("<III",raw,k)
        k+=12
        require(k+n<=len(raw) and i+length<=len(base) and len(dest)+n+length<=size,"range bounds")
        dest+=view[k:k+n]
        k+=n
        if not length:break
        dest+=prev[i:i+length]
    require(i==0 and k==len(raw) and len(dest)==size and sha(dest)==digest,"output integrity")
    return dest


def create(base,old_digest,source,new_digest,output):
    ancestor=read(base,old_digest)
    raw=read(source,new_digest)
    payload=encode(ancestor,raw)
    require(decode(ancestor,payload,len(raw),new_digest)==raw,"round trip")
    save(output,payload)
    return dict(bytes=len(payload),sha256=sha(payload),original_bytes=len(raw),original_sha256=new_digest)


def recover(base,old_digest,delta,delta_digest,target,size,new_digest):
    raw=decode(read(base,old_digest),read(delta,delta_digest),size,new_digest)
    save(target,raw)
    return dict(bytes=len(raw),sha256=sha(raw))


def job_info(rid,number,log,result):
    require(re.fullmatch("sg021-[a-z0-9-]{5,44}",rid) and type(number) is int,"job identifier")
    messages=[line for line in log.splitlines() if line.startswith(b"RESULT ")]
    require(messages==[f"RESULT {rid} {sha(result)} success True bytes {len(result)}".encode()],"terminal log")
    r=json.loads(result)
    require(r["success"] is True and r["run_id"]==rid,"successful job required")
    out=r["outputs"]
    row,=out["staged"]
    require(row["number"]==number,"job number")
    a=row["archive"]
    require(re.fullmatch(r"fs-v1-[a-z0-9_-]+-[QG]\.zip",a["name"]),"archive name")
    pins={"pins.json":out["pins_sha256"],f"stage-{number:04d}.json":row["receipt_sha256"]}
    return pins,a


def bundle(folder,log,base,old_digest,rid,number,target):
    # The producer VM needs the previous full ZIP. The delta is never published
    # in place of a standalone, verified result archive.
    ancestor=read(base,old_digest)
    meta={"worker.log":log.read_bytes(),"result.json":(folder/"result.json").read_bytes()}
    pins,a=job_info(rid,number,meta["worker.log"],meta["result.json"])
    for k,h in pins.items():meta[k]=read(folder/k,h)
    raw=read(folder/a["name"],a["sha256"])
    delta=encode(ancestor,raw)
    require(decode(ancestor,delta,a["bytes"],a["sha256"])==raw,"round trip")
    s=io.BytesIO()
    with zipfile.ZipFile(s,"w") as z:
        for name,value in meta.items():
            z.writestr(zipfile.ZipInfo(name),value,compress_type=zipfile.ZIP_DEFLATED)
        z.writestr(zipfile.ZipInfo("archive.z"),delta)
    data=s.getvalue()
    require(len(data)<=MAX,"bundle size")
    save(target,data)
    return len(data),sha(data),sha(meta["result.json"])


def unpack(folder,base,old_digest,rid,number,source,expected,result_digest):
    raw=read(source,expected)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.namelist()==["worker.log","result.json","pins.json",f"stage-{number:04d}.json","archive.z"]
                and sum(i.file_size for i in z.infolist())<=MAX,"unexpected transport contents")
        meta={k:z.read(k) for k in z.namelist() if k!="archive.z"}
        require(sha(meta["result.json"])==result_digest,"result receipt")
        pins,a=job_info(rid,number,meta["worker.log"],meta["result.json"])
        require(all(sha(meta[k])==h for k,h in pins.items()),"metadata digest")
        meta[a["name"]]=decode(read(base,old_digest),z.read("archive.z"),a["bytes"],a["sha256"])
    folder.mkdir(exist_ok=True,parents=True)
    for name,data in meta.items():save(folder/name,data)
    return {name:[len(data),sha(data)] for name,data in meta.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("base_sha256")
    parser.add_argument("delta",type=Path)
    parser.add_argument("delta_sha256")
    parser.add_argument("target",type=Path)
    parser.add_argument("bytes",type=int)
    parser.add_argument("sha256")
    a=parser.parse_args()
    print(json.dumps(recover(a.base,a.base_sha256,a.delta,a.delta_sha256,a.target,a.bytes,a.sha256)))
