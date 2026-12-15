"""Build an offline evidence finder from fixed reports. No calls to a model or a network."""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parent.parent
OUT = HERE / ".local"
sys.path.append(str(EXP))
import history


def check(b, message):
    if not b:
        raise ValueError(message)


def pack(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",",":")).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


@lru_cache(maxsize=None)
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def local(name):
    path = (ROOT/name).resolve()
    check(path.is_relative_to(ROOT) and path.is_file(), name)
    return path


def rel(path):
    return path.resolve().relative_to(ROOT).as_posix()


def records(path):
    with (gzip.open(path) if path.suffix==".gz" else path.open("rb")) as f:
        yield from map(json.loads,f)


def movies(folder, manifests):
    clips = {}
    for m in manifests:
        for c in json.loads((folder/m).read_bytes())["clips"]:
            name = rel(folder/c["path"])
            check(sha(local(name))==c["sha256"] and c["clip_id"] not in clips, name)
            clips[c["clip_id"]]=dict(video=name,video_sha256=c["sha256"])
    return clips


def graph_rows():
    box = "ego_7115c084e3af"
    clips = movies(EXP,["tum_sources.json","ego_sources.json"])
    catalog = {i["frame_id"]:i for n in ("tum","ego") for i in records(EXP/"inputs"/(n+".jsonl"))}
    for n in ("tum-v1","ego-d-v1","box-d-v1"):
        folder = EXP/"index_compare/reports"/n
        spec = json.loads((folder/"summary.json").read_bytes())["spec"]
        body = list(records(folder/"indexes.jsonl.gz"))
        check(spec["index_sha256"]==digest(pack(body)), n)
        for p in body:
            clip,c = p["clip"],p["condition"]
            if (p["sample"]!="K2" or c.startswith("R0") or (n=="ego-d-v1" and clip==box)):
                continue
            idx = p["index"]
            check(idx["index_id"]==history.fingerprint({k:v for k,v in idx.items() if k!="index_id"}),n)
            for key,observations in sorted(idx["entities"].items()):
                for e in observations:
                    if e.get("status","observed")!="observed":
                        continue
                    f = catalog[e["frame_id"]]
                    t = f["t_ms"]
                    check(f["clip_id"]==clip and e["t_ms"]==t, "clock drift")
                    refs = history.route(idx["entities"],key,t)
                    check(all(r["t_ms"]<=t for r in refs["links"]), "future evidence")
                    info = e["features"]
                    label = info["name"]
                    words = [label,*info.get("aliases",[]),*[s for k,s in info.items() if k not in ("name","aliases")]]
                    geometry = c=="R2-geo"
                    note = ("座標の包含から推定した親候補" if geometry and refs["path"] else
                            "名称と位置の候補。収納先は不明" if not refs["path"] else "モデルが推定した親候補")
                    if refs["issues"] and refs["path"]:
                        note += "。経路に未確認の区間あり"
                    if label=="package":
                        words += ["荷物","包み"]
                    source = EXP/"runs"/spec["run"]/e["source_ref"]["path"]
                    check(source.is_file(), str(source))
                    yield dict(family="室内・手元",model=c,clip=clip,frame=f["frame_id"],t=t,
                        label=label,words=words,path=f["path"],sha256=f["sha256"],boxes=[e["bbox"]],
                        route=refs["path"],note=note+" · "+e["event_id"].split(".")[-1],
                        evidence=rel(source),entity=key,play_ms=t,**clips[clip])


