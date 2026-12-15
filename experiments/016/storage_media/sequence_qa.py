"""Sequence QA on chronological RGB panels. This process never reads answer candidates."""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import io
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw, ImageFont, __version__ as PIL_VERSION

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"015"))
import sg_log as log
import vision

ROOT = log.ROOT
RUNS = HERE/".local"/"runs"
FIXED = {
    "queries.jsonl":"75e8ba5decbdde2581a777aad31fe3ac3cbcc642718cf16cb9a92d28aed890a5",
    "sample_frames.jsonl":"b4b3fb80bd7f79e770e851e0b24a47e68771ee760f3f841de1cd9f84b6ca3821",
}
MODELS = ("Q","G")
MODES = ("head","both")
CAM = {"head":"H","left":"L","right":"R"}
STATUS = ["visible","inferred","unknown"]
WIDTH,HEIGHT,BAR = 416,260,36
PROMPT = """同じ場面を複数の時点で撮った画像を読み、次の質問に日本語で答えてください。
枠は左上から右へ、行の終わりで次の行へ進む時刻順です。Fで始まる記号はこの画像内のコマID、
Hは頭部、Lは左手首、Rは右手首、sは経過秒です。同時点の別視点を別の出来事と数えないでください。
質問時点で直接画面から読み取れる答えはvisible、以前に見えた物の移動や対応から推測する答えは
inferred、判断材料が足りない場合はunknownとしてください。見えない間の中身や個体の一致を断定しないでください。
JSONで category、根拠としたコマIDの配列 evidence_frames（最大6件、根拠がなければ空配列）、
具体的な場所または探索候補 position（不明なら空文字）、理由を含む短い自由記述 answer を出力してください。
質問時点 {seconds:.3f} s
{text}"""


def location(run):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",run):
        raise ValueError("unsafe run name")
    return RUNS/run


def load_inputs():
    for name,sha in FIXED.items():
        if log.sha(HERE/name)!=sha:
            raise ValueError("frozen input changed: "+name)
    prompts = list(log.stream_rows(HERE/"queries.jsonl"))
    frames = list(log.stream_rows(HERE/"sample_frames.jsonl"))
    if len(prompts)!=15 or len({q["query_id"] for q in prompts})!=15:
        raise ValueError("prompt inventory")
    if any(set(q)!={"query_id","segment","at_ms","text"} for q in prompts):
        raise ValueError("unexpected prompt fields")
    if Counter(f["camera_id"] for f in frames)!={"head":44,"left":5,"right":10}:
        raise ValueError("camera inventory")
    if len({f["frame_id"] for f in frames})!=len(frames):
        raise ValueError("frame collision")
    for f in frames:
        path = (ROOT/f["path"]).resolve()
        if not path.is_relative_to((HERE/".local/frames").resolve()) or log.sha(path)!=f["sha256"]:
            raise ValueError("input integrity "+f["frame_id"])
    return prompts,frames


def select(question,frames,mode):
    if mode not in MODES:
        raise ValueError("bad camera set")
    segment = question["segment"]
    keep = []
    for f in frames:
        cam = f["camera_id"]
        if mode=="head" and cam!="head":
            continue
        if f["clip_id"]!=(segment if cam=="head" else segment+"_"+cam):
            continue
        if not 0<=f["head_relative_ns"]<=question["at_ms"]*10**6:
            continue
        keep.append(f)
    if not 1<=len(keep)<=16 or not any(f["camera_id"]=="head" for f in keep):
        raise ValueError("invalid panel size")
    return sorted(keep,key=lambda f:(f["head_relative_ns"],CAM[f["camera_id"]]))


@lru_cache(maxsize=64)
def tile(path,sha):
    raw = (ROOT/path).read_bytes()
    if log.digest(raw)!=sha:
        raise ValueError("image changed")
    with Image.open(io.BytesIO(raw)) as im:
        if im.size!=(1920,1200) or im.mode!="RGB":
            raise ValueError("unexpected RGB size or format")
        return im.resize((WIDTH,HEIGHT),Image.Resampling.LANCZOS)


def panel(chosen):
    # Keep the image and tile dimensions equal across a matched comparison.
    # The head-only layout never depends on the wrist contents or future frames.
    heads = sum(f["camera_id"]=="head" for f in chosen)
    cols,rows = (2,2) if heads<=3 else ((4,3) if heads<=7 else (4,4))
    if not heads or len(chosen)>cols*rows:
        raise ValueError("too many panels")
    image = Image.new("RGB",(cols*WIDTH,rows*(HEIGHT+BAR)),(24,30,36))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=22)
    mapping = {}
    for i,f in enumerate(chosen):
        code = f"F{i+1:02d}"
        x,y = i%cols*WIDTH,i//cols*(HEIGHT+BAR)
        label = f"{code}   {CAM[f['camera_id']]}   {f['head_relative_ns']/1e9:.3f} s"
        draw.text((x+11,y+4),label,fill="white",font=font)
        image.paste(tile(f["path"],f["sha256"]),(x,y+BAR))
        mapping[code] = {k:f[k] for k in ("frame_id","camera_id","head_relative_ns","sha256")}
    out = io.BytesIO()
    image.save(out,format="JPEG",quality=94,subsampling=0)
    return out.getvalue(),mapping


