"""Geometry-first comparisons on frozen R1 boxes. No graph or model runs."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys

import recover as rec
from recover import EXP, MODES, as_json, digest, require, sha

sys.path.insert(0, str(EXP/"household_eval"))
import audit
import survey_score as score
import survey_reference as ref


def matched_label(d, blank):
    if blank:
        require(d["pred_label"]==rec.BLANK and not d["pred_text"]
                and d["pred_category"] is None and d["pred_product_id"] is None
                and not any(d[k] for k in ("kind_hit","product_hit","specific_hit","source_name_hit")),
                "anonymous label leak")
        return "anonymous", "anonymous"
    kind = "right" if d["kind_hit"] else ("conflict" if d["pred_category"] else "unknown")
    product = "right" if d["product_hit"] else ("conflict" if d["pred_product_id"] else "unknown")
    return kind, product


def extras(d, visible):
    require(d["status"]=="unassigned", "unmatched only")
    best = d["best_iou"]
    relation = ("competing" if best>=.5 else "near" if best>=.30 else "slight" if best>0 else "outside")
    touched = [g["id"] for g in visible
               if score.mask_metrics(g["visible_mask"],d["pred_bbox"],g["pixels"])["inside"]]
    missing = {}
    for field,src,key in (("absent_kind","pred_category","category"),("absent_product","pred_product_id","obj_id")):
        missing[field] = d[src] is not None and not any(g[key]==d[src] for g in visible)
    return dict(extra=relation, mask_contacts=touched, **missing)


def evaluate_frame(frame, sample, mode):
    nodes = frame["candidates"][mode]
    original = frame["outcome"]
    # The existing grader requires a complete array. Only the original prediction has an outcome.
    # The synthetic array below never enters the archive; keep the actual status on every record.
    diagnostic = mode!="strict" and bool(nodes) and original=="invalid"
    temporary = dict(condition=frame["condition"],source_ref=frame["source_ref"],
                     outcome="ok" if diagnostic else original, nodes=nodes)
    details = score.score(sample,temporary,[])
    visible = [g for g in sample["objects"] if g["pixels"]]
    for d in details:
        d.pop("outcome")
        d["array_evaluable"] = d.pop("eligible", None)
        d.update(mode=mode, source_outcome=original, diagnostic_only=diagnostic,
                 anonymous=d.get("pred_id") in frame["anonymous"])
        if d["status"]=="matched":
            d["kind_assessment"],d["product_assessment"] = matched_label(d,d["anonymous"])
        elif d["status"]=="unassigned":
            d.update(extras(d,visible))
    return details


def summarize(rows):
    ref_rows = [d for d in rows if d["status"]!="unassigned"]
    frame_sets = {r["frame_id"]:r["source_outcome"] for r in ref_rows}
    success = [d for d in ref_rows if d["status"]=="matched"]
    extra = [d for d in rows if d["status"]=="unassigned"]
    res = dict(frames=len(frame_sets), visible=len(ref_rows),
               original_failures=sum(v!="ok" for v in frame_sets.values()),
               recovered_frames=len({d["frame_id"] for d in rows if d["diagnostic_only"]}),
               predictions=len(success)+len(extra), anonymous=sum(d["anonymous"] for d in rows),
               at30=sum(bool(d["id30"]) for d in ref_rows), matched=len(success),
               at70=sum(bool(d["id70"]) for d in ref_rows),
               anonymous_match=sum(d["anonymous"] for d in success),
               kind_hit=sum(d["kind_hit"] for d in success), product_hit=sum(d["product_hit"] for d in success),
               specific_hit=sum(d["specific_hit"] for d in success),
               source_name_hit=sum(d["source_name_hit"] for d in success), unassigned=len(extra),
               no_mask_contact=sum(not d["mask_contacts"] for d in extra),
               absent_kind=sum(d["absent_kind"] for d in extra),
               absent_product=sum(d["absent_product"] for d in extra))
    for k in ("kind","product"):
        for item in ("conflict","unknown"):
            res[k+"_"+item] = sum(d[k+"_assessment"]==item for d in success)
        require(res[k+"_hit"]+res[k+"_conflict"]+res[k+"_unknown"]+res["anonymous_match"]==len(success),
                "label ledger")
    for name in ("competing","near","slight","outside"):
        res[name] = sum(d["extra"]==name for d in extra)
    return res


def compare(mode_a, mode_b, a, b):
    def keyed(rows):
        return {(d["frame_id"],d["object_id"]):d for d in rows if "object_id" in d}
    x,y = keyed(a),keyed(b)
    require(x.keys()==y.keys(), "pairing")
    result = dict(before=mode_a,after=mode_b,denominator=len(x))
    for key,name in (("pred_id","location"),("kind_hit","kind"),("product_hit","product")):
        changes = Counter((bool(x[i].get(key)),bool(y[i].get(key))) for i in x)
        result.update({name+"_both":changes[True,True], name+"_gain":changes[False,True],
                       name+"_loss":changes[True,False],name+"_neither":changes[False,False]})
    result["changed_id"] = sum(bool(x[i].get("pred_id")) and bool(y[i].get("pred_id"))
                               and x[i]["pred_id"]!=y[i]["pred_id"] for i in x)
    result["named_to_anonymous"] = sum(bool(x[i].get("pred_id")) and not x[i]["anonymous"]
                                        and y[i]["anonymous"] for i in x)
    aa,bb = summarize(a),summarize(b)
    for k in ("predictions","matched","kind_hit","product_hit","unassigned","competing","no_mask_contact",
              "kind_conflict","product_conflict","absent_kind","absent_product"):
        result["delta_"+k] = bb[k]-aa[k]
    return result


def assess(model):
    fixed = rec.recover(model)
    rec.check(model,{"frozen.json":as_json(fixed)},False)
    samples, reference = ref.load()
    require(reference["visible"]==reference["objects"]==120 and score.terms(rec.BLANK)==(None,None),
            "wrong reference")
    condition = "R1-"+model
    official, source = audit.read_run("common",[condition],samples)
    original = []
    frames,all_rows,totals,strata = [],{k:[] for k in MODES},[],[]
    for sample,f,row in zip(samples,fixed["frames"],official[condition],strict=True):
        require(sample["frame_id"]==f["frame"] and digest(row)==f["prediction_sha256"], "wrong frame")
        base = score.score(sample,row,[])
        original.extend(base)
        for mode in MODES:
            rows = evaluate_frame(f,sample,mode)
            if mode=="strict" or row["outcome"]=="ok":
                for d,plain in zip(rows,base,strict=True):
                    restored = dict(d,outcome=d["source_outcome"],eligible=d["array_evaluable"])
                    require(all(restored[k]==v for k,v in plain.items()),"official correspondence drift")
            values = summarize(rows)
            require(values["predictions"]==len(f["candidates"][mode]), "prediction count")
            frames.append(dict(mode=mode,frame=f["frame"],source_outcome=f["outcome"],reason=f["reason"],**values))
            all_rows[mode].extend(rows)
    baseline = score.summarize(original)
    for mode,rows in all_rows.items():
        total = summarize(rows)
        require(total["visible"]==120 and total["frames"]==24
                and (mode!="strict" or all(total[k]==baseline[k] for k in total.keys() & baseline.keys())),
                "strict total or reference drift")
        totals.append(dict(mode=mode,**total))
        for key in ("clip_id","source_outcome","gt_category"):
            for code in sorted({d[key] for d in rows if key in d}):
                stats = summarize([d for d in rows if d.get(key)==code])
                if key=="gt_category":
                    for field in ("predictions","unassigned","no_mask_contact","absent_kind","absent_product",
                                  "competing","near","slight","outside"):
                        stats.pop(field)
                strata.append(dict(mode=mode,by=key,value=code,**stats))
    paired = [compare(a,b,all_rows[a],all_rows[b]) for a,b in combinations(MODES,2)]
    tables = {name+".csv":audit.csv_bytes(data) for name,data in
              (("totals",totals),("paired",paired),("frames",frames),("strata",strata),
               ("correspondence",[r for rows in all_rows.values() for r in rows]))}
    counts = Counter(e["decision"] for f in fixed["frames"] for e in f["entries"])
    info = dict(condition=condition, scope="YCB-V development. Post-hoc diagnostic only. No graph repair.",
                archive=source, frozen=sha(rec.HERE/model/"frozen.json"), reference=reference,
                outcomes=Counter(f["outcome"] for f in fixed["frames"]),
                original_empty=sum(f["outcome"]=="ok" and not f["candidates"]["strict"] for f in fixed["frames"]),
                invalid_decisions=counts, strict=baseline, totals=totals, paired=paired,
                input_sha256={p.name:sha(p) for p in (ref.TRUTH,ref.SELECTION,ref.CLASSES,ref.survey.INPUT)},
                code={p.name:sha(p) for p in map(Path,[__file__,audit.__file__,score.__file__,ref.__file__])},
                tables={k:digest(v) for k,v in tables.items()})
    tables["summary.json"] = as_json(info)
    return info,tables


if __name__=="__main__":
    a = rec.args()
    info,files = assess(a.model)
    rec.check(a.model,files,a.save)
    print(a.model,info["outcomes"],info["invalid_decisions"])
    for row in info["totals"]:
        print(row["mode"], "positions/kinds/products/unassigned",
              *(row[k] for k in ("matched","kind_hit","product_hit","unassigned")))
