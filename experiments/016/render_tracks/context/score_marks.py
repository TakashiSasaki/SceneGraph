"""Evaluate the sealed predictions with the prior, independently rebuilt mask assignment."""
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import sys

import associate_marks as am
from associate_marks import DEST, HERE, pd, rm, tr, packed, require, sha, digest, stable
import assess as original

REPORTS = HERE/"reports"
SHORT = ("forward", "reverse", "mutual")
LONG = (*SHORT, "unique_text")
SEGMENTS = ("all", "moved", "parent_changed", "reappeared", "closed_gap", "stationary")


def tsv(records):
    stream = io.StringIO()
    names = list(dict.fromkeys(k for r in records for k in r))
    out = csv.DictWriter(stream, names, delimiter="\t", lineterminator="\n", restval=0)
    out.writeheader()
    out.writerows(records)
    return stream.getvalue().encode()


def rows(file):
    with gzip.open(file, "rb") as stream:
        for line in stream:
            yield json.loads(line)


def check_predictions():
    proof = pd.read(DEST/"proof.json")
    require(proof["cells"] == 768 and sha(rm.OUT/"receipt.json") == proof["ocr"] and
            sha(Path(am.__file__)) == proof["script"] and set(proof["files"]) ==
            {"features.jsonl.gz", "links.jsonl.gz"}, "missing prediction evidence")
    for k, v in proof["files"].items():
        require(sha(DEST/k) == v, "changed predictions")
    return rm.checked()


def labels(sources):
    result, hashes = {}, {}
    for name, raw in sources.items():
        for file, blob in original.reports(raw).items():
            path = pd.folder(name)/file
            require(path.read_bytes() == blob, "changed mapping " + str(path))
            hashes[name+"/"+file] = sha(path)
        for r in rows(pd.folder(name)/"details.jsonl.gz"):
            clip = r["clip"]
            inv = original.ref.inventory(pd.read(original.ref.DATA/(clip+"_00000000.json")))
            codes = {clip+"/"+k: rm.ocr.norm(obj["code"]) for k, obj in inv.items() if obj["code"]}
            result[name, clip] = {**r, "codes": codes}
    require(len(result) == 48, "assignment count")
    return result, hashes


def reading_truth(truth, frames):
    results, counts = [], Counter()
    mapping, codes = truth["mapping"], truth["codes"]
    for f in frames:
        for n in f["nodes"]:
            uid, word = n["uid"], n["text"]
            k = mapping.get(uid)
            code = codes.get(k)
            state = ("missing" if code else "silent") if not word else (
                "unassigned" if not k else "unmarked" if not code else "correct" if word == code else "different")
            counts.update(["nodes",state])
            counts["attached"] += bool(word)
            counts["coded"] += bool(code)
            counts["parent"] += bool(n["parent"])
            if word or code:
                results.append(dict(uid=uid, instance=k, expected=code, text=word, state=state))
    return counts, results


def edge_quality(x, y, mapping):
    if x not in mapping or y not in mapping:
        return "unknown"
    return "same" if mapping[x] == mapping[y] else "wrong"


def top(record):
    return record["order"][0] if record["order"] else None


def long_links(pairs, mapping):
    """Count actual top suggestions on all 12 image pairs, including unassigned detections."""
    total = {name: Counter() for name in LONG}
    for item in pairs:
        fwd, rev = item["forward"], item["reverse"]
        for side, src in (("forward", fwd), ("reverse", rev)):
            for uid, val in src.items():
                other = top(val)
                if not other:
                    continue
                outcome = edge_quality(uid, other, mapping)
                total[side].update(["links",outcome])
                total[side]["ties"] += val["ties"] > 1
                if side == "forward" and top(rev[other]) == uid:
                    total["mutual"].update(["links",outcome])
                    total["mutual"]["ties"] += val["ties"] > 1 or rev[other]["ties"] > 1
                    if val["tentative"] and rev[other]["tentative"]:
                        total["unique_text"].update(["links",outcome])
    return total


