"""Sensitivity of the same top-ranked detection to neighboring boxes in the evaluation."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys

import query_score as qs
from query_score import HERE, OUT, DEST, digest, packed, pd, require, sha, search, stable, tsv
import top_only


def examine(views, ranks, judgments, truth):
    references = {c:search.reference(c) for c in search.SETS["all"]}
    lookup = {(cond,cid,g["frame_id"]):g for cond,clips in views.items()
              for cid,seq in clips.items() for g in seq}
    mapping = {}
    for k,g in lookup.items():
        mapping[k] = search.correspondence(g, references[k[1]][k[2]])
    records = []
    for r,j in zip(ranks,judgments,strict=True):
        require(all(r[k] == j[k] for k in ("condition","id","clip","form","level")), "unaligned")
        if "item_1" not in j:
            continue
        cid = r["clip"]
        ident, overlap, item, when = top_only.check_candidate(r, references[cid], truth[r["id"]])
        row = dict(condition=r["condition"],id=r["id"],form=r["form"],level=r["level"],task=j["task"],
                   returned=bool(r["ranked"]),official=j["item_1"], isolated=item,
                   official_when=j["when_1"], isolated_when=when, isolated_id=ident, iou=overlap)
        if r["ranked"]:
            candidate = r["ranked"][0]
            fid, selected = candidate["frame"], candidate["node"]
            key = (r["condition"],cid,fid)
            original = mapping[key].get(selected)
            require(j["candidates"][0]["oid"] == original, "assigned ID mismatch")
            node = lookup[key]["nodes"][selected]
            row.update(frame=fid, node=selected, category=node["category"], observed=node["text"],
                       bbox=node["bbox"], official_id=original)
            if ident is not None and ident != original:
                other = [k for k,v in mapping[key].items() if v == ident]
                require(len(other) == 1, "lost assignment without competing box")
                rival = lookup[key]["nodes"][other[0]]
                f = references[cid][fid]
                target = [v/f["size"][i%2] for i,v in enumerate(f["boxes"][ident])]
                row["competitor"] = dict(**rival, iou=search.iou(rival["bbox"],target))
        records.append(row)
    require(len(records)==15360, "unexpected identity subset")
    return records


def compare(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["condition"],r["form"],r["level"]].append(r)
    table = []
    for (name,form,level), group in sorted(groups.items()):
        require(len(group)==len({x["id"] for x in group})==120, "unpaired")
        table.append(dict(condition=name,form=form,level=level,n=len(group),
                          **{k:sum(v[k] for v in group) for k in
                             ("returned","official","isolated","official_when","isolated_when")},
                          gain=sum(v["isolated"] and not v["official"] for v in group),
                          loss=sum(v["official"] and not v["isolated"] for v in group)))
    return table


def run(save):
    views, ranks = qs.frozen()
    proof = pd.read(OUT/"receipt.json")
    require(proof["rank"] == sha(DEST/"receipt.json") and all(sha(OUT/k) == h for k,h in proof["files"].items()),
            "unverified results")
    judgments = json.loads(gzip.decompress((OUT/"details.json.gz").read_bytes()))
    answers = search.QUERIES/"script_answers.jsonl"
    require(sha(answers) == proof["labels"]["truth"], "different answers")
    truth = {x["query_id"]:x for x in search.stream_rows(answers)}
    data = examine(views, ranks, judgments, truth)
    table = compare(data)
    files = {"head.tsv":tsv(table), "cases.jsonl.gz":gzip.compress(b"".join(packed(v)+b"\n" for v in data),mtime=0)}
    check = dict(cases=len(data), groups=len(table), parent=sha(OUT/"receipt.json"),
                 scripts=[sha(Path(__file__)),sha(Path(top_only.__file__))],files={k:digest(v) for k,v in files.items()})
    files["proof.json"] = packed(check)+b"\n"
    for name, body in files.items():
        stable(OUT/"single"/name, body, save)
    print(len(table), len(data), digest(check))


if __name__=="__main__":
    run("--save" in sys.argv)
