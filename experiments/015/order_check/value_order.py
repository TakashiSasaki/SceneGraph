"""Inspect emitted A/B values separately from the direction implied by the field names."""
import argparse
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
HOME = EXP.parent.parent
ORIGINAL = EXP/"runs/dev40-v1"
LOCAL = HOME/".local/field-order-v1"
PREVIOUS = ("object_id","predicate","subject_id")
CURRENT = ("subject_id","predicate","object_id")


def verify(ok, why):
    if not ok:
        raise ValueError(why)


def packed(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def unpack(text, order):
    raw = json.loads(text)
    verify(list(raw)==["edges"],"wrong root")
    values = []
    for edge in raw["edges"]:
        verify(tuple(edge)==order and edge["subject_id"] in ("A","B") and
               edge["object_id"] in ("A","B"),"different labels or order")
        values.append(list(edge.values()))
    return values


def compare(before,after):
    if not before and not after:
        return "empty"
    if not before or not after:
        return "added" if after else "removed"
    if before==after:
        return "identical_self" if all(x==y for x,_,y in before) else "identical_reversal"
    if [[y,p,x] for x,p,y in before]==after:
        return "semantic_same"
    if [v[1] for v in before]==[v[1] for v in after]:
        return "same_predicates"
    return "different_predicates_or_count"


def checked_answer(folder,keys,stats):
    body = (folder/"response.bin").read_bytes()
    out = read(folder/"output.json")
    choice = json.loads(body)["choices"][0]
    text = choice["message"]["content"]
    verify(out["outcome"]=="ok" and choice["finish_reason"]=="stop" and
           out["result"]["text"]==text and out["result"]["response_sha256"]==digest(body),
           "different response "+folder.name)
    events = unpack(text,keys)
    verify(len(events)==sum(stats["fields"].values()),"changed edge count")
    return events,digest(body)


def extract(phase):
    src = EXP/"field_order"
    controls = src/"registration.json"
    cfg = read(controls)
    out = src/"reports"/phase/"summary.json"
    report = read(out)
    archive = LOCAL/phase/"index.json"
    manifest = LOCAL/"requests.jsonl"
    verify(digest(packed(cfg))==report["registration"] and cfg["requests"]==sha(manifest)
           and sha(archive)==report["index_sha256"] and report["phase"]==phase,"changed experiment")
    data = read(archive)
    tickets = {r["task_id"]:r for r in map(json.loads,manifest.read_bytes().splitlines())}
    result = []
    for task,meta in data.items():
        if meta.get("group") not in ("Q/P/fields","G/P/fields"):
            continue
        spec = tickets[task]
        old = meta["source_attempt"]
        new = meta["trials"][0]
        verify(spec["stage"]=="P" and spec["arm"]=="fields" and spec["attempt"]==old and
               spec["outcome"]=="ok" and spec["model"]==meta["group"][0]
               and re.fullmatch("[0-9a-f]{32}",old) and re.fullmatch("[0-9a-f]{32}",new["id"]),
               "unexpected baseline "+task)
        row = dict(task=task,origin=meta["origin"],source=old,trial=new["id"],model=spec["model"],
                   image=spec["unit"],reused=meta["state"]=="reused",first_phase=spec["phase"])
        if new["outcome"]!="ok":
            row.update(change="unavailable",outcome=new["outcome"])
        elif not meta["previous"]["fields"] and not new["order"]["fields"]:
            # Paired empty outputs and their key orders were already checked by field_order/results.py.
            row.update(change="empty",before=[],after=[])
        else:
            a = ORIGINAL/"raw"/old[:2]/old
            b = LOCAL/"inference"/"raw"/new["id"][:2]/new["id"]
            verify(sha(a/"output.json")==spec["response"] and
                   b==LOCAL/"inference"/new["path"],"wrong source")
            q,v = read(a/"input.json"),read(b/"input.json")
            wire = v.pop("transport")
            verify(q==v and wire["variant"]=="fields" and wire["wire_sha256"]==sha(b/"wire.bin")
                   and wire["original_sha256"]==read(a/"output.json")["result"]["payload_sha256"],
                   "different pictures, prompts or settings")
            before,h1 = checked_answer(a,PREVIOUS,meta["previous"])
            after,h2 = checked_answer(b,CURRENT,new["order"])
            row.update(change=compare(before,after),before=before,after=after,raw=[h1,h2])
        result.append(row)
    verify(len(result)==sum(group["first"]["root"]["edges"] for k,group in report["per_request_keys"].items()
                            if k.endswith("/P/fields")),"unexpected request total")
    return result,{x.relative_to(HOME).as_posix():sha(x) for x in (controls,manifest,out,archive,Path(__file__))}


def summary(rows):
    totals = []
    for m in "QG":
        chosen = [r for r in rows if r["model"]==m]
        verify(len(chosen)==len({r["task"] for r in chosen})>0,"duplicate key")
        grouped = defaultdict(list)
        for row in chosen:
            grouped[row["trial"]].append(row)
        for zz in grouped.values():
            verify(len({packed(r.get("after")) for r in zz})==1,"one trial has multiple replies")
        for unit,items in (("logical",chosen),("distinct_first_attempt",[zz[0] for zz in grouped.values()])):
            count = Counter(r["change"] for r in items)
            triples = [(x,y) for r in items if r["change"]!="unavailable" and len(r["before"])==len(r["after"])==1
                       for x,y in [(r["before"][0],r["after"][0])] if x[0]!=x[2] and y[0]!=y[2]]
            totals.append(dict(model=m,unit=unit,calls=len(items),categories=count,
                distinct_images=len({r["image"] for r in items}),one_valid_edge=len(triples),
                one_identical_reversal=sum(x==y for x,y in triples),
                one_semantic_same=sum(x==y[::-1] for x,y in triples),
                one_other_predicate=sum(x[1]!=y[1] for x,y in triples),
                outcomes_by_image={k:Counter(x["change"] for x in items if x["image"]==k)
                                   for k in sorted({r["image"] for r in items})}))
    return totals


def run(phase,save):
    rows,pins = extract(phase)
    out = {"per_request.jsonl.gz":gzip.compress(b"".join(packed(x)+b"\n" for x in rows),mtime=0),
           "summary.json":packed(summary(rows))+b"\n"}
    out["receipt.json"] = packed(dict(phase=phase,inputs=pins,
            outputs={k:digest(v) for k,v in out.items()}))+b"\n"
    root=HERE/"reports"/("values-"+phase)
    if save:
        root.mkdir(parents=True,exist_ok=True)
    for name,b in out.items():
        path=root/name
        if save and not path.exists():
            with path.open("xb") as f:
                f.write(b)
        verify(path.read_bytes()==b,"changed "+name)
    print(phase,len(rows),sha(root/"receipt.json"))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase",choices=["main","dino","relay"])
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    run(args.phase,args.save)
