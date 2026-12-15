"""Evaluate frozen outputs on annotated *positive* boxes without scoring other boxes as errors."""
import argparse
from collections import Counter,defaultdict
import csv
from pathlib import Path

from frames import digest,lines,load,save
from evaluate import iou,detection
from history import norm
from model_inputs import DATASETS,HERE,ROOT

# Independent evaluation aliases. E.g. desk and table are not interchangeable here.
NAMES={
    "Book":["本","books"],"Shelf":["棚","shelves"],"Bookcase":["本棚","bookshelf","bookshelves"],
    "Box":["箱","boxes","cardboard box"],"Drawer":["引き出し","drawer","drawers"],
    "Desk":["机","work desk"],"Computer keyboard":["キーボード","keyboard"],
    "Computer monitor":["モニター","monitor"],"Chair":["椅子","office chair"],
    "Cup":["カップ"],"Bottle":["ボトル","water bottle"]
}
ALIAS={norm(n):c for c,words in NAMES.items() for n in [c,*words]}
QUERY={"本":"Book","棚":"Shelf","箱":"Box","机":"Desk","椅子":"Chair","キーボード":"Computer keyboard",
       "モニター":"Computer monitor","引き出し":"Drawer","カップ":"Cup","ボトル":"Bottle"}


def public_truth():
    path=ROOT/".local/data/openimages"
    ids={r["clip_id"].removeprefix("still_"):r["frame_id"] for r in lines(HERE/"inputs/public.jsonl")}
    with (path/"classes.csv").open(encoding="utf8") as f:
        cls=dict(csv.reader(f))
    with (path/"bbox.csv").open(encoding="utf8") as f:
        for i,row in enumerate(csv.DictReader(f),2):
            if (row["ImageID"] not in ids or row["Confidence"]!="1" or
                    row["IsGroupOf"]!="0" or row["IsDepiction"]!="0"):
                continue
            frame=ids[row["ImageID"]]
            yield dict(unit_id=f"oi-row-{i}",observable=True,name=cls[row["LabelName"]],
                       boxes={frame:[float(row[k]) for k in ("XMin","YMin","XMax","YMax")]})


def lookup_event(row):
    x=row["features"]
    raw=x.get("aliases",[x["name"]])[0]
    mapped=ALIAS.get(norm(raw),raw)
    return dict(row,features=dict(x,name=mapped))


def boxes(index,search,save_to):
    catalog=load(index/"indexes.json")
    retrieval=load(search/"retrieval.json")
    if retrieval["indexes_sha256"]!=digest(index/"indexes.json"):
        raise ValueError("Search and index are from different snapshots")
    if save_to.exists():
        raise FileExistsError(save_to)
    public=list(public_truth()) if any(g["dataset"]=="public" for g in catalog["groups"]) else []
    truth={"public":public}
    if any(g["dataset"]=="synthetic" for g in catalog["groups"]):
        truth["synthetic"]=list(lines(DATASETS["synthetic"][0].parent/"evaluation/detection.jsonl"))
    target=defaultdict(list)
    for row in public:
        for fid,box in row["boxes"].items():
            target[fid,row["name"]].append(box)
    queries={q["query_id"]:q for q in lines(HERE/"queries/public.jsonl")}
    receipts={}
    grouped=defaultdict(list)
    for group in catalog["groups"]:
        grouped[group["dataset"],group["condition"]].append(group)
    for (dataset,condition),groups in sorted(grouped.items()):
        scope=f"{dataset}/{condition}"
        received={k for g in groups for k in g["observed_frames"]}
        # Use all requested frame IDs, including failed tasks, to avoid survivor bias.
        all_requested={f for g in groups for f in g.get("requested_frames",g["observed_frames"])}
        all_events=[e for g in groups for e in lines(index/g["path"]/"observations.jsonl")]
        receipt=dict(requested_frames=len(all_requested),valid_frames=len(received),
                     events=len(all_events),failed_or_unavailable=len(all_requested-received))
        entries=[g for g in retrieval["by_partition"] if g["dataset"]==dataset and g["condition"]==condition]
        receipt["search"]={}
        for i in sorted({e["level"] for e in entries}):
            subset=[e for e in entries if e["level"]==i]
            receipt["search"][f"I{i}"]=dict(asked=sum(x["queries"] for x in subset),
                candidate_returned=sum(x["returned"] for x in subset),
                candidate_with_parent=sum(x["with_path"] for x in subset),
                states=dict(sum((Counter(x["states"]) for x in subset),Counter())))
        if dataset in truth and not condition.startswith("R0"):
            eligible=[]
            for g in truth[dataset]:
                boxes={k:v for k,v in g["boxes"].items() if k in all_requested}
                if g["observable"] and boxes:
                    eligible.append(dict(g,boxes=boxes))
            scored=([lookup_event(e) for e in all_events] if dataset=="public" else all_events)
            d=detection(lines(DATASETS[dataset][1]),scored,eligible,catalog["condition"])
            by_label=defaultdict(Counter)
            for item,gt in zip(d["units"],eligible):
                by_label[gt["name"]].update(n=1,position=bool(item["location_hits"]),
                                             named=bool(item["hits"]))
            receipt["boxes"]=dict(positive_units=len(eligible),position=sum(bool(r["location_hits"]) for r in d["units"]),
                                  named=sum(bool(r["hits"]) for r in d["units"]),by_label=dict(by_label))
            save(save_to/scope/"detections.json",d)
        if dataset=="public" and not condition.startswith("R0"):
            detail=[]
            for g in entries:
                if g["level"]!=4:
                    continue
                fid=g["segment"]+":00000000"
                if fid not in all_requested:
                    continue
                for answer in lines(search/g["path"]):
                    word=queries[answer["query_id"]]["text"].removesuffix("はどこ")
                    expected=target[fid,QUERY[word]]
                    if not expected:
                        continue
                    values=[]
                    for r in answer["ranked"]:
                        links=r["links"]
                        box=links[0]["bbox"] if links and links[0]["frame_id"]==fid else None
                        values.append(max(iou(box,b) for b in expected) if box else 0)
                    detail.append(dict(query_id=answer["query_id"],label=QUERY[word],
                          iou_by_candidate=values,hit1=max(values[:1],default=0)>=.5,
                          hit3=max(values[:3],default=0)>=.5))
            receipt["public_I4_candidate_box_only"]=dict(positive_pairs=len(detail),
                  hit1=sum(r["hit1"] for r in detail),hit3=sum(r["hit3"] for r in detail))
            save(save_to/scope/"public_queries.jsonl",detail,many=True)
        receipts[scope]=receipt
    save(save_to/"measurement.json",dict(indexes_sha256=digest(index/"indexes.json"),
         retrieval_sha256=digest(search/"retrieval.json"),
         annotation_hashes=dict(
             public_bbox=digest(ROOT/".local/data/openimages/bbox.csv") if public else None,
             public_classes=digest(ROOT/".local/data/openimages/classes.csv") if public else None,
             synthetic=digest(DATASETS["synthetic"][0].parent/"evaluation/detection.jsonl")
                       if "synthetic" in truth else None),
         scope="Positive boxes on requested frames only. Retrieval hits ignore containment and abstention.",
         results=receipts))
    return receipts


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("indexes","search","out"):
        cli.add_argument(key,type=Path)
    a=cli.parse_args()
    for key,r in boxes(a.indexes,a.search,a.out).items():
        print(key,r["requested_frames"],r["valid_frames"],r["events"],
              {k:v for k,v in r.get("boxes",{}).items() if k!="by_label"},
              r.get("public_I4_candidate_box_only",""))
