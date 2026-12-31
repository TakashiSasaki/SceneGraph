"""Align the 60 K2 frames and their 510 complementary frames by recorded time."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json

from capture import ROOT,HERE,require,sha
from direct import EGO,GAP,manifest,lines
from direct_graphs import summarize

CLIP="ego_7115c084e3af"


def sources(images=False):
    frames=[x for x in lines(ROOT/"experiments/016/ego_frames.jsonl") if x["clip_id"]==CLIP]
    require([f["number"] for f in frames]==list(range(570)) and
            len({f["frame_id"] for f in frames})==len({f["rgb_sha256"] for f in frames})==570,
            "box frame inventory")
    selected={}
    configs=[]
    for job,expected in [(EGO,60),(GAP,510)]:
        raw=gzip.decompress((job.dest/"manifest.json.gz").read_bytes())
        cfg=json.loads(raw)["config"]
        configs.append({k:v for k,v in cfg.items() if k not in {"selection","sources"}})
        subset=[x for x in manifest(raw,job) if x["clip_id"]==CLIP]
        require(len(subset)==expected,"wrong box split")
        for x in subset:
            require(x["frame_id"] not in selected,"overlapping selections")
            selected[x["frame_id"]]=(job,x)
    require(configs[0]==configs[1],"different recognition settings")
    out=[]
    for frame in frames:
        job,x=selected[frame["frame_id"]]
        require(x["t_ms"]==frame["t_ms"] and ("K2" in frame["selected"])==(job==EGO)
                and x["id"]==frame["frame_id"].replace(":","_"),"frame time or K2 membership")
        if images:
            from PIL import Image
            p=(ROOT/x["path"]).resolve()
            require(p.is_relative_to(ROOT) and sha(p.read_bytes())==x["sha256"],"PNG digest mismatch")
            with Image.open(p) as im:
                require(list(im.size)==frame["size"] and sha(im.convert("RGB").tobytes())==frame["rgb_sha256"],
                        "RGB digest mismatch")
        out.append((job,frame,x))
    return out


def saved(job,model):
    out={}
    for p in sorted(job.dest.glob(model+"-*.jsonl.gz")):
        with gzip.open(p,"rb") as f:
            for row in map(json.loads,f):
                t=row["task"]
                unit=t["unit_id"]
                if not unit.startswith(CLIP+"_") or t["task_id"]!=f"R1-{model}/{unit}":continue
                require(unit not in out and t["config_sha256"]==job.config,"duplicate box frame")
                trial=row["trials"][-1]
                e=trial["end"]
                require(t["selected_attempt_id"]==e["attempt_id"] and e["outcome"]==t["outcome"],
                        "unselected attempt")
                status=e["outcome"]
                fields=dict(outcome=status,nodes="-",kept="-",self_edges="-",proposed_nodes="-",
                            blank_labels="-",seconds=e["duration_s"],
                            attempt=e["attempt_id"],source=p.relative_to(HERE).as_posix())
                if status in ("ok","invalid"):
                    data,=[json.loads(x["text"]) for x in trial["artifacts"] if x["metadata"]["kind"]=="response"]
                    proposals=((data.get("result") or {}).get("data") or {}).get("nodes")
                    if isinstance(proposals,list) and all(isinstance(n,dict) and
                                                         isinstance(n.get("label"),str) for n in proposals):
                        fields.update(proposed_nodes=len(proposals),
                                      blank_labels=sum(not n["label"].strip() for n in proposals))
                if status=="ok":
                    stats=summarize(data["result"])
                    fields.update({k:stats[k] for k in ("nodes","kept","self_edges")})
                    require(fields["blank_labels"]==0,"accepted graph with blank labels")
                out[unit]=(t["input_artifact_ids"],fields)
    return out


def table(write=False,images=False):
    evidence={(j,m):saved(j,m) for j in (EGO,GAP) for m in "QG"}
    rows=[]
    for job,frame,x in sources(images):
        r=dict(frame=frame["number"],t_ms=x["t_ms"],frame_id=x["frame_id"],job=job.number,
               selection="K2" if job==EGO else "complement",png_sha256=x["sha256"])
        for m in "QG":
            result=evidence[job,m].pop(x["id"],None)
            if result:
                require(result[0]==[x["sha256"]],"wrong input")
                data=result[1]
            else:
                data=dict(outcome="pending",nodes="-",kept="-",self_edges="-",proposed_nodes="-",
                          blank_labels="-",seconds="-",attempt="-",source="-")
            r.update({m+"_"+k:v for k,v in data.items()})
        rows.append(r)
    require(not any(evidence.values()),"unmatched box records")
    counts=[]
    for m in "QG":
        for name in ("K2","complement","all"):
            subset=[r for r in rows if name=="all" or r["selection"]==name]
            outcomes=Counter(r[m+"_outcome"] for r in subset)
            valid=[r for r in subset if r[m+"_outcome"]=="ok"]
            invalid=[r for r in subset if r[m+"_outcome"]=="invalid" and r[m+"_proposed_nodes"]!="-"]
            counts.append(dict(model=m,selection=name,frames=len(subset),sealed=len(subset)-outcomes["pending"],
                               pending=outcomes["pending"],ok=len(valid),truncated=outcomes["truncated"],
                               invalid=outcomes["invalid"],other=sum(v for k,v in outcomes.items()
                                   if k not in ("pending","ok","truncated","invalid")),
                               empty=sum(not r[m+"_nodes"] for r in valid),
                               with_nodes=sum(bool(r[m+"_nodes"]) for r in valid),
                               with_edges=sum(bool(r[m+"_kept"]) for r in valid),
                               kept=sum(r[m+"_kept"] for r in valid),
                               self_edges=sum(r[m+"_self_edges"] for r in valid),
                               invalid_inspected=len(invalid),
                               invalid_with_blank=sum(r[m+"_blank_labels"]>0 for r in invalid),
                               invalid_all_blank=sum(r[m+"_blank_labels"]==r[m+"_proposed_nodes"]>0 for r in invalid),
                               invalid_nodes=sum(r[m+"_proposed_nodes"] for r in invalid),
                               invalid_blank_labels=sum(r[m+"_blank_labels"] for r in invalid)))
    for stem,data in [("box-direct",rows),("box-direct-counts",counts)]:
        out=io.StringIO()
        w=csv.DictWriter(out,fieldnames=data[0],delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        p=HERE/"paired"/(stem+".tsv")
        payload=out.getvalue().encode()
        if write:p.write_bytes(payload)
        require(p.read_bytes()==payload,"stale "+stem)
    return counts


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--images",action="store_true",help="also check decoded RGB pixels against the video frame index")
    args=cli.parse_args()
    for row in table(args.write,args.images):
        if row["selection"]=="all":print(row)
