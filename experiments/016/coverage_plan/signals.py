"""Read the published 016 ledgers and fixed development controls. No workers or job queue."""
from collections import Counter, defaultdict
from hashlib import sha256

import collect as c
from collect import EXP, HERE, PROJECT, check, digest, load, rows, tab

VERSIONS = ("signals.py","advance.py","next.tsv","audit.py","collect.py",
            "actions.tsv","requirements.tsv","../conditions.tsv")
CLIP = "ego_7115c084e3af"


def versions():
    return {f:digest(HERE/f) for f in VERSIONS}


def checked_rows(path, fingerprint):
    raw = c.read(path)
    check(sha256(raw).hexdigest()==fingerprint,"changed table "+str(path))
    return c.unpack(raw)


def media(hash_files):
    result = c.media(hash_files)
    files = result["manifests"]
    def verify(path,ref):
        p = (PROJECT/path).resolve()
        check(p.is_relative_to(PROJECT) and p.is_file() and (not hash_files or digest(p)==ref),
              "missing or changed "+path)
        result["checked_files"] += 1
    def doc(path):
        files[path] = digest(EXP/path)
        return load(EXP/path)
    h = doc("household_media/summary.json")
    for filename,key in h["hashes"].items():
        src = "household_media/"+filename
        check(digest(EXP/src)==key,"YCB-V metadata "+src)
        files[src] = key
    rgb = rows(EXP/"household_media/inputs.jsonl")
    truth = rows(EXP/"household_media/truth.jsonl")
    by_id = {r["frame_id"]:r["sha256"] for r in rgb}
    check(len(by_id)==len(rgb)==len(truth)==h["images"]==24 and
          by_id=={r["frame_id"]:r["sha256"] for r in truth}
          and Counter(t["scene_id"] for t in truth)=={k:8 for k in (49,50,59)},"YCB-V split")
    for item in rgb:
        check(set(item)=={"clip_id","frame_id","id","path","sha256","t_ms","time_s"},"YCB-V input fields")
        verify(item["path"],item["sha256"])
    objects = [o for row in truth for o in row["objects"]]
    for o in objects:
        verify(o["mask"],o["mask_sha256"])
        verify(o["full_mask"],o["full_sha256"])
    check(2*len(objects)==h["mask_images"]==240,"YCB-V mask counts")
    result["inventory"]["ycb"] = dict(scenes=h["scenes"],images=len(rgb),objects=len(objects),
        masks=h["mask_images"],ids=len({o["id"] for o in objects}),questions=len(doc("measurements/household-questions.json")["questions"]))
    p = doc("render3d_queries/pixel_summary.json")
    l = doc("render3d_queries/later_scope.json")
    base = "render3d-v2/canonical"
    seen = set()
    ids = {}
    for group,n in [(base,144),("overhead-v1",18),("second-pass-v1",36)]:
        index = ".local/"+group+"/receipts.jsonl"
        ref = p["receipts_sha256"] if group==base else l["later_receipts_sha256"][group]
        frames = checked_rows(EXP/index,ref)
        files[index] = ref
        check(len(frames)==n,"3D capture count")
        if group!=base:
            seal = doc(".local/"+group+"/complete.json")
            check(seal["receipts"]==ref and seal["total"]==n,"3D supplemental capture seal")
        ids[group] = {f["frame_id"]:f["sha256"] for f in frames}
        check(len(ids[group])==n and not seen.intersection(ids[group]),"duplicate view")
        seen.update(ids[group])
        for frame in frames:
            verify(frame["path"],frame["sha256"])
            for k,suffix in [("mask",".mask.png"),("exr",".exr")]:
                verify(frame["path"][:-4]+suffix,frame[k])
    check(p["complete"] and l["base_results_unchanged"] and p["frames"]==144 and p["questions"]==240,
          "3D reference protocol")
    result["inventory"]["render"] = dict(frames=p["frames"],questions=p["questions"],
        later=len(seen)-p["frames"],missing_scopes=l["scopes_missing_before"],after=l["scopes_missing_after"],
        later_questions=len(l["queries"]),certified=p["coverage_attested"])
    lookups = {name:{r["frame_id"]:r["sha256"] for r in rows(EXP/("inputs/"+name+".jsonl"))}
               for name in ("ego","tum","synthetic","public")}
    lookups.update({"render3d":ids[base],"render3d-extra":ids["overhead-v1"]|ids["second-pass-v1"],
                    "ycb-video":by_id})
    return result,lookups


