"""Pair each initial R1 relation call with its first review, retaining pre-generation failures."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import re

from context_error import validate
from rejection_case import HERE, FOLDER, check, components, digest, packed, payload, source_rows

DESIGN = HERE/"registration"/"design.tsv"
FRAMES = tuple(f"r22_{k:08d}" for k in range(6))
PATTERN = re.compile(r"(r1-global|r1-local)/(relationships|review)/([0-9]+)/(r22_[0-9]{8})")
STAGES = ("relationships", "review")
LIMIT = 8192
LABEL = 96
FIELDS = ("prompt", "generated", "status", "attempt", "request", "response")
OUTCOMES = ("ok", "invalid", "truncated", "http_error")
SUFFIX = (" Independently recheck all candidates and correct the following tentative "
          "observations using only visible evidence. ")


def configs():
    registered = json.loads((DESIGN.parent/"settings.json").read_bytes())
    check(digest(DESIGN.read_bytes()) == registered["files"]["design.tsv"], "changed design")
    selection = defaultdict(dict)
    for row in csv.DictReader(io.StringIO(DESIGN.read_text("utf8")), delimiter="\t"):
        if row["mode"].startswith("r1-"):
            selection[row["run_id"]][row["mode"]] = row["condition"]
    check(len(selection) == 12 and all(set(r) == {"r1-global","r1-local"} for r in selection.values()),
          "expected all 12 solo runs")
    return [(run, modes, registered["configs"][run]) for run, modes in selection.items()]


def read_call(folder, selected, index, config):
    key, aid = selected["task_id"], selected["selected_attempt_id"]
    ref = folder/"raw"/aid[:2]/aid
    check(re.fullmatch("[a-f0-9]{32}", aid) and ref.resolve() == ref, "wrong artifact path")
    def raw(file):
        b = (ref/file).read_bytes()
        check(digest(b) == index[aid,file], "artifact changed " + key)
        return b
    req = json.loads(raw("input.json"))
    out = json.loads(raw("output.json"))
    wire = raw("response.bin")
    result = out["result"]
    status = selected["outcome"]
    check(status == out["outcome"] and selected["config_sha256"] == config
          and selected["request_sha256"] == out["request_sha256"] == digest([config,req])
          and result["response_sha256"] == digest(wire) and status in OUTCOMES, "unpaired output")
    if (aid, "crop.jpg") in index:
        image = raw("crop.jpg")
    else:
        image = (HERE/"views"/(selected["unit_id"]+".png")).read_bytes()
    check(digest(image) == req["image_sha256"] and digest(payload(req, image)) == result["payload_sha256"],
          "different image or submitted payload")
    props = folder/"servers"/result["server"]/"props.json"
    check(json.loads(props.read_bytes())["default_generation_settings"]["n_ctx"] == LIMIT
          and req["settings"]["max_tokens"] == 4096, "wrong budget")
    if status == "http_error":
        event = dict(outcome=status, stage=selected["stage"], tokens=None, hit_limit=False,
                     files={"response.bin":digest(wire)})
        info = validate(event, result, wire)
        check(info["limit"] == LIMIT, "different context")
        prompt, generated = info["prompt"], None
    else:
        reply = json.loads(wire)
        usage = reply["usage"]
        choice = reply["choices"][0]
        check(usage == result["usage"] and choice["message"]["content"] == result["text"]
              and result["http_status"] == 200 and choice["finish_reason"] == result["finish_reason"]
              and (choice["finish_reason"] != "stop") == (status == "truncated"), "different usage")
        prompt, generated = usage["prompt_tokens"], usage["completion_tokens"]
        check(prompt+generated == usage["total_tokens"], "inconsistent token count")
    return req, dict(prompt=prompt, generated=generated, status=status, attempt=aid,
                     request=out["request_sha256"], response=digest(wire))


def extract(run, modes, config):
    folder = HERE.parent/"runs"/run
    records = {cond+"/"+frame for cond in modes.values() for frame in FRAMES}
    tasks = {}
    for t in source_rows(folder, "tasks.jsonl"):
        key = t["task_id"]
        if PATTERN.fullmatch(key) or key in records or key.startswith(("r1-global/review-merged/",
                                                                       "r1-local/review-merged/")):
            tasks[key] = t
    check(records <= tasks.keys() and all(r["state"] == "finished" for r in tasks.values()),
          "unsealed solo records")
    selected = {r["selected_attempt_id"] for r in tasks.values()}
    check(len(selected) == len(tasks), "duplicate attempt")
    index = {(r["attempt_id"],Path(r["path"]).name):r["sha256"]
             for r in source_rows(folder,"artifacts.jsonl") if r["attempt_id"] in selected}
    seen = set()
    for mode in modes:
        for frame in FRAMES:
            aid = tasks[f"{mode}/review-merged/{frame}"]["selected_attempt_id"]
            data = (folder/"raw"/aid[:2]/aid/"output.json").read_bytes()
            check(digest(data) == index[aid,"output.json"], "different grouping")
            groups = json.loads(data)["result"]["group_ids"]
            for pos, ids in enumerate(groups):
                row = dict(run=run, mode=mode, frame=frame, group=pos, groups=len(groups))
                inputs = []
                for stage in STAGES:
                    key = f"{mode}/{stage}/{pos}/{frame}"
                    seen.add(key)
                    req, values = read_call(folder,tasks[key],index,config)
                    check(req.pop("stage") == stage, "wrong stage")
                    inputs.append(req)
                    row.update({stage+"_"+k:v for k,v in values.items()})
                first, review = inputs
                a, b = first.pop("prompt"), review.pop("prompt")
                _, boxes, _, previous = components(b)
                check(first == review and b == a+SUFFIX+packed(previous).decode()
                      and [x["id"] for x in boxes][:len(ids)] == ids, "different candidates")
                row.update(model=first["model"], candidates=len(boxes), prior=len(previous["nodes"]))
                for name, items in (("candidate", boxes),("prior", previous["nodes"])):
                    sizes = [len(x["label"]) for x in items]
                    row[name+"_chars"] = sum(sizes)
                    row[name+"_max"] = max(sizes, default=0)
                yield row
    check(seen == {k for k in tasks if PATTERN.fullmatch(k)}, "unmatched group")


def stats(rows):
    out = []
    for model in ("Q","G"):
        data = [r for r in rows if r["model"] == model]
        for scope in ("all","long","short"):
            selected = [r for r in data if scope == "all" or (r["candidate_max"]>LABEL) == (scope == "long")]
            for stage in STAGES:
                def column(field):
                    return [r[stage+"_"+field] for r in selected]
                prompts = column("prompt")
                outputs = column("generated")
                outcomes = column("status")
                counts = Counter(outcomes)
                check(sum(counts[k] for k in OUTCOMES) == len(selected), "unknown output")
                out.append(dict(model=model, scope=scope, stage=stage, pairs=len(selected),
                                max_input=max(prompts, default="-"),
                                over4096=sum(p>4096 for p in prompts),
                                **{k:counts[k] for k in OUTCOMES},
                                context_cut=sum(k=="truncated" and n is not None and p+n >= LIMIT
                                                for p,n,k in zip(prompts,outputs,outcomes,strict=True)),
                                generation_cut=sum(k=="truncated" and n==4096 for k,n in zip(outcomes,outputs)),
                                both_ok=sum(r["relationships_status"]==r["review_status"]=="ok"
                                            for r in selected)))
    return out


def check_roster(data):
    names = {run: next(iter(modes.values())).split("-")[1] for run,modes,_ in configs()}
    keys = set()
    attempts = set()
    batches = defaultdict(list)
    for r in data:
        key = (r["run"],r["mode"],r["frame"])
        check(names.get(r["run"]) == r["model"], "wrong model")
        batches[key].append(r["groups"])
        check((*key,r["group"]) not in keys and 0<=r["group"]<r["groups"], "repeated group")
        keys.add((*key,r["group"]))
        for stage in STAGES:
            aid = r[stage+"_attempt"]
            check(aid not in attempts and all(stage+"_"+k in r for k in FIELDS), "unpaired attempt")
            attempts.add(aid)
            status = r[stage+"_status"]
            prompt = r[stage+"_prompt"]
            generated = r[stage+"_generated"]
            check(status in OUTCOMES and type(prompt) is int and prompt > 0, "wrong input count")
            if status == "http_error":
                check(generated is None and prompt > LIMIT, "wrong pre-generation failure")
            else:
                check(type(generated) is int and generated >= 0 and prompt <= LIMIT, "wrong output count")
    check(set(batches) == {(run,m,f) for run,modes,_ in configs() for m in modes for f in FRAMES}
          and all(set(counts)=={len(counts)} for counts in batches.values()), "incomplete roster")


def table(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def main(export=False, sources=False):
    target, totals = FOLDER/"reviews.jsonl.gz", FOLDER/"reviews.tsv"
    if sources or export:
        gathered = []
        for run, modes, config in configs():
            part = list(extract(run,modes,config))
            gathered.extend(part)
            print(run,len(part),flush=True)
        check_roster(gathered)
        if export and not target.exists():
            with target.open("xb") as f:
                f.write(gzip.compress(b"".join(packed(r)+b"\n" for r in gathered),mtime=0))
    rows = list(map(json.loads, gzip.decompress(target.read_bytes()).splitlines()))
    check_roster(rows)
    if sources or export:
        check(rows == gathered, "review records differ")
    result = table(stats(rows))
    if export and not totals.exists():
        with totals.open("xb") as f:
            f.write(result)
    check(result == totals.read_bytes(), "summary differs")
    print(result.decode(), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export",action="store_true",help="write from completed raw runs")
    parser.add_argument("--sources",action="store_true",help="compare against original ledgers and crops")
    main(**vars(parser.parse_args()))
