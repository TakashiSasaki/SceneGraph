"""Development only. Local validation CSV, original 40 pictures, and first-attempt dev8 outputs."""
import csv
import json
from collections import Counter,defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
DEV = EXP/"dataset"
LABELS = DEV/"evaluation"
OLD = EXP.parent/"003"
OI = ROOT/".local/data/openimages"
RUN = EXP/"runs/dev8-v1"
sys.path.insert(0,str(EXP))

import evaluate_core as core
import evaluate_detector as det
from graphs import merge,source_ids
from sg_log import read,sha,digest,stream_rows,packed

CLASSES = core.CONFIG["classes"]
SIDES = det.SIDES
MEASURED = EXP/"measurements/dev8-v1-detector.json"
JOB_NAMES = {"objects","joint","dino_postprocess"}
INPUT_FILES = [OI/k for k in ("classes.csv","bbox.csv","vrd.csv","validation-annotations-human-imagelabels.csv")]
INPUT_FILES += [DEV/"dev40.jsonl",DEV/"dev8.jsonl",OLD/"annotations.jsonl",OLD/"config.json",MEASURED,
                RUN/"manifest.json"]
INPUT_FILES += [LABELS/f for f in ("dev40-annotations.jsonl","dev-negative-candidates.jsonl",
                                    "dev-missing-alternates.jsonl","dev-class-review.csv","dev-relation-review.csv")]


def require(condition,message):
    if not condition:
        raise ValueError(message)


def hashed(files):
    return {f.relative_to(ROOT).as_posix():sha(f) for f in files}


def csvrows(file,ids=None):
    with file.open(encoding="utf-8-sig",newline="") as stream:
        for n,r in enumerate(csv.DictReader(stream),2):
            if ids is None or r["ImageID"] in ids:
                yield n,r


def dev_inputs():
    old = {r["id"]:r for r in stream_rows(OLD/"annotations.jsonl")}
    gt = {r["id"]:r for r in stream_rows(LABELS/"dev40-annotations.jsonl")}
    images = {r["id"]:r for r in stream_rows(DEV/"dev40.jsonl")}
    sub = [r["id"] for r in stream_rows(DEV/"dev8.jsonl")]
    require(len(old)==len(gt)==len(images)==40 and set(gt)==set(images)==set(old) and
            len(sub)==len(set(sub))==8 and set(sub)<=set(gt),"development ID mismatch")
    for i,t in old.items():
        require(all(gt[i][k]==v for k,v in t.items()),"changed selected positive")
        file = (DEV/images[i]["path"]).resolve()
        require(file==OLD/"images"/(i+".jpg") and sha(file)==images[i]["sha256"],"wrong original image")
    candidates = list(stream_rows(LABELS/"dev-negative-candidates.jsonl"))
    missing = list(stream_rows(LABELS/"dev-missing-alternates.jsonl"))
    relations = [r for _,r in csvrows(LABELS/"dev-relation-review.csv")]
    classes = [r for _,r in csvrows(LABELS/"dev-class-review.csv")]
    require(len(classes)==80 and {(r["image_id"],r["class"]) for r in classes}==
             {(i,k) for i in sub for k in CLASSES} and
             len(candidates)==len(relations)==50 and {r["candidate_id"] for r in candidates}==
             {r["candidate_id"] for r in relations} and
             not any(r["judgement"].strip() for r in classes+relations),
             "changed human assessment or sampling scheme, review separately")
    require(Counter(c["kind"] for c in candidates)=={"reverse":40,"predicate":8,"alternate_object":2}
            and {r["id"] for r in missing}|{c["image_id"] for c in candidates if c["kind"]=="alternate_object"}==set(sub),
            "wrong negative inventory")
    for c in candidates:
        t = gt[c["image_id"]]
        if c["kind"]=="reverse":
            require(c["subject"]==t["object"] and c["object"]==t["subject"] and
                    c["predicate"]==t["predicate"],"bad reversal")
        else:
            require(c["image_id"] in sub and c["subject"]==t["subject"] and
                    ((c["object"]==t["object"] and c["predicate"]!=t["predicate"]) if c["kind"]=="predicate"
                     else (c["object"]!=t["object"] and c["predicate"]==t["predicate"])),"bad control")
    return gt,images,sub,candidates


def state(label,checks,positives):
    """An absent subgroup never implies absence of the superordinate category."""
    exact_absent = [r for r in checks if r["confidence"]==0 and r["description"].casefold()==label]
    narrower = [r for r in checks if r["confidence"]==0 and r["description"].casefold()!=label]
    support = bool(positives or any(r["confidence"]==1 for r in checks))
    value = ("conflict" if support else "absent") if exact_absent else "presence_evidence" if support else "unknown"
    return value,exact_absent,narrower


