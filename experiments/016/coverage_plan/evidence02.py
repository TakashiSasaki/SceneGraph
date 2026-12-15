"""016 progress-02. Read immutable evidence and ledger prefixes, never a dispatcher or server."""
from collections import Counter
import csv
import gzip
import json
from hashlib import sha256

import signals
import collect as old
from collect import EXP, HERE, PROJECT, check, digest, load, rows, rel, tab

GOAL = EXP.parent/"GOAL.md"
NAMES = ("book","rack")


def versions():
    return signals.versions() | {f:digest(HERE/f) for f in ("evidence02.py","progress02.py")}


class Sources:
    def __init__(self, files):
        self.files = files

    def path(self, name, expected=None):
        p = EXP/name
        value = digest(p)
        check(self.files.setdefault(name,value)==value and (not expected or value==expected), "changed "+name)
        return p

    def doc(self, name, expected=None):
        return load(self.path(name,expected))

    def gz(self, name, expected=None, multi=False):
        with gzip.open(self.path(name,expected),"rb") as f:
            return [json.loads(line) for line in f] if multi else json.load(f)

    def bundle(self, root, manifest="manifest.json", key="files"):
        root = root.rstrip("/")
        doc = self.doc(root+"/"+manifest)
        for name,ref in doc[key].items():
            self.path(root+"/"+name,ref)
        return doc


def photos(x, s):
    # Original 38 stills and 8+6 additions have separate attribution and reference files.
    public = rows(x.path("inputs/public.jsonl"))
    old_hash = {r["sha256"] for r in public}
    book = rows(x.path("books_media/inputs.jsonl"))
    rack = rows(x.path("rack_media/inputs.jsonl"))
    source = x.doc("books_media/frozen.json")
    for k,h in source.items():
        x.path("books_media/"+k,h)
    x.bundle("books_media","summary.json","hashes")
    rs = x.bundle("rack_media","summary.json","hashes")
    rq = x.bundle("rack_media","questions-lock.json")
    photos = {}
    for group,frames,prefix in (("book",book,"books_media"),("rack",rack,"rack_media")):
        credits = rows(x.path(prefix+"/credits.jsonl"))
        check(len({r["id"] for r in credits}) == len(credits) == len(frames) and
              {r["id"] for r in credits} == {r["id"] for r in frames},"photo attribution "+group)
        x.path(prefix+"/README.md")
        for row in frames:
            p = ((EXP/prefix if group=="book" else PROJECT)/row["path"]).resolve()
            check(p.is_relative_to(PROJECT) and digest(p)==row["sha256"], "still pixels "+row["id"])
        photos[group] = len(frames)
    check(len(old_hash)==len(public)==38 and len(book)==8 and len(rack)==6 and
          len(old_hash|{r["sha256"] for r in book+rack})==52, "same still or missing photo")
    book_gold = rows(x.path("books_media/truth.jsonl"))
    book_words = rows(x.path("books_media/words.jsonl"))
    check(len(book_gold)==len({r["ann_id"] for r in book_gold})==24 and
          {r["ann_id"] for r in book_gold}<={r["id"] for r in book_words} and
          sum(w["utf8_string"]!="." for w in book_words)==567, "book reference scope")
    rack_gold = rows(x.path("rack_media/truth.jsonl"))
    boxes = [n for r in rack_gold for n in r["objects"]]
    check(len(boxes)==rs["boxes"]==299 and Counter(n["category"] for n in boxes)==rs["counts"]
          and not rs["official_relations"] and not rq["physical_truth"]
          and rq["derived"]==rq["provisional"]==12, "rack reference limits")
    inv = s["materials"]["inventory"]
    clips = {grp:inv[grp][key] for grp,key in (("tum","clips"),("ego","clips"),("storage","recordings"),
                                             ("external","clips"))}
    clips["ycb"] = len(inv["ycb"]["scenes"])
    check(sum(clips.values())==33 and inv["public"]["input"]==len(public),"recording count")
    return dict(public=len(public),**photos,total=len(public)+len(book)+len(rack),clips=clips,
                book_words=len(book_words),book_queries=len(book_gold),rack_categories=rs["counts"],
                rack_boxes=len(boxes),derived=rq["derived"],provisional=rq["provisional"])


