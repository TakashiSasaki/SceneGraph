"""Choose train layouts by ID before reading images. Copy only RGB records, never decode masks here."""
import argparse
from collections import Counter
import io
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent.parent/"bin_media"
LOCK = HERE.parent/"decisions-v1"
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(MEDIA))
import rules
from source import sha, digest, need, lines, packed, read, ROOT
import wisdom
from bin_probe import CODES
from sg_log import stream_rows

PREFIX = "016|bin_counts|wisdom-followup-v1|"
COHORT = HERE/"cohort.json"
INPUTS = HERE/"inputs.jsonl"
MAP = HERE/"mapping.jsonl"
RGB = HERE/".local/rgb"
MANIFEST = "0bbcc708555fc6ae33731966e47d3a309d529fd8cd0cf1a7024bb75847472865"
PREVIOUS = "76200bc3a0028471c10c32eaab8c03dadb6cedf941bda096535aa65157721e89"
EXTRA = {"bin_media/wisdom.py":"a12b10cb4e0f8b8d928222aeb7ce19093a281df9be18842e9730de394be41960",
         "bin_counts/evaluate_counts.py":"d4486677e55770ea3911b050ac03a33f871b3cc00327cd7d90e24ab8f0e58910",
         "bin_counts/review_counts.py":"42f2272d72007c32055562d4ca877a183b34b4ac045d2239101ba4aff3b788d2"}


def fixed(path,raw,save):
    need(path.resolve()==path and path.is_relative_to(HERE),"outside transfer folder")
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    need(path.is_file() and sha(path)==digest(raw),"missing or changed "+path.name)


def unchanged():
    file = LOCK/"manifest.json"
    need(sha(file)==MANIFEST,"different prior")
    old = read(file)
    need(old["primary"]==rules.PRIMARY=="full" and old["options"]==rules.POLICIES
         and all(sha(ROOT/k)==v for k,v in old["code"].items())
         and all(sha(MEDIA.parent/k)==v for k,v in EXTRA.items()),"prior code or policies changed")


def member(index,view,mask=False):
    part = "modal_segmasks" if mask else "color_ims"
    return f"wisdom-real/{view}/{part}/image_{index:06}.png"


def rank(train,previous,members):
    need(len(set(train))==len(train)==100 and all(type(v) is int and 0<=v<400 for v in train),
         "different train split")
    need(len(previous)==12 and set(previous)<set(train),"wrong exclusions")
    # No substitution on damaged or missing data. Every train image and mask is expected.
    need(all(members[member(i,v,m)]==1 for i in train for v in wisdom.VIEWS for m in (True,False)),
         "missing or duplicate image or mask")
    ranked = sorted((digest((PREFIX+str(i)).encode()),i) for i in set(train)-set(previous))
    need(len(ranked)==88,"unexpected eligible count")
    return [dict(scene=i,rank=n,sha256=d,selected=n<=20) for n,(d,i) in enumerate(ranked,1)]


def inventory():
    unchanged()
    orig = wisdom.ORIGIN[wisdom.ARCHIVE.name]
    need(wisdom.ARCHIVE.stat().st_size==orig["size"] and sha(wisdom.ARCHIVE)==orig["sha256"],"archive")
    prior = MEDIA/"reference/wisdom.jsonl"
    need(sha(prior)==PREVIOUS,"old 24 changed")
    photos = {(x["scene"],x["view"]):x["sha256"] for x in stream_rows(prior)}
    excluded = sorted({i for i,_ in photos})
    need(set(photos)=={(i,v) for i in excluded for v in wisdom.VIEWS} and len(set(photos.values()))==24,
         "invalid prior pairs")
    splits = [wisdom.split(v) for v in wisdom.VIEWS]
    need(splits[0]==splits[1],"views disagree")
    members = Counter(subprocess.check_output(["tar.exe","-tf",str(wisdom.ARCHIVE)]).decode().splitlines())
    ranked = rank(splits[0]["train"]["ids"],excluded,members)
    sampling = dict(prefix=PREFIX,ranked=ranked,split="train",archive=orig,
                    official_sha256={k:v["sha256"] for k,v in splits[0].items()},excluded=excluded,
                    prior_reference_sha256=PREVIOUS,prior_manifest_sha256=MANIFEST,
                    views=list(wisdom.VIEWS),scope="development",class_agnostic=True,
                    primary=["R2-D","full"],comparator=["R2-D","original"],
                    policies=rules.POLICIES,source_conditions=CODES,paired_layouts=20)
    return sampling,set(photos.values())


def source_row(raw):
    checksum = digest(raw)
    ident = "b"+digest(["016/bin",checksum])[:16]
    path = RGB/(ident+".png")
    return dict(id=ident,clip_id=ident,frame_id=ident+":00000000",t_ms=0,time_s=0.,
                sha256=checksum,path=path.relative_to(ROOT).as_posix())


def prepare(save=False):
    sampling,previous = inventory()
    fixed(COHORT,packed(sampling)+b"\n",save)
    scenes = [r["scene"] for r in sampling["ranked"] if r["selected"]]
    print("paired train layouts",scenes,"cohort sha256",sha(COHORT),flush=True)
    inputs,mapping = [],[]
    for i in scenes:
        for view in wisdom.VIEWS:
            name = member(i,view)
            raw = wisdom.read_member(name)
            row = source_row(raw)
            need(row["sha256"] not in previous,"overlap with first study")
            with wisdom.Image.open(io.BytesIO(raw)) as im:
                need(im.mode=="RGB" and im.format=="PNG" and not im.getexif(),"image metadata")
                im.load()
            fixed(ROOT/row["path"],raw,save)
            inputs.append(row)
            mapping.append(dict(id=row["id"],sha256=row["sha256"],scene=i,view=view,
                                source_image=name,source_mask=member(i,view,True)))
    need(len(inputs)==len({x["id"] for x in inputs})==len({x["sha256"] for x in inputs})==40,"duplicates")
    for path,rows in ((INPUTS,inputs),(MAP,mapping)):
        fixed(path,lines(sorted(rows,key=lambda r:r["id"])),save)
        print(path.name,len(rows),sha(path))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    prepare(parser.parse_args().save)
