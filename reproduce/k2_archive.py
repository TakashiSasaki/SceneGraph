"""Archive detector checkpoints, new video sources and completed dispatcher events for the K2 grid."""
import argparse
import json
from pathlib import Path
import shutil

from restore import ROOT,catalog,destination,sha,require
from evidence_layout import K2_CLIPS,REQUERY_CLIPS
from extra_runs_archive import freeze,OUT
from extend_evidence import extend,dispatch_slice
from tum_stage_archive import ready
import recognition_chain as chain
import k2_records as records
import k2_media as media

TAG="evidence-k2-detection-20261227"


def clips(ds):
    seen=set()
    data=[]
    for clip in media.sources(ds):
        video=media.video(clip,ds)
        key=video.relative_to(ROOT).as_posix()
        require(key not in seen and video==destination(ROOT,key),"unexpected clip")
        seen.add(key)
        if key in K2_CLIPS:
            data.append((video,clip["sha256"],clip["bytes"]))
        else:
            require(key in REQUERY_CLIPS,"missing published clip")
    require(len(data)==dict(tum=5,ego=7)[ds],"extra movies")
    return freeze("k2-videos-"+ds,sorted(data),"k2-video")


def preserved(key):
    name,count=records.GROUPS[key]
    original=records.original(key)
    frozen=records.FROZEN/name
    files=[]
    for src in sorted(original.rglob("*")):
        if src.is_dir()or src.name=="writer.lock":
            continue
        copy=frozen/src.relative_to(original)
        require(src.is_file()and src==src.resolve()and not src.is_symlink()and
                destination(ROOT,copy.relative_to(ROOT).as_posix())==copy,"unexpected file "+str(src))
        token=sha(src)
        size=src.stat().st_size
        if not copy.exists():
            copy.parent.mkdir(exist_ok=True,parents=True)
            with src.open("rb") as f,copy.open("xb")as g:
                shutil.copyfileobj(f,g)
        require(copy.stat().st_size==size and sha(copy)==token,"copy mismatch")
        files.append((copy,token,size))
    require({p for p,h,n in files}=={p for p in frozen.rglob("*")if p.is_file()},"stale files")
    return files


def package(key):
    name,count=records.GROUPS[key]
    ds=key.split("-")[0]
    frozen=records.FROZEN/name
    out=records.DEST/key
    sealed=records.snapshot(key,records.original(key))
    records.write_or_verify(out,sealed,False)
    files=preserved(key)
    records.write_or_verify(out,records.snapshot(key,frozen),False)
    records.write_or_verify(out,records.report(key),False)
    label="k2-detector-"+key
    path=OUT/(label+".zip")
    prior=OUT/(label+"-decode.json")
    if prior.is_file() and path.is_file():
        checked=json.loads(prior.read_bytes())
        require(checked==dict(zip=sha(path),boundary=sha(out/"boundary.json"),engine=sha(Path(chain.__file__))),
                "changed decode proof; repeat with a clean export folder")
    else:
        chain.replay(frozen,base=True,pixels=True,offline=True,checkpoint=(ds,count),only_detector=True)
    result=freeze(label,files,"k2-detection")
    if not prior.exists():
        with prior.open("x",encoding="utf8")as f:
            json.dump(dict(zip=sha(path),boundary=sha(out/"boundary.json"),engine=sha(Path(chain.__file__))),f)
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path)
    cli.add_argument("--tag")
    cli.add_argument("--prepare",choices=["media",*records.GROUPS])
    opts=cli.parse_args()
    if opts.prepare:
        require(not opts.tag and not opts.output,"use only --prepare before all detector jobs close")
        if opts.prepare=="media":
            for ds in media.COUNTS:
                clips(ds)
        else:
            package(opts.prepare)
        return
    base=catalog()
    require(opts.tag==TAG and opts.output and not opts.output.exists()and
            all(m["release"]!=TAG for m in base["files"].values()),"new catalog and correct tag required")
    additions=[clips(ds)for ds in media.COUNTS]
    additions.extend(package(key) for key in records.GROUPS)
    logs=list(dispatch_slice(452,457,["016/k2_deadline/supplement.py","verify","ego"]))
    additions.append(ready("dispatch-452-457",logs,"logs"))
    revised=extend(base,TAG,additions)
    with opts.output.open("x",encoding="utf8",newline="\n")as f:
        json.dump(revised,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
