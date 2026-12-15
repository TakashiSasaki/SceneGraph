"""Score fixed records. Public labels refer to words, never to whole books."""
import argparse
from collections import Counter, defaultdict
import gzip
import json

from common import HERE, encode, load, need, normalize, questions, rows, save, sha
from rank import BRANCHES, overlap, rank


def at_least_half(a, b):
    # Decimal input such as 0.1/0.2 can round down at the inclusive boundary.
    return overlap(a, b) >= .5 - 1e-12


def grade(pred, ref):
    def correct(w):
        return w["image"] == ref["image"] and at_least_half(w["bbox"], ref["bbox"])
    on_image = [w for w in pred if w["image"] == ref["image"]]
    first = next((j for j,w in enumerate(pred,1) if correct(w)), None)
    return dict(returned=bool(pred), image1=bool(pred) and pred[0]["image"] == ref["image"],
                word1=first == 1, word3=first is not None and first <= 3, any_word=first is not None,
                outcome=("no_candidate" if not pred else "other_photo_only" if not on_image else
                         "other_region_only" if first is None else "rank_lower" if first > 1 else "hit"))


def count_matches(gt, words, text):
    """Maximum-cardinality matching on IoU-threshold edges. One OCR word contributes at most once."""
    edges = [[i for i,p in enumerate(words) if (not text or normalize(p["raw"]) == t["token"])
              and at_least_half(p["bbox"], t["bbox"])] for t in gt]
    used = {}
    def visit(j, seen):
        for i in edges[j]:
            if i not in seen:
                seen.add(i)
                if i not in used or visit(used[i], seen):
                    used[i] = j
                    return True
        return False
    return sum(visit(j,set()) for j in range(len(gt)))


def evidence(words):
    mapping = {r["openimages_id"]:r["id"] for r in rows(HERE / "credits.jsonl")}
    sizes = {r["id"]:r["size"] for r in rows(HERE / "inputs.jsonl")}
    targets = defaultdict(list)
    for a in rows(HERE / "words.jsonl"):
        if a["utf8_string"] == ".":
            continue
        k = mapping[a["image_id"]]
        w,h = sizes[k]
        x,y,dx,dy = a["bbox"]
        tok = normalize(a["utf8_string"])
        need(bool(tok), "unscorable text")
        targets[k].append(dict(bbox=[x/w,y/h,(x+dx)/w,(y+dy)/h],token=tok))
    details = {}
    for branch, tags in BRANCHES.items():
        detail = {}
        for k,gt in targets.items():
            # Full word pass uses all proposals, including the different orientations, once each.
            pred = [w for w in words if w["image"] == k and w["pass"] in tags]
            detail[k] = dict(total=len(gt),predictions=len(pred),located=count_matches(gt,pred,False),
                             transcribed=count_matches(gt,pred,True))
        total = {m:sum(t[m] for t in detail.values()) for m in next(iter(detail.values()))}
        need(total["total"] == 567, "word denominator")
        details[branch] = dict(total=total, per_image=detail)
    return details


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    frozen = load(HERE/"frozen.json")
    for n in ("ocr.json.gz","inputs.jsonl","questions.tsv","rank.py","common.py","ranks.jsonl"):
        need(sha(HERE/n) == frozen[n], "rank evidence changed " + n)
    by_query = rows(HERE/"ranks.jsonl")
    terms = questions()
    words = json.loads(gzip.decompress((HERE/"ocr.json.gz").read_bytes()))["words"]
    need(by_query == [dict(id=k,method=tag,ranked=rank(words,t,v)) for tag,v in BRANCHES.items()
                      for k,t in terms.items()], "rank mismatch")
    # Only now load the public transcriptions, word extents and question-target associations.
    refs = {r["id"]:r for r in rows(HERE/"truth.jsonl")}
    need(set(refs) == set(terms), "wrong question ids")
    totals, kinds, cases = defaultdict(Counter), defaultdict(lambda:defaultdict(Counter)), []
    for row in by_query:
        key, tag = row["id"], row["method"]
        ref = refs[key]
        need(terms[key] == normalize(ref["text"]), "reference mismatch")
        result = grade(row["ranked"], ref)
        cases.append(dict(id=key,method=tag,kind=ref["kind"],**result))
        for counts in [totals[tag], kinds[tag][ref["kind"]]]:
            counts["n"] += 1
            counts[result["outcome"]] += 1
            counts.update({k:int(v) for k,v in result.items() if k != "outcome"})
    pairs = {}
    for a,b in (("native","large"),("large","multi"),("multi","all"),("native","all")):
        hit = lambda tag:{r["id"] for r in cases if r["method"] == tag and r["word1"]}
        pairs[a+"_to_"+b] = dict(gain=sorted(hit(b)-hit(a)),loss=sorted(hit(a)-hit(b)))
    summary = dict(total=totals, groups=kinds, changes=pairs, words=evidence(words),
                   hashes={n:sha(HERE/n) for n in ("frozen.json","truth.jsonl","words.jsonl","score.py")})
    save(HERE/"scores.jsonl", b"".join(map(encode,cases)), args.save)
    save(HERE/"summary.json", (json.dumps(summary,indent=2,sort_keys=True)+"\n").encode(), args.save)
    for method,c in totals.items():
        print(method, dict(c), summary["words"][method]["total"])


if __name__ == "__main__":
    main()
