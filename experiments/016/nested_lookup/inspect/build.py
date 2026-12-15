"""Link saved lexical matches, tie orders and recognition evidence. No model or web access."""
from collections import Counter
import argparse
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
SOURCE=HERE.parent/"reports/all-v1"
TIES=HERE.parent/"shared_ties/reports"
MEDIA=HERE.parents[1]/"nested_media"
RUN=MEDIA/"runs/nested-v1"


def check(ok,note):
    if not ok:
        raise ValueError(note)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(d):
    return json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()


def rows(path):
    with (gzip.open(path) if path.suffix==".gz" else path.open("rb")) as f:
        return list(map(json.loads,f))


def rel(path):
    return Path(os.path.relpath(path,HERE)).as_posix()


def proof(path,sha):
    check(path.resolve().is_relative_to(ROOT) and digest(path.read_bytes())==sha,"bad asset "+str(path))
    return rel(path)


def gather():
    movies={x["clip_id"]:x for x in rows(MEDIA/"attribution.jsonl")}
    originals={k:proof(MEDIA/".local"/x["file"],x["sha256"]) for k,x in movies.items()}
    clips={r["frame_id"]:r for r in rows(HERE/"preview/index.jsonl")}
    frames={}
    for r in rows(MEDIA/"sample_frames.jsonl"):
        key=r["frame_id"]
        clip=clips[key]
        f=r["clip_id"]
        check(r["video_sha256"]==movies[f]["sha256"] and clip["id"]==r["id"] and
              abs(clip["start_ms"]+clip["anchor_ms"]-r["t_ms"])<=1 and
              0<=clip["anchor_ms"]<clip["duration_ms"],"clip origin")
        frames[key]=dict(film=f,at=r["t_ms"],original=originals[f],image=proof(ROOT/r["path"],r["sha256"]),
            video=proof(HERE/"preview/.local"/(r["id"]+".mp4"),clip["sha256"]),
            offset=clip["anchor_ms"],start=clip["start_ms"])
    check(len(movies)==3 and len(frames)==len(clips)==30,"preview coverage")
    queries=[dict(id=x["id"],question=x["text"],alternate=x["alternate"],name=x["name_ja"],
                  status=x["status"],refs=x["visible_frames"]+x["parent_frames"])
             for x in rows(MEDIA/"queries.jsonl")]
    originals=rows(SOURCE/"rankings.jsonl.gz")
    check(len(originals)==4704 and digest(gzip.decompress((SOURCE/"rankings.jsonl.gz").read_bytes()))==
          "018641e10ed9964fd46b97b2e142bfa81d0f72cf74b6bcfbdc631e85f3fde3f8","new rankings")
    parents={(p["condition"],p["id"]):p for p in originals
             if (p["scope"],p["form"],p["rule"])==("library","text","container")}
    obs={o["task_id"]:o for o in rows(SOURCE/"observations.jsonl.gz")}
    tasks={t["task_id"]:t for t in rows(RUN/"tasks.jsonl")}
    arts={t["artifact_id"]:t for t in rows(RUN/"artifacts.jsonl")}
    check(len(queries)==12 and len(obs)==480 and len(parents)==192,"wrong set")
    all_hits={}
    meta={}
    src={}
    for (method,q),parent in parents.items():
        key=method+"/"+q
        hits=[]
        for h in parent["hits"]:
            tid=h["task"]
            o=obs[tid]
            frame=h["frame_id"]
            check(o["outcome"]=="ok" and o["frame_id"]==frame and o["condition"]==method and
                  frames[frame]["at"]==h["t_ms"] and o["source_ref"]==h["source"],"candidate")
            if tid not in src:
                art=arts[tasks[tid]["response_artifact_id"]]
                check(h["source"]==art["path"],"response path")
                src[tid]=proof(RUN/art["path"],art["sha256"])
            if h["object_id"] is None:
                check(method.startswith("R0-") and h["bbox"] is None,"caption")
                term=o["text"]
            else:
                item,=(n for n in o["nodes"] if n["id"]==h["object_id"])
                check(item["bbox"]==h["bbox"] and item["label"]==h["label"],"lost node")
                term=item.get("text","")
            hits.append(dict(frame=frame,task=tid,label=h["label"] or "自由記述",text=term,
                node=h["object_id"],box=h["bbox"],words=list(dict.fromkeys(h["full"]+h["cues"]+h["broad"]+h["wrap"])),
                path=[[e["relation"],e["name"],e["basis"]] for e in h["route"]],end=h["route_status"],
                top=h["score"]==parent["hits"][0]["score"]))
        all_hits[key]=hits
        meta[method]=Counter(o["outcome"] for o in obs.values() if o["condition"]==method)
    with (TIES/"cases.tsv").open(encoding="utf8") as f:
        cases={(x["condition"],x["id"],x["method"]):x for x in csv.DictReader(f,delimiter="\t")}
    orders={}
    for r in rows(TIES/"rankings.jsonl.gz"):
        m,q,t=r["condition"],r["id"],r["method"]
        k=m+"/"+q
        c=cases[m,q,t]
        check(digest(pack(parents[m,q]))==r["parent"] and sorted(r["order"])==list(range(len(all_hits[k]))),
              "different candidates")
        ids=list(dict.fromkeys(all_hits[k][i]["frame"] for i in r["order"]))
        check(("|".join(ids[:3]) or "-")==c["top3"] and len(ids)==int(c["frames"]),"top 3")
        orders[k+"/"+t]=r["order"]
    check(len(orders)==len(cases)==960 and len(meta)==16,"ranking list")
    return dict(frames=frames,queries=queries,stats=meta,sources=src,hits=all_hits,orders=orders)


def output(save):
    files=gather()
    buf=b"window.OBS="+pack(files).replace(b"<",b"\\u003c")+b";\n"
    report=dict(digest=digest(buf),n={k:len(v) for k,v in files.items()},
                hits=sum(len(v) for v in files["hits"].values()),
                files={rel(f):digest(f.read_bytes()) for f in [HERE/"index.html",HERE/"review.js",
                        HERE/"preview/index.jsonl",TIES/"cases.tsv",TIES/"rankings.jsonl.gz",
                        SOURCE/"rankings.jsonl.gz",SOURCE/"observations.jsonl.gz",MEDIA/"queries.jsonl"]})
    for path,content in [(HERE/".local/data.js",buf),(HERE/"proof.json",pack(report)+b"\n")]:
        if save and not path.exists():
            path.parent.mkdir(exist_ok=True,parents=True)
            with path.open("xb") as f:
                f.write(content)
        check(path.read_bytes()==content,"different output "+str(path))
    print(report["n"],report["hits"],report["digest"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    output(**vars(parser.parse_args()))
