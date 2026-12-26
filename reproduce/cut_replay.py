"""Reproduce registered selections, event pools and rankings for all K2 cutoffs on CPU."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

import cut_metrics as metrics
from tum_lookup import check
from evidence_layout import K2_STAGE
from restore import ROOT

sys.path.insert(0,str(metrics.BASE))
import supplement as sp
import retrieval as rt


def restore_box(store=False):
    """Restore just the twelve extra PNGs used by the earlier box cutoffs."""
    import k2_media as media
    jobs=[j for j in metrics.plan()if j["clip"]==metrics.BOX]
    needed=set().union(*(j["causal"]for j in jobs))-jobs[-1]["control"]
    check(len(needed)==12,"box delta")
    clip,=[q for q in media.sources("ego")if q["clip_id"]==metrics.BOX]
    media.video(clip,"ego")
    table={r["number"]:r for r in media.decoder.catalog()[1]if r["frame_id"]in needed}
    check(len(table)==12 and all(r["storage"]=="gap" for r in table.values()),"unexpected extra selection")
    seen=set()
    for i,blob in media.decoder.regenerated(clip,table,pixels=True):
        ref=table[i]
        fid=ref["frame_id"]
        ident=fid.replace(":","_")
        check(fid not in seen and fid in needed and ident.startswith(metrics.BOX+"_") and
              ident[len(metrics.BOX)+1:].isdigit() and len(ident)==len(metrics.BOX)+9,"bad extra frame")
        path=metrics.EX/".local/complement"/(ident+".png")
        check(path==path.resolve()==ROOT/ref["path"] and not path.is_symlink(),"unsafe PNG path")
        media.check_frame(path,blob,ref,store)
        seen.add(fid)
    check(seen==needed,"missing box frames")
    print("verified",len(seen),"extra box frames",flush=True)


def ensure(ds,only=None):
    known=set()
    paths=[]
    for job in metrics.plan():
        cid,cut=job["clip"],job["quarter"]
        group="box"if cid==metrics.BOX else job["dataset"]
        if group==ds and (only is None or cid==only):
            known.add(cid)
            for var in ("causal","control")if cut<4 else ("causal",):
                folder,_=metrics.case(cid,cut,var)
                check(folder==folder.resolve()and (folder/"receipt.json").is_file(),"missing report "+folder.name)
                paths.append(folder)
    check(len(known)==(1 if only else {"tum":6,"ego":7,"box":1}[ds]) and
          len(paths)==len(set(paths))==7*len(known),"wrong reports")
    return paths


def refuse(*args,**kwargs):
    raise RuntimeError("inference not allowed in the replay command")


def substitute(folder):
    name=Path(folder).name
    check(name in ("tum-k2-v1","ego-k2-v1","deadline-gap-ego-v1","deadline-gap-tum-v1"),"wrong detector")
    return rt.Archive(ROOT/K2_STAGE/name)


def replay(ds,only=None,raw=False,saved_box=False):
    reports=ensure(ds,only)
    with patch.object(rt.rank,"build",refuse):
        if raw and ds!="box":
            inputs=sp.records(ds,"verify")
            with patch.object(sp,"Archive",substitute):
                src=sp.verified(ds,inputs)
                sp.combined(ds,src,"build",only)
        else:
            table={}
            if raw:
                rt.archive.cache_clear()
                # Original 016-inventory contains the D-only box runs directly.
                original=rt.archive_detector.DEST if saved_box else metrics.EX
                with patch.object(rt.archive_detector,"DEST",original):
                    table=rt.box_frames()
            checked=[]
            for cid,jobs in rt.inputs()[2].items():
                group="box"if cid==metrics.BOX else "ego"if cid.startswith("ego_")else "tum"
                if group!=ds or only and cid!=only:
                    continue
                for job in jobs:
                    for variant in ("causal","control")if job["cut"]<4 else ("causal",):
                        name,parts,rows,path=rt.execute(job,variant,table,"check"if raw else "replay")
                        checked.append(path)
                        print(name,len(rows),"ranks verified",flush=True)
            check(sorted(reports)==sorted(checked),"incomplete reports")
            for archive in {k for k,_ in table.values()}:
                archive.check_pin()
    print(ds,len(reports),"reports",len(reports)*160,"ranking orders",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sets",choices=("tum","ego","box"),nargs="+")
    p.add_argument("--clip")
    p.add_argument("--raw",action="store_true",help="also check the exact PNGs and encoder journals")
    p.add_argument("--store-box",action="store_true",help="also restore twelve additional box PNGs")
    p.add_argument("--saved-box",action="store_true",help="use the local detector-era-v1 backup, after the box run advances")
    a=p.parse_args()
    check(not a.saved_box or a.raw and "box" in a.sets,"--saved-box needs --raw and box")
    if a.store_box:
        check("box"in a.sets,"select box for --store-box")
        restore_box(True)
    check(not a.clip or len(a.sets)==1,"one set for --clip")
    for ds in a.sets:
        replay(ds,a.clip,a.raw,a.saved_box)
