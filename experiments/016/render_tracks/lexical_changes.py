"""Audit which Japanese Top-1 changes come from a moved rank vs changed reference assignment."""
from collections import Counter, defaultdict
import argparse
import csv
import gzip
import io
import json

from lexical_rank import p, search, digest, sha, packed, read, require

CONTRASTS = (("R2-D","R2-low"), ("R2-D","box30-phrase25"), ("R2-D","box30-text35"),
             ("R2-low","box20-phrase25"), ("box30-phrase25","box20-phrase25"),
             ("box30-text35","box30-phrase25"))


def signature(row):
    """A renumbered local ID does not change an otherwise identical result."""
    return row["frame"],row["path"][-1]["label"],tuple(row["bbox"]),row["score"]


def cause(good, missed):
    if not missed:
        return "candidate_vs_empty",None
    rank = next((i for i,x in enumerate(missed,1) if signature(x)==signature(good)),None)
    if rank == 1:
        return "same_head_reassigned",rank
    return ("different_head" if rank else "absent_from_other_list"),rank


def evidence(good, bad, scenes, references, records):
    accepted, a = good
    missed, b = bad
    winner = accepted["ranked"][0]
    fid = winner["frame"]
    oid = a["candidates"][0]["oid"]
    name, rank = cause(winner,missed["ranked"])
    other = missed["ranked"][0] if missed["ranked"] else {}
    saved = b["candidates"][rank-1] if rank else {}
    changed = bool(rank and saved["oid"] != oid)
    if name=="same_head_reassigned":
        require(changed, "unchanged assignment and identical winning candidate")
    if name=="different_head" and changed:
        name="different_head_and_reassigned"
    detail = dict(cause=name,matched_condition=accepted["condition"],matched_frame=fid,
                  matched_node=winner["node"],matched_score=winner["score"], physical=oid,
                  other_top_frame=other.get("frame"),other_top_node=other.get("node"),other_top_score=other.get("score"),
                  same_box_rank=rank, same_box_assigned=saved.get("oid"),
                  competing_node=None,competing_score=None,competing_label=None,winning_iou=None,competing_iou=None)
    if changed:
        clip = accepted["clip"]
        scene = scenes[missed["condition"],fid]
        ref = references[clip][fid]
        mapping = search.correspondence(scene,ref)
        competing = next((k for k,v in mapping.items() if v==oid),None)
        require(competing is not None,"assignment changed without competing match")
        node = scene["nodes"][competing]
        box = [v/ref["size"][i%2] for i,v in enumerate(ref["boxes"][oid])]
        detail.update(competing_node=competing,competing_score=node["score"],competing_label=node["label"],
                      winning_iou=search.iou(winner["bbox"],box),competing_iou=search.iou(node["bbox"],box))
    records.append(detail)
    return detail


def analyze(root):
    seal,report = read(root/"frozen.json"),read(root/"summary.json")
    require(report["seal"]==sha(root/"frozen.json") and
            all(sha(root/k)==v for k,v in {**seal["files"],**report["artifacts"]}.items()),"different evidence")
    def load(k):
        return json.loads(gzip.decompress((root/(k+".json.gz")).read_bytes()))
    rankings,graded = load("ranks"),load("search")
    scenes = {(c,s["frame_id"]):s for c,d in load("scenes").items() for rows in d.values() for s in rows}
    references = {clip:search.reference(clip) for clip in search.SETS["all"]}
    require(report["reference"]==digest(references), "different geometry")
    cases = defaultdict(dict)
    hints = defaultdict(Counter)
    for r,a in zip(rankings,graded,strict=True):
        require(all(a[k]==r[k] for k in ("id","condition","form","level","clip")), "mispaired record")
        if a["level"] != 4 or "item_1" not in a:
            continue
        c,f,i = a["condition"],a["form"],a["id"]
        cases[c,f][i] = r,a
        h = hints[c+"/"+f]
        h["total"] += 1
        if r["parsed"]["code"]:
            h["parsed_code"] += 1
            h["code_candidate"] += bool(r["ranked"])
    records, counts = [],defaultdict(Counter)
    for left,right in CONTRASTS:
        for form in ("queries","paraphrases"):
            x,y = cases[left,form],cases[right,form]
            require(x.keys()==y.keys() and len(x)==120, "wrong denominator")
            for ident in sorted(x):
                a,b = x[ident],y[ident]
                if a[1]["item_1"] == b[1]["item_1"]:
                    continue
                gain = b[1]["item_1"]
                detail = evidence(b if gain else a,a if gain else b,scenes,references,records)
                direction = "gain" if gain else "loss"
                detail.update(base=left,other=right,form=form,query=ident,direction=direction)
                counts[left+"_to_"+right+"/"+form+"/"+direction][detail["cause"]] += 1
    header = ["base","other","form","query","direction"] + [k for k in records[0]
                                                   if k not in ("base","other","form","query","direction")]
    text = io.StringIO()
    writer = csv.DictWriter(text,header,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
    writer.writeheader()
    writer.writerows(records)
    summary = dict(turnover=counts, codes=hints, scores=sha(root/"summary.json"),script=sha(__file__))
    return {"changes.tsv":text.getvalue().encode(),
            "changes.json":(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--save")
    group.add_argument("--check")
    args=cli.parse_args()
    root=p.folder(args.save or args.check)
    for k,v in analyze(root).items():
        if args.save:
            p.save(root/k,v)
        else:
            require((root/k).read_bytes()==v,"attribution changed "+k)
        print(k,digest(v))


if __name__=="__main__":
    main()
