"""Compare the fixed 64-character period test to a full-length suffix scan, offline."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

import generation_limits as gl
from generation_limits import audit, check, td, tsv, unique, write_or_verify


def wider(text):
    """Use borders of reversed prefixes to find the longest exactly tiled suffix.

    The shortest period yields the most copies for an equal span. Keep the original
    minima (8 whole tiles and 64 characters), including its whitespace exclusion.
    A rotated block at the end is counted in the same way as in periodic_end().
    """
    reverse = text[::-1]
    border = [0]*len(text)
    best = (0, 0, 0)
    for i in range(1, len(reverse)):
        j = border[i-1]
        while j and reverse[j] != reverse[i]:
            j = border[j-1]
        if reverse[j] == reverse[i]:
            j += 1
        border[i] = j
        n = i+1
        w = n-j
        if n >= 64 and n % w == 0 and n // w >= 8 and reverse[:w].strip():
            best = (n, n//w, w)
    return best


def inside_field(text, span):
    """Name a field only if the entire repeated suffix is inside its unfinished JSON string."""
    if not span:
        return "-"
    pos, key = 0, None
    while (start := text.find('"',pos)) != -1:
        between = text[pos:start].strip()
        try:
            value, end = json.decoder.scanstring(text,start+1,True)
        except ValueError as e:
            if ("Unterminated string" in str(e) and key and between == ":"
                    and start+1 <= len(text)-span):
                return key if key in {"label","color","text","kind","id","object_id",
                                      "subject_id","predicate"} else "other"
            return "-"
        key = None if between == ":" else value
        pos = end
    return "-"


def analyze(call, raw):
    check(all(call[k] == raw[k] for k in ("run","task","attempt")) and
          call["response"] == audit.digest(raw["raw"].encode()), "unmatched raw response")
    text = json.loads(raw["raw"])["choices"][0]["message"]["content"]
    check(call["body"] == audit.digest(text.encode()), "changed final answer")
    fixed = gl.periodic_end(text)
    check(fixed == tuple(int(call[k]) for k in ("periodic_chars","copies","period")), "fixed check changed")
    span, copies, period = wider(text)
    check((span,copies,period) >= fixed and span == copies*period and
          (not span or text.endswith(text[-period:]*copies)), "not an exact suffix")
    graph = call["output"] == "graph"
    field = inside_field(text, span) if graph else "-"
    old = int(call["signal"]) if "signal" in call else "-"
    check((call["outcome"] == "truncated") == (call["boundary"] != "stop"), "unexpected cutoff")
    return dict(clip=call.get("clip",call["sample"]), model=call["model"], output=call["output"],
                attempt=call["attempt"], task=call["task"], outcome=call["outcome"], boundary=call["boundary"],
                total_chars=len(text), fixed=fixed[0], fixed_width=fixed[2], old_signal=old,
                span=span, copies=copies, width=period, extra=int(span > 0 and not fixed[0]),
                missed=int(span > 0 and old == 0) if old != "-" else "-", field=field)


def scan(folder):
    calls = list(td.rows(folder/"calls.tsv.gz"))
    unique(calls, "attempt")
    files = defaultdict(dict)
    for call in calls:
        files[call["raw_file"]][call["attempt"]] = call
    out = []
    for src, group in files.items():
        path = (audit.ROOT/src).resolve()
        check(path.is_relative_to(gl.HERE.parent.resolve()) and path.name == "responses.jsonl.gz",
              "unexpected response location")
        with gzip.open(path, "rb") as f:
            for raw in map(json.loads,f):
                if raw["attempt"] in group:
                    out.append(analyze(group.pop(raw["attempt"]),raw))
        check(not group, "missing record")
    check(len(out) == len(calls), "missing calls")
    return sorted(out, key=lambda r:(r["task"], r["attempt"]))


def groups(rows, baseline):
    data = []
    for clip in ([] if baseline else ["all"]) + sorted({r["clip"] for r in rows}):
        block = [r for r in rows if clip == "all" or r["clip"] == clip]
        for model, output in sorted({(r["model"],r["output"]) for r in block}):
            for outcome in ("truncated","ok","invalid"):
                chunk = [r for r in block if (r["model"],r["output"],r["outcome"]) == (model,output,outcome)]
                hits = sum(bool(r["span"]) for r in chunk)
                old = sum(bool(r["fixed"]) for r in chunk)
                extra = sum(r["extra"] for r in chunk)
                check(old+extra == hits, "fixed match not covered")
                data.append(dict(clip=clip,model=model,output=output,outcome=outcome,calls=len(chunk),
                                 fixed=old,wider=hits,extra=extra,
                                 missed=sum(r["missed"] for r in chunk) if not baseline else "-",
                                 in_label=sum(r["field"]=="label" for r in chunk),
                                 other_field=sum(r["field"] not in ("-","label") for r in chunk),
                                 max_width=max((r["width"] for r in chunk),default=0)))
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    scope = ap.add_mutually_exclusive_group(required=True)
    scope.add_argument("--through", type=int, choices=range(1,7))
    scope.add_argument("--baseline", action="store_true", help="only the 2419 earlier limit diagnostics")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    folder = gl.HERE if a.baseline else td.BASE/"paired"/f"through-{a.through}"
    rows = scan(folder)
    n = 2419 if a.baseline else 4*sum(td.CLIPS[k] for k in td.indices(a.through))
    check(len(rows) == n, "wrong frame sample")
    write_or_verify(folder, {"periods.tsv":tsv(groups(rows,a.baseline)),
                             "period-calls.tsv.gz":tsv(rows)},a.write)


if __name__ == "__main__":
    main()