def run_data(path,lookups):
    run = c.run_state(path.parent)
    ref = run["export_sha256"]
    data = checked_rows(path.parent/"predictions.jsonl",ref) if ref else []
    ds = run["dataset"]
    if ds=="ycb-video":
        sampling = path.parent/"sampling.json"
        cfg = load(sampling)
        check(cfg["phase"]=="development" and cfg["source"]==digest(EXP/"household_media/inputs.jsonl")
              and path.parent.name=="household-"+cfg["group"]+"-v1","YCB-V source mismatch")
        run["vocabulary"] = cfg["group"]
        run["queries"] = len(cfg["queries"])
    ids = defaultdict(set)
    if ds in lookups and not run["selection"].startswith("complement-"):
        for r in data:
            check(lookups[ds].get(r["frame_id"])==r["sha256"],"input hash mismatch "+run["path"])
    for r in data:
        if r["outcome"]=="ok":
            ids[r["condition"]].add(r["frame_id"])
    # Distinguish requested inputs from exports and both from successful model calls.
    run["paired"] = {k:len(ids.get(k+"-Q",set())&ids.get(k+"-G",set())) for k in ("R6-noD","R6-withD")}
    run["input_frames"] = len({r["frame_id"] for r in data})
    run["export_verified"] = ds in lookups and not run["selection"].startswith("complement-")
    return run,ids


def temporal(runs,ids):
    root = ".local/temporal/box-temporal-full-v1/"
    ref = load(EXP/"measurements/box-temporal-full-v1.json")
    frames = {r["frame_id"]:r["selected"] for r in rows(EXP/"ego_frames.jsonl") if r["clip_id"]==CLIP}
    check(len(frames)==570 and ref["clip"]==CLIP and ref["full"],"EgoViz interval")
    k2 = {k for k,keys in frames.items() if "K2" in keys}
    check(len(k2)==60,"K2 size")
    sets = {"box-k2-v1":k2,"box-gap-v1":set(frames)-k2}
    for job,expected in sets.items():
        check(all(ids[job][cond]==expected for cond in ("R2-D","R2-low","R2-geo","R2-cap12")),
              "incomplete frame partition "+job)
        check(runs[job]["dataset"]=="ego","expected EgoViz")
    counts = {}
    for mode in ("R2-D","R2-low"):
        extra = set(load(EXP/(root+mode+"-triggers.json"))["extra"])
        check(len(extra)==ref["triggers"][mode]["extra"] and extra<=sets["box-gap-v1"],"trigger source")
        for k in ("K0","K1","K1_equal","K2","K3","K4","K2_plus"):
            key = mode+"-"+k
            path = EXP/(root+key+".json")
            check(digest(path)==ref["details"][key],"temporal details "+key)
            packet = load(path)
            expected = k2|extra if k=="K2_plus" else {f for f,v in frames.items() if k in v}
            variants = ref["conditions"][key]["variants"]
            required = {"independent1"} if k=="K4" else {d+n for d in ("forward","backward","mutual") for n in "12"}
            check(set(packet["frames"])==expected and len(packet["frames"])==len(expected)
                  and set(variants)==set(packet["answers"])==required and all(x["frames"]==len(expected) for x in variants.values()),
                  "temporal selection "+key)
            counts[key] = len(expected)
    return dict(frames=len(frames),original=len(k2),extra=ref["triggers"],counts=counts)


