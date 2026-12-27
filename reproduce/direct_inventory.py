"""Link 016 descriptions and direct graphs to original requests, repetitions, and exact content."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import re
from statistics import median

import reply_time as timing
from reply_time import audit, ev
from tum_lookup import check, tsv, unique, write_or_verify

BASE = timing.COST.parent
HERE = BASE/"direct-replies"
CONDITIONS = ("R0-Q", "R0-G", "R1-Q", "R1-G")
SIZES = {"reference":424, "box":60, "diagram":288}
FIRST = re.compile(r'^\s*\{\s*"edges"\s*:\s*\[\s*')
COMMA = re.compile(r'\s*,\s*')


def sequential_self(text):
    """One-based character where the eighth complete self edge is known from the prefix."""
    first = FIRST.match(text)
    if not first:
        return None
    pos = first.end()
    def fields(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("duplicate field")
        return dict(pairs)
    decoder = json.JSONDecoder(object_pairs_hook=fields)
    for i in range(1, 9):
        if i > 1:
            comma = COMMA.match(text, pos)
            if not comma:
                return None
            pos = comma.end()
        try:
            edge, pos = decoder.raw_decode(text, pos)
        except (ValueError, RecursionError):
            return None
        if edge != dict(predicate="on", object_id=f"n{i}", subject_id=f"n{i}"):
            return None
    return pos


def evidence_files():
    for part in ev.BLOCKS:
        yield "reference", ev.SOURCE/part
    yield "reference", timing.COST
    yield "box", BASE/"box-history/service"
    for name in ("Q", "G"):
        yield "diagram", BASE/"diagram-trials"/name


def material(tasks, records, section, folder, validate):
    tasks = [t for t in tasks if t["condition"] in CONDITIONS]
    samples = unique(records, "run", "task")
    calls = [samples[ev.pair(t)] for t in tasks]
    check(all(t["kind"]=="reply" and t["state"]=="finished" for t in tasks), "incomplete direct group")
    if validate and tasks:
        import replay_recognition
        replay_recognition.validate(calls, tasks)
    for t, rec in zip(tasks, calls, strict=True):
        check(t["attempt"] == rec["attempt"] and audit.digest(rec["raw"].encode()) == t["response"],
              "incorrect attempt or reply")
        yield extract(t, rec, section, folder, validate)


def extract(task, rec, section, folder, validate=False):
    row = timing.call(task, rec, section, validate, context=8192)
    wire = json.loads(rec["raw"])
    text = wire["choices"][0]["message"]["content"]
    rule = timing.PRIMARY[row["output"]]
    standard = timing.mark(row, rule, 3072)
    quick = sequential_self(text) if row["output"] == "graph" else None
    if quick and validate:
        check(sequential_self(text[:quick])==quick and sequential_self(text[:quick-1]) is None,
              "unverified self-edge prefix")
    first = min((v for v in (standard, quick) if v is not None), default=None)
    # Keep the raw text out of TSV. Its hash and request id give two independent lookup keys.
    row.update(unit=row["task"].split("/", 1)[1], body=audit.digest(text.encode()),
               payload=rec["payload"], primary=rule, standard_at=standard or "-",
               eight_at=quick or "-", either_at=first or "-",
               raw_file=(folder/"responses.jsonl.gz").relative_to(audit.ROOT).as_posix())
    return row


def group_by(rows, *fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in fields)].append(row)
    return groups


def pack_frames(rows, conditions):
    by_frame = group_by(rows, "run", "unit")
    check(len(unique(rows, "attempt")) == len(unique(rows, "run", "task")) == len(rows),
          "repeated task or response id")
    pairs = []
    for (run, unit), group in by_frame.items():
        by = {r["condition"]:r for r in group}
        check(set(by)==set(conditions) and len(by)==len(group) and
              len({(r["group"], r["source"]) for r in group})==1, "wrong matched frame")
        r = group[0]
        pairs.append(dict(group=r["group"], run=run, unit=unit, source=r["source"],
                          **{k:by[k]["status"] for k in conditions},
                          **{k+"_attempt":by[k]["attempt"] for k in conditions}))
    return pairs


def alarms(rows, condition, scope):
    is_graph = condition.startswith("R1-")
    masks = ("standard", "eight", "either") if is_graph else ("standard",)
    for method in masks:
        marked = [r for r in rows if r[method+"_at"]!="-"]
        hits = [r for r in marked if r["outcome"]=="truncated"]
        remaining = [(r["chars"]-r[method+"_at"])/r["chars"] for r in hits]
        count = Counter(r["outcome"] for r in rows)
        flagged = Counter(r["outcome"] for r in marked)
        yield dict(sample=scope, condition=condition, rule=method, calls=len(rows),
                   truncated=count["truncated"], detected=len(hits), missed=count["truncated"]-len(hits),
                   valid=count["ok"], valid_flagged=flagged["ok"],
                   graph_flagged=sum(r["status"] in ("nodes", "edges") for r in marked),
                   invalid=count["invalid"], invalid_flagged=flagged["invalid"],
                   median_chars_after_pct=round(100*median(remaining),3) if remaining else "-",
                   truncated_call_s=round(sum(r["call_us"] for r in hits)/1e6,6))


def counts(rows, condition, scope):
    by_text = group_by(rows, "body")
    repeated = [part for part in by_text.values() if len({r["source"] for r in part})>1]
    shared = [r for part in repeated for r in part]
    cnt = Counter(r["status"] for r in rows)
    check(all(len({v["status"] for v in group})==1 for group in by_text.values()),
          "identical text with different outcomes")
    return dict(sample=scope, condition=condition, calls=len(rows), files=len({r["source"] for r in rows}),
                payloads=len({r["payload"] for r in rows}), bodies=len(by_text),
                shared_bodies=len(repeated), largest=max((len({r["source"] for r in group})
                                                           for group in by_text.values()), default=0),
                shared=len(shared), shared_truncated=sum(r["status"]=="truncated" for r in shared),
                shared_empty=sum(r["status"]=="empty" for r in shared),
                shared_graph=sum(r["status"] in ("nodes", "edges") for r in shared),
                descriptions=cnt["description"], truncated=cnt["truncated"], invalid=cnt["invalid"],
                empty=cnt["empty"], nodes_only=cnt["nodes"], edges=cnt["edges"],
                with_nodes=cnt["nodes"]+cnt["edges"],
                seconds=round(sum(r["call_us"] for r in rows)/1e6,6),
                truncated_s=round(sum(r["call_us"] for r in rows if r["status"]=="truncated")/1e6,6))


def both(rows, scope):
    def available(r, key):
        return r[key] in ("nodes","edges","description")
    for a, b in (("R0-Q","R0-G"), ("R1-Q","R1-G"), ("R0-Q","R1-Q"), ("R0-G","R1-G")):
        if a not in rows[0] or b not in rows[0]:
            continue
        events = Counter((available(r,a),available(r,b)) for r in rows)
        yield dict(sample=scope, a=a, b=b, n=len(rows), both=events[True,True],
                   only_a=events[True,False], only_b=events[False,True],
                   neither=events[False,False], both_truncated=sum(r[a]==r[b]=="truncated" for r in rows))


def summary(groups, conditions):
    overall, alerts, pairs = [], [], []
    for scope, rows in groups:
        if not rows:
            continue
        frames = pack_frames(rows, conditions)
        pairs.extend(both(frames, scope))
        for k in conditions:
            subset = [r for r in rows if r["condition"]==k]
            overall.append(counts(subset, k, scope))
            alerts.extend(alarms(subset, k, scope))
    return {"summary.tsv":tsv(overall), "prefix.tsv":tsv(alerts), "pairs.tsv":tsv(pairs)}


def matches(rows):
    for (condition, digest), part in sorted(group_by(rows, "condition", "body").items(),
            key=lambda pair:(pair[0][0], -len(pair[1]), pair[0][1])):
        by_img = group_by(part, "source")
        if len(by_img)<2:
            continue
        first, other = list(by_img.values())[:2]
        r = first[0]
        yield dict(condition=condition, body=digest, status=r["status"], calls=len(part), files=len(by_img),
                   runs=len({x["run"] for x in part}), chars=r["chars"], self_edges=r["self_edges"],
                   complete_edges=r["complete_edges"], standard_at=r["standard_at"], eight_at=r["eight_at"],
                   first=r["attempt"], other=other[0]["attempt"])


def in_order(rows):
    return sorted(rows, key=lambda r:(list(SIZES).index(r["group"]), r["run"], r["unit"], r["condition"]))


def register(data):
    rows = in_order(data)
    frames = pack_frames(rows, CONDITIONS)
    check(Counter(x["group"] for x in frames)==SIZES, "unexpected block count")
    first, last, repeats = {}, {}, []
    for r in rows:
        key = r["source"], r["condition"]
        if key in first:
            prior = first[key]
            check(prior["group"]=="reference" and r["group"] in ("diagram","box"),
                  "unregistered repeat")
            repeats.append(dict(group=r["group"], source=r["source"], condition=r["condition"],
                                prior_run=prior["run"], prior_unit=prior["unit"], prior=prior["attempt"],
                                run=r["run"], unit=r["unit"], attempt=r["attempt"],
                                same_payload=int(prior["payload"]==r["payload"]),
                                same_body=int(prior["body"]==r["body"]), before=prior["status"], after=r["status"]))
        first.setdefault(key,r)
        last[key] = r
    check(len(first)==len(last)==755*4 and
          Counter(r["group"] for r in repeats)=={"box":36,"diagram":32}, "different repeated images")
    check(len(unique(repeats,"source","condition"))==68,"multiple repeats")
    chosen = list(first.values())
    new = [r for r in chosen if r["group"]!="reference"]
    groups = [("first",chosen), ("last",list(last.values())), ("all",rows),
              ("reference",[r for r in rows if r["group"]=="reference"]), ("novel",new),
              ("repeat",[r for r in rows if first[r["source"],r["condition"]] is not r])]
    for block in ("box", "diagram"):
        groups.append((block,[r for r in rows if r["group"]==block]))
        groups.append(("new_"+block, [r for r in new if r["group"]==block]))
    groups += [(run, group) for (run,), group in sorted(group_by(rows,"run").items())]
    for r in rows:
        key = r["source"], r["condition"]
        r.update(first=int(first[key] is r), last=int(last[key] is r))
    result = summary(groups, CONDITIONS)
    result.update({"calls.tsv.gz":tsv(rows), "frames.tsv.gz":tsv(frames), "repeat.tsv":tsv(repeats),
                   "matches.tsv":tsv(list(matches(chosen)))})
    return result


def load_sources(validate):
    for block, folder in evidence_files():
        tasks, records = ev.block(folder, False)
        yield from material(tasks, records, block, folder, validate)


def get_body(folder, attempt):
    check(re.fullmatch("[0-9a-f]{32}",attempt), "invalid attempt")
    with gzip.open(folder/"calls.tsv.gz","rt",encoding="utf8") as f:
        row, = [r for r in csv.DictReader(f,delimiter="\t") if r["attempt"]==attempt]
    p = audit.ROOT/row["raw_file"]
    check(p.is_relative_to(BASE) and p==p.resolve() and p.name=="responses.jsonl.gz","invalid response path")
    with gzip.open(p, "rt", encoding="utf8") as f:
        rec, = [v for v in map(json.loads, f) if v["attempt"]==attempt]
    text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
    check(row["body"]==audit.digest(text.encode()) and row["response"]==audit.digest(rec["raw"].encode())
          and row["payload"]==rec["payload"] and row["source"]==rec["request"]["image_sha256"]
          and ev.pair(rec)==ev.pair(row), "record mismatch")
    return text


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate",action="store_true",help="decode replies and verify alarm locations")
    parser.add_argument("--write",action="store_true",help="create absent tables, verifying existing ones")
    parser.add_argument("--body",metavar="ATTEMPT",help="show a reply by ID")
    opt = parser.parse_args()
    if opt.body:
        print(get_body(HERE,opt.body))
    else:
        data = list(load_sources(opt.validate))
        write_or_verify(HERE,register(data),opt.write)
        print("Checked",len(data),"calls and",len({x["source"] for x in data}),"distinct images")
