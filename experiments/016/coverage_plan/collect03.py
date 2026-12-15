"""Read a new 016 snapshot without loading inference code, launchers or the job queue."""
from collections import Counter,defaultdict
from hashlib import sha256
import json

import collect as c
import evidence02 as old
import signals
from collect import EXP,HERE,PROJECT,check,load,packed,rows,digest,tab,rel

STOPPED = {"box-requery-v1","public-rank-v1","bin-wisdom-transfer-v1"}
ORDER = "storage_replay/prompt_trial/.local/ordered-v1"
NEW = ("collect03.py","checks03.py","progress03.py","describe03.py","reports/progress-02/checksums.json",
       "reports/progress-02/ledger.tsv")


def versions():
    return old.versions()|{k:digest(HERE/k) for k in NEW}


def add_sources(x):
    names = ("PLAN.md","METHODS.md","SEARCH.md","MATERIALS.md","ego_attribution.json","tum_checks.json",
             "public_media/ATTRIBUTION.md","storage_media/README.md","independent_media/README.md",
             "household_media/README.md","household_media/YCB_LICENSE.txt","bin_media/README.md",
             "bin_counts/README.md","bin_counts/holdout/README.md","render3d/README.md","synthetic.py")
    for name in names:
        x.path(name)


def summarize():
    # New supplementary measurements can have scalar summaries. Never infer complete searches from them.
    manifest,lookup = {},defaultdict(set)
    for p in sorted((EXP/"measurements").glob("*.json")):
        doc = load(p)
        manifest[rel(p)] = digest(p)
        if not isinstance(doc,dict) or not isinstance(doc.get("summary"),dict):
            continue
        for condition,info in doc["summary"].items():
            if not isinstance(info,dict):
                continue
            for level,data in info.get("search",{}).items():
                if isinstance(data,dict) and "asked" in data:
                    lookup[f"{condition}/{level}/lexical"].add(p.name)
            if condition.count("/")==2 and "negative_n" in info:
                tag,i,m = condition.split("/")
                lookup["/".join([tag,i,{"e5":"text-vector","siglip":"image-vector"}.get(m,m)])].add(p.name)
    return manifest,{k:sorted(v) for k,v in lookup.items()}


def ordered(x):
    # A config-only journal. No model export table is defined for this task type.
    folder = EXP/ORDER
    reg = x.doc("storage_replay/prompt_trial/registration.json")
    cfg = x.doc(ORDER+"/config.json")
    req = rows(x.path(ORDER+"/tasks.jsonl"))
    tasks = c.task_table(req)
    attempts = rows(x.path(ORDER+"/attempts.jsonl"))
    check(sha256(packed(cfg)).hexdigest()==reg["config_sha256"] and
          all(r["config_sha256"]==reg["config_sha256"] and r["run_id"]==folder.name for r in req),
          "ordered prompt task binding")
    check(set(tasks)==set(cfg["inputs_by_task"]) and len(tasks)==len(reg["requests"]),"ordered task coverage")
    ends = {r["attempt_id"]:r for r in attempts if r["event"]=="end"}
    starts = [r for r in attempts if r["event"]=="start"]
    states,outcomes,arms = Counter(),Counter(),defaultdict(Counter)
    for r in tasks.values():
        result = r.get("outcome",r["state"])
        states[r["state"]] += 1
        outcomes[result] += 1
        arms[r["condition_id"]][result] += 1
        if r["state"]=="finished":
            end = ends[r["selected_attempt_id"]]
            check(end["task_id"]==r["task_id"] and result==end["outcome"],"wrong prompt attempt")
    active = states["planned"]+states["running"]
    return dict(path=ORDER,dataset="ordered-qa",selection="after prior replay",status="open" if active else "terminal_log",
                states=states,outcomes=outcomes,logical=len(tasks),terminal=len(tasks)-active,open=active,
                starts=len(starts),attempts_open=sum(r["attempt_id"] not in ends for r in starts),
                retries=sum(r["attempt_no"]>1 for r in starts),success=outcomes["ok"],
                outputs={},exported=0,expected_exports=None,by_condition=arms,
                manifest_sha256=digest(folder/"config.json"),task_prefix_sha256=digest(folder/"tasks.jsonl"),
                export_sha256=None,cutoff=max(r["utc"] for r in req),frozen=False,evaluated=[],
                paired={},input_frames=0,export_verified=False)