def survey(x):
    root = "household_text/reports/dev-v1/"
    manifests = {k:x.bundle(root+k) for k in ("ocr","prediction","evaluation","directions","word_locations",
                                              "summary","ocr_replay")}
    ev = manifests["evaluation"]
    pred = manifests["prediction"]
    ocr = manifests["ocr"]
    x.path(root+"ocr/manifest.json",pred["ocr"])
    x.path(root+"prediction/manifest.json",ev["prediction"])
    x.path(root+"evaluation/manifest.json",manifests["summary"]["inputs"]["scores"])
    x.path("household_media/truth.jsonl",ev["source"]["truth"])
    path = x.path(root+"evaluation/totals.csv")
    with path.open(encoding="utf-8-sig",newline="") as f:
        data = list(csv.DictReader(f))
    dimensions = ("group","condition","label","method","direction","cadence")
    check(len(data)==len({tuple(r[k] for k in dimensions) for r in data})==ev["rows"]["totals"]==1080,
          "text tracking strata")
    shared = x.doc(root+"summary/paired.json")
    check(len(shared)==72 and sum(v["conditions"] for v in shared.values())==len(data), "tracking pairs")
    long = {}
    for method in ("appearance","text","unique"):
        for cadence in ("stride2","target15"):
            row, = [r for r in data if tuple(r[k] for k in dimensions)==
                    ("common","R2-D","any",method,"forward",cadence)]
            long[cadence+"/"+method] = {k:int(row[k]) for k in ("opportunities","both","same_identity","wrong_identity")}
    counts = Counter()
    for key,row in shared.items():
        if key.split("/")[0] in ("stride2","target15") and "/appearance/" not in key:
            counts.update({k:row["same_identity"][k] for k in ("added","removed")})
    return dict(images=ocr["frames"],jobs=ocr["jobs"],failures=ocr["failures"],rows=len(data),
                groups=len(shared),pairs=long,changes=dict(counts),observations=pred["observations"])


def book_read(x):
    root = "book_dino_read/"
    ocr = x.doc(root+"ocr-lock.json")
    for ref in ocr["receipts"]:
        x.path(root+"raw/"+ref["file"],ref["sha256"])
    words = x.gz(root+"words.json.gz",ocr["word_hash"])
    check(len(words)==ocr["total"], "book OCR")
    totals = {}
    for prefix in ("","clean-"):
        seal = x.bundle(root,prefix+"frozen.json","results")
        report = x.doc(root+prefix+"summary.json")
        x.path(root+prefix+"frozen.json",report["rank_seal"])
        details = x.gz(root+prefix+"details.json.gz",report["details"])
        results = {}
        for key,group in details.items():
            for tag,items in group.items():
                expected = report["groups"][key]["totals"][tag]
                n = sum(r["word1"] for r in items.values())
                check(len(items)==24 and n==expected["word1"], "book rank count "+key)
                results[key+"/"+tag]=n
        check(len(results)*24==seal["total"]==7776, "book contrasts")
        totals[prefix or "raw"] = results
    diff = x.doc(root+"warning-effects.json")
    changed = sum(totals["raw"][k]!=v for k,v in totals["clean-"].items())
    check(changed==diff["word1_changes"]==0, "review OCR warnings")
    graph = x.doc("book_graphs/plan.json")
    check(graph["tasks"]==96 and graph["rankings"]==600,"book graph plan")
    return dict(passes=ocr["passes"],words=len(words),rankings=seal["total"],warning_passes=diff["flagged"],
                differences=changed, tasks=graph["tasks"],rank_plan=graph["rankings"],
                word1={k:totals["clean-"]["common/R2-D/"+k] for k in
                       ("en3/all/keep","en3/item/prefer","en3/item/require","cut/all","cut/item","cut/item10")})


