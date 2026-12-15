"""Generate and seal an opaque image manifest. No answer, prediction or GPU access."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent/"probe_eval"
sys.path.insert(0, str(PRIOR))
from protocol import (EXP, ROOT, ASSETS, SAMPLES, QUESTIONS, PROBE_SEAL, E5, FORMS, LANGS, N, SEED,
                      require, digest, packed, load, rows, create, now, prompts, inventory)

MANIFEST = HERE/"inputs/independent.jsonl"
SCHEDULE = HERE.parent/"sample_frames.jsonl"
PRIOR_SEAL = "6cd9597c86b8a69015a5c4f49bfd00e98173cd27c9266f028c7108b6e3ed61ac"
SCHEDULE_SEAL = "412acaa5dd1c776798c873c606f0053c84a6f68744464a38ddcab06961bf52d4"
PLAN = HERE/"plan.json"
CAPTIONS = ["R0-Q","R0-G"]
DINO = ["R2-D","R2-geo","R2-low","R2-cap12"]
GRAPHS = ["R1-Q","R1-G"] + DINO + [p+"-"+m for p in ("R3","R4","R6-noD","R6-withD") for m in "QG"]
CONDITIONS = CAPTIONS + GRAPHS
UNIONS = ["U-Q","U-G"]
VIEWS = ["label","attributes","position","history"]
THRESHOLDS = (0.30,0.50,0.70)
HISTORY_IOU = .30
SPLIT = "independent_candidates"
FROZEN = ("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","sources.jsonl",
          "conditions.jsonl","predictions.jsonl")


def run_folder(name):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,48}",name), "invalid run ID")
    target = HERE/"runs"/name
    require(target.resolve()==target, "unexpected run path")
    return target


def method_grid():
    """Names, recognition condition, evidence, optional caption model."""
    for c in CAPTIONS:
        yield c, c, "caption", None
    for c in GRAPHS+UNIONS:
        for view in VIEWS:
            yield c+"/"+view, c, view, None
            if view in ("position","history"):
                for m in ("QG" if c in DINO else c[-1]):
                    yield c+"/"+view+"+cap"+m, c, view, "R0-"+m


def design():
    require(digest(PRIOR/"plan.json")==PRIOR_SEAL, "wrong prior experiment")
    config = load(PRIOR/"plan.json")["configuration"]
    require(config["prior_registration_sha256"]==PROBE_SEAL and digest(QUESTIONS)==config["questions"]
            and digest(ASSETS)==config["encoder_manifest"], "query or encoder version changed")
    for name in ("protocol.py","rank.py","score.py","english.jsonl"):
        require(digest(PRIOR/name)==config["files"][name], "changed shared dependency "+name)
    require(digest(SCHEDULE)==SCHEDULE_SEAL, "different time series")
    return config


def questions():
    qs = prompts(rows(QUESTIONS),rows(PRIOR/"english.jsonl"))
    require(len(qs)==2*N, "wrong number of questions")
    return qs


def manifest(copy=False):
    cfg = design()
    files = inventory(SAMPLES)
    schedule = rows(SCHEDULE)
    idx = {f["photo_sha256"]:f for f in schedule}
    require(list(files)==cfg["image_sha256"]==sorted(idx) and len(schedule)==len(idx)==N,
            "wrong frames or duplicate images")
    clips = Counter(f["clip_id"] for f in schedule)
    require(len(clips)==11 and set(clips.values())=={3,4}, "unexpected clip sizes")
    require(len({(f["clip_id"],f["t_ms"]) for f in schedule})==N, "ambiguous timeline")
    if copy:
        (HERE/".local").mkdir(exist_ok=True)
    result = []
    for key,path in files.items():
        f = idx[key]
        require(f["split"]==SPLIT and type(f["t_ms"])==int and f["t_ms"]>=0, "invalid frame")
        with Image.open(path) as img:
            require(img.mode=="RGB" and img.format=="PNG" and img.n_frames==1 and not img.info,
                    "expected one metadata-free RGB PNG")
        target = HERE/".local"/(key+".png")
        require(target.resolve()==target, "unexpected local mirror path")
        if copy and not target.exists():
            create(target,path.read_bytes())
        if copy or target.exists():
            require(digest(target)==key, "changed local copy")
        # The opaque clip key and time are kept out of prompts and vector text.
        clip = sha256(("scene_probe|"+f["clip_id"]).encode()).hexdigest()[:16]
        result.append(dict(id="i"+key[:16],frame_id=key,clip_id="c"+clip,sha256=key,
                           path=target.relative_to(ROOT).as_posix(),t_ms=f["t_ms"],time_s=f["t_ms"]/1000))
    require(len({r["id"] for r in result})==N and len({r["clip_id"] for r in result})==11, "ID collision")
    return result


def configuration(inputs):
    require(rows(MANIFEST)==inputs, "manifest changed")
    files = [HERE/name for name in ("scene_plan.py","run_scene.py","retrieve.py","evaluate_scene.py",
                                     "test_scene.py","README.md")]
    files += [MANIFEST, EXP/"recognition.py", *(EXP.parent/"015"/name for name in
              ("sg_log.py","run_core.py","catalog.py","conditions.tsv","vision.py","detector.py",
               "detector_extras.py","run_detector.py"))]
    return dict(schema=1,split=SPLIT,scope="auxiliary screen matches to AI proposals, no physical GT",
                files={f.relative_to(ROOT).as_posix():digest(f) for f in files},
                roster_sha256=SCHEDULE_SEAL,prior_plan_sha256=PRIOR_SEAL,probes_sha256=PROBE_SEAL,
                recognition=CONDITIONS,frames=N,clips=11,groups=9,forms=list(FORMS),languages=list(LANGS),
                views=[list(r) for r in method_grid()],encoding=E5,history_iou=HISTORY_IOU,
                localization=list(THRESHOLDS),primary="Japanese original, exact frame at 1 and 3, IoU >= .50",
                ties="ascending photo SHA-256, first emitted node",device_retrieval="cpu",seed=SEED)


def verified(copy=False):
    inputs = manifest(copy)
    require(load(PLAN)["configuration"]==configuration(inputs), "protocol changed")
    return inputs


def verify_frozen(folder):
    end = load(folder/"frozen.json")
    require(end["run"]==folder.name and end["plan_sha256"]==digest(PLAN) and
            set(end["files"])==set(FROZEN), "incomplete or unrelated recognition run")
    for f,value in end["files"].items():
        require(digest(folder/f)==value, "recognition changed "+f)
    require(load(folder/"manifest.json")["split"]==SPLIT, "wrong run split")
    return end


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for key in ("prepare","seal","check"):
        mode.add_argument("--"+key,action="store_true")
    args = parser.parse_args()
    require(len(questions())==72,"question count")
    if args.prepare:
        data = manifest(copy=True)
        MANIFEST.parent.mkdir(exist_ok=True)
        if not MANIFEST.exists():
            create(MANIFEST,b"".join(map(packed,data)))
        require(rows(MANIFEST)==data, "different input manifest")
        print("Frames",len(data),"input SHA-256",digest(MANIFEST))
    else:
        if args.seal:
            create(PLAN,dict(registered_jst=now(),configuration=configuration(manifest())))
        verified()
        print("Plan SHA-256",digest(PLAN))
