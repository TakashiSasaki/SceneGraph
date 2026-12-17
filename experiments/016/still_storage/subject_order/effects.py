"""Follow the same 016 pair from the emitted A/B values to the chosen parent."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import score as prior
from infer import (HERE, RUN, SOURCE, TICKETS, CONFIG, ROOT, records, require, read, sha, digest, packed,
                   save_or_check, compact)
from metric import PARENTS, parents_of
sys.path.insert(0, str(ROOT/"experiments/015/order_check"))
import value_order as vo

DEST = HERE/"effects"
REPORTS = prior.REPORTS


def order_and_mapping(t, c):
    """Check actual replies, including empty and multi-edge outputs, before deduplication."""
    require(t["id"] == c["id"] and t["attempt"] == c["parent"] and
            t["wire_sha256"] == c["wire"] and t["mapping"] == c["mapping"], "request mismatch")
    old, new = t["attempt"], c["attempt"]
    x, y = SOURCE/"raw"/old[:2]/old, RUN/"raw"/new[:2]/new
    require(y.relative_to(RUN).as_posix() == c["folder"] and sha(x/"output.json") == t["parent"],
            "wrong raw path")
    b = read(y/"input.json")
    require(digest(b) == t["request"] and digest(b["coordinates"]) == c["mapping"], "mapping drift")
    old_result = read(x/"output.json")["result"]
    texts, hashes = [], []
    for folder, reference, obj in ((x, old_result["response_sha256"], c["parent_generated"]),
                                   (y, c["response"], c["generated"])):
        body = (folder/"response.bin").read_bytes()
        require(digest(body) == reference, "response mismatch")
        hashes.append(reference)
        choice = json.loads(body)["choices"][0]
        if obj is None:
            require(folder == y and c["outcome"] != "ok", "unexplained missing response")
            texts.append(None)
        else:
            content = choice["message"]["content"]
            require(choice["finish_reason"] == "stop" and digest(json.loads(content)) == obj,
                    "changed generated data")
            texts.append(content)
    mapping = b["coordinates"]["display"]
    require(len(mapping) == len(set(mapping.values())), "non-bijective mapping")
    row = dict(id=t["id"], model=t["model"], stage=t["stage"], image=t["unit"], wire=c["wire"],
               attempts=[old,new], mapping=mapping, response=hashes, outcome=c["outcome"])
    if t["stage"] == "P":
        before = vo.unpack(texts[0], vo.PREVIOUS)
        after = vo.unpack(texts[1], vo.CURRENT) if texts[1] is not None else None
        require(set(mapping) == {"A","B"}, "non-pair")
        change = vo.compare(before,after) if after is not None else "failed"
        row.update(change=change, before=before, after=after,
                   one=bool(after is not None and len(before)==len(after)==1))
    else:
        require(t["stage"] == "F", "unexpected stage")
        row.update(change="whole", one=False)
    emitted = []
    for text in texts:
        result = {}
        if text is not None:
            for i,e in enumerate(json.loads(text)["edges"]):
                key = (mapping.get(e["subject_id"]),e["predicate"],mapping.get(e["object_id"]))
                result.setdefault(key,i)
        emitted.append(result)
    return row, emitted


def frequencies(rows):
    result = []
    for m in "QG":
        pairs = [x for x in rows if x["model"]==m and x["stage"]=="P"]
        wire = defaultdict(list)
        for x in pairs:
            wire[x["wire"]].append(x)
        for kind, groups in (("request",[[x] for x in pairs]), ("input",list(wire.values()))):
            for scope in ("all","one"):
                counts = Counter()
                for group in groups:
                    if scope=="one" and not all(x["one"] for x in group):
                        continue
                    values = {x["change"] for x in group}
                    counts[next(iter(values)) if len(values)==1 else "mixed"] += 1
                result.append(dict(model=m, unit=kind, scope=scope, total=sum(counts.values()), **counts))
    return result


def link_status(edges, a, p, b):
    options = parents_of(edges, {"left_of"} if p=="left_of" else PARENTS)
    direct, backward = (a,p,b) in edges, (b,p,a) in edges
    state = "both" if direct and backward else "forward" if direct else "reverse" if backward else "none"
    return dict(state=state, choices=len(options[a]), unique=int(direct and len(options[a])==1),
                strict=int(direct and len(options[a])==1 and not backward))


def paths(rows, graphs, calls, raw):
    decisions = defaultdict(list)
    for s, wrapper in zip(rows, graphs, strict=True):
        variant, graph = s["variant"], wrapper["graph"]
        require(variant == wrapper["variant"] and s["source"] == digest(graph), "graph pairing")
        ident = (s["id"], s["condition"])
        require(ident == (graph["id"], graph["condition"]), "different photo or condition")
        selected = {}
        for e in graph["edges"]:
            u, p, v, via = e["subject_id"], e["predicate"], e["object_id"], e["via"]
            require(via in wrapper["dependencies"] and calls[via]["image"] == s["id"], "cross-image")
            original = (v,p,u) if variant=="reverse" else (u,p,v)
            j = raw[via][int(variant=="subject")].get(original)
            require(j is not None, "edge missing from raw response")
            selected[u,p,v] = (via,j)
        typed = {r["id"]:r["typed"] for r in s["objects"]}
        for r in s["objects"]:
            if not r.get("both"):
                continue
            a, p, b = typed[r["id"]], r["predicate"], typed[r["target"]]
            st = link_status(selected, a,p,b)
            require(r["hit"] == ((a,p,b) in selected) and r["reverse"] == ((b,p,a) in selected),
                    "direction drift")
            links = []
            for key in ((a,p,b),(b,p,a)):
                if key in selected:
                    via, j = selected[key]
                    links.append(dict(id=via, index=j, direction="forward" if key[0]==a else "reverse",
                                      change=calls[via]["change"]))
            decisions[(*ident,r["id"])].append(dict(variant=variant, medium=s["medium"], child=a,
                   parent=b, predicate=p, target=r["target"], evidence=links, **st))
    table = []
    for (image,condition,child), results in sorted(decisions.items()):
        each = {r["variant"]:r for r in results}
        require(set(each) in ({"original","reverse","subject"},{"original","reverse"}) and
                len(each) == len(results) and
                len({(r["child"],r["predicate"],r["parent"],r["target"]) for r in results})==1,
                "different assignment")
        t = each["original"]
        row = dict(image=image, medium=t["medium"], condition=condition, child=child, parent=t["target"],
                   predicate=t["predicate"], source_id=t["child"], destination_id=t["parent"])
        for v in ("original","reverse","subject"):
            values = each.get(v,dict(state="failed", unique=0, strict=0, choices=0, evidence=[]))
            row.update({v+"_"+k:values[k] for k in ("state","choices","unique","strict")})
            row[v+"_refs"] = "|".join(x["direction"]+"@"+x["id"]+"#"+str(x["index"])+":"+x["change"]
                                         for x in values["evidence"]) or "-"
        table.append(row)
    require(len(table)==sum(r["counts"].get("both",0) for r in rows if r["variant"]=="original"),
            "incomplete link table")
    return table


def examine():
    seal = read(REPORTS/"receipt.json")
    require(seal["code"]==sha(Path(prior.__file__)) and seal["plan"]==sha(CONFIG)
            and sha(TICKETS)==read(CONFIG)["requests"] and
            all(sha(REPORTS/k)==v for k,v in seal["files"].items()), "different parent report")
    proof = records(REPORTS/"calls.jsonl.gz")
    tickets = records(TICKETS)
    by_id, raw = {}, {}
    for t,c in zip(tickets,proof,strict=True):
        by_id[t["id"]], raw[t["id"]] = order_and_mapping(t,c)
    require(len(tickets)==len(by_id)==4829 and
            Counter(x["model"]+x["stage"] for x in by_id.values())==prior.n.EXPECTED, "calls")
    rows, graphs = (records(REPORTS/(k+".jsonl.gz")) for k in ("details","graphs"))
    require(len(rows)==len(graphs)==864, "graph population")
    table = paths(rows,graphs,by_id,raw)
    summary = frequencies(list(by_id.values()))
    files = {"values.jsonl.gz":compact(by_id.values()),"frequencies.tsv":prior.as_tsv(summary),
             "links.tsv":prior.as_tsv(table)}
    proof = dict(source=sha(REPORTS/"receipt.json"), code=sha(Path(__file__)), compare=sha(Path(vo.__file__)),
                 calls=len(by_id), links=len(table), files={k:digest(v) for k,v in files.items()})
    return dict(files, **{"proof.json":packed(proof)+b"\n"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for name,data in examine().items():
        save_or_check(DEST/name,data,args.save)
        print(name,digest(data))
