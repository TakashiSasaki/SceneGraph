"""Replay independent pair calls after preselecting their IDs. Never resample a reply."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sample_pairs as plan
from sample_pairs import (HERE, S, SOURCE, PATH, METHODS, VARIANTS, stream_rows, require, sha, save_or_check,
                          digest, packed, metric, unpack, as_tsv)
from compare import refs

OUT = HERE/"reports"
FIELDS = ("ok nodes box typed refs_typed both hits reverse multiple cyclic where found found3 guide first full "
          "needs_review wrong_chain lists listed count_ok members_ok claims").split()


def records():
    proof = json.loads((SOURCE/"effects/proof.json").read_bytes())
    require(sha(PATH/"receipt.json")==proof["source"] and
            all(sha(SOURCE/"effects"/k)==v for k,v in proof["files"].items()),"changed value audit")
    values = {x["id"]:x for x in unpack(SOURCE/"effects/values.jsonl.gz") if x["stage"]=="P"}
    meta = {x["id"]:x for x in unpack(PATH/"calls.jsonl.gz") if x["stage"]=="P"}
    require(values.keys()==meta.keys() and len(values)==4778, "pair requests")
    calls = {}
    for index,(variant,folder) in enumerate(zip(VARIANTS,("transfer-v1","subject-v1"),strict=True)):
        journal = list(stream_rows(S/".local/runs"/folder/"attempts.jsonl"))
        if variant=="original":
            require(journal==unpack(S/"reports/transfer/attempts.jsonl.gz"), "original attempts")
        ends = [r for r in journal if r["task_id"] in meta and r["event"]=="end"]
        require(len(ends)==len({r["task_id"] for r in ends})==4778, "missing or retried")
        for r in ends:
            k = r["task_id"]
            x, a = values[k], meta[k]
            require(x["attempts"][index]==r["attempt_id"] and x["model"]==a["model"]
                    and x["image"]==a["unit"] and r["outcome"]==a["outcome"]=="ok"
                    and x["wire"]==a["wire"] and x["attempts"]==[a["parent"],a["attempt"]]
                    and (index==0 or r["duration_s"]==a["seconds"]), "call drift")
            calls[variant,k] = r["duration_s"]
    return values,calls


def selection(cells,entry,trace,values):
    nodes = entry["graph"]["nodes"]
    idx = {n["id"]:j for j,n in enumerate(nodes)}
    require([n["id"] for n in nodes]==trace["nodes"] and [n["bbox"] for n in nodes]==trace["boxes"],
            "selection drift")
    by_pair = {}
    for k in entry["dependencies"]:
        v = values[k]
        require(v["model"]==cells["model"] and v["image"]==cells["image"] and
                set(v["mapping"])=={"A","B"},"foreign call")
        a,b = sorted(idx[name] for name in v["mapping"].values())
        require(a<b and (a,b) not in by_pair,"duplicated or self request")
        by_pair[a,b] = k
    require(set(by_pair)==set(trace["selected"]["all"]),"missing pair response")
    for x in entry["graph"]["edges"]:
        a,b = sorted((idx[x["subject_id"]],idx[x["object_id"]]))
        key = by_pair[a,b]
        v = values[key]
        order = {name:ab for ab,name in v["mapping"].items()}
        original = cells["variant"]=="original"
        triple = [order[x["subject_id"]],x["predicate"],order[x["object_id"]]]
        require(x["via"]==key and (triple[::-1] if original else triple) in v["before" if original else "after"],
                "unsupported edge")
    return by_pair


def assess(cell,g,kept,ref,questions,old):
    result = dict(g,edges=[e for e in g["edges"] if e["via"] in kept])
    row = metric.score(result,ref,questions)
    if cell["method"]=="all":
        require(packed(old)==packed(row) and result==g,"baseline changed")
    require([(n["id"],n["typed"],n["matched"]) for n in row["objects"]]==
            [(n["id"],n["typed"],n["matched"]) for n in old["objects"]], "different assignment")
    typed = {r["id"]:r["typed"] for r in old["objects"]}
    offered = {frozenset(k) for k in kept.values()}
    available, missing, hit, lost = [], [], [], []
    for n,x in zip(old["objects"],row["objects"],strict=True):
        if not n.get("both"):
            continue
        present = frozenset((n["typed"],typed[n["target"]])) in offered
        require(x["hit"]==(n["hit"] and present) and x["reverse"]==(n["reverse"] and present),
                "pair mismatch")
        (available if present else missing).append(n["id"])
        if n["hit"]:
            (hit if present else lost).append(n["id"])
    counts = {k:row["counts"].get(k,0) for k in FIELDS}
    require(counts["both"]==len(available)+len(missing) and counts["hits"]==len(hit) and
            len(hit)+len(lost)==old["counts"].get("hits",0), "link accounting")
    counts.update(offered=len(available), pruned=len(missing), lost_hit=len(lost), kept_edges=len(result["edges"]))
    for k in ("full","wrong_chain","needs_review","members_ok","count_ok"):
        change = counts[k]-old["counts"].get(k,0)
        counts[k+"_gain"],counts[k+"_loss"] = int(change>0),int(change<0)
    return counts,dict(available=available,missing=missing,hit=hit,lost=lost,output=digest(result),
                       answers=row["answers"])


def summarize(rows,calls):
    totals, bins, unique = defaultdict(Counter),defaultdict(Counter),defaultdict(set)
    for x in rows:
        base = x["condition"],x["variant"],x["method"],x["medium"]
        for group in (totals[base], bins[x["variant"],x["method"],x["medium"],x["size"]]):
            group.update(x["counts"])
            group.update(images=1,pairs=x["pairs"],seconds=x["seconds"])
        unique[x["variant"],x["method"]].update(x["calls"])
    def report(entries,names):
        result = []
        for group,counts in sorted(entries.items()):
            res = dict(zip(names,group,strict=True))
            counts = dict(counts,seconds=round(counts["seconds"],4))
            result.append(dict(**res,**counts))
        return result
    conditions = report(totals,("condition","variant","method","medium"))
    require(len(conditions)==256 and all(x["images"]==(16 if x["medium"]=="real" else 8)
            for x in conditions),"denominators")
    size = report(bins,("variant","method","medium","size"))
    budget = []
    for v in VARIANTS:
        total = unique[v,"all"]
        require(len(total)==4778,"missing global requests")
        for k in METHODS:
            chosen = unique[v,k]
            require(chosen<=total and chosen==unique[VARIANTS[0],k],"unpaired selection")
            def seconds(ids):
                return round(sum(calls[v,key] for key in sorted(ids)),4)
            budget.append(dict(variant=v,method=k,requests=len(chosen),avoided=len(total-chosen),
                               seconds=seconds(chosen),avoided_seconds=seconds(total-chosen)))
    return conditions,size,budget


def run(save):
    cells,traces,lookup = plan.plan()
    values,calls = records()
    references,questions = refs()
    old = {(r["condition"],r["id"],r["variant"]):{k:v for k,v in r.items() if k!="variant"}
           for r in unpack(PATH/"details.jsonl.gz")}
    photo = defaultdict(list)
    for q in questions:
        photo[q["image"]].append(q)
    pairs, rows = {}, []
    for cell in cells:
        i,cond,v,m = (cell[k] for k in ("image","condition","variant","method"))
        key = cond,i,v
        entry = lookup[key]
        g = entry["graph"]
        trace = traces[cell["source"]]
        if key not in pairs:
            pairs[key] = selection(cell,entry,trace,values)
        picked = [pairs[key][pair] for pair in trace["selected"][m]]
        kept = {tid:tuple(values[tid]["mapping"].values()) for tid in picked}
        require(len(kept)==cell["pairs"] and g["image"]==cell["sha256"],"changed selection")
        stats, proof = assess(cell,g,kept,references[i],photo[i],old[key])
        n = len(g["nodes"])
        size = "failed" if g["outcome"]!="ok" else "zero" if n==0 else "1-20" if n<=20 else "21+"
        rows.append(dict(**cell,**proof,medium=references[i]["medium"],size=size,scene=references[i]["scene"],
                         status=g["outcome"],calls=picked,seconds=sum(calls[v,t] for t in picked),counts=stats))
    main,sizes,budget = summarize(rows,calls)
    files = {"summary.tsv":as_tsv(main),"size.tsv":as_tsv(sizes),"budget.tsv":as_tsv(budget),
             "photos.jsonl.gz":gzip.compress(b"".join(packed(x)+b"\n" for x in rows),mtime=0)}
    proof = dict(cases=len(rows),cells=len(main),pair_requests=len(values),source=sha(HERE/"proof.json"),
                 raw=sha(SOURCE/"effects/proof.json"),code=sha(Path(__file__)),
                 hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(proof)+b"\n"
    for name,data in files.items():
        save_or_check(OUT/name,data,save)
    print(len(rows),len(main),len(values),digest(proof))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.save)
