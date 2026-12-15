"""Compare development-only CPU FP32 and CUDA detector replays from preserved arrays."""
import argparse
from collections import Counter
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.special import expit
import book_run
import rack_run
import recognition as r
from recognition import HERE,ROOT,digest,read,packed,sha
from detector import ASSETS,iou
from render_search import require,stored
sys.path.insert(0,str(HERE/"local_compare"))
from records import Archive


def opened(pkg,group,device):
    a=Archive(HERE/"runs"/(("cpu2-" if device=="cpu" else "")+pkg.run_id(group)))
    spec=pkg.sampling(group)
    require(a.cfg["selection"]=="fixed_"+digest(spec)[:20] and a.cfg["sources"]==spec["photos"]
            and a.cfg["queries"]==spec["queries"] and a.cfg.get("device","cuda")==device,"device input drift")
    loads=[x["environment"] for x in a.rows("model") if x["model"]=="Grounding DINO Tiny"]
    require(loads and all((m["device"]=="cpu")== (device=="cpu") and m["asset"]==read(ASSETS)
                          for m in loads),"wrong runtime")
    return a,loads[0]


def read_one(a,f,k):
    ident=f["id"]
    req,p,ref,duration=a.evidence(f"D/{ident}/{k}")
    q=a.cfg["queries"][k]
    require(req["query"]==p["query"]==q and req["image_sha256"]==p["image_sha256"]==f["sha256"]
            and req["weights_manifest_sha256"]==sha(ASSETS) and req.get("device","cuda")==a.cfg.get("device","cuda"),
            "bad request")
    with np.load((a.folder/ref).parent/"raw.npz",allow_pickle=False) as raw:
        require(str(raw["query"])==q and str(raw["image_sha256"])==f["sha256"] and
                raw["image_size_wh"].tolist()==[p["width"],p["height"]] and raw["input_ids"].tolist()==p["input_ids"]
                and raw["offset_mapping"].tolist()==p["offset_mapping"],"wrong image metadata")
        boxes=raw["pred_boxes"]
        scores=expit(raw["logits"]).max(1)
    mask=scores>np.float32(.20)
    require(len(boxes)==len(scores) and np.isfinite(scores).all() and np.isfinite(boxes).all(),"non-finite prediction")
    # PyTorch and scipy sigmoid can differ by one rounding step.
    saved={x["index"] for x in p["rows"]}
    require(all(abs(float(scores[i])-.20)<1e-6 for i in saved^set(np.flatnonzero(mask))),"proposal count drift")
    for row in p["rows"]:
        i=row["index"]
        cx,cy,w,h=[float(v) for v in boxes[i]]
        expected=np.array([cx-w/2,cy-h/2,cx+w/2,cy+h/2])*([p["width"],p["height"]]*2)
        require(np.allclose(expected,row["xyxy"],atol=.001,rtol=1e-6) and
                abs(row["score"]-float(scores[i]))<1e-6,"bad box or score")
    return p,dict(ref=ref,raw=p["raw_sha256"],seconds=duration,forward=p["forward_s"],proposals=len(saved))


def checked(a,f,condition,ps):
    row=a.row(condition+"/"+f["id"])
    nodes,trace=r.detector_nodes(ps,threshold=.20 if condition=="R2-low" else .30,
                                cap=12 if condition=="R2-cap12" else None)
    require(row["outcome"]=="ok" and nodes==row["nodes"] and
            (r.geometry(nodes) if condition=="R2-geo" else [])==row["edges"],"reduction mismatch")
    return row


def pairs(left,right,t):
    if not left or not right:
        return []
    scores=np.array([[iou(a["bbox"],b["bbox"]) if a["label"]==b["label"] else 0.
                      for b in right] for a in left])
    eligible=scores>=t
    ii,jj=linear_sum_assignment(-(eligible*(len(left)+1+scores)))
    return [dict(cpu=left[i]["id"],cuda=right[j]["id"],iou=float(scores[i,j]))
            for i,j in zip(ii,jj) if eligible[i,j]]


def evaluate(name,pkg,group):
    a,ec=opened(pkg,group,"cpu")
    b,eg=opened(pkg,group,"cuda")
    require(all(ec[k]==eg[k] for k in ["torch","transformers","processor","tokenizer"]),"runtime drift")
    frames=[]
    totals={c:Counter() for c in pkg.D}
    for f in a.cfg["sources"]:
        cpu,gpu,details=[],[],[]
        for k in range(len(a.cfg["queries"])):
            x,ra=read_one(a,f,k)
            y,rb=read_one(b,f,k)
            require(x["input_ids"]==y["input_ids"] and x["offset_mapping"]==y["offset_mapping"],"token mismatch")
            cpu.append(x)
            gpu.append(y)
            details.append(dict(query=x["query"],cpu=ra,cuda=rb))
        comparisons={}
        for c in pkg.D:
            x=checked(a,f,c,cpu)
            y=checked(b,f,c,gpu)
            l,u=x["nodes"],y["nodes"]
            half=pairs(l,u,.50)
            strict=pairs(l,u,.95)
            d=dict(cpu=len(l),cuda=len(u),equal=int(l==u),same_count=int(len(l)==len(u)),
                   typed50=len(half),typed95=len(strict),equal_labels=int([n["label"] for n in l]==[n["label"] for n in u]))
            totals[c].update(d)
            comparisons[c]=dict(summary=d,pairs50=half,pairs95=strict)
        frames.append(dict(image=f["id"],sha=f["sha256"],requests=details,outputs=comparisons))
    a.check_pin()
    b.check_pin()
    return dict(summary=totals,photos=frames,devices=[ec["device"],eg["device"]],
                manifests=[a.fp,b.fp],torch=ec["torch"],transformers=ec["transformers"])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("name",choices=["book","rack"])
    args=p.parse_args()
    pkg=book_run if args.name=="book" else rack_run
    results={g:evaluate(args.name,pkg,g) for g in pkg.GROUPS}
    data=dict(groups=results,code=sha(Path(__file__)),weights=sha(ASSETS),
              note="Typed one-to-one agreement between devices, not ground truth. R2-geo duplicates R2-D boxes.")
    target=HERE/"measurements"/("devices-"+args.name+"-v1.json")
    stored(target,packed(data)+b"\n")
    for k,m in results.items():
        print(k,dict(m["summary"]["R2-D"]))


if __name__=="__main__":
    main()
