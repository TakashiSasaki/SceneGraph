"""Replay the registered independent supplementary comparisons, respecting 60/20 panels."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from summarize import EXP, HERE, VIEWS, encode, check, inputs, read, sha, packed, digest, ec
from extra_tables import pair
import evaluate_extras as ee


def measures(view, family, code, rows, metric, groups):
    check(len(rows)==len(groups) and {r["id"]:r["group"] for r in rows}==groups, "wrong panel "+code)
    check(not any(r["state"] in ec.PENDING for r in rows), "pending "+code)
    relation = metric=="relation"
    if relation:
        check(all(r["both"] or not (r["hit"] or r["reverse"]) for r in rows), "ungrounded "+code)
    def count(key):
        return sum(r[key] for r in rows) if all(key in r for r in rows) else "-"
    def sensitivity(threshold):
        if family=="phrase":
            return "-"
        key = threshold if family=="detector" else "iou_"+threshold
        return sum(r["sensitivity"][key] for r in rows)
    wins = [r for r in rows if r["hit" if relation else "both"]]
    result = dict(view=view,family=family,condition=code,metric=metric,images=len(rows),
                  non_ok=sum(r["state"]!="ok" for r in rows),incomplete=count("incomplete"),
                  normal_empty=count("normal_empty"),nodes=count("n"),endpoints=count("endpoints"),
                  both=count("both"),tested=count("target_in_scope"),sampled_pairs=count("sampled_pairs"),
                  score=len(wins),edges=count("e") if relation else "-",
                  forward_only=sum(not r["reverse"] for r in wins) if relation else "-",
                  bidirectional=sum(r["reverse"] for r in wins) if relation else "-",
                  reverse_only=sum(r["reverse"] and not r["hit"] for r in rows) if relation else "-",
                  iou30=sensitivity("0.3"),iou70=sensitivity("0.7"))
    return dict(**result,**{g:sum(r["group"]==g for r in wins) for g in sorted(set(groups.values()))},
                hit_ids=" ".join(sorted(r["id"] for r in wins)) or "-")


def replay(view, data, parent, groups, sample):
    small = {i:groups[i] for i in sample}
    for pop,n in ((groups,60),(small,20)):
        check(len(pop)==n and sorted(Counter(pop.values()).values())==[n//4]*4, "panel strata")
    index = dict(data["rows"])
    check(len(index)==47 and index.keys()==data["conditions"].keys() and
          not any(k.startswith("T02-") for k in index), "wrong graph scope")
    for k,controls in data["core_controls"].items():
        src = parent[k]
        check(len(src)==len(controls)==60 and all(
            {f:r[f] for f in ("id","group","state","both","hit","e")}==c
            for r,c in zip(src,controls)), "parent drift "+k)
        index[k] = src
    results, contrasts = [], []
    weights = {}
    for family,pop in (("graphs",groups),("detector",groups),("phrase",small)):
        if family=="graphs":
            panel = index
            for k,stat in sorted(data["conditions"].items()):
                metric = stat["metric"]
                again = ee.summarize(panel[k],metric=="relation")
                check(packed(again)==packed({a:b for a,b in stat.items() if a!="groups"}), "summary "+k)
                results.append(measures(view,family,k,panel[k],metric,pop))
            pairs = data["comparisons"]
            check(len(pairs)==96 and len({(v["base"],v["other"]) for v in pairs})==96, "graph contrasts")
        else:
            det = family=="detector"
            panel = data[family]["rows"]
            check(set(panel)==({"D00","D07-full-tiles"} if det else {"V01","V02","V03"}), "scope "+family)
            metric = "both_endpoints" if det else "relation"
            for k,rows in sorted(panel.items()):
                row = measures(view,family,k,rows,metric,pop)
                check(dict(images=len(rows),states=Counter(r["state"] for r in rows),
                           hits=row["score"],both=row["both"],edges=sum(r["e"] for r in rows))
                      ==data[family]["summary"][k], "summary "+k)
                if not det:
                    check(all((r["both"],r["target_in_scope"],r["sampled_pairs"],r["id"])==
                              (s["both"],s["target_in_scope"],s["sampled_pairs"],s["id"])
                              for r,s in zip(rows,panel["V01"],strict=True)), "unmatched pairs")
                results.append(row)
            pairs = [dict(**c,other=k.split("_vs_")[0],labels=[family],images=len(pop),metric=metric)
                     for k,c in sorted(data[family]["comparisons"].items())]
            check({(p["base"],p["other"]) for p in pairs}==({("D00","D07-full-tiles")} if det else
                  {("V01","V02"),("V01","V03"),("V02","V03")}), "missing contrasts")
        for c in pairs:
            left,right = panel[c["base"]],panel[c["other"]]
            key = tuple(r["id"] for r in left)
            if key not in weights:
                weights[key] = ec.bootstrap_weights(left)
            if c["metric"]=="both_endpoints":
                left,right = ([dict(r,hit=r["both"],reverse=False,e=0) for r in xs] for xs in (left,right))
            same = ec.compare(left,right,weights[key])
            if family=="graphs" and c["metric"]=="both_endpoints":
                same["edge_delta"] = None
            check(not same["pending"] and packed(same)==packed({k:c[k] for k in same}), "paired replay")
            contrasts.append(dict(view=view,family=family,**pair(left,right,c)))
    return results,contrasts


def export(save):
    core,_,ids,sample,proof = inputs("test")
    extra = read(EXP/"measurements/test-extra-v1.json")
    check(extra["phase"]==core["phase"]=="test" and extra["inventory"]["planned_outputs"]==2180 and
          all(extra[k]==core[k] for k in ("annotation_sha256","aliases_sha256")) and
          extra["bootstrap"]==dict(seed=ec.SEED,reps=ec.REPS), "different experiment")
    all_rows = defaultdict(list)
    for view in VIEWS:
        p = core[view]
        groups = {r["id"]:r["group"] for r in p["detector_rows"]["D"]}
        check(groups.keys()==ids, "wrong independent ids")
        rows,pairs = replay(view,extra[view],p["rows"],groups,sample)
        all_rows["conditions"].extend(rows)
        all_rows["comparisons"].extend(pairs)
    for path in (Path(__file__),HERE/"summarize.py",EXP/"extra_tables.py",EXP/"evaluate_extras.py",
                 EXP/"evaluate_core.py"):
        proof[path.relative_to(EXP).as_posix()] = sha(path)
    blobs = {k+".tsv":encode(v) for k,v in all_rows.items()}
    receipt = dict(inputs=proof,files={k:digest(v) for k,v in blobs.items()},
                   rows={k:len(v) for k,v in all_rows.items()})
    blobs["receipt.json"] = packed(receipt)+b"\n"
    for name,blob in blobs.items():
        path = HERE/"reports"/"extensions"/name
        if save and not path.exists():
            path.parent.mkdir(exist_ok=True,parents=True)
            with path.open("xb") as f:
                f.write(blob)
        check(path.read_bytes()==blob, "changed "+name)
    print(digest(receipt),receipt["rows"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    export(parser.parse_args().save)