def racks(x):
    result = {}
    for backend in ("gpu","cpu2"):
        root = "rack_eval/reports/"+backend
        x.bundle(root,"frozen.json")
        summary = x.doc(root+"/summary.json")
        x.path(root+"/frozen.json",summary["source"])
        for k,h in summary["references"].items():
            x.path("rack_media/"+k,h)
        raw = x.gz(root+"/observed.jsonl.gz",multi=True)
        labels = x.gz(root+"/localization.jsonl.gz",multi=True)
        key = lambda r:(r["group"],r["condition"],r["id"])
        check(len(labels)==len(raw)==72==len(set(map(key,raw))) and set(map(key,raw))==set(map(key,labels)),
              "warehouse groups")
        result[backend] = {}
        for label,t in summary["groups"].items():
            case = [r for r in labels if "/".join(key(r)[:2])==label]
            check(len(case)==6 and sum(r["node_count"] for r in case)==t["candidates"],"warehouse outputs")
            counts = {k:sum(len(r["box_scores"][k]["matches"]) for r in case)
                      for k in ("geometry","standard","expanded")}
            check(all(v==t["localization"][k]["matched"] for k,v in counts.items()), "warehouse matches")
            for k in ("standard","expanded"):
                n = sum(int(r["derived"][k]["count"]["count_exact"])+int(r["derived"][k]["locate"]["exact"])
                        for r in case)
                check(n==t["questions"][k]["exact"] and t["questions"][k]["questions"]==12, "rack questions")
                counts[k+"_answers"] = n
            result[backend][label] = dict(candidates=t["candidates"],**counts)
    plan = x.doc("measurements/rack-windows-plan-v1.json")
    ids = plan["common"]["spec"]["ids"]
    check(len(ids)==len({r["id"] for r in ids})==120 and all(p["spec"]["ids"]==ids for p in plan.values()),
          "rack tile scope")
    original = {r["id"]:r["sha256"] for r in rows(EXP/"rack_media/inputs.jsonl")}
    for r in ids:
        file = (PROJECT/r["path"]).resolve()
        check(file.is_relative_to(PROJECT) and digest(file)==r["sha256"] and r["parent_sha256"]==original[r["clip_id"]],
              "tile origin")
    return dict(results=result,tiles=len(ids),planned={k:v["requests"] for k,v in plan.items()})


def neighbors(x):
    root = ".local/neighbors-v1/"
    values = {}
    for name,filename in (("neighbors-v1","cases"),("neighbor-replay-v1","after"),
                          ("neighbor-policy-v1","policy-scores")):
        doc = x.doc("measurements/"+name+".json")
        data = x.gz(root+filename+".jsonl.gz",doc["details"],True)
        values[name]=len(data)
        if filename=="after":
            values["matches"] = {}
            for method in ("R2-D","R2-low","R2-cap12"):
                chosen = [r for r in data if r["condition"]==method and r["mode"]=="row_nms"]
                counts = Counter()
                for row in chosen:
                    counts.update(row["counts"])
                stats = doc["counts"][method+"/row_nms/all"]
                check(len({r["frame"] for r in chosen})==len(chosen)==36 and
                      all(stats[k]==counts[k] for k in ("eligible","proposed","before_ok","ok")),"adjacency")
                values["matches"][method] = {k:stats[k] for k in ("eligible","proposed","before_ok","ok","both_labels")}
    doc = x.doc("measurements/set-order-v1.json")
    data = rows(x.path(".local/set-order-v1/cases.jsonl",doc["details"]))
    changes = [r for r in data if r["first_exact"]!=r["legacy_exact"]]
    check(len(data)==doc["rows"] and len(changes)==len(doc["changed"])
          and {old.packed(r) for r in changes}=={old.packed(r) for r in doc["changed"]},"corrected set rows")
    values.update(rows=len(data),changes=len(changes),sets={})
    for prefix in ("lexical","repair-search3d-all-d-v1-8e96613f/class+print+links"):
        for cond in ("R2-D","R2-low"):
            name=prefix+"/"+cond
            r = doc["counts"][name+"/queries/4"]
            chosen = [a for a in data if a["suite"]+"/"+a["condition"]==name and
                      a["form"]=="queries" and a["level"]==4]
            check(len(chosen)==r["n"]==48 and sum(a["first_exact"] for a in chosen)==r["ranked"] and
                  sum(a["legacy_exact"] for a in chosen)==r["legacy"],"set order "+name)
            values["sets"][("model/" if prefix=="lexical" else "control/")+cond] = [r["legacy"],r["ranked"]]
    return values


