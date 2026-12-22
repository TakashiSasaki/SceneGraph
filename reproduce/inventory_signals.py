"""Replay a previously frozen repetition indicator without modifying trial outcomes."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re
import sys

import panel_inventory as inv
from panel_inventory import require, log, locate, DIR, OUTPUT, EX

sys.path.insert(0, str(EX/"016/scope_grid/prefix"))
import signals

ORIGINAL = OUTPUT/"cpu-inventory-first"
SIGNAL_FILE = Path(signals.__file__).resolve()
require(SIGNAL_FILE == EX/"016/scope_grid/prefix/signals.py", "unexpected rules module")
require(log.sha(SIGNAL_FILE) == "0d247daa230ede10564bde970ce19fd13eb408d6de841316f7c4b6814b88f367",
        "changed prefix rules")


def original():
    design, jobs = inv.design()
    inv.compare_plan(design, jobs)
    require(ORIGINAL.resolve()==ORIGINAL, "redirected source")
    reference = inv.evaluate(ORIGINAL, inv.config(design,4), jobs)
    require(reference == log.read(ORIGINAL/"comparison.json"), "old inventory changed")
    locate.materialize(DIR/"totals.tsv", inv.pools.table(reference), False)
    return reference


def features(text):
    flags = signals.detect(text)
    first = flags.get("main")
    if first:
        require(signals.detect(text[:first]).get("main") == first and
                "main" not in signals.detect(text[:first-1]), "noncausal boundary")
    field, label_number = "-", None
    try:
        json.loads(text)
    except json.JSONDecodeError as exc:
        field = "other"
        if exc.msg.startswith("Unterminated string"):
            k = re.search(r'"(label|text|color|kind|id)"\s*:\s*$',text[:exc.pos])
            if k:
                field = k[1]
                if field == "label":
                    label_number = len(re.findall(r'"label"\s*:',text[:exc.pos]))
    return dict(length=len(text), field=field, label_number=label_number, early=flags.get("early"), main=first,
                strict=flags.get("strict"), remaining=len(text)-first if first else 0)


def measure(folder, calls):
    result = []
    for row in calls:
        attempt = row["attempt"]
        path = folder/"raw"/attempt[:2]/attempt/"response.bin"
        require(path.resolve()==path and path.is_relative_to(folder) and re.fullmatch("[0-9a-f]{32}", attempt),
                "wrong response")
        source = None
        if row["text"] is not None:
            require(log.sha(path)==row["response"], "changed raw output")
            source = log.read(path)["choices"][0]["message"]["content"]
            require(log.digest(source.encode())==row["text"], "changed content")
        flags = features(source) if source is not None else dict.fromkeys(features(""))
        result.append(dict(task=row["task"], outcome=row["outcome"], attempt=attempt,
                           tokens=(row["tokens"] or {}).get("completion_tokens"), **flags))
    require(len(result)==len({x["task"] for x in result}), "duplicate result")
    return result


def table(rows):
    columns = list(rows[0])
    return ("\t".join(columns)+"\n"+"".join(
        "\t".join("-" if r[k] is None else str(r[k]) for k in columns)+"\n" for r in rows)).encode()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",action="store_true")
    args=cli.parse_args()
    rows=measure(ORIGINAL,original()["calls"])
    locate.materialize(DIR/"repetition.tsv",table(rows),args.export)
    print(len(rows), "requests, grouped by model, status and main indicator",
          Counter((r["task"][0], r["outcome"], bool(r["main"])) for r in rows))
