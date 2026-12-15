"""Read-only evidence collection for 016. Standard library only, no model or device introspection."""
import ast
from collections import Counter,defaultdict
import csv
from datetime import datetime,timezone,timedelta
from hashlib import sha256,file_digest
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
PROJECT = EXP.parents[1]
JOBS = PROJECT/".local/scenegraph-jobs/development-01/events.jsonl"
PLANS = [EXP.parent/"GOAL.md",EXP/"PLAN.md",EXP/"METHODS.md",EXP/"SEARCH.md",
         EXP/"conditions.tsv",EXP/"conditions.py",HERE/"requirements.tsv",HERE/"scenes.tsv",
         HERE/"actions.tsv",HERE/"collect.py",HERE/"audit.py",EXP.parent/"development-01.txt",EXP.parent/"dispatch.py"]
KEYS = ("K0","K1","K1_equal","K2","K2_extra","K3","K4","K2_window","K3_window")
JST = timezone(timedelta(hours=9))


def now():
    return datetime.now(JST).isoformat(timespec="seconds")


def check(cond,text):
    if not cond:
        raise ValueError(text)


def read(path):
    for i in range(4):
        try:
            return path.read_bytes()
        except PermissionError:
            if i==3:
                raise
            time.sleep(.05)


def load(path):
    return json.loads(read(path))