def ordinal(order, uid):
    return order.index(uid)+1 if uid in order else 0


def detail(truth, predictions, frames):
    events = {n["uid"]: n for f in frames for n in f["nodes"]}
    table = {**truth, "events": events}
    local, summaries = {}, []
    for direction in SHORT:
        stats, evidence = original.evaluate_links(table, predictions["local"][direction])
        local[direction] = evidence
        tally = stats["any_role"]
        summaries.append(dict(window="short", direction=direction,
                              **{k: tally["links_"+k] for k in ("same","wrong","unknown")}, links=tally["links"]))
    distant = predictions["distant"]
    for name, counts in long_links(distant, truth["mapping"]).items():
        summaries.append(dict(window="long", direction=name, **counts))
    for row in summaries:
        require(sum(row.get(k,0) for k in ("same","wrong","unknown")) == row.get("links",0), "link total")

    by_pair = {(x["before"], x["after"]):x for x in distant}
    short = {d:{(x["left"], x["right"]):x["state"] for x in local[d]["decisions"]} for d in SHORT}
    traces = []
    for ident, obj in truth["target"].items():
        for pair in obj["transitions"]:
            key = (pair["before"], pair["after"])
            window = "long" if "long" in pair["tags"] else "short"
            require((key in by_pair) == (window == "long"), "time boundary mismatch")
            rec = dict(instance=ident, before=key[0], after=key[1], window=window, tags=pair["tags"],
                       status=pair["status"], left=pair["left"], right=pair["right"])
            traces.append(rec)
            if pair["status"] != "matched":
                continue
            x, y = pair["left"], pair["right"]
            a, b = events[x], events[y]
            text = tr.equal_text(a,b)
            rec.update(text=text, parent=tr.parent_evidence(a,b), same_label=a["label"] == b["label"],
                       same_kind=a["kind"] == b["kind"], code_agrees=bool(text == 1 and
                       a["text"] == truth["codes"].get(ident)))
            if window == "short":
                for direction in SHORT:
                    rec[direction] = int(short[direction][x,y] == "retained")
                continue
            choices = by_pair[key]
            u, v = choices["forward"][x], choices["reverse"][y]
            fwd = ordinal(u["order"], y)
            rev = ordinal(v["order"], x)
            mutual = fwd == rev == 1
            rec.update(rank=fwd, reverse_rank=rev, forward=int(fwd == 1), reverse=int(rev == 1),
                       mutual=int(mutual), unique_text=int(mutual and u["tentative"] and v["tentative"]),
                       in_three=int(0 < fwd <= 3), valid=int(fwd > 0), top_tie=int(fwd == 1 and u["ties"] > 1),
                       conflicts=int([x,y] in choices["conflicts"]))
    return traces, summaries, local


def tally(traces):
    groups = defaultdict(Counter)
    for row in traces:
        for tag in row["tags"]:
            if tag not in SEGMENTS:
                continue
            c = groups[row["window"],tag]
            c["visible"] += 1
            if row["status"] != "matched":
                c["missed"] += 1
                continue
            c.update({"matched":1, "same_text":int(row["text"] == 1), "exact_text":int(row["code_agrees"]),
                      "different_text":int(row["text"] == -1), "same_parent_hint":int(row["parent"] == 1),
                      "different_parent_hint":int(row["parent"] == -1)})
            for field in (*LONG, "in_three", "valid", "conflicts", "top_tie"):
                c[field] += row.get(field,0)
    return groups


