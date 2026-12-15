"""Read sealed DINO tasks first. Only then inspect the two providers' held-aside development annotations."""
import argparse
from collections import Counter
import json
import sys
from scipy.optimize import linear_sum_assignment
from bin_probe import CODES,HERE,EXP,BASE,ROOT,SPECS,need,digest,planning,read,sha,packed,lines,store
sys.path.insert(0,str(EXP/"rack_eval"))
from archive import Archive,verify_detector,selected
from source import np,iou,overlap

GOLD = {"wisdom":"76200bc3a0028471c10c32eaab8c03dadb6cedf941bda096535aa65157721e89", "armbench":"68f163cdfec21f59a45df23ee1159c0f8307805e67dcbb448a2b919e59f3b12a"}


def before(folder,plan):
    arc = Archive(folder)
    need(arc.name==plan["run"] and read(folder/"manifest.json")["split"]=="development" and
         {k:v for k,v in arc.cfg.items() if k!="assets"}==plan,"changed execution")
    expected = {c+"/"+row["id"] for c in CODES for row in plan["sources"]}
    need(set(arc.pred)==expected and len(arc.tasks)==len(expected)+plan["queries_total"],"incomplete export")
    proof,observed = {},[]
    for src in plan["sources"]:
        arc.raw(src["id"])
        for c in CODES:
            r,parents = verify_detector(arc,src,c,plan["queries"],"gpu")
            for tid in [*parents,r["task_id"]]:
                proof[tid] = selected(arc,tid)
            need(r["outcome"]=="ok" or not r["nodes"],"failed output contains boxes")
            observed.append(dict(id=r["id"],sha256=r["sha256"],frame_id=r["frame_id"],condition=c,
                               outcome=r["outcome"],nodes=r["nodes"],task_id=r["task_id"],
                               source_ref=r["source_ref"],count=len(r["nodes"]) if r["outcome"]=="ok" else None))
    arc.check_pin()
    return observed,dict(fp=arc.fp,tasks=digest(proof),export=arc.pin["predictions.jsonl"],blind=digest(observed))


def after(tag,plan):
    file = HERE/"reference"/(tag+".jsonl")
    lock = read(file.with_suffix(".json"))
    need(sha(file)==lock["reference_sha256"]==GOLD[tag] and lock["input_sha256"]==plan["source_digest"],
         "annotation lock")
    records = [json.loads(line) for line in file.read_bytes().splitlines()]
    docs = {r["id"]:r for r in records}
    need(len(docs)==len(records)==len(plan["sources"]),"wrong annotation coverage")
    if tag=="armbench":
        import armbench
        val = BASE/"annotations/armbench/val.json"
        need(sha(val)==lock["val_sha256"],"different COCO data")
        val = read(val)
    else:
        import wisdom
    for src in plan["sources"]:
        doc = docs[src["id"]]
        need(all(doc[k]==v for k,v in src.items()),"different source mapping")
        if tag=="wisdom":
            p = ROOT/doc["mask"]
            need(p.resolve()==p and p.parent==BASE/"annotations/wisdom" and sha(p)==doc["mask_sha256"],
                 "bad instance mask")
            w,h,objects = wisdom.instances(p.read_bytes())
        else:
            p = ROOT/doc["annotation"]
            need(p.resolve()==p and p.parent==BASE/"annotations/armbench" and sha(p)==doc["annotation_sha256"],
                 "bad polygon annotation")
            image, = [img for img in val["images"] if img["id"]==doc["scene"]]
            w,h = image["width"],image["height"]
            objects = armbench.correspond(image,read(p),[a for a in val["annotations"] if a["image_id"]==doc["scene"]])
        need((w,h,objects,len(objects),overlap(objects))==
             (doc["width"],doc["height"],doc["objects"],doc["quantity"],doc["overlap"]),"wrong object references")
    return docs