def detail_totals():
    result = {}
    for name,filename in [("joined-v2","rows"),("oracle3d-all","rows"),("search3d-base-v1","assessments"),
                          ("search3d-all-d-v1","assessments")]:
        summary = load(EXP/("measurements/"+name+".json"))
        data = checked_rows(EXP/(".local/"+name+"/"+filename+".jsonl"),summary["details"])
        result[name] = len(data)
        if name.startswith("search3d"):
            check(len({tuple(r[k] for k in ("clip","id","condition","form","level")) for r in data})==len(data),
                  "repeated search "+name)
            result[name+"-failed"] = sum(bool(r["failed"]) for r in data)
    for name in ("all-d-v1","all-low-v1"):
        doc = load(EXP/("render_tracks/reports/"+name+"/summary.json"))
        check(doc["frames"]==144 and doc["clips"]==24,"tracking scope")
    data = load(EXP/"order_eval/summary.json")
    cases = checked_rows(EXP/"order_eval/frames.jsonl",data["details_sha256"])
    check(len(cases)==data["planned"]==48 and data["scope"]=="r22" and data["complete"],"order subset")
    usable = {}
    for m,group in data["conditions"].items():
        for arm,cell in group.items():
            items = [r for r in cases if r["model"]==m and r["arm"]==arm]
            check(len({r["id"] for r in items})==len(items)==cell["completed"]==6
                  and sum(r["status"]=="usable" for r in items)==cell["usable"],"schema order validation")
            usable[m+"/"+arm] = cell["usable"]
    result["order"] = usable
    path = EXP/"storage_history/reports"
    for name,ref in load(path/"checks.json")["artifacts"].items():
        if not name.startswith(".local/"):
            check(digest(path/name)==ref,"cutoff data "+name)
    for file in ("dino_cutoffs","vlm_cutoffs","controls"):
        result[file] = len(rows(path/(file+".jsonl")))
    for file in ("scenario","models"):
        check(load(path/(file+".json"))["physical_ground_truth"] is False,"wrong storage scope")
    result["history_questions"] = load(path/"scenario.json")["questions"]
    for group,key,export in [("pruning","files","counts.tsv"),("synthetic_ablation","checksums","status.tsv")]:
        folder = EXP/(group+"/reports/pilot")
        doc = load(folder/"receipt.json")
        check(digest(folder/export)==doc[key][export],"diagnostic data "+group)
        data = tab(folder/export)
        if group=="pruning":
            result["pairs"] = [int(data[0][k]) for k in ("all","priority")]
        else:
            result["interventions"] = doc["specification"]["arms"]
            check(digest(folder/"comparisons.tsv")==doc[key]["comparisons.tsv"],"intervention results")
            original = [r for r in tab(folder/"comparisons.tsv") if r["panel"]=="original80"]
            check(bool(original),"missing original panel")
            result["max_original_ready"] = max(int(r["ready"]) for r in original)
    return result


def collect(hash_files=False):
    start,ver = c.now(),versions()
    materials,lookups = media(hash_files)
    check(not materials["inventory"]["external"]["physical_independence"]
          and not materials["inventory"]["storage"]["physical_gt"],"revisit physical evidence")
    runs,ids = {},{}
    for directory,filename in [("runs","manifest.json"),("independent_media/scene_probe/runs","manifest.json"),
                               ("storage_media/.local/runs","config.json")]:
        for path in sorted((EXP/directory).glob("*/"+filename)):
            name = path.parent.name
            check(name not in runs,"ambiguous run "+name)
            runs[name],ids[name] = run_data(path,lookups)
    for key in ("R2-D","R2-low","R2-geo","R2-cap12"):
        check(ids["render-v1"][key].isdisjoint(ids["render-pilot-v1"][key]),"mixed render sets")
    measurements,search = c.summaries()
    files = {}
    for pattern in ("*/reports/*/summary.json","*/reports/*/receipt.json","*/reports/*/blind.json",
                    "runs/household-*/sampling.json","render3d_queries/later_scope.json",
                    "render3d_queries/*summary.json","order_eval/summary.json","household_media/summary.json",
                    "storage_history/reports/*.json","bottle_review/verification.json"):
        for path in EXP.glob(pattern):
            files[c.rel(path)] = digest(path)
    files.update({"measurements/"+key:info["sha256"] for key,info in measurements.items()})
    details = detail_totals()
    box = temporal(runs,ids)
    controls = load(EXP/"measurements/household-control-v1.json")
    check(controls["synthetic_predictions"] is True,"changed control")
    rq = load(EXP/"measurements/box-requery-v2-D.json")
    check(rq["manifest"]==runs["box-requery-v2"]["manifest_sha256"],"unlinked requery")
    details.update(requery=rq["n"],window=rq["window_count"],region=len(load(EXP/"measurements/region-read-v1-all.json")["rows"]),
        local=len(load(EXP/"measurements/tum-local-v1.json")["frames"]),
        r6=load(EXP/"local_compare/reports/tum-r6-v1/summary.json")["all_four_judgments"],
        track=load(EXP/"track_compare/reports/box-k2-a09-v1/summary.json")["observations"],
        bottle=load(EXP/"bottle_review/verification.json"),video_ocr=load(EXP/"video_ocr_rank/reports/v1/receipt.json")["frames"])
    check(load(EXP/"track_compare/reports/box-k2-a09-v1/summary.json")["with_text"]==0,
          "revisit text tracking support")
    check(ver==versions() and all(digest(EXP/k)==v for k,v in files.items()),"evidence changed, retry read")
    return dict(schema="016-progress-1",start_jst=start,end_jst=c.now(),versions=ver,runs=runs,files=files,
                search=search,materials=materials,details=details,temporal=box,scoring=c.scoring_scope())
