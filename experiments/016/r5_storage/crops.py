"""Append-only crop sharing. The index is confined to one run and rebuilt from its attempts."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import uuid

LIMIT = 512                         # operational cap per physical file, including its first name
DINO = "Grounding DINO Tiny"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def fingerprint(path):
    return digest(path.read_bytes())


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_ino and
            not getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"not a plain local file: {path}")
    return info


def directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and path.resolve(strict=True)==path and
            not getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"not a local directory: {path}")


def publish(path,data):
    """Flush to a new file then publish without ever replacing an existing path."""
    tmp = path.with_name(path.name+"."+uuid.uuid4().hex+".partial")
    with tmp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        require(tmp.read_bytes()==data,"short write")
        if os.name=="nt":
            os.rename(tmp,path)   # Windows rename fails if destination exists.
        else:
            os.link(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def probe(side,folder):
    """Only called in D, once the normal writer lock has been acquired."""
    directory(side)
    directory(folder)
    require(side.stat().st_dev==folder.stat().st_dev, "probe must be on raw volume")
    with tempfile.TemporaryDirectory(dir=side) as td:
        seed = Path(td)/"a"
        linked = seed.with_name("b")
        publish(seed,b"r5 crop hard link probe\n")
        os.link(seed,linked)
        require(seed.samefile(linked) and regular(seed).st_nlink==2,"hard links unavailable")


def aid_path(root,aid):
    require(re.fullmatch("[0-9a-f]{32}",aid),"bad attempt identifier")
    return root/"raw"/aid[:2]/aid/"crop.jpg"


def validate_parent(root,path):
    require(path==aid_path(root,path.parent.name),"outside current attempt")
    for p in (root/"raw",path.parent.parent,path.parent):
        directory(p)


def request(path):
    src = path.with_name("input.json")
    regular(src)
    value = json.loads(src.read_bytes())
    require(value["model"]==DINO and value["detector_format"]==1, "unexpected input")
    return value


class Index:
    def __init__(self,root,limit=LIMIT):
        directory(root)
        require(1<limit<=LIMIT,"bad sharing limit")
        self.root = root
        self.limit = limit
        self.donor = {}
        self.counts = Counter()
        self.sizes = {}
        self.logical = 0
        self.new = Counter()

    @staticmethod
    def key(info):
        return info.st_dev,info.st_ino

    def remember(self,path,sha,info):
        key = self.key(info)
        require(info.st_nlink<=self.limit,"link limit exceeded")
        if key in self.sizes:
            require(self.sizes[key]==(info.st_size,sha),"inconsistent link contents")
        self.sizes[key] = info.st_size,sha
        self.logical += info.st_size
        self.counts[key] += 1
        if self.counts[key]<self.limit:
            self.donor[sha] = path,key
        elif self.donor.get(sha,(None,None))[1]==key:
            del self.donor[sha]

    def restore(self,attempts,artifacts,config):
        """An interrupted attempt can have a crop before its artifact row was committed."""
        refs = {}
        for row in artifacts:
            if not row["path"].endswith("/crop.jpg") or not row["task_id"].startswith("dino/"):
                continue
            aid = row["attempt_id"]
            require(aid not in refs and row["run_id"]==self.root.name and row["kind"]=="raw" and
                    row["path"]==aid_path(self.root,aid).relative_to(self.root).as_posix() and
                    row["artifact_id"]==digest(encoded([aid,row["path"]])),"foreign crop artifact")
            refs[aid] = row
        physical = {}
        pending = set()
        for item in attempts:
            if not item["task_id"].startswith("dino/"):
                continue
            require(item["run_id"]==self.root.name,"foreign attempt")
            aid = item["attempt_id"]
            target = aid_path(self.root,aid)
            if item["event"]=="end":
                artifact = digest(encoded([aid,target.relative_to(self.root).as_posix()]))
                require(aid not in pending and
                        (artifact in item["output_artifact_ids"])==os.path.lexists(target),
                        "missing crop record or attempt link")
                continue
            require(item["event"]=="start","unexpected attempt state")
            row = refs.pop(aid,None)
            if not os.path.lexists(target):
                require(not row,"missing crop: "+str(target))
                continue
            validate_parent(self.root,target)
            req = request(target)
            require(digest(encoded([config,req]))==item["request_sha256"],"attempt input changed")
            sha = req["image_sha256"]
            info = regular(target)
            if row is not None:
                require((sha,info.st_size,item["task_id"])==(row["sha256"],row["size"],row["task_id"]),
                        "journal or crop changed")
            else:
                pending.add(aid)
            key = self.key(info)
            if key not in physical:
                require(fingerprint(target)==sha,"corrupt crop: "+str(target))
                physical[key] = info.st_nlink
            self.remember(target,sha,info)
        require(not refs,"crop without attempt")
        require(physical==dict(self.counts),"unexpected link outside the run's recorded crops")
        return len(pending)

    def write(self,path,data):
        validate_parent(self.root,path)
        require(isinstance(data,bytes) and data and not os.path.lexists(path),"existing or invalid destination")
        sha = digest(data)
        require(request(path)["image_sha256"]==sha,"different crop requested")
        donor = self.donor.get(sha)
        if donor is None:
            publish(path,data)
            info = regular(path)
            require(info.st_nlink==1 and path.read_bytes()==data,"bad first copy")
            self.new["first"] += 1
        else:
            old,key = donor
            validate_parent(self.root,old)
            info = regular(old)
            require(self.key(info)==key and info.st_nlink==self.counts[key]<self.limit,
                    "donor replaced, external link or link count changed")
            require(info.st_size==len(data) and old.read_bytes()==data,"different donor bytes")
            os.link(old,path)      # Fails rather than replacing a concurrent destination.
            info = regular(path)
            require(self.key(info)==key and info.st_nlink==self.counts[key]+1 and
                    path.read_bytes()==data,"link verification failed")
            self.new["linked"] += 1
        self.remember(path,sha,info)

    def summary(self,cluster):
        def allocated(size):
            return ((size+cluster-1)//cluster)*cluster
        count = sum(self.counts.values())
        body = sum(size for size,_ in self.sizes.values())
        total = sum(allocated(v[0])*self.counts[k] for k,v in self.sizes.items())
        physical = sum(allocated(size) for size,_ in self.sizes.values())
        return dict(files=count,distinct_files=len(self.sizes),logical_bytes=self.logical,
                    distinct_bytes=body,cluster=cluster,rounded_without_sharing=total,
                    rounded_with_sharing=physical,rounded_saved=total-physical,
                    created=dict(self.new))
