"""Separate stopped and cut-off responses. Use only complete inventory elements, never guessed text."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import score
from score import n, m, order_probe, original, read, require, packed, digest, sha
from recovery import evaluate as recovery

OUT = HERE/"reports"
ARMS = ("unique","valid","prefix")


def extract(model, state, text, strict):
    keys, arrays = order_probe.prefix(text)
    require(keys.count("nodes") <= 1, "ambiguous node array")
    elements = arrays.get("nodes",[])
    if state != "truncated":
        require(state in ("ok","invalid") and elements == json.loads(text)["nodes"], "incomplete parser")
    items, issues = recovery.individual(model, dict(nodes=elements))
    typed = [dict(x,label=n.parent.canonical(x["label"])) for x in items if n.parent.canonical(x["label"])]
    if state=="ok":
        require(typed==strict["nodes"], "single node decoder drift")
    else:
        require(not strict["nodes"], "baseline used failure")
    unique = {}
    counts = Counter()
    for item in typed:
        key = (item["label"],tuple(item["bbox"]))
        unique.setdefault(key,item)
        counts[key] += 1
    data = dict(complete_nodes=len(elements),valid_boxes=len(items),typed=len(typed),unique=len(unique),
                repeated=len(typed)-len(unique),peak=max(counts.values(),default=0),
                invalid=issues["invalid"],duplicate_id=issues["duplicate"],
                blank=issues["empty"],other=issues["outside"])
    out = {}
    for method in ARMS:
        allowed = (state=="ok" or method=="prefix" or (method=="valid" and state!="truncated"))
        kept = list(unique.values()) if allowed else []
        out[method] = dict(status="ok" if allowed and (state=="ok" or kept) else state,nodes=kept)
    return data, out


def comparisons(arms):
    for model in "QG":
        for name in ("original", *n.ARMS):
            k = model+"-"+name
            for extra in (False,True):
                prev = k+".fallback" if extra else k
                for variant in ARMS:
                    key = k+"."+variant+(".D" if extra else "")
                    require(key in arms and prev in arms, "missing comparison")
                    yield variant+("_union" if extra else ""), prev, key
                    prev = key
                if extra:
                    yield "detector", n.DINO, prev


def audit_inputs():
    receipt = read(score.OUT/"receipt.json")
    parent = read(score.PARENT/"receipt.json")
    require(sha(score.PARENT/"receipt.json")==receipt["parent"] and
            sha(original.TRUTH)==parent["truth"] and sha(Path(m.__file__))==receipt["matching"]==parent["alignment"]
            and sha(Path(score.__file__))==receipt["code"] and sha(Path(order_probe.__file__))==receipt["probe"],
            "unverified protocol")
    for r,d in ((receipt, score.OUT), (parent,score.PARENT)):
        require(all(sha(d/k)==v for k,v in r["files"].items()), "changed table")
    rows = score.records((score.OUT/"responses.jsonl.gz").read_bytes())
    base = {(v["id"],v["method"]):v for v in score.records((score.PARENT/"records.jsonl.gz").read_bytes())}
    pred, _ = score.assemble(rows,base)
    gold = {v["id"]:v for v in original.stream_rows(original.TRUTH)}
    names = [f"{model}-{arm}" for model in "QG" for arm in ("original",*n.ARMS)]
    require(len(rows)==448 and len(gold)==56 and
            {(r["id"],r["condition"]) for r in rows}=={(i,k) for i in gold for k in names}, "wrong cohort")
    return rows,pred,gold


def raw(row):
    root = n.parent.FOLDER if row["arm"]=="original" else n.FOLDER
    folder = root/"raw"/row["attempt"][:2]/row["attempt"]
    require(row["run"]==root.name and root/row["source_ref"]==folder/"output.json", "wrong raw path")
    out = read(folder/"output.json")
    obj = out["result"]
    reply = (folder/"response.bin").read_bytes()
    message = json.loads(reply)["choices"][0]
    require(sha(folder/"response.bin")==row["response_sha256"]==obj["response_sha256"] and
            message["finish_reason"]==row["finish_reason"] and row["outcome"]==out["outcome"] and
            message["message"]["content"]==obj["text"] and row["tokens"]==obj["usage"]["completion_tokens"],
            "changed response")
    if row["arm"]!="original":
        require(sha(folder/"wire.bin")==row["transport"]["wire_sha256"], "changed wire")
    return obj["text"]


def process():
    rows, pred, gold = audit_inputs()
    baseline = list(next(iter(pred.values())))
    observations, decoded, lookup = [], [], {}
    for r in rows:
        i,k = r["id"],r["condition"]
        text = raw(r)
        detail, methods = extract(r["model"],r["outcome"],text,pred[i][k])
        info = dict(id=i,condition=k,outcome=r["outcome"],attempt=r["attempt"],tokens=r["tokens"],
                    seconds=r["seconds"],text_hash=digest(text.encode()),**detail)
        observations.append(info)
        lookup[k,i] = info
        for key, v in methods.items():
            dst = k+"."+key
            det = pred[i][n.DINO]
            pred[i][dst] = v
            pred[i][dst+".D"] = n.parent.add(v,det) if v["status"]=="ok" else det
        decoded.append(dict(id=i,condition=k,attempt=r["attempt"],methods=methods))
    require(all(len(v)==73 for v in pred.values()), "variant coverage")
    equality = []
    for model in "QG":
        for i in sorted(gold):
            a,b = (lookup[model+"-"+name,i] for name in ("list","enum"))
            x,y = (read(n.FOLDER/"raw"/aid[:2]/aid/"input.json") for aid in (a["attempt"],b["attempt"]))
            require(x["prompt"]==y["prompt"] and x["image_sha256"]==y["image_sha256"] and
                    x["settings"]==y["settings"] and x["transport"]["wire_sha256"]!=y["transport"]["wire_sha256"],
                    "schema check")
            equality.append(dict(model=model,id=i,list_attempt=a["attempt"],enum_attempt=b["attempt"],
                                 list_state=a["outcome"],enum_state=b["outcome"],
                                 same_text=int(a["text_hash"]==b["text_hash"]),
                                 same_nodes=int(pred[i][model+"-list"]==pred[i][model+"-enum"])))
    totals = defaultdict(Counter)
    for v in observations:
        bucket = totals[v["condition"],v["outcome"]]
        bucket.update({k:v[k] for k in ("tokens","seconds","complete_nodes","valid_boxes","typed","unique",
                                      "repeated","duplicate_id","invalid","blank","other")})
        bucket.update(images=1,any_unique=int(bool(v["unique"])),with_repeat=int(v["peak"]>1))
    health = [dict(condition=k,outcome=state,**total) for (k,state),total in sorted(totals.items())]
    with patch.object(m,"comparisons",comparisons):
        files = m.tables(pred,gold)
    for file in ("summary.tsv","images.tsv"):
        names = {k:k for k in baseline}
        before = dict(score.subset((score.OUT/file).read_bytes(),names))
        after = dict(score.subset(files[file],names))
        require(before==after and len(before)==25*3*(3 if file=="summary.tsv" else 56), "control drift")
    files.update({"generation.tsv":m.encode(health), "repetitions.tsv":m.encode(observations),
                  "schema_pairs.tsv":m.encode(equality), "decoded.jsonl.gz":original.compress(decoded)})
    files["receipt.json"] = packed(dict(code=sha(Path(__file__)),prior=sha(score.OUT/"receipt.json"),
        protocol=sha(HERE/"PROTOCOL.md"),individual=sha(Path(recovery.__file__)),responses=len(rows),
        photos=len(pred),conditions=73,files={k:digest(v) for k,v in files.items()}))+b"\n"
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    files = process()
    original.store(files,OUT,parser.parse_args().save)
    print("repetitions",digest(files["receipt.json"]))
