"""Replay the two order controls against the same additional public annotations as dev40."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP, ROOT = HERE.parent, HERE.parents[2]
sys.path.insert(0, str(EXP))
import known_relations as kr
import known_overlap as overlap
from known_relations import check, digest, packed, read, sha, stream_rows, table

VIEWS = ("first", "selected")
SIZES = {"main":1200, "dino":160, "relay":400, "crop":160}


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def index(items, keys):
    mapping = {}
    for r in items:
        key = tuple(r[k] for k in keys)
        check(key not in mapping, "duplicate row "+str(key))
        mapping[key] = r
    return mapping


def controls(phase):
    if phase == "crop":
        src = EXP/"crop_order"
        out = src/"reports"
        info = read(out/"source.json")
        cfg = read(src/"registration.json")
        check(all(sha((src if k in ("run.py","PROTOCOL.md") else EXP)/k) == v
                  for k,v in cfg["files"].items()), "crop code changed")
        folder = ROOT/".local/crop-order-v1/inference"
        check(info["config"] == sha(src/"registration.json") and info["score_code"] == sha(src/"results.py")
              and info["annotations"] == sha(kr.SELECTION)
              and info["tasks_sha256"] == sha(folder/"tasks.jsonl")
              and info["attempts_sha256"] == sha(folder/"attempts.jsonl"), "different crop inputs")
        fields = ("model","method","id","view")
        xs = index(rows(out/"images.tsv"), fields)
        gs = index(stream_rows(out/"graphs.jsonl"), fields)
        expected = {(r["condition"],r["id"],view) for r in cfg["cells"] for view in VIEWS}
        check(xs.keys() == gs.keys() and len(xs) == len(expected) == 2*SIZES[phase], "crop sample")
        for key,g in gs.items():
            model,method,i,view = key
            code = f"H05-{model}-{method}-recrop"
            check((code,i,view) in expected, "unregistered cell")
            x = xs[key]
            expected_score = {k:int(x["fixed_"+k]) for k in ("both","hit","reverse","edges")}
            yield code,"fixed",i,view,None,g["edges"],expected_score
    else:
        src = EXP/"field_order"
        base = ROOT/".local/field-order-v1"/phase
        out = src/"reports"/phase
        info = read(out/"summary.json")
        cfg = read(src/"registration.json")
        check(all(sha(EXP/k)==v for k,v in cfg["code"].items()), "order code changed")
        check(info["registration"] == digest(cfg) and info["phase"] == phase and
              info["graph_sha256"] == sha(base/"graphs.jsonl") and
              info["index_sha256"] == sha(base/"index.json") and
              info["changes_sha256"] == sha(out/"changes.tsv") and
              cfg["ledger"] == sha(src/"cells.tsv"), "different order inputs")
        keys = ("condition","variant","image")
        expected = index((r for r in rows(src/"cells.tsv") if r["phase"] == phase), keys)
        current = index(stream_rows(base/"graphs.jsonl"), keys)
        check(current.keys() == expected.keys() and len(current) == SIZES[phase], "order sample")
        for (code,arm,i),rec in current.items():
            for view in VIEWS:
                g = rec[view]["graph"]
                score = rec[view]["score"]
                check(score["id"] == i, "wrong photo")
                if g is None:
                    check(score["state"]=="upstream_failed", "unexplained missing graph")
                ns = g["nodes"] if g is not None else (None if score["n"] else [])
                es = g["edges"] if g is not None else []
                yield code,arm,i,view,ns,es,dict(score, edges=score["e"])


def metrics(items, ns, es, absence, expected):
    selected, sums, _, conflicts = kr.measure(items,ns,es,absence)
    check(all(expected[k]==v for k,v in selected.items()) and expected["edges"] == len(es)
          and expected.get("n",len(ns)) == len(ns), "primary score mismatch")
    possible = overlap.candidates(items,ns,es)
    result = {}
    for cut in overlap.CUTS:
        reduced,_ = overlap.collapse(items,cut)
        values,matches,strict = overlap.stats(reduced,possible)
        values.update(edges=len(es),nonempty=int(bool(es)),primary=sums["selected"],
                      absent=sums["edges_touching_absent"])
        result[cut] = dict(values=values,matched=matches,forward=strict,
                           conflicts=[[list(k),v] for k,v in sorted(conflicts.items())])
    return result


def compare(a,b):
    check(a["annotated"]==b["annotated"] and a.keys()==b.keys(), "different references")
    result = dict(images=1,annotated=a["annotated"])
    for k in a:
        if k=="annotated":
            continue
        result["before_"+k] = a[k]
        result["after_"+k] = b[k]
    for k in ("matched","unidirectional"):
        delta=b[k]-a[k]
        result[k+"_more"]=max(delta,0)
        result[k+"_less"]=max(-delta,0)
        result[k+"_better_images"]=int(delta>0)
        result[k+"_worse_images"]=int(delta<0)
    return result

def compute(phase):
    saved=read(kr.OUT/"inputs.json")
    check(all(sha(ROOT/f)==v for f,v in saved.items()), "changed annotation inputs")
    receipt=read(kr.OUT/"grouping.json")
    check(receipt["inputs"]==sha(kr.OUT/"inputs.json") and receipt["code"]==sha(Path(overlap.__file__))
          and receipt["outputs"][0]==sha(kr.OUT/"overlap.tsv"), "changed baseline")
    before=index(rows(kr.OUT/"overlap.tsv"), ("condition","iou_percent"))
    specs=read(kr.BASE),read(kr.EXTRA)
    scores={}
    for j,d in enumerate(specs):
        for code, xs in d["selected"]["rows"].items():
            if j and not code.startswith("H05-"):
                continue
            check(xs == d["first"]["rows"][code], "different baseline attempts")
            scores[code]={r["id"]:dict(r,edges=r["e"]) for r in xs}
    source=kr.Graphs(*specs)
    facts,absent=kr.facts()
    check(len(facts)==40, "cohort")
    totals=defaultdict(Counter)
    proofs=[]
    cache={}
    for code,arm,i,view,nodes,edges,expected in controls(phase):
        neg={k for img,k in absent if img==i}
        if (code,i) not in cache:
            x=scores[code][i]
            _,ns,es=source.get(code,i,x.get("pool"))
            cache[code,i]=(ns,metrics(facts[i],ns,es,neg,x))
        previous,base=cache[code,i]
        if nodes is None:
            nodes=previous
        actual=metrics(facts[i],nodes,edges,neg,expected)
        for cut in overlap.CUTS:
            diff=compare(base[cut]["values"],actual[cut]["values"])
            totals[code,arm,view,cut].update(diff)
        proofs.append(dict(condition=code,arm=arm,image=i,view=view,baseline=base[90],changed=actual[90]))
    summary=[]
    for (code,arm,view,cut),counts in sorted(totals.items()):
        stamp=before[code,str(cut)]
        check(counts["images"]==40 and counts["annotated"]==int(stamp["annotated"]), "wrong sample")
        for k,v in stamp.items():
            if k not in ("images","condition","iou_percent","annotated"):
                check(counts["before_"+k]==int(v), "baseline mismatch "+code+" "+k)
        summary.append(dict(condition=code,variant=arm,view=view,group_iou=cut,**counts))
    check(len(proofs)==SIZES[phase]*2 and len(summary)*40==len(proofs)*len(overlap.CUTS), "incomplete")
    src = EXP/("crop_order" if phase=="crop" else "field_order")
    files = [kr.OUT/"grouping.json",src/"registration.json",src/"results.py",Path(__file__)]
    if phase=="crop":
        files.extend(src/"reports"/k for k in ("source.json","graphs.jsonl","images.tsv"))
    else:
        files.append(src/"reports"/phase/"summary.json")
    sizes={str(c):next(r["annotated"] for r in summary if r["group_iou"]==c) for c in overlap.CUTS}
    data={"summary.tsv":table(summary),
          "by_image.jsonl.gz":gzip.compress(b"".join(packed(x)+b"\n" for x in proofs),mtime=0)}
    result=dict(phase=phase,images=len(facts),paired_rows=len(proofs),annotations=sizes,
                sources={f.relative_to(ROOT).as_posix():sha(f) for f in files},
                results={k:digest(blob) for k,blob in data.items()})
    data["receipt.json"]=packed(result)+b"\n"
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=SIZES)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    dest=HERE/"reports"/args.phase
    for name,blob in compute(args.phase).items():
        path=dest/name
        if args.save and not path.exists():
            dest.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:
                f.write(blob)
        check(path.read_bytes()==blob, "archive mismatch "+name)
        print(args.phase,name,digest(blob))
