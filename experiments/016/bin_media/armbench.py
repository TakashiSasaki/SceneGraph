"""Reproduce six whole ARMBench Same-Object-Transfer validation photos without a 19.8 GB download."""
import argparse
import io
import json
import tarfile
import zlib
from source import BASE,ROOT,np,need,store,digest,publish,obj,obtain

REVISION = "4444a1cc2c592afc3eea2b7da63aff11328e9aea"
REPO = "https://huggingface.co/datasets/amazon/armbench-segmentation"
URL = REPO+"/resolve/"+REVISION+"/archive/armbench-segmentation-0.1.tar.gz"
SIZE = 19814367023
UPSTREAM_SHA = "ba09e89c7967ad42213b0077b0da1a2267d96ba1943dc439116b23a107b80b41"
OFFSET = 18200189081
LENGTH = 50_000_000
PART_SHA = "cf06d209d33ca84c9c49c0ded9d00d4f18fb4a6412cf299f5b20acf5a15cf55a"
PART = BASE/f"a{OFFSET}_{LENGTH}.deflate"
PREFIX = "armbench-segmentation-0.1/same-object-transfer-set/"
IMAGE_IDS = [444,453,458,459,460,469]


def unpack(data):
    # Byte-aligned DEFLATE stored block. No initial window/dictionary from outside the saved range is assumed.
    n = int.from_bytes(data[1:3],"little")
    need(len(data)==LENGTH and digest(data)==PART_SHA and data[0]==0 and n>=32768
         and int.from_bytes(data[3:5],"little")==65535-n,"not the released segment")
    dec = zlib.decompressobj(-15).decompress(data,100_000_000)
    need(len(dec)==67_558_128 and dec.find(PREFIX.encode())==50261,"different decoded range")
    # Start at a complete, checksum-valid tar header. Stop at the next dataset, before the partial tail.
    payload = {}
    with tarfile.open(fileobj=io.BytesIO(dec[50261:]),mode="r|") as source:
        for member in source:
            if not member.name.startswith(PREFIX):
                need(member.name=="armbench-segmentation-0.1/zoomed-out-tote-transfer-set","unexpected member")
                break
            if member.isdir():
                continue
            name = member.name.removeprefix(PREFIX)
            need(member.isfile() and 0<member.size<10_000_000 and name not in payload and
                 not name.startswith("/") and ".." not in name,"wrong member")
            payload[name] = source.extractfile(member).read()
    need(sum(s.startswith("images/") for s in payload)==6 and
         sum(s.startswith("annotations/") for s in payload)==3323,"different subset")
    return payload


def correspond(image,info,details):
    w,h = image["width"],image["height"]
    need(info["imagePath"]==image["file_name"] and info["imageWidth"]==w and info["imageHeight"]==h,
         "image annotation mismatch")
    objects = []
    for i,(poly,ann) in enumerate(zip(info["shapes"],details,strict=True)):
        need(ann["image_id"]==image["id"] and ann["iscrowd"]==0 and ann["category_id"]==1
             and poly["label"]=="Object" and poly["shape_type"]=="polygon","foreign annotation")
        pts = np.array(poly["points"],dtype=np.float64)
        need(pts.ndim==2 and pts.shape[1]==2 and pts.shape[0]>=3 and np.isfinite(pts).all()
             and np.array_equal(pts,np.rint(pts)) and
             ann["segmentation"]==[np.vstack((pts,pts[0])).flatten().tolist()],"COCO/LabelMe disagreement")
        xy = pts.min(axis=0)
        end = pts.max(axis=0)+1
        need(ann["bbox"]==np.r_[xy,end-xy].tolist(),"COCO bounds mismatch")
        objects.append(obj("a"+str(ann["id"]),np.r_[xy,end].astype(int).tolist(),w,h,annotation=ann["id"],
                           shape=i,polygon_sha256=digest(poly["points"]),polygon_area=ann["area"]))
    return objects


def main(save,download):
    payload = unpack(obtain(PART,URL,LENGTH,PART_SHA,download,OFFSET,SIZE).read_bytes())
    license_text = payload["License-CC-BY.txt"]
    need(digest(license_text)=="9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411",
         "release license changed")
    base = BASE/"annotations/armbench"
    store(base/"License-CC-BY.txt",license_text,save)
    store(base/"val.json",payload["val.json"],save)
    truth = json.loads(payload["val.json"])
    need(truth["categories"]==[dict(id=1,name="Object")],"new classes")
    examples,ids = [],[]
    for photo in truth["images"]:
        name = "images/"+photo["file_name"]
        if name not in payload:
            continue
        ids.append(photo["id"])
        details = [a for a in truth["annotations"] if a["image_id"]==photo["id"]]
        file = "annotations/"+photo["file_name"].removesuffix(".jpg")+".json"
        label = payload[file]
        objects = correspond(photo,json.loads(label),details)
        path = base/(digest(label)+".json")
        store(path,label,save)
        examples.append((payload[name],"jpg",dict(width=photo["width"],height=photo["height"],objects=objects,
           scene=photo["id"],view="single",selection="complete members of fixed public range",
           source_image=PREFIX+name,source_label=PREFIX+file,annotation_sha256=digest(label),
           annotation=path.relative_to(ROOT).as_posix())))
    need(ids==IMAGE_IDS and sum(len(r["objects"]) for x,y,r in examples)==46,"unexpected validation coverage")
    publish("armbench",examples,dict(name="Amazon ARMBench Same-Object-Transfer-Set",landing=REPO,
            license="CC BY 4.0",license_sha256=digest(license_text),revision=REVISION,url=URL,
            distribution_bytes=SIZE,provider_lfs_sha256=UPSTREAM_SHA,full_download=False,
            range_start=OFFSET,range_length=LENGTH,range_sha256=PART_SHA,split="val",labels=["Object"],
            val_sha256=digest(payload["val.json"]),cross_view_instance_mapping=False),save)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    main(a.save,a.download)