def i5(x):
    root = "i5_bridge/reports/pilot-v1/"
    for name,ref in x.doc(root+"sha256.json").items():
        x.path(root+name,ref)
    doc = x.doc(root+"summary.json")
    requests = x.gz(root+"requests.jsonl.gz",multi=True)
    arms = {r["arm"]:{k:int(v) for k,v in r.items() if k!="arm"} for r in tab(EXP/(root+"arms.tsv"))}
    check(len(arms)==12 and len(requests)==doc["requests"]==sum(a["requests"] for a in arms.values())
          and {r["state"] for r in requests}=={"not_run"}
          and len({r["request_digest"] for r in requests})==doc["distinct_requests"]
          and sum(r["pilot_window"] for r in arms.values())==doc["question_windows"]
          and len(tab(EXP/(root+"questions.tsv")))==doc["condition_questions"],"I5 pilot")
    return dict(arms=arms,windows=doc["question_windows"],questions=doc["queries_with_windows"],
                requests=doc["requests"],distinct=doc["distinct_requests"],states=doc["states"])


def verify_household(x, folder, tasks):
    artifacts = {r["artifact_id"]:r for r in old.unpack(old.read(folder/"artifacts.jsonl"),True)}
    found = {k:Counter() for k in ("R0-Q","R0-G","R1-Q","R1-G")}
    for row in tasks.values():
        key = row["condition_id"]
        if key not in found or row["state"] not in ("finished","reused"):
            continue
        output = artifacts[row["response_artifact_id"]]
        path = (folder/output["path"]).resolve()
        check(path.parent.parent.parent==folder/"raw" and path.name=="output.json","original result path")
        result = x.doc(rel(path),output["sha256"])
        check(result["request_sha256"]==row["request_sha256"] and row["outcome"]==result["outcome"],"household trial")
        info = result["result"] or {}
        if info.get("response_sha256"):
            x.path(rel(path.with_name("response.bin")),info["response_sha256"])
        found[key]["checked"] += 1
        found[key]["nonempty"] += int(row["outcome"]=="ok" and bool(
            info.get("text","").strip() if key.startswith("R0") else info.get("nodes")))
    return found