def make_request(m,q,raw,codes):
    # Only question wording, cutoff, anonymous codes and the composed image
    # cross the server boundary. The mapping stays with the local journal.
    prompt = PROMPT.format(seconds=q["at_ms"]/1000,text=q["text"])
    schema = vision.obj(category=vision.enum(STATUS),
                        evidence_frames=vision.arr(vision.enum(list(codes)),min(6,len(codes))),
                        position={"type":"string"},answer={"type":"string"})
    return vision.request(m,prompt,raw,schema)


def validate(data,codes):
    if (not isinstance(data,dict) or set(data)!={"category","evidence_frames","position","answer"}
            or data["category"] not in STATUS):
        raise ValueError("invalid schema or category")
    ids = data["evidence_frames"]
    if (not isinstance(ids,list) or len(ids)>6 or not all(isinstance(x,str) and x in codes for x in ids)
            or len(set(ids))!=len(ids)):
        raise ValueError("invalid evidence IDs")
    if (not isinstance(data["position"],str) or not isinstance(data["answer"],str)
            or not data["answer"].strip()):
        raise ValueError("empty answer or invalid strings")
    return data


def call(server,folder,spec,raw,codes):
    log.write(folder/"panel.jpg",raw)
    result = server.call(folder,spec,raw,"sequence_qa")
    if result.get("_outcome","ok")=="ok":
        try:
            validate(result.get("data"),codes)
        except ValueError as exc:
            return dict(result,_outcome="invalid",error=str(exc))
    return result


def config():
    runtime = log.read(log.HERE.parent/"014/preflight.json")["runtime_sha256"]
    return dict(task="development_storage_qa",inputs=FIXED,settings=vision.SETTINGS,
                models=MODELS,camera_modes=MODES,weights=[w["expected"] for w in vision.WEIGHTS],
                runtime=runtime,pillow=PIL_VERSION,python=sys.version,
                scripts={f.name:log.sha(f) for f in (Path(__file__),Path(vision.__file__),Path(log.__file__))})


def check_server_files(model,cfg):
    i = 0 if model=="Q" else 2
    if log.sha(vision.BINARY)!=cfg["runtime"]:
        raise ValueError("server hash mismatch")
    for w in vision.WEIGHTS[i:i+2]:
        if log.sha(w["path"])!=w["expected"]:
            raise ValueError("weight hash mismatch")


def sheets(prompts,frames):
    result = {}
    for q in prompts:
        for mode in MODES:
            raw,mapping = panel(select(q,frames,mode))
            result[q["query_id"],mode] = raw,mapping
    return result


def plan(journal,prompts,images):
    work = {m:[] for m in MODELS}
    for q in prompts:
        key = q["query_id"]
        for mode in MODES:
            raw,mapping = images[key,mode]
            for model in MODELS:
                condition = "SEQ-"+model+"-"+mode
                tid = condition+"/"+key
                spec = make_request(model,q,raw,mapping)
                meta = dict(at_ms=q["at_ms"],segment=q["segment"],codes=mapping,
                            panel_sha256=log.digest(raw),spec_sha256=log.digest(spec))
                journal.plan(tid,condition,"sequence_qa",key,meta=meta)
                work[model].append((tid,spec,raw,mapping))
    return work


def infer(journal,server,work):
    for tid,spec,raw,mapping in work:
        journal.execute(tid,spec,lambda folder:call(server,folder,spec,raw,mapping))
        task = journal.tasks[tid]
        print(tid,task["state"],task.get("outcome"),flush=True)
        journal.snapshot()


def run(run_id,stages):
    folder = location(run_id)
    if not stages or set(stages)-{"prepare","Q","G"}:
        raise ValueError("use prepare, Q or G")
    with log.lock(folder/"qa.lock"):
        cfg = config()
        path = folder/"config.json"
        if path.exists():
            if log.digest(log.read(path))!=log.digest(cfg):
                raise ValueError("configuration drift")
        else:
            log.write(path,cfg)
        prompts,frames = load_inputs()
        images = sheets(prompts,frames)
        journal = log.Journal(folder,log.digest(cfg))
        work = plan(journal,prompts,images)
        print("tasks",len(journal.tasks),"unique requests",len({log.digest(s) for w in work.values()
                                                               for _,s,_,_ in w}),flush=True)
        print(journal.snapshot(),flush=True)
        for model in stages:
            if model=="prepare" or not any(journal.tasks[tid]["state"] in ("planned","running")
                                           for tid,_,_,_ in work[model]):
                continue
            check_server_files(model,cfg)
            with vision.Server(model,folder).running() as server:
                infer(journal,server,work[model])
        return journal.snapshot()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("stages",nargs="+",choices=("prepare","Q","G"))
    args = parser.parse_args()
    print(run(args.run,args.stages))