def scan(x,lookups):
    manifests = ["runs/*/manifest.json","independent_media/scene_probe/runs/*/manifest.json",
                 "storage_media/.local/runs/*/config.json","schema_order/.local/household-schema-rest-v1/manifest.json",
                 "bin_media/.local/runs/*/manifest.json","bin_counts/holdout/.local/runs/*/manifest.json",
                 "bin_media/graph_compare/.local/runs/*/manifest.json"]
    inventory = {}
    for tag,key in (("bin-armbench","bin_media/inputs/armbench.jsonl"),("bin-wisdom","bin_media/inputs/wisdom.jsonl"),
                    ("bin-wisdom-transfer","bin_counts/holdout/inputs.jsonl")):
        data = rows(x.path(key))
        inventory[tag] = {r["frame_id"]:r["sha256"] for r in data}
    inventory["bin-graphs"] = inventory["bin-armbench"]|inventory["bin-wisdom"]
    tiles = x.doc("measurements/rack-windows-plan-v1.json")["common"]["spec"]["ids"]
    inventory["rack-tiles"] = {r["frame_id"]:r["sha256"] for r in tiles}
    lookups = lookups | inventory
    runs,ids = {},{}
    for pat in manifests:
        for p in sorted(EXP.glob(pat)):
            name = p.parent.name
            check(name not in runs,"ambiguous run "+name)
            if name=="household-repeat-v1":
                # This experiment uses a separate three-frame selection, not a YCB vocabulary sweep.
                data = c.run_state(p.parent)
                cfg = x.doc(rel(p),data["manifest_sha256"])["config"]
                export = signals.checked_rows(p.parent/"predictions.jsonl",data["export_sha256"])
                check(all(lookups["ycb-video"][r["frame_id"]]==r["sha256"] for r in [*cfg["sources"],*export]),
                      "repeat source")
                data.update(dataset="ycb-repeat",paired={},input_frames=len({r["frame_id"] for r in export}),
                            export_verified=True)
                runs[name] = data
            else:
                runs[name],ids[name] = signals.run_data(p,lookups)
            # Legacy run_state estimates an export count from a product. Only credit actual published rows.
            runs[name]["expected_exports"] = None
            if runs[name]["dataset"] in inventory:
                cfg = x.doc(rel(p),runs[name]["manifest_sha256"])["config"]
                check({r["frame_id"]:r["sha256"] for r in cfg["sources"]}==inventory[cfg["dataset"]],
                      "different frame subset "+name)
    runs["ordered-v1"]=ordered(x)
    for tag in ("R2-D","R2-low","R2-geo","R2-cap12"):
        check(ids["render-v1"][tag].isdisjoint(ids["render-pilot-v1"][tag]),"repeated rendering")
    return runs,ids


