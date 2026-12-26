"""Verify the public action and retrieval contrasts directly from the scored records."""
from collections import Counter, defaultdict
import argparse
import csv
import gzip
import hashlib
import io

from check import EXP, read, records, require, table

TRAIN = EXP / "016/perception_eval/individual/assessment/all"
VALID = EXP / "016/perception_valid/search/tables"
ARMS = ("Q", "G", "QD", "GD", "QS", "GS")


def verified(folder, name):
    info = read(folder / name)
    for k, value in info["hashes"].items():
        require(hashlib.sha256((folder / k).read_bytes()).hexdigest() == value, "changed " + k)
    return info


def paired(left, right):
    require(left and left.keys() == right.keys(), "unpaired units")
    require(set(left.values()) | set(right.values()) <= {0, 1}, "nonbinary event")
    c = Counter((left[k], right[k]) for k in left)
    return dict(n=len(left), kept=c[1,1], gain=c[0,1], loss=c[1,0], neither=c[0,0],
                delta=c[0,1]-c[1,0])


def train():
    proof = verified(TRAIN, "summary.json")
    items, clips = {}, set()
    for arm in ARMS:
        summary = proof["summary"][arm]
        actions, last, props = [[r for r in records(TRAIN / (name+".jsonl")) if r["condition"] == arm]
                                for name in ("events", "last", "presented")]
        events = {x["key"]: x["matched"] for x in actions}
        questions = {x["clip"]+"/"+x["item"]: x["hit"] for x in last if x["relevant"]}
        cohort = {r["clip"] for r in last}
        require(len(last) == len({(r["clip"],r["item"]) for r in last}) == 100 and len(cohort) == 25
                and (not clips or cohort == clips) and len(events) == len(actions) == 78
                and sum(r["relevant"] for r in last) == len(questions) == 33, "development cohort")
        clips = cohort
        items[arm, "events"], items[arm, "last"] = events, questions
        require(summary["status"] == {"ok":204} and len(props) == summary["presentations"]
                and sum(events.values()) == summary["events"]["matched"]
                and sum(questions.values()) == summary["search"]["hit"], "development totals")
        for verb in ("in", "out", "pretend"):
            rows = [r for r in actions if r["action"] == verb]
            expected = summary["by_action"][verb]
            require(len(rows) == expected["labels"] and sum(r["matched"] for r in rows) == expected["matched"],
                    "action type")
        print(arm, len(props), "proposals,", sum(events.values()), "/78 events,",
              sum(questions.values()), "/33 last actions")
    all_pairs = defaultdict(dict)
    for r in records(TRAIN / "paired.jsonl"):
        key = r["a"], r["b"], r["metric"]
        unit = r["unit"]
        require(unit not in all_pairs[key] and r["left"] == items[key[0],key[2]][unit]
                and r["right"] == items[key[1],key[2]][unit]
                and r["change"] == r["right"]-r["left"], "bad action pair")
        all_pairs[key][unit] = r["change"]
    require(len(all_pairs) == len(proof["comparisons"]) == 18, "missing contrasts")
    for (a,b,t), changes in all_pairs.items():
        require(changes.keys() == items[a,t].keys() and paired(items[a,t],items[b,t])
                == proof["comparisons"]["/".join((a,b,t))], "development contrast")
    return clips


def matches(rows, **filters):
    return [r for r in rows if all(r[k] == v for k,v in filters.items())]


def compare(pairs, a, b, field, **filters):
    left, right = ({k:int(r[field]) for k,r in x.items()} for x in (a,b))
    delta = paired(left,right)
    if pairs:
        row, = matches(pairs, metric=field, **filters)
        require(all(int(row[k]) == delta[k] for k in ("n","gain","loss","delta")), "paired totals")
    return sum(left.values()), sum(right.values()), delta


def retrieval(folder, development):
    info = verified(folder,"receipt.json")
    require(len(info["hashes"]) == 23 and info["n"] == 25, "validation coverage")
    found = {}
    for name, modes in (("search",(("five-30","latest"), ("single-30","latest"))),
                        ("control",(("single-30","combined"),))):
        with gzip.open(folder / (name+"_queries.tsv.gz"),"rt",encoding="utf8") as f:
            rows = list(csv.DictReader(f,delimiter="\t"))
        for condition,rule in modes:
            sel = dict(condition=condition,rule=rule,limit="full")
            subset = matches(rows,**sel)
            summary, = matches(table(folder / (name+"_summary.tsv")), label="all", **sel)
            present = [r for r in subset if int(r["positive"])]
            by_id = {(r["clip"],r["label"]):r for r in present}
            require(len(subset) == len({(r["clip"],r["label"]) for r in subset}) == 125
                    and len(by_id) == len(present) == int(summary["n"]) == 68, "validation questions")
            for k in ("second_1","second_3"):
                require(sum(int(r[k]) for r in present) == int(summary[k]), "last seen "+k)
            found[condition if name=="search" else rule] = by_id
    a,b,c = (found[k] for k in ("five-30","single-30","combined"))
    clips = {k[0] for k in a}
    require(len(clips) == 25 and not clips.intersection(development), "overlapping or missing clip")
    for stem,n in (("",47),("expanded_",60)):
        events = table(folder/(stem+"events.tsv"))
        groups = []
        for condition in ("five-30","single-30"):
            rows = matches(events,condition=condition)
            group = {(r["clip"],r["action"]):r for r in rows}
            require(len(group) == len(rows) == n and all(r["clip"] in clips for r in rows), "event units")
            groups.append(group)
        for metric in ("both","forward"):
            result = compare(table(folder / (stem+"paired_events.tsv")), *groups, metric,
                             base="five-30", test="single-30")
            print(stem+"events", metric, *result)
    for metric in ("second_1","second_3"):
        print("single", metric, *compare(table(folder / "search_paired.tsv"), a,b,metric,limit="full",
              base="five-30",base_rule="latest",test="single-30",test_rule="latest"))
        print("combined", metric, *compare(table(folder / "control_pairs.tsv"), b,c,metric,limit="full",
              condition="single-30",rule="combined"))
        print("combined vs five (additional)", metric, *compare(None,a,c,metric))
    for clip,label in sorted(a):
        key = clip,label
        rows = [x[key] for x in (a,b,c)]
        require(len({(r["last"],r["last_us"],r["at_us"]) for r in rows})==1, "different time targets")
        if len({(r["second_1"], r["second_3"]) for r in rows}) == 1:
            continue
        detail = dict(clip=clip,label=label,last=rows[0]["last"],last_us=rows[0]["last_us"])
        for code,row in zip(("five","single","combined"), rows):
            for field in ("second_1","second_3","first","first_id","first_gap_us","first_iou","rank_second","reason"):
                detail[code+"_"+field] = row[field]
        yield detail


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    changes = list(retrieval(VALID, train()))
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(changes[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(changes)
    dest = VALID.parent/"changed_queries.tsv"
    if args.save and not dest.exists():
        with dest.open("xb") as f:
            f.write(buf.getvalue().encode())
    require(dest.read_bytes() == buf.getvalue().encode(), "different question changes")
    print(len(changes),"questions changed in the first one or three ranks")