def fixture_rows():
    media = EXP/"storage_media"
    clips = movies(media, ["sources.json","wrist_sources.json"])
    frames = {f["frame_id"]:f for f in records(media/"sample_frames.jsonl")}
    folder = EXP/"storage_replay/reports"
    src = folder/"fixture.jsonl"
    check(sha(src)=="536a6ae6a714b46936abdaf46c894d0d739a8eecbc2fa3054e5808b62c824de7"
          and sha(folder/"questions.tsv")=="278192c99c7cfb23308ebba04a21c8e554cf6f40867d1b6974e9e77acb826a84",
          "fixture revision")
    with (folder/"questions.tsv").open(encoding="utf-8-sig") as f:
        labels = {(r["query"][:3],r["role"]):r["label"] for r in csv.DictReader(f,delimiter="\t")}
    def link(event):
        f = frames[event["frame"]]
        check(f["head_relative_ns"]==event["ns"] and f["source_sha256"]==clips[f["clip_id"]]["video_sha256"],
              "timestamp or movie mismatch")
        return dict(path=f["path"],sha256=f["sha256"],frame=f["frame_id"],t=event["ns"]/1e6,
                    play_ms=f["pts_us"]/1000,**clips[f["clip_id"]])
    parents = {"u01":"青緑の容器","u02":"容器","u03":"容器","u04":"箱","u05":"袋"}
    for case in records(src):
        child = case["last_direct"]
        if not child:
            continue
        clip = case["clip"]
        label = labels[clip,case["role"]]
        in_parent = child["place"]=="@p"
        place = parents[clip] if in_parent else child["place"]
        lead = case["possible_parent_based_update"]
        check(case["scope"]=="AI_fixture_only" and not case["reviewed"] and
              child["ns"]<=case["at_ns"], "wrong presentation time")
        secondary = None
        if lead:
            check(in_parent and child["ns"]<lead["ns"]<=case["at_ns"], "bad continuity")
            secondary = dict(**link(lead),place=lead["place"])
        yield dict(family="仮の収納履歴",model="AI仮注釈",clip=clip,entity=clip+"-"+case["role"],
            at=case["at_ns"]/1e6,label=label,words=[label],boxes=[],route=[place],lead=secondary,
            note="仮の目視記録。現物確認なし。現在地は不明",evidence=rel(src),**link(child))


def validate(rows):
    for r in rows:
        check(all(k in r for k in ("family","model","clip","frame","t","path","boxes","route","words",
                                   "label","note","evidence","sha256")), "missing evidence field")
        check(isinstance(r["label"],str) and r["label"] and isinstance(r["words"],list)
              and all(isinstance(x,str) for x in r["words"]+r["route"]), "invalid text")
        check(r["t"] is None or r["t"]>=0, "relative time")
        for b in r["boxes"]:
            check(len(b)==4 and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1, f"bad box {b}")
        if "count" in r:
            check(len(r["boxes"])==r["count"], "count mismatch")
        local(r["evidence"])
        for h in [r]+([r["lead"]] if r.get("lead") else []):
            check(sha(local(h["path"]))==h["sha256"],h["path"])
            if "video" in h:
                check(sha(local(h["video"]))==h["video_sha256"] and h["play_ms"]>=0, "bad link")


def build(save):
    import pictures
    import products
    rows = [*graph_rows(), *pictures.rows(), *products.rows(), *fixture_rows()]
    validate(rows)
    raw = pack(rows)
    template = (HERE/"template.html").read_text(encoding="utf8")
    inline = (HERE/"query.js").read_text(encoding="utf8")
    root = os.path.relpath(ROOT,OUT).replace("\\","/")+"/"
    markup = template.replace("/*QUERY_SOURCE*/",inline).replace("/*ROOT_PATH*/",json.dumps(root))
    markup = markup.replace("/*SEARCH_ROWS*/",raw.decode().replace("<","\\u003c"))
    data = {"catalog.json":raw,"index.html":markup.encode()}
    evidence = dict(sources=Counter(r["family"] for r in rows),frames=len({r["path"] for r in rows}),
        movies=len({r["video"] for r in rows if "video" in r}),
        files={name:digest(buf) for name,buf in data.items()},
        code={p.name:sha(p) for p in [Path(__file__),HERE/"query.js",HERE/"template.html",
                                      HERE/"pictures.py",HERE/"products.py",EXP/"history.py"]})
    for path,buf in [(OUT/k,v) for k,v in data.items()]+[(HERE/"receipt.json",pack(evidence)+b"\n")]:
        if save and not path.exists():
            path.parent.mkdir(exist_ok=True,parents=True)
            with path.open("xb") as f:
                f.write(buf)
        check(path.read_bytes()==buf,"rebuild mismatch "+str(path))
    print(evidence["sources"],evidence["frames"],evidence["movies"],evidence["files"])


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    build(p.parse_args().save)