def packed(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def unpack(raw,append=False):
    if raw and not raw.endswith(b"\n"):
        check(append,"unexpected partial export")
        raw = raw[:raw.rfind(b"\n")+1]
    return [json.loads(s) for s in raw.splitlines() if s]


def rows(path):
    return unpack(read(path))


def tab(path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        result = list(csv.DictReader(f,delimiter="\t"))
    check(all(None not in r and all(r.values()) for r in result),"malformed table "+path.name)
    return result


def rel(path):
    return path.relative_to(EXP).as_posix()


def media(hash_files):
    """Count recordings, views, frames and scopes independently. No GT credits from sample count."""
    assets,checks = {},{}
    def verify(path,key):
        path = path.resolve()
        check(path.is_relative_to(PROJECT),"source outside project")
        check(path.is_file() and (not hash_files or digest(path)==key),"missing or changed "+path.name)
        assets[path] = key
    def table(path):
        p = EXP/path
        checks[path] = digest(p)
        return rows(p) if p.suffix==".jsonl" else load(p)
    info = {}
    for dataset,manifest,catalog in (
        ("tum","tum_sources.json","tum_frames.jsonl"),
        ("ego","ego_sources.json","ego_frames.jsonl"),
        ("public","public_media/still_sources.json","public_media/still_frames.jsonl"),
        ("synthetic",".local/demo-v2/sources.json","inputs/synthetic_frames.jsonl")):
        clips = table(manifest)["clips"]
        frames = table(catalog)
        data = table("inputs/"+dataset+".jsonl")
        questions = table("queries/"+dataset+".jsonl")
        for clip in clips:
            if clip["kind"]=="video":
                verify((EXP/manifest).parent/clip["path"],clip["sha256"])
        chosen = "K2" if dataset in ("tum","ego") else "K3"
        selection = Counter(k for f in frames for k in f["selected"])
        check({r["frame_id"] for r in data}=={r["frame_id"] for r in frames if chosen in r["selected"]}
              and len(data)==selection[chosen] and all(f["sources_sha256"]==checks[manifest] for f in frames),
              "wrong source or source selection "+dataset)
        for row in data:
            verify(PROJECT/row["path"],row["sha256"])
        info[dataset] = dict(clips=len(clips),frames=len(frames),groups=sorted({c["scene_id"] for c in clips}),
                             keys={k:selection[k] for k in KEYS},input=len(data),selection=chosen,
                             questions=len(questions),kind=clips[0]["kind"])
    still = table("public_media/assets.jsonl")
    info["public"]["collections"] = Counter(row["collection"] for row in still)
    check({r["sha256"] for r in still}=={r["sha256"] for r in rows(EXP/"inputs/public.jsonl")},
          "photo attribution mismatch")
    events = table(".local/demo-v2/scripted_events.jsonl")
    check(len(table(".local/demo-v2/evaluation/answers.jsonl"))==80,"fixture questions changed")
    info["synthetic"]["events"] = len(events)
    item_counts = Counter(e["frame_id"][:3] for e in events if e["kind"]=="item" and
                          e["frame_id"].endswith("_t0:00000000"))
    info["synthetic"]["inventory"] = item_counts
    storage = table("storage_media/verification.json")
    for group in ("streams_sha256","samples_sha256"):
        for path,value in storage[group].items():
            check(digest(EXP/"storage_media"/path)==value,"changed storage receipt "+path)
    sequences = table("storage_media/attribution.jsonl")
    views = table("storage_media/sources.json")["clips"]+table("storage_media/wrist_sources.json")["clips"]
    for clip in views:
        verify(EXP/"storage_media"/clip["path"],clip["sha256"])
    samples = table("storage_media/sample_frames.jsonl")
    for f in samples:
        verify(PROJECT/f["path"],f["sha256"])
    chosen = table("storage_media/inputs.jsonl")+table("storage_media/wrist_inputs.jsonl")
    ids = {r["frame_id"] for r in chosen}
    check(len(chosen)==len(ids) and ids<={r["frame_id"] for r in samples},"camera input overlap")
    cases = table("storage_media/cases.jsonl")
    check({q["query_id"] for q in table("storage_media/queries.jsonl")}=={r["query_id"] for r in cases},
          "unpaired storage question")
    info["storage"] = dict(recordings=len(sequences),groups=sorted({r["group_id"] for r in sequences}),
        views=len(views),decoded=storage["decoded_frames"],sample=len(samples),
        samples_by_camera=Counter(r["camera_id"] for r in samples),input=len(chosen),
        input_by_camera=Counter(r["camera_id"] for r in samples if r["frame_id"] in ids),
        questions=len(cases),case_classes=Counter(r["provisional_status"] for r in cases),
        physical_gt=sum(r["physical_ground_truth"] is True for r in cases),
        confirmed_sessions=storage["independent_sessions_confirmed"],review=Counter(r["review_status"] for r in cases))
    check(not set(info["storage"]["groups"])&set(info["ego"]["groups"]),"overlapping EgoViz group")
    clips = table("independent_media/sources.json")["clips"]
    for c in clips:
        verify(EXP/"independent_media"/c["path"],c["sha256"])
    attrs = table("independent_media/attribution.jsonl")
    check({r["sha256"] for r in attrs}=={c["sha256"] for c in clips},"video attribution mismatch")
    audit = table("independent_media/probes/audit.json")
    queries = table("independent_media/probes/queries.jsonl")
    photos = table("independent_media/sample_sources.json")["clips"]
    keys = []
    for c in photos:
        for p in c["photos"]:
            verify(EXP/"independent_media"/p["path"],p["sha256"])
            keys.append(p["sha256"])
    check(len(keys)==len(set(keys))==len(audit["frames"]) and set(keys)=={f["photo_sha256"] for f in audit["frames"]},
          "independent media mismatch")
    with (EXP/"independent_media/probes/review_template.csv").open(encoding="utf-8-sig",newline="") as f:
        reviews = list(csv.DictReader(f))
    info["external"] = dict(clips=len(clips),authors=len(set(r["group_id"] for r in attrs)),
        decoded=audit["video_frames"],sample=len(keys),questions=len(queries),
        paraphrases=sum(bool(r.get("paraphrase")) for r in queries),
        template_entries=sum(bool(r["judgement"]) for r in reviews),
        physical_independence=table("independent_media/verification.json")["physical_independence_verified"])
    scene_rows = tab(HERE/"scenes.tsv")
    groups = set(info["tum"]["groups"]+info["ego"]["groups"]+[c["clip_id"] for c in views])
    for scene in scene_rows:
        check(item_counts[scene["id"]]==int(scene["合成T0物品数"]),"wrong scene size")
        for k,allowed in (("開発の公開写真ID例",{s["id"] for s in still}),
                          ("開発の動画または撮影群例",groups|{"-"}),
                          ("開発外の実写候補",{c["clip_id"] for c in clips})):
            check(set(scene[k].split(","))<=allowed,"unknown scene reference "+scene["id"])
    return dict(inventory=info,checked_files=len(assets),hash_files=hash_files,manifests=checks)


def task_table(data):
    latest = {}
    for i,r in enumerate(data,1):
        check(r["event_seq"]==i,"task sequence gap")
        latest[r["task_id"]] = r
    return latest


def run_state(folder):
    qa = folder.parent == EXP/"storage_media/.local/runs"
    manifest = read(folder/("config.json" if qa else "manifest.json"))
    doc = json.loads(manifest)
    cfg = doc.get("config",doc)
    # Read a single published export first. Journal updates since this export are separate.
    export = read(folder/"predictions.jsonl") if (folder/"predictions.jsonl").is_file() else b""
    tasks = read(folder/"tasks.jsonl") if (folder/"tasks.jsonl").exists() else b""
    task = task_table(unpack(tasks,True))
    attempts = unpack(read(folder/"attempts.jsonl"),True) if (folder/"attempts.jsonl").exists() else []
    states = Counter(r["state"] for r in task.values())
    active = sum(states[k] for k in ("running","planned"))
    ends = {r["attempt_id"] for r in attempts if r["event"]=="end"}
    starts = [r for r in attempts if r["event"]=="start"]
    outputs,by_stage = defaultdict(Counter),defaultdict(Counter)
    seen = set()
    for r in unpack(export):
        signature = (r["condition"],r["frame_id"])
        check(signature not in seen and r["run_id"]==folder.name,"unpaired export "+folder.name)
        seen.add(signature)
        outputs[r["condition"]][r["outcome"]] += 1
    for r in task.values():
        by_stage[r["condition_id"]][r.get("outcome",r["state"])] += 1
    overview = ("no_tasks" if not task else "open" if active else "terminal_log")
    sources = cfg.get("sources",[])
    conditions = cfg.get("conditions",[])
    expected = len(sources)*len(conditions) if sources and conditions and cfg.get("dataset") else None
    return dict(path=rel(folder),dataset=cfg.get("dataset","storage-qa" if qa else "-"),
        selection=cfg.get("selection","15 probes" if qa else "-"),
        status=overview,states=states,outcomes=Counter(r.get("outcome",r["state"]) for r in task.values()),
        logical=len(task),open=active,terminal=len(task)-active,starts=len(starts),
        attempts_open=sum(r["attempt_id"] not in ends for r in starts),
        retries=sum(r["attempt_no"]>1 for r in starts),success=sum(r.get("outcome")=="ok" for r in task.values()),
        outputs=outputs,exported=len(seen),expected_exports=expected,by_condition=by_stage,
        manifest_sha256=sha256(manifest).hexdigest(),export_sha256=sha256(export).hexdigest() if export else None,
        task_prefix_sha256=sha256(tasks[:tasks.rfind(b"\n")+1]).hexdigest(),
        cutoff=max((r["utc"] for r in task.values()),default=None),frozen=(folder/"frozen.json").is_file(),
        evaluated=sorted(rel(p) for p in folder.glob("search/*/evaluation.json")))


def queue():
    # Match the dispatch key without importing or starting the dispatcher.
    tree = ast.parse(read(EXP.parent/"dispatch.py"))
    programs = next(ast.literal_eval(x.value) for x in tree.body if isinstance(x,ast.Assign)
                    and getattr(x.targets[0],"id",None)=="PROGRAMS")
    events = unpack(read(JOBS),True) if JOBS.exists() else []
    latest = {e["key"]:e for e in events}
    done = {e["key"] for e in events if e["event"]=="done"}
    status = []
    for line in (EXP.parent/"development-01.txt").read_text(encoding="utf8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        row = line.split()
        program = programs.get(row[0],row[0])
        if not program.startswith("016/"):
            continue
        path = EXP.parent/program
        key = sha256(packed([row,digest(path)])).hexdigest() if path.is_file() else None
        entry = latest.get(key,{})
        status.append(dict(command=" ".join(row),key=key,script=program,
                           last="done" if key in done else entry.get("event","queued" if key else "missing_script"),
                           utc=entry.get("utc")))
    return status


def summaries():
    measurements,lookup = {},defaultdict(set)
    for file in sorted((EXP/"measurements").glob("*.json")):
        value = load(file)
        if not isinstance(value,dict):
            continue
        name = value.get("run")
        tag = file.name
        info = dict(sha256=digest(file),run=name)
        for cond,entry in value.get("summary",{}).items():
            if not isinstance(entry,dict):
                continue
            for level,q in entry.get("search",{}).items():
                if "asked" in q:
                    lookup[f"{cond}/{level}/lexical"].add(tag)
            if cond.count("/")==2 and "negative_n" in entry:
                c,i,m = cond.split("/")
                method = dict(e5="text-vector",siglip="image-vector").get(m,m)
                lookup[f"{c}/{i}/{method}"].add(tag)
        measurements[tag] = info
    return measurements,{k:sorted(v) for k,v in lookup.items()}


def scoring_scope():
    public = load(EXP/"measurements/public-v1-D.json")["summary"]["R2-D"]
    rank = load(EXP/"measurements/public-rank-v2.json")["summary"]["R2-D/I2/lexical"]
    checks = load(EXP/"synthetic_checks.json")
    probes = load(EXP/"independent_media/probe_eval/runs/probe-v1/evaluation.json")
    return dict(public_boxes=public["boxes"]["positive_units"],positive_questions=rank["n"],
        explicit_negative_questions=rank["negative_n"],script_intervals=checks["detection"]["K3"],
        screen_matches=len(probes["rows"]),screen_methods=len({r["method"] for r in probes["rows"]}),
        probe_forms=sorted({r["form"] for r in probes["rows"]}))


def auxiliary():
    extra = {}
    location = EXP/"independent_media/probe_eval/runs"
    for d in sorted(location.iterdir()):
        if not d.is_dir():
            continue
        files = {p.name:digest(p) for p in d.glob("*.json")}
        item = dict(files=files,seal="complete.json" in files or "seal.json" in files)
        if d.name.startswith("video-index"):
            item["sealed_clips"] = len(list(d.glob("*/complete.json")))
            item["recorded_frames"] = sum(load(p)["count"] for p in d.glob("*/complete.json"))
            if "complete.json" in files:
                check(load(d/"complete.json")["total"]==item["recorded_frames"],"index total mismatch")
        if "evaluation.json" in files and "complete.json" in files:
            saved = load(d/"evaluation.json")
            item["evaluation_rows"] = len(saved.get("rows",[]))
            item["linked"] = saved.get("seal_sha256")==files["complete.json"]
        extra[d.name] = item
    return extra


def collect(hash_files=False):
    start = now()
    versions = {p.relative_to(PROJECT).as_posix():digest(p) for p in PLANS}
    for r in tab(HERE/"requirements.tsv"):
        for path in r["実装または資料"].split(","):
            check((EXP/path).is_file(),"missing reference "+path)
    materials = media(hash_files)
    measurements,search = summaries()
    runs = {}
    for root in [EXP/"runs",EXP/"independent_media/scene_probe/runs"]:
        for path in sorted(root.glob("*/manifest.json")):
            check(path.parent.name not in runs,"ambiguous run")
            runs[path.parent.name] = run_state(path.parent)
    for path in sorted((EXP/"storage_media/.local/runs").glob("*/config.json")):
        check(path.parent.name not in runs,"ambiguous storage QA run")
        runs[path.parent.name] = run_state(path.parent)
    queue_log = queue()
    extras = auxiliary()
    programs = {rel(p):digest(p) for folder in [EXP,EXP/"storage_media",EXP/"synthetic_eval",
                EXP/"independent_media/scene_probe",EXP/"independent_media/probe_eval"]
                for p in sorted(folder.glob("*.py"))}
    pilot = load(EXP/"synthetic_eval/pilot.json")
    check(versions=={p.relative_to(PROJECT).as_posix():digest(p) for p in PLANS},"plan changed, retry read")
    return dict(schema=1,start_jst=start,end_jst=now(),versions=versions,programs=programs,
                materials=materials,measurements=measurements,search=search,runs=runs,
                queue=queue_log,auxiliary=extras,scoring=scoring_scope(),synthetic_pilot=dict(snapshot=pilot["snapshot"],
                received=pilot["specification"]["records"],ready=pilot["summary"]["R1-Q/features"]["ready"]))
