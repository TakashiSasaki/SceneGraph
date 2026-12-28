"""Recheck paired output limits on experiments 014 and 016. No inference or network calls."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

from tum_lookup import check, tsv, unique, write_or_verify

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "experiments/014/runs"
EXP = ROOT / "experiments/016"
REPORTS = EXP / "limit_extension/reports"
HERE = ROOT / "reproduce/inventory/generation-stops/extensions"
FOLDERS = {"household-recheck-v1": EXP/"runs/household-recheck-v1",
           "household-limit-v1": EXP/"runs/household-limit-v1",
           "limit-extension-v1": EXP/"limit_extension/.local/limit-extension-v1"}
MEASURES = ("prompt", "generated", "spare", "empty", "auxiliary")


def read(path):
    return json.loads(path.read_bytes())


def boundary(reply, cap, context):
    choice, = reply["choices"]
    u = reply["usage"]
    p, g, total = u["prompt_tokens"], u["completion_tokens"], u["total_tokens"]
    check(0 < p and 0 <= g <= cap and p+g == total <= context, "usage outside configured range")
    reason = choice["finish_reason"]
    check(reason in ("length", "stop"), "unhandled finish reason")
    key = "stop"
    if reason == "length":
        check(g == cap or total == context, "length without either boundary")
        key = "both" if g == cap and total == context else "output" if g == cap else "context"
    message = choice["message"]
    return dict(prompt=p, generated=g, spare=context-total, boundary=key,
                empty=int(not message.get("content")), auxiliary=int(bool(message.get("reasoning_content"))))


def sentences(text):
    return Counter(s.strip() for s in re.findall(r"[^.!?]+[.!?]", text) if s.strip())


def image_pairs():
    roots = (OLD/"full_image", OLD/"full_image_v2")
    configs = [read(p/"config.json") for p in roots]
    check([(c.pop("max_tokens"), c.pop("context")) for c in configs] == [(1536, 4096), (4096, 8192)]
          and configs[0] == configs[1], "014 settings differ")
    images = {}
    for model in ("qwen", "gemma"):
        for mode in ("description", "direct"):
            paths = [{p.name:p for p in (base/model).glob("*-"+mode+".json")} for base in roots]
            check(len(paths[0]) == 40 and set(paths[0]) == set(paths[1]), "expected 40 images per condition")
            for name in sorted(paths[0]):
                old, new = [read(p[name]) for p in paths]
                check(all(old[k] == new[k] for k in ("image_id", "image_sha256", "mode", "prompt"))
                      and old["mode"] == mode and old["image_id"]+"-"+mode+".json" == name,
                      "different 014 source or prompt")
                i, sha = old["image_id"], old["image_sha256"]
                check(images.setdefault(i, sha) == sha, "014 image changed")
                x, y = old["request_settings"], new["request_settings"]
                check((x.pop("max_tokens"), y.pop("max_tokens")) == (1536, 4096) and x == y,
                      "014 request settings differ")
                replies = [json.loads(r["response_text"]) for r in (old, new)]
                a, b = [boundary(r, c, n) for r, c, n in zip(replies, (1536, 4096), (4096, 8192))]
                check(a["prompt"] == b["prompt"], "014 input lengths differ")
                for row, reply in zip((old, new), replies):
                    check(row["http_status"] == 200 and row["finish_reason"] == reply["choices"][0]["finish_reason"],
                          "014 status mismatch")
                # Only the final answer string is compared. An unchanged prefix is not a decoder trace.
                first, later = [r["choices"][0]["message"]["content"] or "" for r in replies]
                top = then = "-"
                if mode == "description" and a["boundary"] != "stop":
                    patterns = sentences(first)
                    if patterns:
                        phrase, top = patterns.most_common(1)[0]
                        then = sentences(later)[phrase]
                yield dict(model=model, mode=mode, image=i, sha256=sha, prompt=a["prompt"],
                           first=a["boundary"], later=b["boundary"], tokens1=a["generated"],
                           tokens2=b["generated"], spare1=a["spare"], spare2=b["spare"],
                           chars1=len(first), chars2=len(later), same=int(first == later),
                           prefix=int(later.startswith(first)), sentence1=top, sentence2=then)
    check(len(images) == 40, "different 014 image sets")


def changes():
    reports = [json.loads(line) for line in (REPORTS/"changes.jsonl").read_bytes().splitlines()]
    check(len(unique(reports, "source")) == 300, "wrong 016 source count")
    for row in reports:
        arms = row["arms"]
        cut = arms["original"]["status"] == "truncated"
        check(cut == (row["group"] == "truncated"), "wrong original status")
        if cut:
            check(arms["original"]["answer"] is None and arms["extend"]["status"] == "ok",
                  "unexpected answer after extension")
            if "repeat" in arms:
                check(arms["repeat"]["status"] == "truncated", "repeat did not truncate")
            yield row


def arm(root, ref, limit):
    check(re.fullmatch("[0-9a-f]{32}", ref["attempt"]) and
          ref["ref"] == f"raw/{ref['attempt'][:2]}/{ref['attempt']}", "wrong request reference")
    path = root/ref["ref"]
    request = read(path/"input.json")
    check(request["model"] == "G" and request["settings"].pop("max_tokens") == limit, "wrong settings")
    output = read(path/"output.json")
    raw = (path/"response.bin").read_bytes()
    body = json.loads(raw)
    r = output["result"]
    check(sha256(raw).hexdigest() == ref["response"] == r["response_sha256"]
          and output["outcome"] == ref["status"] and r.get("data", {}).get("answer") == ref["answer"]
          and r["http_status"] == 200 and r["usage"] == body["usage"]
          and r["finish_reason"] == body["choices"][0]["finish_reason"], "016 reply not linked to report")
    check(re.fullmatch("G-[0-9a-f]+", r["server"]), "unexpected model ID")
    folder = root/"servers"/r["server"]
    props = read(folder/"props.json")
    cmd = read(folder/"start.json")["cmd"]
    check(cmd.count("--port") == 1 and props["total_slots"] == 1 and
          props["default_generation_settings"]["n_ctx"] == 8192, "wrong context")
    cmd[cmd.index("--port")+1] = "PORT"
    result = boundary(body, limit, 8192)
    return request, cmd, result


def measurements(rows):
    for row in rows:
        same = None
        for name, cap in [("original", 512), ("extend", 1536), ("repeat", 512)]:
            if name not in row["arms"]:
                continue
            x = row["arms"][name]
            request, command, result = arm(FOLDERS[x["run"]], x, cap)
            if same is None:
                same = request, command
            check(same == (request, command), "different prompt, image, launch or sampling settings")
            yield dict(source=row["source"], arm=name, run=x["run"], attempt=x["attempt"],
                       response=x["response"], cap=cap, **result)


def validate(rows, records):
    lookup = unique(records, "source", "arm")
    unique(records, "attempt")
    for row in rows:
        before = None
        for name, cap in [("original", 512), ("extend", 1536), ("repeat", 512)]:
            if name not in row["arms"]:
                continue
            ref = row["arms"][name]
            r = dict(lookup.pop((row["source"], name)))
            check(all(r[key] == ref[key] for key in ("attempt", "run", "response"))
                  and int(r["cap"]) == cap, "016 identifier mismatch")
            for key in MEASURES:
                r[key] = int(r[key])
            check(r["empty"] in (0, 1) and r["auxiliary"] in (0, 1)
                  and 0 < r["prompt"] and r["spare"] > 0
                  and r["generated"] + r["prompt"] + r["spare"] == 8192, "016 usage mismatch")
            if before is None:
                before = r
            check(r["prompt"] == before["prompt"], "input length changed")
            if name == "extend":
                check(r["boundary"] == "stop" and not r["empty"] and 0 < r["generated"] <= cap,
                      "016 extended answer incomplete")
                answer = ref["answer"]
                hold = answer in ("other", "uncertain", None)
                matched = row["truth"] is not None
                correct = matched and row["truth"] == answer
                check(correct == ref["correct"], "wrong product comparison")
                yield dict(source=row["source"], sample=row["sample"], repeat=int("repeat" in row["arms"]),
                           first=before["generated"], later=r["generated"], delta=r["generated"]-before["generated"],
                           prompt=r["prompt"], empty=before["empty"], auxiliary=before["auxiliary"],
                           matched=int(matched), held=int(hold), correct=int(correct),
                           wrong=int(matched and not correct and not hold))
            else:
                check(r["boundary"] == "output" and r["generated"] == cap, "not an output-cap stop")
    check(not lookup, "unexpected extra measurements")


def summarize(pairs, key):
    usage = [r["later"] for r in pairs]
    check(usage, "no extensions")
    tally = lambda k: sum(r[k] for r in pairs)
    return dict(sample=key, n=len(pairs), repeat_cut=tally("repeat"), empty=tally("empty"),
                auxiliary=tally("auxiliary"), min=min(usage), median=median(usage), max=max(usage),
                **{"le"+str(t):sum(x <= t for x in usage) for t in (512, 640, 768, 1024, 1280, 1536)},
                matched=tally("matched"), correct=tally("correct"), wrong=tally("wrong"),
                held_matched=sum(r["held"] and r["matched"] for r in pairs),
                unmatched_returned=sum(not r["held"] and not r["matched"] for r in pairs))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", action="store_true", help="also check 102 original 016 requests and server settings")
    ap.add_argument("--write", action="store_true", help="create missing tables from the raw runs")
    args = ap.parse_args()
    if args.write and not args.raw:
        ap.error("--write needs --raw")
    groups = list(changes())
    check(Counter(x["sample"] for x in groups) == {"pilot24": 8, "remaining276": 39}, "wrong subsets")
    if args.raw:
        logs = list(measurements(groups))
    else:
        with (HERE/"usage016.tsv").open(encoding="utf8", newline="") as f:
            logs = list(csv.DictReader(f, delimiter="\t"))
    check(len(logs) == 102, "wrong number of measurements")
    pairs = list(validate(groups, logs))
    summary = []
    arms = read(REPORTS/"summary.json")["inference"]["arms"]
    for key in ("all", "pilot24", "remaining276"):
        subset = [r for r in pairs if key == "all" or r["sample"] == key]
        line = summarize(subset, key)
        recorded = arms[key+"/truncated/all/extend"]
        check(all(line[k] == recorded.get(k, 0)
                  for k in ("n", "matched", "correct", "wrong", "held_matched", "unmatched_returned"))
              and recorded["ok"] == line["n"] and recorded["tokens"] == sum(r["later"] for r in subset),
              "016 report differs from extensions")
        summary.append(line)
    result = {"pairs014.tsv": tsv(list(image_pairs())), "usage016.tsv": tsv(logs),
              "pairs016.tsv": tsv(pairs), "summary016.tsv": tsv(summary)}
    write_or_verify(HERE, result, args.write)


if __name__ == "__main__":
    main()
