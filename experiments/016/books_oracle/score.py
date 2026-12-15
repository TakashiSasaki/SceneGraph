"""Compare only complete, frozen oracle-crop OCR results against the original transcriptions."""
import argparse
import csv
import gzip
import io
import json
import sys
import unicodedata
from collections import Counter,defaultdict

from design import HERE, MEDIA, ANGLES, SHIFTS, EXTRAS, conditions, sha, pack, need, rows, save
from recognize import settings
sys.path.insert(0, str(MEDIA))
from common import normalize


def load():
    complete = json.loads((HERE/"complete.json").read_bytes())
    runtime = json.loads((HERE/"runtime.json").read_bytes())
    plan = json.loads((HERE/"geometry.json").read_bytes())
    need(complete["runtime"] == sha(HERE/"runtime.json") and runtime["geometry"] == sha(HERE/"geometry.json")
         and runtime["code"] == sha(HERE/"recognize.py") and plan["design"] == sha(HERE/"design.py"),
         "prediction dependency changed")
    groups = defaultdict(dict)
    for file,digest in complete["parts"].items():
        p = HERE/"raw"/file
        need(sha(p) == digest,"crop data changed")
        raw = list(map(json.loads,gzip.decompress(p.read_bytes()).splitlines()))
        expected = [(r["ann_id"],tag,ang) for r in plan["positions"] if r["image"]+".jsonl.gz"==file
                    for tag,ang in conditions(r)]
        need(expected == [(t["ann_id"],t["tag"],t["angle"]) for t in raw], "wrong subset")
        for r in raw:
            need(tuple(r["settings"])==settings(r["tag"]) and r["tag"] not in groups[r["ann_id"]], "method drift")
            groups[r["ann_id"]][r["tag"]] = r
    need(len(groups)==567 and sum(map(len,groups.values()))==complete["total"]==9216,"incomplete results")
    need(all(sha(MEDIA/n)==h for n,h in plan["reference"].items()), "label drift")
    return groups,plan["positions"]


def match(expected, result):
    return normalize(expected)==normalize(result["raw"])


def strict(expected, result):
    clean = lambda x:unicodedata.normalize("NFKC",x).strip().casefold()
    return clean(expected)==clean(result["raw"])


def compare(ann, record, group):
    oriented = "center"+str(record["angle"])
    expected = ann["utf8_string"]
    choices = [f"center{angle}" for angle in ANGLES]
    automatic = max(choices, key=lambda k:(bool(group[k]["raw"].strip()),group[k]["conf"]))
    selected = dict(group,oriented=group[oriented],confidence=group[automatic])
    successes = {name:match(expected,row) for name,row in selected.items()}
    successes["any_angle"] = any(successes[k] for k in choices)
    exact = {name:strict(expected,row) for name,row in selected.items()}
    exact["any_angle"] = any(exact[k] for k in choices)
    return dict(ann_id=record["ann_id"], image=record["image"], successes=successes, strict=exact,
                angle=record["angle"], automatic=group[automatic]["angle"],
                clipped=[k for k,g in group.items() if g["clipped"]])


def aggregate(items):
    counts = Counter()
    exact = Counter()
    clipped = Counter()
    tested = Counter()
    changes = defaultdict(Counter)
    shifts = {}
    for r in items:
        tested.update(r["successes"].keys())
        counts.update({k:int(v) for k,v in r["successes"].items()})
        exact.update({k:int(v) for k,v in r["strict"].items()})
        clipped.update(r["clipped"])
        for k, hit in r["successes"].items():
            old = r["successes"]["oriented"]
            changes[k]["gain"] += int(hit and not old)
            changes[k]["loss"] += int(old and not hit)
    for pct in (10,25,50):
        directions = [k for k in SHIFTS if k.endswith(str(pct))]
        need(len(directions)==4,"axis coverage")
        vectors = [sum(t["successes"][k] for k in directions) for t in items]
        shifts[pct]=dict(tries=4*len(items),hits=sum(vectors),all_directions=vectors.count(4),
                         none=vectors.count(0),gained=sum(changes[k]["gain"] for k in directions),
                         lost=sum(changes[k]["loss"] for k in directions))
    return dict(n=len(items), tested=tested, matches=counts, strict=exact, clipped=clipped,
                angles=Counter(t["angle"] for t in items), changes_from_oriented=changes,shifted=shifts)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    args=ap.parse_args()
    groups,positions=load()
    labels = {r["id"]:r for r in rows(MEDIA/"words.jsonl") if r["utf8_string"]!="."}
    need(set(groups)==set(labels),"incomplete public label set")
    table={r["ann_id"]:compare(labels[r["ann_id"]],r,groups[r["ann_id"]]) for r in positions}
    targets=rows(MEDIA/"truth.jsonl")
    primary={r["id"]:r for r in rows(MEDIA/"scores.jsonl") if r["method"]=="all"}
    need(len(targets)==24 and {t["ann_id"] for t in targets}=={r["ann_id"] for r in positions if r["extra"]},
         "anchor set changed")
    focus=[]
    lines=[]
    mark=lambda b:"Y" if b else "N"
    for r in targets:
        ident=r["ann_id"]
        need(r["text"]==labels[ident]["utf8_string"] and r["image"]==table[ident]["image"],"target mismatch")
        q=table[ident]
        focus.append(q)
        values=groups[ident]
        hit=q["successes"]
        shots=direction_hits(q)
        center=values["center"+str(q["angle"])]
        lines.append(dict(id=r["id"], target=r["text"], ann_id=ident,
                          whole_frame_head=mark(primary[r["id"]]["word1"]),
                          orientation=q["angle"], chosen=q["automatic"], centered_raw=center["raw"].strip(),
                          char_raw=values["char"]["raw"].strip(), digits_raw=values["digits"]["raw"].strip(),
                          **{k:mark(hit[k]) for k in [*["center"+str(a) for a in ANGLES],
                            "oriented","confidence","any_angle",*EXTRAS]},**shots))
    out=io.StringIO()
    writer=csv.DictWriter(out,list(lines[0]),delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
    writer.writeheader()
    writer.writerows(lines)
    save(HERE/"queries.tsv",out.getvalue().encode(),args.save)
    word_file=HERE/"words.jsonl.gz"
    raw=b"".join(map(pack,table.values()))
    if args.save and not word_file.exists():
        save(word_file,gzip.compress(raw,mtime=0),True)
    need(gzip.decompress(word_file.read_bytes())==raw,"different per-word results")
    report=dict(
        all_words=aggregate(list(table.values())), selected=aggregate(focus),
        by_image={k:aggregate([r for r in table.values() if r["image"]==k])
                  for k in sorted({r["image"] for r in table.values()})},
        by_kind={k:aggregate([table[t["ann_id"]] for t in targets if t["kind"]==k])
                 for k in sorted({t["kind"] for t in targets})},
        all_digits=aggregate([q for a,q in table.items() if labels[a]["utf8_string"].isdigit()]),
        hashes={f.name:sha(f) for f in (HERE/"complete.json", MEDIA/"truth.jsonl", MEDIA/"scores.jsonl",
                                       MEDIA/"common.py", HERE/"score.py",HERE/"queries.tsv",word_file)})
    save(HERE/"summary.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),args.save)
    for group in (report["all_words"],report["selected"],report["by_kind"]["volume"]):
        print(group["n"],dict(group["matches"]), group["shifted"])


def direction_hits(q):
    return {"hits_of_4_at_"+str(p):sum(q["successes"][k] for k in SHIFTS if k.endswith(str(p)))
            for p in (10,25,50)}


if __name__=="__main__":
    main()