def assign(objects,nodes,cut):
    g = sorted(objects,key=lambda r:r["id"])
    n = sorted(nodes,key=lambda r:r["id"])
    need(len({v["id"] for v in g})==len(g) and len({v["id"] for v in n})==len(n),"duplicate ID")
    b = np.array([[iou(x["bbox"],y["bbox"]) for y in n] for x in g]).reshape(len(g),len(n))
    ok = b>=cut-1e-12
    left,right = linear_sum_assignment(np.where(ok,min(b.shape)+1+b,0.),maximize=True)
    pairs = [dict(object_id=g[i]["id"],candidate=n[j]["id"],label=n[j]["label"],iou=float(b[i,j]))
             for i,j in zip(left,right) if ok[i,j]]
    matched = {p["object_id"] for p in pairs}
    others = {p["candidate"] for p in pairs}
    return dict(pairs=pairs,missed=[x["id"] for x in g if x["id"] not in matched],
                competing=[x["id"] for i,x in enumerate(g) if x["id"] not in matched and ok[i].any()],
                unassigned=[x["id"] for x in n if x["id"] not in others])


def score(r,doc):
    need(all(doc[k]==r[k] for k in ("id","sha256","frame_id")),"different frame")
    quantity = doc["quantity"]
    scores = {str(c):assign(doc["objects"],r["nodes"],c) for c in (.3,.5,.7)}
    success = r["outcome"]=="ok"
    need((r["count"]==len(r["nodes"])) if success else (r["count"] is None and not r["nodes"]),
         "wrong count or status")
    exact = quantity==r["count"]
    return dict(**{k:v for k,v in r.items() if k!="nodes"},scene=doc["scene"],view=doc["view"],
        selection=doc["selection"],expected=quantity,successful=success,count_exact=exact,
        supported_exact=exact and len(scores["0.5"]["pairs"])==quantity,
        absolute_error=abs(r["count"]-quantity) if success else None,scores=scores)


def summarize(rows):
    good = [x for x in rows if x["successful"]]
    return dict(images=len(rows),outcomes=Counter(r["outcome"] for r in rows),
        all_instances=sum(r["expected"] for r in rows),instances_successful=sum(r["expected"] for r in good),
        proposed=sum(r["count"] for r in good),covered={str(c):sum(len(r["scores"][str(c)]["pairs"]) for r in rows)
            for c in (.3,.5,.7)},competing=sum(len(r["scores"]["0.5"]["competing"]) for r in rows),
        unassigned=sum(len(r["scores"]["0.5"]["unassigned"]) for r in rows),count_returned=len(good),
        count_exact=sum(r["count_exact"] for r in good),supported_exact=sum(r["supported_exact"] for r in good),
        mae=sum(r["absolute_error"] for r in good)/len(good) if good else None)


def main(tag,save):
    plan = planning(tag)
    observed,proof = before(HERE/".local/runs"/plan["run"],plan)
    docs = after(tag,plan)
    scores = [score(r,docs[r["id"]]) for r in observed]
    groups = {c+"/"+v:summarize([r for r in scores if r["condition"]==c and r["view"]==v]) for c in CODES
              for v in sorted({r["view"] for r in scores})}
    grouping = {c+"/"+v+"/"+s:summarize([r for r in scores if r["condition"]==c and r["view"]==v
                and r["selection"]==s]) for c in CODES for v,s in sorted({(r["view"],r["selection"]) for r in scores})}
    summary = dict(tag=tag,development=True,class_agnostic=True,reference=GOLD[tag],provenance=proof,
        code={p.name:sha(p) for p in (HERE/"bin_eval.py",HERE/(tag+".py"),EXP/"rack_eval/archive.py",
              EXP/"local_compare/records.py")},details=digest(lines(scores)),groups=groups,subgroups=grouping)
    dest = HERE/"reports"/plan["run"]
    store(dest/"details.jsonl",lines(scores),save)
    store(dest/"summary.json",(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode(),save)
    for k,t in groups.items():
        print(k,"matched",t["covered"]["0.5"],"/",t["all_instances"],"proposed",t["proposed"],
              "count exact",t["count_exact"],"fully supported",t["supported_exact"],"MAE",t["mae"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=[*SPECS,"both"])
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    for name in (SPECS if a.dataset=="both" else [a.dataset]):
        main(name,a.save)
