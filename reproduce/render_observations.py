"""Pair box, category and parent evidence on all visible objects, including failed images."""
import argparse
from collections import Counter
import gzip
from itertools import combinations
import json

from render_queries import BASE, CLIPS, DEST, SCENES, SETS, check_or_save, paired, read, require, sha, table
from sg_log import digest

REPORTS = BASE/"render3d_eval/reports"
STAGES = {"dino":"detectors-144-v1","direct":"direct-144-v1"}
CONTROL = "visible-oracle"
OBS = ("box","label","typed","code","edge")
ROLES = ("all","item","container","furniture","area")


def evidence(name,methods):
    return load_frames(REPORTS/name,methods)


def load_frames(base,methods,*,refined=False):
    allowed = ("ok","invalid","truncated") + (("upstream_failed",) if refined else ())
    report = read(base/"summary.json")
    path = base/"matches.jsonl.gz"
    require(report["conditions"]==methods and report["scope"]=="all" and report["intended"]==144 and
            sha(path)==report["sha256"][path.name],"different stage")
    cases = {k:{} for k in [CONTROL,*methods]}
    with gzip.open(path,"rb") as f:
        for line in f:
            x = json.loads(line)
            cid = x["condition"]
            key = x["meta"]["id"]
            require(x["outcome"] in allowed and x["ready"]==(x["outcome"]=="ok")
                    and key not in cases[cid],"missing, changed or duplicate frame")
            cases[cid][key] = x
    for c,frames in cases.items():
        require(frames.keys()==report["inputs"].keys() and len(frames)==144 and
                dict(Counter(x["outcome"] for x in frames.values()))==report["results"][c]["outcomes"],
                "incomplete conditions")
    return cases,report


def observations(frame):
    rows = frame["details"]
    visible = {x["truth_id"] for x in rows if x["pixels"]>0}
    for x in rows:
        if not x["pixels"]:
            continue
        endpoints = x["parent"] in visible
        coded = bool(x["code"])
        box = x["prediction"] is not None
        require(x["eligible"]==frame["ready"] and (not box or frame["ready"]),"failure marked as a hit")
        yield (frame["meta"]["id"],x["truth_id"]),dict(
            scene=CLIPS[frame["meta"]["clip_id"]],role=x["role"],instance=x["instance"],
            eligible=x["eligible"],box=box,label=bool(x.get("name_correct")),
            typed=bool(x.get("typed_prediction")),code=bool(x.get("code_correct")) if coded else None,
            edge=bool(x.get("edge_correct")) if endpoints else None)


def rows_for(cases,report):
    data = {}
    for condition,frames in cases.items():
        source = report["results"][condition]["groups"]["all"]
        entries = {}
        for key,frame in frames.items():
            require(frame["meta"]==cases[CONTROL][key]["meta"],"different frame state")
            for idx,obj in observations(frame):
                require(idx not in entries,"duplicate observation")
                entries[idx] = obj
        require(len(entries)==2634 and sum(x["role"]=="item" for x in entries.values())==1906
                and sum(x["edge"] is not None for x in entries.values())==2405 and
                sum(x["code"] is not None for x in entries.values())==972,"different visible population")
        for key,original in zip((*OBS,"eligible"),("matched","named","matched_typed_assignment",
                                                     "code_exact","edge_correct","eligible"),strict=True):
            require(sum(bool(x[key]) for x in entries.values())==source.get(original,0),
                    "changed "+key+" total for "+condition)
        require(all(x["box"] and x["label"] and x["typed"] for x in entries.values()) or
                condition!=CONTROL,"broken reference")
        data[condition] = entries
    return data


def cohort(entries,scene,role):
    return {k:x for k,x in entries.items() if (scene=="all" or scene==x["scene"]) and
            (role=="all" or role==x["role"])}