def frames(x):
    root = "frame_inputs/reports"
    lock = x.bundle(root,"lock.json")
    replay = x.doc(root+"/replay.json")
    x.path(root+"/lock.json",replay["catalog"])
    data = x.gz(root+"/inputs.jsonl.gz",multi=True)
    check(lock["rows"]==len(data)==len({v["frame_id"] for v in data})==16862 and
          len({v["clip_id"] for v in data})==lock["clips"]==14 and
          lock["all_source_frames_redecoded"] and lock["source_selection_recomputed"],"A02 scan")
    seen = {}
    moved = 0
    for r in data:
        check(("K2" in r["selected"])==("K4" in r["selected"])==(r["k4_order"] is not None),"K4 membership")
        if r["path"]:
            path = (PROJECT/r["path"]).resolve()
            check(path.is_relative_to(PROJECT) and digest(path)==r["sha256"],"frame changed")
        check(bool(r["path"])==(r["storage"]!="stream"),"storage label")
    for row in tab(EXP/root/"totals.tsv"):
        group = row["dataset"]
        method = row["method"]
        values = [r for r in data if (group=="all" or r["dataset"]==group) and method in r["selected"]]
        saved = sum(bool(r["path"]) for r in values)
        check((len(values),saved,len(values)-saved)==tuple(int(row[k]) for k in ("total","stored","stream")),"A02 counts")
        if group!="all" and method=="K4":
            actual = 0
            for clip in {v["clip_id"] for v in values}:
                chosen = [v for v in values if v["clip_id"]==clip]
                check(len({v["k4_order"] for v in chosen})==len(chosen),"K4 order duplicates")
                actual+=sum(a!=b for a,b in zip(sorted(chosen,key=lambda r:r["number"]),sorted(chosen,key=lambda r:r["k4_order"])))
            check(actual==replay["K4"][group]["moved"],"K4 permutation")
            moved+=actual
        if group=="all":
            seen[method]=dict(n=len(values),stored=saved,stream=len(values)-saved)
    check(set(seen)==set(lock["methods"]) and lock["inference_runs"]==replay["inference_runs"]==0,"frame catalog")
    return dict(keys=seen,restored=len(replay["restored"]),moved=moved)


def record():
    import checks03
    before = versions()
    start = c.now()
    media,lookups = signals.media(True)
    check(not media["inventory"]["external"]["physical_independence"] and
          not media["inventory"]["storage"]["physical_gt"],"reassess independence")
    files,search = summarize()
    x = old.Sources(files)
    add_sources(x)
    paragraph, = [s for s in old.GOAL.read_text("utf8").splitlines() if s.startswith("不足する場面は合成データ")]
    x.path("../GOAL.md")
    for pat in ("*/reports/*/summary.json","*/reports/*/receipt.json","*/reports/*/blind.json",
                "runs/household-*/sampling.json","render3d_queries/later_scope.json","render3d_queries/*summary.json",
                "order_eval/summary.json","household_media/summary.json","storage_history/reports/*.json",
                "bottle_review/verification.json"):
        for p in EXP.glob(pat):
            x.path(rel(p))
    runs,ids=scan(x,lookups)
    details = signals.detail_totals()
    temporal = signals.temporal(runs,ids)
    check(x.doc("measurements/household-control-v1.json")["synthetic_predictions"] is True,"control type")
    rq = x.doc("measurements/box-requery-v2-D.json")
    check(rq["manifest"]==runs["box-requery-v2"]["manifest_sha256"],"requery")
    track = x.doc("track_compare/reports/box-k2-a09-v1/summary.json")
    check(track["with_text"]==0,"revisit text tracking")
    details.update(requery=rq["n"],window=rq["window_count"],region=len(x.doc("measurements/region-read-v1-all.json")["rows"]),
                   local=len(x.doc("measurements/tum-local-v1.json")["frames"]),
                   r6=x.doc("local_compare/reports/tum-r6-v1/summary.json")["all_four_judgments"],
                   track=track["observations"],bottle=x.doc("bottle_review/verification.json"),
                   video_ocr=x.doc("video_ocr_rank/reports/v1/receipt.json")["frames"])
    s = dict(schema="016-progress-3",start_jst=start,interval_end=c.now(),versions=before,materials=media,
             goal=dict(sha256=files["../GOAL.md"],paragraph=paragraph),runs=runs,files=files,search=search,
             temporal=temporal,details=details,scoring=c.scoring_scope())
    live = old.logged(x,s)
    live["active"] = {n:v for n,v in live["active"].items() if n not in STOPPED}
    s["extra"] = dict(photos=old.photos(x,s),text=old.survey(x),book=old.book_read(x),rack=old.racks(x),
                      render=old.neighbors(x),bridge=old.i5(x),live=live)
    for job in runs.values():
        job["expected_exports"]=None
    s["added"] = dict(frames=frames(x),bin=checks03.bins(x,s),support=checks03.support(x,s))
    check(before==versions() and all(digest(EXP/k)==v for k,v in files.items()),"evidence changed, retry capture")
    s["end_jst"]=c.now()
    return s