def reference(gt,candidates):
    with (OI/"classes.csv").open(encoding="utf-8-sig",newline="") as file:
        names = dict(csv.reader(file))
    checks,boxes,relations = defaultdict(list),defaultdict(list),defaultdict(list)
    for n,r in csvrows(OI/"validation-annotations-human-imagelabels.csv",gt):
        name = names.get(r["LabelName"],"")
        k = core.norm(name)
        if k in CLASSES:
            require(r["Source"]=="verification" and r["Confidence"] in ("0","1"),"wrong source label")
            checks[r["ImageID"],k].append(dict(line=n,mid=r["LabelName"],description=name,
                                              confidence=int(r["Confidence"])))
    alt = [c["source_box"] for c in candidates if c["kind"]=="alternate_object"]
    for n,r in csvrows(OI/"bbox.csv",gt):
        label = core.norm(names.get(r["LabelName"],""))
        if label in CLASSES and r["Confidence"]=="1":
            if r in alt:
                alt.remove(r)
            boxes[r["ImageID"],label].append(dict(label=label,line=n,
                bbox=[float(r[k]) for k in ("XMin","YMin","XMax","YMax")],
                group=r["IsGroupOf"]=="1",depiction=r["IsDepiction"]=="1"))
    require(not alt,"unmatched alternate box")
    selected = set()
    for n,r in csvrows(OI/"vrd.csv",gt):
        i = r["ImageID"]
        if r==gt[i]["original"]:
            selected.add(i)
        def side(j):
            return dict(label=core.norm(names.get(r["LabelName"+j],"")),
                        bbox=[float(r[k+j]) for k in ("XMin","YMin","XMax","YMax")])
        relations[i].append(dict(line=n,subject=side("1"),object=side("2"),
                                 predicate=core.norm(r["RelationshipLabel"],True)))
    require(selected==set(gt),"unconfirmed selected VRD")
    table = {}
    for i,g in gt.items():
        for label in CLASSES:
            h,bb = checks[i,label],boxes[i,label]
            found = [s for s in SIDES if g[s]["label"]==label]
            vrd = [r["line"] for r in relations[i] if any(r[s]["label"]==label for s in SIDES)]
            status,negative,narrow = state(label,h,bb or vrd or found)
            table[i,label] = dict(image=i,label=label,state=status,
                negative_lines=[r["line"] for r in negative],
                negative_subclasses=[r["description"] for r in narrow],
                positive_lines=[r["line"] for r in h if r["confidence"]==1],
                box_lines=[b["line"] for b in bb],vrd_lines=vrd,selected=found,human_labels=h)
    return table,boxes,relations


def reindex(nodes,origin):
    result = [dict(n,uid=origin+"/"+n["id"],origin=origin) for n in nodes]
    require(len({n["uid"] for n in result})==len(result) and
            all(n["label"] in CLASSES and len(n["bbox"])==4 and n["bbox"][0]<n["bbox"][2] and
                n["bbox"][1]<n["bbox"][3] for n in result),"invalid saved node")
    return result


def packet(nodes,via,status="ok",edges=None,source=None):
    return dict(nodes=nodes,via=via,status=status,edges=edges,source=source or [])


def relation_output(nodes,edges,via,source):
    lookup = {n["id"]:n["uid"] for n in nodes}
    valid = [dict(subject_id=lookup[e["subject_id"]],object_id=lookup[e["object_id"]],predicate=e["predicate"])
             for e in edges if e.get("subject_id") in lookup and e.get("object_id") in lookup and
             e["subject_id"]!=e["object_id"] and isinstance(e.get("predicate"),str)]
    result = packet(nodes,via,edges=valid,source=source)
    result["ignored_edges"] = len(edges)-len(valid)
    return result


