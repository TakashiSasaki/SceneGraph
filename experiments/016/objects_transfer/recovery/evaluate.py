"""Post-hoc replay of storage detections. Never write to source predictions or fill truncated JSON."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import matching as m
import replay as base
from matching import require
from replay import r, sha, read, packed, digest, FOLDER

OFFICIAL = HERE.parent / "reports/all"
OUT = HERE / "reports"


def repetition(text):
    """Shortest repeated suffix with at least one letter and three copies. A flag, not a cause."""
    text = text.rstrip()
    for n in range(1,min(512,len(text)//3)+1):
        chunk = text[-n:]
        if not any(c.isalpha() for c in chunk) or not text.endswith(chunk*3):
            continue
        copies = 3
        while text.endswith(chunk*(copies+1)):
            copies += 1
        return {"suffix_chars":n,"copies":copies}
    return {"suffix_chars":0,"copies":0}


def individual(model, data):
    rows = data["nodes"]
    unique = Counter(x["id"] for x in rows if isinstance(x, dict) and isinstance(x.get("id"), str))
    keep, issues = [], Counter()
    for raw in rows:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str) or raw["id"] not in r.r.NAMES:
            issues["bad_id"] += 1
            continue
        if unique[raw["id"]] != 1:
            issues["duplicate"] += 1
            continue
        if not all(isinstance(raw.get(k), str) for k in ("label","text","color")):
            issues["bad_string"] += 1
            continue
        try:
            n = dict(raw, label=raw["label"].strip() or "?")
            item = r.r.decode(model, dict(nodes=[n], edges=[]))["nodes"][0]
            m.coords(item)
        except (KeyError, TypeError, ValueError, IndexError):
            issues["invalid"] += 1
            continue
        item["label"] = raw["label"]
        if not item["label"].strip():
            issues["empty"] += 1
        elif not r.canonical(item["label"]):
            issues["outside"] += 1
        keep.append(item)
    return keep, issues


def verify_reply(rec):
    path = (FOLDER/rec["path"]).resolve()
    require(path.is_relative_to(FOLDER.resolve()) and sha(path)==rec["sha256"], "unverified result")
    answer = read(path)
    obj = answer["result"]
    state = rec["outcome"]
    require(obj is not None and obj.get("_outcome", "ok")==state and answer["outcome"]==state,
            "attempt outcome mismatch")
    raw = path.with_name("response.bin")
    require(sha(raw)==obj["response_sha256"], "bad response")
    choice = read(raw)["choices"][0]
    require(choice["finish_reason"]==obj["finish_reason"] and choice["message"]["content"]==obj["text"],
            "unexpected response body")
    if obj["finish_reason"]!="stop":
        require(state=="truncated" and "data" not in obj, "non-terminal response")
        return obj, [], Counter(unfinished=1)
    try:
        data = json.loads(obj["text"])
    except ValueError:
        require(state=="invalid" and "data" not in obj, "unexpected JSON error")
        return obj, [], Counter(json_error=1)
    require(data==obj["data"], "raw JSON differs")
    try:
        r.r.decode(rec["stage"], data)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
        require(state=="invalid" and obj["error"]==str(exc), "unreproducible rejection")
    else:
        require(state=="ok", "successful decode has failed status")
    items, issues = individual(rec["stage"], data)
    if state=="ok":
        require(items==obj["nodes"], "successful nodes altered")
    return obj, items, issues


def anchored(items, proposals, agree):
    matrix = []
    for n in items:
        label = r.canonical(n["label"])
        def allowed(x):
            return label==x["label"] or (label is None and not agree)
        matrix.append([m.overlap(m.coords(n),m.coords(d)) if allowed(d) else 0. for d in proposals])
    links = m.assign(matrix, .50)
    used = set(links.values())
    trace = [dict(visual=items[i]["id"], detector=proposals[j]["id"],
                  iou=matrix[i][j], known=r.canonical(items[i]["label"]) is not None)
             for i,j in sorted(links.items())]
    return dict(status="ok",nodes=[x for j,x in enumerate(proposals) if j in used]), trace


def variants(model, origin, items, completed):
    strict = origin[model]
    valid = dict(status="ok" if completed else strict["status"],
                 nodes=[dict(n,label=r.canonical(n["label"])) for n in items if r.canonical(n["label"])])
    if strict["status"]=="ok":
        require(valid["nodes"]==strict["nodes"], "changed valid prediction")
    out = {model:strict, model+".valid":valid}
    trace = {}
    for d in r.MAIN:
        det = origin[d]
        require(det["status"]=="ok" or (det["status"]=="invalid" and not det["nodes"]),
                "unexpected detector failure "+d)
        k = model+"+"+d
        out[d] = det
        out[k] = origin[k]
        out[k+".backup"] = strict if strict["status"]=="ok" else det
        out[k+".fallback"] = origin[k] if strict["status"]=="ok" else det
        out[k+".valid"] = r.add(valid, det) if completed else det
        for tag in ("position","agreement"):
            part, evidence = anchored(items, det["nodes"], tag=="agreement")
            out[k+"."+tag] = r.add(valid, part if det["status"]=="ok" else det)
            trace[k+"."+tag] = evidence
    return out, trace


def comparisons(arms):
    for model in r.VLM:
        yield "partial", model, model+".valid"
        for d in r.MAIN:
            k = model+"+"+d
            for name, x, y in (
                ("fallback", k, k+".fallback"),
                ("backup", model, k+".backup"),
                ("partial_union", k+".fallback", k+".valid"),
                ("versus_detector", d, k+".valid"),
                ("position", model+".valid", k+".position"),
                ("agreement", model+".valid", k+".agreement"),
                ("gate", k+".valid", k+".position"),
                ("names", k+".position", k+".agreement"),
            ):
                require(x in arms and y in arms, "missing comparison")
                yield name,x,y


def position_rows(gold, positions):
    records = []
    for ident, groups in sorted(positions.items()):
        boxes = [dict(b,label="_") for b in gold[ident]["boxes"]]
        for name, items in groups.items():
            nodes = [dict(x,label="_") for x in items]
            matched,_ = m.matches(boxes, nodes)
            for t, links in matched.items():
                records.append(dict(id=ident,condition=name,iou=f"{t:.2f}",predictions=len(nodes),
                                    boxes=len(boxes),matched=len(links),
                                    complete=int(bool(boxes) and len(links)==len(boxes)),
                                    assignment=m.join(f"{i+1}={items[j]['id']}" for i,(j,_) in sorted(links.items()))))
    groups = defaultdict(list)
    for row in records:
        groups[row["condition"],row["iou"]].append(row)
    rows = []
    for (name, t), vals in groups.items():
        require(len(vals)==len(gold), "position cohort")
        rows.append(dict(condition=name,iou=t,images=len(vals),
                         **{k:sum(x[k] for x in vals) for k in ("predictions","boxes","matched","complete")}))
    return {"positions.tsv":m.encode(rows), "position_images.tsv":m.encode(records)}


def load(blob):
    return [json.loads(x) for x in gzip.decompress(blob).splitlines()]


def tab(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf8")), delimiter="\t"))


def process():
    official = base.replay(True)
    base.store(official, OFFICIAL, False)
    selected = [x for x in load(official["attempts.jsonl.gz"]) if x["selected"] and x["stage"] in r.VLM]
    attempts = {x["task"]:x for x in selected}
    ref = defaultdict(dict)
    for rec in load(official["records.jsonl.gz"]):
        ref[rec["id"]][rec["method"]] = rec
    require(len(ref)==56 and len(selected)==112 and
            set(attempts)=={v+"/"+i for v in r.VLM for i in ref}, "unexpected cohort")
    pred, evidence, audits, positions = {}, [], [], {}
    for ident, origin in sorted(ref.items()):
        pred[ident],positions[ident] = {},{}
        for model in r.VLM:
            rec = attempts[model+"/"+ident]
            obj, items, issues = verify_reply(rec)
            require(rec["outcome"]==origin[model]["status"], "changed source outcome")
            completed = "data" in obj and obj["finish_reason"]=="stop"
            changed, trace = variants(model,origin,items,completed)
            for method, result in changed.items():
                if method in pred[ident]:
                    require(result==pred[ident][method] and method in r.MAIN, "inconsistent control")
                pred[ident][method] = result
            groups = {model+".strict":obj.get("nodes",[]),model+".named":[n for n in items if n["label"].strip()],
                      model+".any":items}
            positions[ident].update(groups)
            audits.append(dict(id=ident,model=model,attempt=rec["attempt"],outcome=rec["outcome"],
                               complete_json=int(completed),reason=obj.get("error",obj["finish_reason"]),
                               seconds=rec["seconds"],finish=obj["finish_reason"],**repetition(obj["text"]),
                               tokens=obj["usage"]["completion_tokens"],original=len(obj.get("data",{}).get("nodes",[])),
                               retained=len(items),named=len(groups[model+".named"]),typed=len(changed[model+".valid"]["nodes"]),
                               **{k:issues[k] for k in "bad_id duplicate bad_string invalid empty outside unfinished json_error".split()}))
            evidence.append(dict(id=ident,model=model,task=rec["task"],attempt=rec["attempt"],
                                 response=obj["response_sha256"],issues=issues,items=items,links=trace,
                                 variants={k:v for k,v in changed.items() if k not in origin}))
    gold = {x["id"]:x for x in base.stream_rows(base.TRUTH)}
    require(sum(len(g["boxes"]) for g in gold.values())==127 and sum(len(g["absent"]) for g in gold.values())==42,
            "unexpected annotations")
    with patch.object(m,"comparisons",comparisons):
        files = m.tables(pred, gold)
    controls = set(r.MAIN) | set(r.VLM) | {v+"+"+d for v in r.VLM for d in r.MAIN}
    for filename in ("summary.tsv","images.tsv","absent.tsv","matches.tsv.gz"):
        def control(data):
            if filename.endswith(".gz"):
                data = gzip.decompress(data)
            return [x for x in tab(data) if x["condition"] in controls]
        require(control(files[filename])==control(official[filename]), "official mismatch "+filename)
    files.update(position_rows(gold, positions))
    files["audit.tsv"] = m.encode(audits)
    files["diagnostics.jsonl.gz"] = base.compress(evidence)
    files["receipt.json"] = packed(dict(protocol=sha(HERE/"PROTOCOL.md"),code=sha(Path(__file__)),
                                        formal=digest(official["receipt.json"]),images=len(ref),sources=len(audits),
                                        arms=len(next(iter(pred.values()))),
                                        files={k:digest(v) for k,v in files.items()}))+b"\n"
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    files = process()
    base.store(files,OUT,args.save)
    print("recovery",digest(files["receipt.json"]))
