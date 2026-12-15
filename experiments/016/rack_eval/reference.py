"""Allow only LOCO box geometry and the two registered derivations per photograph."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from match import need, valid, derive, CARRIER

MEDIA = Path(__file__).resolve().parent.parent/"rack_media"


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_targets(doc, keys):
    left, lowest = derive(doc["objects"])
    first, second = keys
    for k,source in enumerate((first,second),1):
        need(source["query_id"]==doc["id"]+f"-q0{k}" and source["source"]=="computed_from_LOCO_bboxes"
             and source["count"]==len(source["ids"]), "non-public question or broken count")
    need(first["compare"]=="count" and sorted(first["ids"])==left and second["compare"]=="bbox_IoU_0.5"
         and second["ids"]==[lowest],"derived answer changed")
    return left,lowest


def load():
    manifest = read(MEDIA/"summary.json")
    lock = read(MEDIA/"questions-lock.json")
    need(manifest["source"]=="LOCO" and manifest["split"]=="development" and
         not manifest["official_relations"] and not manifest["annotated_hidden_contents"],"wrong data scope")
    need(lock["physical_truth"]==0 and lock["derived"]==12,"wrong question scope")
    for name in ("inputs","truth"):
        need(manifest["hashes"][name+".jsonl"]==lock[name]==sha(MEDIA/(name+".jsonl")),name+" changed")
    for name in ("derived.jsonl","questions.jsonl"):
        need(lock["files"][name]==sha(MEDIA/name),"question artifact changed")
    imgs = lines(MEDIA/"inputs.jsonl")
    docs = lines(MEDIA/"truth.jsonl")
    gt = {d["id"]:d for d in docs}
    derived = lines(MEDIA/"derived.jsonl")
    targets = {q["query_id"]:q for q in derived}
    questions = [q for q in lines(MEDIA/"questions.jsonl") if q["query_id"] in targets]
    need(len(questions)==len(derived)==len(targets)==len({q["query_id"] for q in questions})==12,
         "missing or duplicate questions")
    need(len(gt)==len(docs)==len(imgs)==len({s["id"] for s in imgs})==6,"missing photos")
    by_id = {q["query_id"]:q for q in questions}
    totals = Counter()
    for image in imgs:
        doc = gt[image["id"]]
        need(not doc["physical_inventory"] and not doc["official_relations"] and
             all(image[k]==doc[k] for k in ("id","clip_id","frame_id","sha256","t_ms","time_s")),
             "photo mismatch")
        valid(doc["objects"],True)
        w,h = doc["width"],doc["height"]
        for b in doc["objects"]:
            x,y,dx,dy = b["xywh"]
            need(b["bbox"]==[x/w,y/h,(x+dx)/w,(y+dy)/h],"LOCO conversion")
            totals[b["category"]] += 1
        qids = [doc["id"]+suffix for suffix in ("-q01","-q02")]
        for qid in qids:
            need(by_id[qid]["frame_id"]==doc["frame_id"],"wrong question-to-image mapping")
        left,lowest = verify_targets(doc,[targets[qid] for qid in qids])
        doc.update(left=left,lowest=lowest,queries=qids)
    need(totals==manifest["counts"]=={"pallet":89,CARRIER:208,"stillage":2},"LOCO reference changed")
    need(sum(len(d["left"]) for d in docs)==71,"count reference changed")
    return gt, {n:sha(MEDIA/n) for n in ("truth.jsonl","questions-lock.json","inputs.jsonl",
                                         "derived.jsonl","questions.jsonl","summary.json")}