def compare(data,methods):
    totals,contrasts = [],[]
    for scene in ("all",*SCENES):
        for role in ROLES:
            cases = {k:cohort(data[k],scene,role) for k in [CONTROL,*methods]}
            keys = cases[CONTROL].keys()
            require(all(rows.keys()==keys for rows in cases.values()),"mixed IDs")
            if not keys:
                continue
            for metric in OBS:
                valid = {k for k,v in cases[CONTROL].items() if v[metric] is not None}
                if not valid:
                    continue
                common = dict(scene=scene,role=role,metric=metric)
                for m in methods:
                    require({k for k,x in cases[m].items() if x[metric] is not None}==valid,
                            "eligibility changed with the method")
                    xs = [cases[m][k] for k in valid]
                    totals.append(dict(**common,condition=m,visible=len(valid),eligible=sum(x["eligible"] for x in xs),
                                       hits=sum(x[metric] for x in xs),instances=len({x["instance"] for x in xs}),
                                       ever_hit=len({x["instance"] for x in xs if x[metric]})))
                for a,b in combinations(methods,2):
                    joint = {k for k in valid if cases[a][k]["eligible"] and cases[b][k]["eligible"]}
                    for label,scope in (("visible",valid),("joint_ok",joint)):
                        if scope:
                            agg = paired({k:cases[a][k] for k in scope},{k:cases[b][k] for k in scope},metric)
                        else:
                            agg = dict(n=0,both="",only_a="",only_b="",neither="",b_minus_a="")
                        contrasts.append(dict(**common,a=a,b=b,denominator=label,**agg))
    return totals,contrasts


def supplements(which):
    methods = ["R2-D","R2-low","R2-cap12","R2-geo"] if which=="dino" else SETS["direct"][1]
    return supplemental_rows(methods)


def supplemental_rows(methods):
    p = BASE/"measurements"/("extra-views-all-"+digest(methods)[:8]+".json")
    info = read(p)
    require(info["conditions"]==methods and info["scope"]=="all","missing supplementary method")
    condition_ids = {k:set() for k in ["visibility",*methods]}
    totals = {}
    labels = set()
    for r in info["details"]:
        c,clip,t = r["condition"],r["clip"],r["phase"]
        require(CLIPS.get(clip) in ("nested","warehouse") and t in (0,2) and
                (c,clip,t) not in labels,"different supplementary state")
        labels.add((c,clip,t))
        group = f"{CLIPS[clip]}/T{t}/{c}"
        agg = totals.setdefault(group,Counter())
        agg.update(items=len(r["items"]),failed=len(r["failed_frames"]))
        for item in r["items"]:
            key = (clip,t,item["id"])
            require(key not in condition_ids[c],"duplicate physical item")
            condition_ids[c].add(key)
            for metric in (["pixels"] if c=="visibility" else ["pixels","position","category"]):
                valid = [x for x in item["observations"] if x[metric]]
                a = any(not x["extra"] for x in valid)
                b = any(x["extra"] for x in valid)
                flags = dict(before=a,extra=b,union=a or b,new=b and not a)
                require(flags==item["metrics"][metric],"different view assignment")
                for k,value in flags.items():
                    agg[metric+"_"+k] += int(value)
    require(len(labels)==12*len(condition_ids) and all(v==condition_ids["visibility"] for v in condition_ids.values())
            and {k:dict(v) for k,v in totals.items()}==info["totals"],"different supplementary count")
    return [dict(scene=k.split("/")[0],time=k.split("/")[1],condition=k.split("/")[2],**v)
            for k,v in sorted(totals.items()) if not k.endswith("/visibility")]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--dino-only",action="store_true")
    p.add_argument("--primary-only",action="store_true",help="skip the 54 later views")
    opt = p.parse_args()
    data,methods,extra = {},[],[]
    for part,name in STAGES.items():
        if part=="direct" and opt.dino_only:
            continue
        group = SETS[part][1]
        batch = rows_for(*evidence(name,group))
        require(not data or batch[CONTROL]==data[CONTROL],"changed primary state")
        methods.extend(group)
        data.update(batch)
        if not opt.primary_only:
            extra.extend(supplements(part))
    totals,contrasts = compare(data,methods)
    if not opt.dino_only:
        results = [("observations.tsv",totals),("observation-pairs.tsv.gz",contrasts)]
        if extra:
            results.append(("supplementary.tsv",extra))
        for name,rows in results:
            check_or_save(DEST/name,table(rows),opt.save)
    print("Checked",len(totals),"primary totals,",len(contrasts),"paired totals,",len(extra),"later-view totals")


if __name__=="__main__":
    main()