def archive_predictions(images):
    records,sources = {},{}
    for i,img in images.items():
        def get(relative):
            path = EXP.parent/relative
            data = read(path)
            require(data.get("id",data.get("image_id"))==i and data["image_sha256"]==img["sha256"]
                    and data["status"]=="ok","invalid legacy prediction "+relative)
            sources[relative] = sha(path)
            return data
        dino,vlm,gem = (f"003/runs/dino/{i}.json",f"004/runs/direct1536/{i}-direct.json",
                        f"013/runs/gemma/{i}.json")
        base,q,g = get(dino),get(vlm)["graph"],get(gem)
        require([r["class"] for r in base["queries"]]==CLASSES and
                all(n["score"]>.30 for n in base["nodes"]),"unexpected legacy conditions")
        nodes = reindex(base["nodes"],"D")
        pools = dict(D=packet(nodes,"003",source=[dino]),
                 Q=relation_output(reindex(q["nodes"],"Q"),q["edges"],"004",[vlm]),
                 G=packet(reindex(g["nodes"],"G"),"013",source=[gem]))
        for name,cut in (("D040",.40),("D050",.50),("D060",.60),("D070",.70)):
            pools[name] = packet([x for x in nodes if x["score"]>cut],"posthoc_cut",source=[dino])
        pools["Dtop6"] = packet(nodes[:6],"posthoc_cap",source=[dino])
        path = f"003/runs/qwen/{i}-cascade.json"
        cascade = get(path)["graph"]
        # The original cascade clipped coordinates to the image boundary before supplying the list.
        require(cascade["nodes"]==[dict(id=n["id"],label=n["label"],
                  bbox=[min(1.,max(0.,x)) for x in n["bbox"]]) for n in nodes],"cascade changed candidates")
        pools["D_to_Q"] = relation_output(reindex(cascade["nodes"],"D"),cascade["edges"],"003",[dino,path])
        for key,name in (("Q","qwen"),("G","gemma")):
            path = f"014/runs/full_image_v2/{name}/{i}-direct.json"
            r = get(path)
            output = json.loads(r["response_text"])["choices"][0]["message"]["content"]
            edges = json.loads(output)["edges"]
            pools["Q_to_"+key] = relation_output(pools["Q"]["nodes"],edges,"014v2",[vlm,path])
        records[i] = pools
    return records,sources


def dev_predictions(gt,sub,old):
    s = core.Snapshot(RUN)
    require(s.config["phase"]=="dev8" and [r["id"] for r in s.config["sources"]]==sub,"development only")
    gts,gt_hash = core.targets(s)
    saved = read(MEASURED)
    require(gts==[gt[k] for k in sub] and gt_hash==saved["annotations_sha256"] and
            saved["images"]==sub and s.fp==saved["config_sha256"],"wrong dev8 measurement")
    jobs = {tid:r for tid,r in s.tasks.items() if r["stage"] in {"dino_query","dino_postprocess"}
            and r["condition_id"] in det.GROUPS}
    require(digest(jobs)==saved["tasks_sha256"],"changed detector measurement")
    records,traces = {},{}
    for pos,g in enumerate(gts):
        i = g["id"]
        pools,info = core.pools(s,g,True)
        result = {}
        for name in ("JQ","JG","OQ","OG"):
            tid, = source_ids(name,i)
            require(info[name]["status"]=="ok","unexpected dev8 status")
            x = s.result(tid,True)
            result[name] = (relation_output(pools[name],x["data"]["edges"],"015",[tid])
                            if name.startswith("J") else packet(pools[name],"015",source=[tid]))
        for variant in det.VARIANTS:
            group = variant[:3]
            tid = group+"/"+i
            data = s.result(tid,True)
            selection = data if group=="D00" else data[variant]
            nodes = reindex(selection["nodes"],"D") if selection["status"]=="ok" else []
            row = saved["rows"][variant][pos]
            check = core.detect(g,nodes)
            require(row["id"]==i and row["n"]==len(nodes) and row["status"]==selection["status"]
                    and row["endpoints"]==check["endpoints"] and row["both"]==check["both"],
                    "published detector measurement differs")
            result[variant] = packet(nodes,"015",selection["status"],source=[tid])
            traces[i,variant] = selection["trace"]
        require(result["D00"]["nodes"]==pools["D"]==old[i]["D"]["nodes"],"D00 overlap mismatch")
        v = s.result("V03/"+i,True)
        result["V03"] = relation_output(pools["D"],v["edges"],"015_subset",["V03/"+i])
        result["V03"]["examined"] = [d for pair in v["pairs"] for d in pair["decisions"]]
        for name in ("JQ","JG","OQ","OG"):
            require(merge(pools[name],pools["D"])[0]==pools[name+"+D"],"unexpected core combination")
        records[i] = result
    upto = {k:t for k,t in s.tasks.items() if t["stage"] in JOB_NAMES}
    return records,traces,dict(run=s.run_id,config=s.fp,last=max(t["event_seq"] for t in upto.values()),
                jobs=digest(upto),detector_jobs=digest(jobs),first_attempt=True)
