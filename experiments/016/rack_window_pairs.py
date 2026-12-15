"""Audit each LOCO tile condition against its whole-image counterpart. No inference."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import rack_tile_score as t
from rack_tile_score import DEST,HERE,sha,read,require,packed,stored,rack,scorer
from recognition import ROOT,stream_rows

OUT=HERE/"measurements"
SITE=HERE/".local/rack-window-view-v1"
TEMPLATE=HERE/"rack_window_view.html"
BASE=OUT/"rack-windows-v1.json"


def load_gz(path,digest):
    require(sha(path)==digest,"changed data")
    with gzip.open(path,"rb") as f:
        for line in f:
            yield json.loads(line)


def pairwise(before,after,gt,profile):
    require(before["id"]==after["id"]==gt["id"],"wrong comparison")
    def hits(r):
        data=r["box_scores"][profile]
        ids={i["target"] for i in data["matches"]}
        require(len(ids)==len(data["matches"]) and
                ids.isdisjoint(data["unmatched_targets"]) and
                ids.union(data["unmatched_targets"])=={x["id"] for x in gt["objects"]},"bad coverage")
        return ids
    a,b=hits(before),hits(after)
    small={o["id"] for o in gt["objects"] if min(o["xywh"][2:])<32}
    return dict(gained=sorted(b-a),lost=sorted(a-b),kept=sorted(a&b),
                small_gained=sorted((b-a)&small),small_lost=sorted((a-b)&small))


def qa(score,profile):
    s=score["derived"][profile]
    c,l=s["count"],s["locate"]
    require(c["response"]==len(c["returned"]) and c["supported"]==len(c["matched"])
            and c["support_exact"]==(c["response"]==c["expected_count"]==c["supported"]),
            "count mismatch")
    return dict(predicted=c["response"],expected=c["expected_count"],correct=c["supported"],
                exact=c["count_exact"],complete=c["support_exact"],selected=c["returned"],
                pairs={i["candidate"]:i["target"] for i in c["matched"]},
                lowest=l["returned"],available=l["candidate_available"],lowest_ok=l["exact"])


def collect():
    meta=read(BASE)
    seal=read(DEST/"lock.json")
    require(meta["seal"]==sha(DEST/"lock.json") and
            meta["full_image_reference"]==sha(HERE/"rack_eval/reports/gpu/summary.json"),"changed source")
    def index(rows):
        pairs={(r["group"]+"/"+r["condition"],r["id"]):r for r in rows}
        require(len(pairs)==756,"Missing records")
        return pairs
    proposals=index(load_gz(DEST/"proposals.jsonl.gz",seal["hashes"]["proposals.jsonl.gz"]))
    scores=index(load_gz(DEST/"scores.jsonl.gz",meta["score_sha256"]))
    gt,refs=scorer.load()
    require(meta["reference"]==refs and set(proposals)==set(scores),"mismatched references")
    tests={}
    for g in rack.GROUPS:
        for level in t.tiles.CONDITIONS:
            for source in t.SOURCES:
                for rule in t.RULES:
                    key=f"{g}/{source}-{rule}-{level}"
                    tests[key]=dict(group=g,source=source,rule=rule,level=level,
                                    baseline=f"{g}/full-name-{level}")
    require(len(tests)==126 and set(tests)==set(meta["groups"]),"changed condition list")
    return proposals,scores,gt,tests,meta


def simplify(obs,score,doc):
    require(obs["image_sha256"]==doc["sha256"] and score==scorer.evaluate_frame(obs,doc),"scores changed")
    nodes={i["id"]:[i["label"],[round(x,7) for x in i["bbox"]],i["record"],i["source_id"]] for i in obs["nodes"]}
    return dict(nodes=nodes,**{m:dict(q=qa(score,m),
                    pairs={x["candidate"]:x["target"] for x in score["box_scores"][m]["matches"]})
                    for m in t.PROFILES})


def compare(gt,tests,proposals,scores,meta):
    result={}
    changes=[]
    summary=[]
    for key,cfg in tests.items():
        base=cfg["baseline"]
        result[key]={}
        for fid,doc in gt.items():
            result[key][fid]=simplify(proposals[key,fid],scores[key,fid],doc)
        for profile in t.PROFILES:
            metrics=meta["groups"][key]
            loc=metrics["localization"][profile]
            totals=Counter()
            for fid,doc in gt.items():
                diff=pairwise(scores[base,fid],scores[key,fid],doc,profile)
                current=qa(scores[key,fid],profile)
                prior=qa(scores[base,fid],profile)
                gains={k:len(lst) for k,lst in diff.items()}
                totals.update(gains)
                totals.update(count_improved=int(abs(current["predicted"]-current["expected"])<
                                                 abs(prior["predicted"]-prior["expected"])),
                              count_worse=int(abs(current["predicted"]-current["expected"])>
                                              abs(prior["predicted"]-prior["expected"])),
                              count_without_support=int(current["exact"] and not current["complete"]),
                              recovered_lowest=int(current["lowest_ok"] and not prior["lowest_ok"]),
                              lost_lowest=int(prior["lowest_ok"] and not current["lowest_ok"]))
                changes.append(dict(condition=key,base=base,photo=fid,profile=profile,
                                    reference=doc["sha256"],**diff,questions=current))
            old=meta["groups"][base]["localization"][profile]
            require(totals["kept"]+totals["gained"]==loc["matched"] and
                    totals["kept"]+totals["lost"]==old["matched"] and
                    old["size"]["short_lt32px"]["matched"]+totals["small_gained"]-totals["small_lost"]
                    ==loc["size"]["short_lt32px"]["matched"],"broken delta")
            q=metrics["questions"][profile]
            require(totals["count_without_support"]==q["count_exact"]-q["count_and_all_boxes"],"support")
            summary.append(dict(condition=key,dictionary=profile,proposed=metrics["candidates"],
                matched=loc["matched"],small=loc["size"]["short_lt32px"]["matched"],
                unmatched=loc["unmatched_candidates"],competing=loc["reasons"].get("competing_box",0),
                **totals,left=q["total_predicted_left"],left_supported=q["left_supported"],
                count=q["count_exact"],count_complete=q["count_and_all_boxes"],
                count_mae=q["count_mae"],lowest=q["lowest_exact"],available=q["lowest_available"]))
    return result,summary,changes


def execute():
    proposals,scores,gt,tests,meta=collect()
    result,summary,changes=compare(gt,tests,proposals,scores,meta)
    require(len(changes)==1512 and len(summary)==252,"incomplete audit")
    buffer=io.StringIO()
    writer=csv.DictWriter(buffer,fieldnames=list(summary[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)
    table=OUT/"rack-windows-paired-v1.csv"
    stored(table,buffer.getvalue().encode())
    delta=DEST/"paired.jsonl.gz"
    stored(delta,gzip.compress(b"".join(packed(r)+b"\n" for r in changes),mtime=0))
    import os
    questions={q["query_id"]:q["text"] for q in stream_rows(rack.MEDIA/"questions.jsonl")}
    photos={}
    for r in rack.inputs():
        doc=gt[r["id"]]
        photos[r["id"]]=dict(path=Path(os.path.relpath(ROOT/r["path"],SITE)).as_posix(),
            labels={o["id"]:[o["category"],o["bbox"]] for o in doc["objects"]},
            left=doc["left"],lowest=doc["lowest"],questions=[questions[i] for i in doc["queries"]])
    data=packed(dict(photos=photos,tests=tests,results=result)).decode()
    template=TEMPLATE.read_text("utf8")
    require(template.count("/*DATA*/")==1,"template")
    html=template.replace("/*DATA*/",data.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026"))
    page=SITE/"index.html"
    stored(page,html.encode())
    record=dict(comparisons=len(changes),rows=len(summary),version=sha(Path(__file__)),
                summary=sha(table),delta=sha(delta),template=sha(TEMPLATE),html=sha(page),
                parent=sha(BASE),source=sha(HERE/"rack_tile_score.py"))
    stored(OUT/"rack-windows-view-v1.json",packed(record)+b"\n")
    print(record["comparisons"],"pairs",record["rows"],"rows",page,record["html"])


if __name__=="__main__":
    execute()
