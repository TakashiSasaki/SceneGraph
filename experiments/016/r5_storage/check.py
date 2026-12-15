"""Read-only paired pre-D estimates, using exactly the original pre_d.py for the unshared case."""
from collections import Counter,defaultdict
from datetime import datetime
import argparse
import io
import json
import math
import shutil
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
import policy
from policy import pre_d
from crops import digest,require


class Projection:
    def __init__(self,index,cluster):
        self.cluster = cluster
        self.index = index
        self.count = Counter()
        self.bytes = {}
        self.original = pre_d.inspect_frame

    def frame(self,image,words,completed,encode,prices,cluster):
        bill,buckets = self.original(image,words,completed,encode,prices,cluster)
        require(cluster==self.cluster,"allocation unit changed")
        for i,rect in enumerate(words["rects"][1:],1):
            requests = sum((i,k) not in completed for k in range(len(words["names"])))
            if not requests:
                continue
            out = io.BytesIO()
            image.crop(tuple(rect)).save(out,format="JPEG",quality=95,subsampling=0)
            sha = digest(out.getvalue())
            require(self.bytes.setdefault(sha,out.tell())==out.tell(),"image hash collision")
            self.count[sha] += requests
        return bill,buckets

    def apply(self,bill):
        size = rounded = new = after = 0
        for sha,n in self.count.items():
            length = self.bytes[sha]
            chunk = pre_d.allocated(length,self.cluster)
            size += length*n
            rounded += chunk*n
            room = 0
            if sha in self.index.donor:
                _,key = self.index.donor[sha]
                room = self.index.limit-self.index.counts[key]
            copies = math.ceil(max(0,n-room)/self.index.limit)
            after += chunk*copies
            new += copies
        require((sum(self.count.values()),size,rounded)==
                (bill["local"],bill["jpeg_bytes"],bill["jpeg_rounded"]),"inconsistent original pre-D bytes")
        return dict(paths=bill["local"],distinct_hashes=len(self.bytes),new_copies=new,
                    original_rounded=rounded,shared_rounded=after,estimated_saved=rounded-after)


def estimate(name,margin,reserve):
    root,cfg,marker = policy.settings(name)
    active = policy.marker_check(root,policy.HERE/".local"/name,marker)
    index,pending = policy.audit(root,marker)
    cluster = pre_d.cluster_size()
    prices,samples = pre_d.npz_cost(cluster)
    collector = Projection(index,cluster)
    with patch.object(pre_d,"inspect_frame",collector.frame):
        bill,counts = pre_d.inspect_run(name,cfg,prices,cluster)
    require(not any("partial line" in s for s in pre_d.WARNINGS),"partial ledger")
    jpeg = collector.apply(bill)
    shared = Counter(bill)
    shared["jpeg_rounded"] = jpeg["shared_rounded"]
    free = shutil.disk_usage(root).free
    return dict(run=name,registration=marker,checked=datetime.now().astimezone().isoformat(),active=active,
                observed=index.summary(cluster),uncommitted=pending,bill=bill,
                npz_rounded=prices,measurements=samples,priced_by_length=counts,jpeg=jpeg,
                original=pre_d.budget(bill,free,reserve,margin),linked=pre_d.budget(shared,free,reserve,margin),
                warnings=pre_d.WARNINGS)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",choices=tuple(policy.PINS))
    p.add_argument("--reserve-gib",type=float,default=20)
    p.add_argument("--margin",type=float,default=1.5)
    a = p.parse_args()
    if not math.isfinite(a.reserve_gib) or a.reserve_gib<0 or not math.isfinite(a.margin) or a.margin<1:
        p.error("invalid reserve or multiplier")
    data = estimate(a.run,a.margin,math.ceil(a.reserve_gib*pre_d.GIB))
    print(json.dumps(data,sort_keys=True))
    print(a.run,"initial requests remaining",data["bill"]["remaining"],
          "without links GiB",round(data["original"]["budget_bytes"]/pre_d.GIB,3),
          "with links GiB",round(data["linked"]["budget_bytes"]/pre_d.GIB,3),
          "free GiB",round(data["linked"]["free_bytes"]/pre_d.GIB,3),data["linked"]["status"],flush=True)
    return 2 if data["linked"]["status"]=="insufficient" else 0


if __name__=="__main__":
    sys.exit(main())
