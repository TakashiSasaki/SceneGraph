"""Fixed scopes for an extension run. No image labels enter this module."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
from catalog import EXTRAS
from sg_log import digest

PENDING={"detector":"D07-D-full-tiles","hybrid":"H05-D-recrop","triple":"T03"}
DETECTOR={
    "D01-D-combined":"D01-forward","D01-D-reversed":"D01-reverse",
    "D02-D-bare":"D02-no-article","D02-D-text15":"D02-text015","D02-D-text25":"D01-forward",
    "D02-D-text35":"D02-text035","D02-D-bike":"D02-bike","D02-D-mug":"D02-mug",
    "D03-D-020":"D03-020","D03-D-040":"D03-040","D03-D-050":"D03-050",
    "D04-D-030":"D04-030","D04-D-070":"D04-070","D04-D-none":"D04-off",
    "D05-D-suppress":"D05-suppress","D05-D-flag":"D05-flag",
    "D06-D-top2":"D06-02","D06-D-top4":"D06-04","D06-D-top6":"D06-06",
    "D06-D-unlimited":"D06-all","D06-D-balanced":"D06-balanced",
    "D07-D-full-tiles":"D07-full-tiles","D07-D-tiles":"D07-tiles"}
HYBRIDS={f+"-"+k for f,vs in EXTRAS.items() if f.startswith("H") and f not in ("H01","H02")
         for k in vs.split()}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def resolve(decision,ids,sample,phase):
    ids,sample=list(ids),list(sample)
    require(phase in ("test","dev8","dev40","smoke","fixture"),"Unknown phase")
    if phase=="test":
        require(len(ids)==60 and len(sample)==20,"Expected the registered 60/20 split")
    require(len(ids)==len(set(ids)) and len(sample)==len(set(sample)) and
            set(sample)<=set(ids) and sample,"Invalid common sample")
    require(isinstance(decision,dict) and set(decision)=={"sample_ids","mode",*PENDING},
            "Expected mode, sample_ids, detector, hybrid and triple")
    require(decision["sample_ids"]==sample,"Wrong common sample or sample order")
    mode=decision["mode"]
    choices={k:decision[k] for k in PENDING}
    if mode=="pending_review":
        require(choices==PENDING,"Exploratory follow-ups are fixed before review")
    else:
        require(mode=="reviewed","Unknown selection status")
    d,h,t=choices.values()
    require(d is None or d in DETECTOR,"Select at most one non-baseline detection variant")
    require(h is None or h in HYBRIDS,"Select one named H03–H12 variant, without a model suffix")
    require(t in (None,"T02","T03"),"Select T02, T03 or neither")
    family=h[:3] if h else None
    dv=set([DETECTOR[d]] if d else [])
    if dv & {"D01-reverse","D02-text015","D02-text035"}:
        dv.add("D01-forward")
    if family=="H10":
        dv.add("D07-full-tiles" if h=="H10-tiles" else "D03-020")
    if family=="H09":
        # H09 has a local M control and the H05 D recrop on aligned objects.
        hv=["H09-D","H09-M","H05-D-recrop"]
    elif family=="H05":
        how="mean" if h.startswith("H05-mean-") else "D"
        hv=["H05-"+k+"-"+op for k in (["D","mean"] if how=="mean" else ["D"])
            for op in ("static","recrop")]
    elif family=="H03":
        hv=list(dict.fromkeys([h,"H03-iou80"]))
    elif family=="H10":
        hv=[h]
    elif family and family!="H11":
        hv=[family+"-"+variant for variant in EXTRAS[family].split()]
    else:
        hv=[]
    records=[]
    for ident in ids:
        shared=ident in sample
        flags=dict(id=ident,v03=shared,t02=t=="T02" and shared,t03=t=="T03",
                   h11=family=="H11",x02=family=="H10",h09=family=="H09")
        detectors=sorted({v[:3] for v in dv}|({"V03"} if shared else set()))
        codes=[f"{v}-shared-{source}" for v in ("V00","V01","V02") for source in ("D","OQ","OG")]
        by_model={}
        for m in "QG":
            keys=[f"{f}-{m}-{name}" for f in ("BUD1","BUD2") for name in EXTRAS[f].split()]
            keys.extend(f"{v[:3]}-{m}-{v[4:]}" for v in hv)
            if flags["t02"]:
                keys.extend(f"T02-{m}-{var}" for var in EXTRAS["T02"].split())
            by_model[m]=keys
            codes.extend(keys)
            for f in ("T03","H11"):
                if flags[f.lower()]:
                    codes.extend(f"{f}-{m}-{var}" for var in EXTRAS[f].split())
            if flags["x02"]:
                codes.append(f"X02-{m}-tiles")
        consensus=["T02-"+v for v in EXTRAS["T02"].split()] if flags["t02"] else []
        records.append(dict(**flags,detectors=detectors,graphs=codes,sets=by_model,consensus=consensus))
    return dict(phase=phase,decision=decision,detector_views=sorted(dv),records=records)


def outputs(plan):
    for record in plan["records"]:
        i=record["id"]
        for code in record["detectors"]:
            yield f"{code}/{i}"
        for group,kind in [("graphs","graph"),("consensus","consensus")]:
            for code in record[group]:
                yield f"{kind}/{code}/{i}"


def summary(plan):
    from collections import Counter
    tasks=list(outputs(plan))
    require(len(tasks)==len(set(tasks)),"Duplicate execution key")
    groups=Counter(k.split("/")[0] if k.count("/")==1 else k.split("/")[1].split("-")[0] for k in tasks)
    return dict(phase=plan["phase"],images=len(plan["records"]),common=len(plan["decision"]["sample_ids"]),
                decision=plan["decision"],detector_views=plan["detector_views"],
                planned_outputs=len(tasks),by_family=groups,inventory_sha256=digest(tasks))