def logged(x,s):
    # Reconcile the original immutable task prefix, even as other requests in the same log finish.
    active,verified = {},{}
    for folder in (EXP/"i5_bridge/.local/runs/i5-tum-q03-v1",EXP/"schema_order/.local/household-schema-v1"):
        check(folder.name not in s["runs"],"duplicate log")
        job,_ = signals.run_data(folder/"manifest.json",{})
        job["export_verified"] = False
        s["runs"][folder.name] = job
    order = x.doc("schema_order/plan.json")
    calls = rows(x.path("schema_order/requests.jsonl",order["requests_sha256"]))
    check(len(calls)==len({r["task_id"] for r in calls})==18==s["runs"][order["run"]]["logical"],
          "household schema plan")
    plan = x.doc("measurements/household-repeat-v1-plan.json")
    check(order["sources"]==plan["sources"] and len(plan["sources"])==3,"household repeat frames")
    for name,run in s["runs"].items():
        folder = EXP/run["path"]
        if run["states"].get("running") or name=="household-common-v1":
            data = old.read(folder/"tasks.jsonl")
            # Prefix bytes have a known digest. Discover the cutoff using event timestamps.
            end = 0
            for raw in data.splitlines(keepends=True):
                if not raw.endswith(b"\n") or json.loads(raw)["utc"]>run["cutoff"]:
                    break
                end+=len(raw)
            check(sha256(data[:end]).hexdigest()==run["task_prefix_sha256"],"task prefix changed "+name)
            latest = old.task_table(old.unpack(data[:end]))
            ongoing = [r["task_id"] for r in latest.values() if r["state"]=="running"]
            check(len(ongoing)==run["states"].get("running",0),"active task count")
            if ongoing:
                active[name]=ongoing
            if name=="household-common-v1":
                generated=verify_household(x,folder,latest)
        if run["dataset"] not in ("books","racks"):
            continue
        cfg = x.doc(rel(folder/"manifest.json"),run["manifest_sha256"])["config"]
        group = "book" if run["dataset"]=="books" else "rack"
        orig = rows(EXP/("books_media" if group=="book" else "rack_media")/"inputs.jsonl")
        truth = {("photo_"+r["id"]+":00000000" if group=="book" else r["frame_id"]):r["sha256"] for r in orig}
        check({r["frame_id"]:r["sha256"] for r in cfg["sources"]}==truth,"input set mismatch "+name)
        data = signals.checked_rows(folder/"predictions.jsonl",run["export_sha256"]) if run["export_sha256"] else []
        for r in data:
            check(r["sha256"]==truth[r["frame_id"]] and r["task_id"]==r["condition"]+"/"+r["id"],
                  "wrong prediction source "+name)
            if r["outcome"]=="ok":
                p = (folder/r["source_ref"]).resolve()
                check(p.is_relative_to(folder/"raw") and p.name=="output.json","wrong raw path")
                v = load(p)
                check(v["outcome"]=="ok" and r["nodes"]==v["result"].get("nodes",[])
                      and r["edges"]==v["result"].get("edges",[]),"raw/export mismatch "+name)
                x.path(rel(p))
        run["export_verified"] = True
        verified[name]=len(data)
    for grp in NAMES:
        for tag,g in x.doc(f"measurements/devices-{grp}-v1.json")["groups"].items():
            jobs = [s["runs"][prefix+grp+"-"+tag+"-v1"] for prefix in ("cpu2-","")]
            cfg = [load(EXP/job["path"]/"manifest.json")["config_sha256"] for job in jobs]
            check(g["manifests"]==cfg and len(g["photos"])==jobs[0]["input_frames"]==jobs[1]["input_frames"],
                  "different device evidence")
    return dict(active=active,verified=verified,generated=generated,repeat=len(plan["sources"])*len(plan["variants"]),
                order=len(calls))


def collect():
    baseline = versions()
    goal = GOAL.read_text(encoding="utf-8")
    new, = [p for p in goal.splitlines() if p.startswith("不足する場面は合成データ")]
    s = signals.collect(True)
    s["schema"] = "016-progress-2"
    s["versions"] = baseline
    s["goal"] = dict(sha256=digest(GOAL),paragraph=new)
    x = Sources(s["files"])
    x.path("../GOAL.md",s["goal"]["sha256"])
    s["interval_end"] = s["end_jst"]
    s["extra"] = dict(photos=photos(x,s), text=survey(x), book=book_read(x), rack=racks(x),
                      render=neighbors(x), bridge=i5(x), live=logged(x,s))
    check(versions()==baseline and all(digest(EXP/k)==v for k,v in s["files"].items()), "reader inputs changed")
    s["end_jst"] = old.now()
    return s
