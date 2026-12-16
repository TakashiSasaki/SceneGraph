"""Summarize the two registered panels independently, using read-only scored rows."""
import argparse
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import core_tables as tables
import evaluate_core as ec
from sg_log import read, sha, digest, packed, stream_rows
from core_tables import check

FREEZE = EXP/"dataset/evaluation/freeze.json"
COHORT = EXP/"dataset/evaluation/summary.json"
GROUPS = ("object_on","holding","person_on","wearing")
PHASES = {"dev40":("development",40,8), "test":("independent",60,20)}
SENSITIVITY = ("iou_0.3","iou_0.7","no_glass","accept_riding","reject_issue_response")
VIEWS = ("first","selected")


def encode(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def inputs(phase):
    source, n, sample = PHASES[phase]
    freeze = read(FREEZE)
    files = [FREEZE, COHORT, HERE/"README.md", Path(__file__)]
    run = phase+"-v1"
    if phase == "test":
        extra = EXP/"measurements/test-extra-v1.json"
        child = read(extra)
        check(child["source"] == run and child["run_id"] == freeze["runs"]["extra"] and
              child["inventory"]["terminal"], "unfinished independent comparisons")
        files.append(extra)
    path = EXP/"measurements"/(run+".json")
    matrix = path.with_name(run+"-tables.json")
    data = read(path)
    if phase == "test":
        check(data["config_sha256"] == freeze["parent_config_sha256"], "different frozen configuration")
    else:
        check(sha(path) == freeze["development"]["measurements/dev40-v1.json"], "development changed")
    tab = tables.matrix(data)
    check(data["phase"]==phase and data["run_id"]==run and data["planned_images"]==n and
          data["bootstrap"]["seed"]==ec.SEED==20261215 and data["bootstrap"]["repetitions"]==ec.REPS==10000 and
          all(sha(EXP/key)==v for key,v in data["code_sha256"].items()) and
          packed(tab)==packed(read(matrix)), "wrong run or original scores")
    files.extend((path, matrix))
    selected = read(COHORT)[source]["sample_ids"]
    images = EXP/("dataset/dev40.jsonl" if phase=="dev40" else "dataset/images.jsonl")
    ids = [x["id"] for x in stream_rows(images)]
    files.append(images)
    check(len(ids)==len(set(ids))==n and len(selected)==len(set(selected))==sample and
          set(selected)<=set(ids), "panel or sample")
    if phase=="test":
        check(digest(ids)==freeze["sample"]["ids_sha256"] and
              digest(selected)==freeze["sample"]["extras_common20"] and
              not set(ids).intersection(x["id"] for x in stream_rows(EXP/"dataset/dev40.jsonl")), "test overlap")
    else:
        check(set(selected)=={x["id"] for x in stream_rows(EXP/"dataset/dev8.jsonl")}, "dev8 differs")
    proof = {f.relative_to(EXP).as_posix():sha(f) for f in files}
    return data, {x["condition_id"]:x for x in tab["table"]}, set(ids), set(selected), proof


def validate(view, specs, ids, selected):
    order = [(r["id"],r["group"]) for r in view["detector_rows"]["D"]]
    for population in (ids,selected):
        check(Counter(g for i,g in order if i in population)=={g:len(population)//4 for g in GROUPS},
              "unbalanced group")
    check(len(order)==len(ids) and {i for i,_ in order}==ids, "wrong images")
    for key, data in view["detector_rows"].items():
        check([(x["id"],x["group"]) for x in data]==order and
              packed(ec.detector_summary(data))==packed({k:v for k,v in view["detectors"][key].items()
                                                          if k!="groups"}), "detector replay "+key)
    for k, spec in specs.items():
        rows = view["rows"][k]
        check([(x["id"],x["group"]) for x in rows]==order, "image pairing "+k)
        for row, detector in zip(rows, view["detector_rows"][spec["nodes"]],strict=True):
            check(row["both"]==detector["both"] and row["hit"]==(row["direction"] in ("forward","both"))
                  and row["reverse"]==(row["direction"] in ("reverse","both")) and
                  (not (row["hit"] or row["reverse"]) or row["both"]), "direction "+k)
        expected = view["conditions"][k]
        check(packed(ec.summary(rows))==packed({k:v for k,v in expected.items()
              if k not in ("groups","group_macro_rate")}), "condition replay "+k)
    return order


def coverage(rows):
    if any(r["hit"] for r in rows):
        return "found"
    if any(r["reverse"] for r in rows):
        return "reverse"
    return "no_relation" if any(r["both"] for r in rows) else "missing_endpoint"


def image_rows(view, order, selected, meta):
    conditions = view["rows"]
    for j,(image,group) in enumerate(order):
        rows = {k:v[j] for k,v in conditions.items()}
        yield dict(**meta,image=image,group=group,subset=int(image in selected),category=coverage(list(rows.values())),
                   both=sum(x["both"] for x in rows.values()), hits=sum(x["hit"] for x in rows.values()),
                   reverse=sum(x["reverse"] for x in rows.values()),
                   hit_methods="|".join(k for k,r in rows.items() if r["hit"]) or "-",
                   reverse_methods="|".join(k for k,r in rows.items() if r["reverse"]) or "-")


def conditions(meta, specs, view, pick, out):
    for k,c in specs.items():
        rows = pick(view["rows"][k])
        stats = ec.summary(rows)
        direction = stats["direction"]
        check(stats["hits"]==direction["forward"]+direction["both"] and not stats["pending"], "incorrect hits")
        out["conditions"].append(dict(**meta,condition=k,models=c["models"],method=c["solo_method"],
            count=len(rows),both=stats["both"],hit=stats["hits"],forward_only=direction["forward"],
            reverse_only=direction["reverse"],bidirectional=direction["both"],edges=stats["edges"],
            failed=len(rows)-stats["states"]["ok"],empty=stats["normal_empty"],
            missing_target=sum(bool(r["missing_target"]) for r in rows),
            **{s:stats["sensitivity_hits"][s] for s in SENSITIVITY}))
    for pool, detail in view["detector_rows"].items():
        rows = pick(detail)
        d = ec.detector_summary(rows)
        out["detectors"].append(dict(**meta,pool=pool,count=len(rows),endpoints=d["endpoints"],
            both=d["both"],candidates=d["candidates"],pairs=d["pairs"],overlap=d["overlap_pairs_08"],
            suppressed=d["suppressed"],lost_both=len(d["both_lost_to_suppression"]),
            failed=len(rows)-d["states"]["ok"]))


def contrast(meta, view, pick, out):
    weights = ec.bootstrap_weights(pick(view["detector_rows"]["D"]))
    pairs = set()
    for original in view["comparisons"]:
        a,b = original["base"],original["other"]
        pairs.add((a,b))
        x,y = [pick(view["rows"][k]) for k in (a,b)]
        results = ec.compare(x,y,weights)
        if meta["scope"]=="all":
            check(all(packed(v)==packed(original[k]) for k,v in results.items()), "paired bootstrap drift "+a+" "+b)
        labels = original["labels"]
        details = dict(**meta,base=a,other=b,primary=int(any(k.startswith("primary_") for k in labels)),
                       labels="|".join(labels))
        paired = results["paired"]
        gain, loss = paired["other_only"], paired["base_only"]
        new = len(results["gains_new_coverage"])
        lost = sum(r["hit"] and not s["both"] for r,s in zip(x,y,strict=True))
        check(gain-loss==sum(r["hit"] for r in y)-sum(r["hit"] for r in x) and
              sum(paired.values())==len(x), "gain accounting")
        common = results["by_both"]["both"]
        lo,hi = results["delta_ci95"]
        out["contrasts"].append(dict(**details,count=len(x),before=paired["both"]+loss,after=paired["both"]+gain,
            gain=gain,loss=loss,both_hit=paired["both"],neither=paired["neither"],
            new_pair_gain=new,existing_pair_gain=gain-new,lost_pair_loss=lost,retained_pair_loss=loss-lost,
            common=results["common_both"],before_common=common["both"]+common["base_only"],
            after_common=common["both"]+common["other_only"],edge_delta=results["edge_delta"],
            delta=results["delta"],lower=lo,upper=hi))
        for g,group in sorted(results["groups"].items()):
            out["groups"].append(dict(**details,group=g,count=sum(group.values()),both_hit=group["both"],
                 gain=group["other_only"],loss=group["base_only"],neither=group["neither"]))
        if meta["scope"]=="all":
            for r,s in zip(x,y,strict=True):
                if r["hit"]==s["hit"]:
                    continue
                miss = s if r["hit"] else r
                i = r["id"]
                out["changes"].append(dict(**details,image=i,group=r["group"],change="loss" if r["hit"] else "gain",
                     miss_both=int(miss["both"]),reverse=int(miss["reverse"]),miss_state=miss["state"],
                     reasons="|".join(miss["reasons"]) or "-",base_task=f"graph/{a}/{i}",other_task=f"graph/{b}/{i}"))
    check(len(pairs)==len(view["comparisons"])==87, "comparison scope")


def analyze(phase):
    data,specs,ids,selected,proof = inputs(phase)
    out = defaultdict(list)
    for version in VIEWS:
        view = data[version]
        order = validate(view,specs,ids,selected)
        title = dict(phase=phase,view=version)
        out["images"].extend(image_rows(view,order,selected,title))
        for scope in ("all","subset",*GROUPS):
            meta = dict(**title,scope=scope)
            def pick(rows):
                if scope=="all":
                    return rows
                if scope=="subset":
                    return [r for r in rows if r["id"] in selected]
                return [r for r in rows if r["group"]==scope]
            conditions(meta,specs,view,pick,out)
            if scope in ("all","subset"):
                contrast(meta,view,pick,out)
    return out,proof


def comparison(dev,test):
    def collect(items):
        return {(r["view"],r["base"],r["other"]):r for r in items["contrasts"] if r["scope"]=="all"}
    earlier,later = collect(dev),collect(test)
    check(earlier.keys()==later.keys() and len(earlier)==174,"contrast mismatch")
    keep = ("count","before","after","gain","loss","common","before_common","after_common","delta","lower","upper")
    for key, original in earlier.items():
        current = later[key]
        check(original["labels"]==current["labels"], "different contrast")
        yield dict(view=key[0],base=key[1],other=key[2],primary=current["primary"],labels=current["labels"],
                   **{"dev_"+k:original[k] for k in keep},**{"test_"+k:current[k] for k in keep})


def export(phase,save):
    results, proof = analyze(phase)
    if phase=="test":
        previous, prior = analyze("dev40")
        proof.update(prior)
        results["comparison"] = list(comparison(previous,results))
    output = {k+".tsv":encode(v) for k,v in results.items()}
    receipt = dict(phase=phase, files={k:digest(v) for k,v in output.items()}, inputs=proof,
                   rows={k:len(v) for k,v in results.items()},
                   first=Counter(r["category"] for r in results["images"] if r["view"]=="first"))
    output["receipt.json"] = packed(receipt)+b"\n"
    for name,value in output.items():
        path = HERE/"reports"/phase/name
        if save and not path.exists():
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as f:
                f.write(value)
        check(path.read_bytes()==value,"different output "+name)
    print(phase,digest(receipt),receipt["rows"],dict(receipt["first"]))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=PHASES)
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    export(args.phase,args.save)
