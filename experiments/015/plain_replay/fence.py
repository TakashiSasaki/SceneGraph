"""Additional post-hoc X01 sensitivity check after observing fenced Gemma responses."""
import argparse
import re
from replay import HERE, RUN, MODES, LOCK, EXP, core, check, evidence, parse, tally, read, sha, digest, packed

FENCE = re.compile(r"\A[ \t\r\n]*\x60{3}json[ \t]*\r?\n(?P<body>.+?)\r?\n\x60{3}[ \t\r\n]*\Z", re.DOTALL)


def unwrap(text):
    m = FENCE.fullmatch(text)
    if m and "\x60\x60\x60" not in m["body"]:
        return m["body"]
    return text


def measure(model):
    records = evidence(model)
    old = read(HERE/model/"summary.json")
    check(sha(HERE/model/"cases.jsonl")==old["responses"] and
          old["rules"]==sha(HERE/"PROTOCOL.md") and old["code"]==sha(HERE/"replay.py"),"baseline changed")
    for r in records:
        out = read(RUN/r["path"]/"output.json")
        text = (out.get("result") or {}).get("text") or ""
        new = unwrap(text)
        r["wrapper"] = new != text
        r["raw_text_sha256"] = digest(text.encode())
        r["payload_sha256"] = digest(new.encode())
        r["variants"] = {k:parse(model,new,k,out["outcome"]) for k in MODES}
    path = EXP/"dataset/evaluation/dev40-annotations.jsonl"
    base = read(LOCK.parent/"dev40-v1.json")
    check(sha(path)==base["annotation_sha256"] and sha(core.ALIASES)==base["aliases_sha256"],"scoring changed")
    gt = {r["id"]:r for r in core.prefix(path)}
    first = [r for r in records if r["no"]==1]
    other = [r for r in records if r["selected"]]
    summary = dict(first=tally(first,gt), selected=tally(other,gt), source=sha(HERE/model/"summary.json"),
                   wrapped=sum(x["wrapper"] for x in first), code=sha(__file__))
    blob = b"".join(packed(x)+b"\n" for x in records)
    if not summary["wrapped"]:
        check(summary["first"]==old["first"] and summary["selected"]==old["selected"], "non-fence drift")
    return dict(summary, cases=digest(blob)), blob


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    for m in "QG":
        report, cases = measure(m)
        for name, buf in [("unwrapped.json",packed(report)+b"\n"),("unwrapped.jsonl",cases)]:
            path = HERE/m/name
            if args.save and not path.exists():
                with path.open("xb") as f:
                    f.write(buf)
            check(path.read_bytes()==buf,"changed analysis")
        print(m,report["wrapped"],dict(report["first"]["totals"]["strict"]),
              dict(report["first"]["totals"]["both"]),dict(report["first"]["strict_errors"]),digest(report))