def run(save=False):
    sources, design, *_ = check_predictions()
    lookup, pins = labels(sources)
    data = {(x["detector"],x["clip"]):x for x in rows(DEST/"features.jsonl.gz")}
    require(len(data) == 48, "feature count")
    expected = {(x["detector"], x["ocr"], x["mode"], cid)
                for x in design for cid in sources[x["detector"]]["clips"]}
    scores, offers, letters = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    decisions = defaultdict(set)
    observed, output = [], io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", mtime=0, compresslevel=6) as out:
        for prediction in rows(DEST/"links.jsonl.gz"):
            name, ocr, mode, cid = (prediction[k] for k in ("detector", "ocr", "mode", "clip"))
            k = (name, ocr, mode)
            expected.remove((*k,cid))
            truth = lookup[name,cid]
            frames = am.apply(sources[name]["clips"][cid]["frames"], data[name,cid], ocr)
            if mode == "text":
                c, reads = reading_truth(truth, frames)
                letters[name,ocr].update(c)
                observed.append(dict(detector=name, ocr=ocr, clip=cid, reads=reads))
            traces, summaries, local = detail(truth, prediction, frames)
            if ocr == "off" and mode in ("text","appearance"):
                baseline = truth["modes"]["position" if mode == "text" else mode]
                # The archived JSON sorts inventory keys. Compare whole records as a multiset.
                require(all(sorted(map(packed, local["forward"][key])) == sorted(map(packed, baseline[key]))
                            for key in ("links","decisions","instances")), "baseline differs")
            for (window,tag), counts in tally(traces).items():
                scores[(*k,window,tag)].update(counts)
            for r in summaries:
                offers[(*k,r["window"],r["direction"])].update(
                    {field:n for field,n in r.items() if field not in ("window","direction")})
            for row in traces:
                for rule in ("forward","mutual","in_three"):
                    if row.get(rule):
                        decisions[(*k,row["window"],rule)].add((row["instance"],row["before"],row["after"]))
            item = dict(clip=cid, detector=name, ocr=ocr, mode=mode,
                        totals=summaries, transitions=traces,
                        adjacent={d: local[d]["links"] for d in SHORT})
            out.write(packed(item)+b"\n")
    require(not expected and len(letters) == 8, "coverage")
    changes = []
    for trial in design:
        name, ocr, mode = (trial[k] for k in ("detector","ocr","mode"))
        contrasts = []
        if ocr != "off":
            contrasts.append(("ocr","off",mode))
        if mode in ("appearance","combined"):
            contrasts.append(("appearance",ocr,"text" if mode == "appearance" else "parent"))
        if mode in ("parent","combined"):
            contrasts.append(("parent",ocr,"text" if mode == "parent" else "appearance"))
        for window in ("short","long"):
            overall = scores[name,ocr,mode,window,"all"]
            control = pd.read(pd.folder(name)/"summary.json")["results"]["upper"]["storage/"+window]
            require(overall["visible"] == control["visible_pairs"] and overall["matched"] == control["matched"],
                    "different original denominator")
            for rule in (("forward","mutual","in_three") if window == "long" else ("forward","mutual")):
                current = decisions[name,ocr,mode,window,rule]
                require(len(current) == overall[rule], "transition id collision")
                for axis, left, before in contrasts:
                    base = decisions[name,left,before,window,rule]
                    changes.append(dict(**trial, window=window, rule=rule, change=axis, from_ocr=left,
                                        from_mode=before, initial=len(base), final=len(current),
                                        gain=len(current-base), loss=len(base-current)))
    def table(store, fields):
        return tsv([dict(**dict(zip(fields.split(),keys,strict=True)),**v) for keys,v in sorted(store.items())])
    files = {"transitions.tsv":table(scores,"detector ocr mode window tag"),
             "links.tsv":table(offers,"detector ocr mode window direction"),
             "words.tsv":table(letters,"detector ocr"), "changes.tsv": tsv(changes),
             "readings.jsonl.gz": gzip.compress(b"".join(packed(x)+b"\n" for x in observed),mtime=0),
             "evidence.jsonl.gz": output.getvalue()}
    proof = dict(cells=len(design), clips=len(data), compared=len(changes), prediction=sha(DEST/"proof.json"),
                 scripts=[sha(Path(__file__)),sha(Path(original.__file__))], labels=pins,
                 files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(proof)+b"\n"
    for key, blob in files.items():
        stable(REPORTS/key, blob, save)
    print(len(design), len(changes), digest(proof))


if __name__ == "__main__":
    run("--save" in sys.argv)
