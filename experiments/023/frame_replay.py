"""Frame-level replay of a single cumulative TUM 944 archive, including inherited attempts."""
import argparse
from collections import defaultdict
from decimal import Decimal
import gzip
import json
import re
from statistics import median

from label_watch import observe
from replay import HERE, get_archive, period, put, require, rows, sha, table, tsv

SNAPSHOT = "sg021-tum-g-20270102-s2"
ARCHIVE_SHA = "abd1b7ecc18a60d516383da1a1b5789672bfe3d12e0ed339bad5d9f3201b0df8"


def replay(run, download):
    require(re.fullmatch(r"sg021-tum-g-[0-9]{8}-[a-z]+[12]", run), "unexpected run")
    info, calls = rows(run, 944)
    require(info["name"] == "fs-v1-tum-freiburg1_desk-k2-G.zip", "archive identity")
    if run == SNAPSHOT:
        require(info["sha256"] == ARCHIVE_SHA and len(calls) == 3564, "snapshot changed")
    intervals = []
    for row in table((HERE.parent/"021/continuations.tsv").read_bytes()):
        if row["number"] != "944":
            continue
        if row["run"] != run:
            _, previous = rows(row["run"], 944)
            require(calls[:len(previous)] == previous and len(previous) == int(row["calls"]),
                    "changed ancestor")
        require(int(row["calls"]) >= len(intervals), "cumulative order")
        intervals.extend([row["run"]] * (int(row["calls"])-len(intervals)))
        if row["run"] == run:
            break
    require(len(intervals) == len(calls) and row["run"] == run, "unknown interval")
    with get_archive(944, run, info, download) as z:
        for call, first in zip(calls, intervals, strict=True):
            key = call["attempt"]
            require(call["model"] == "G" and re.fullmatch("[a-f0-9]{32}", key), "attempt identity")
            text = ""
            tokens = int(call["generated_tokens"] or 0)
            if call["response_sha256"] != "-":
                raw = z.read(f"raw/{key[:2]}/{key}/response.bin")
                require(sha(raw) == call["response_sha256"], "response hash")
                obj = json.loads(raw)
                if call["outcome"] != "http_error":
                    choice, = obj["choices"]
                    text = choice["message"]["content"]
                    require(isinstance(text, str) and choice["finish_reason"] == call["finish"]
                            and obj["usage"]["completion_tokens"] == tokens, "response metadata")
            else:
                require(not tokens and call["outcome"] == "failed", "missing response")
            alerts = []
            chunks = ({"choices": [{"delta": {"content": text[i:i+37]}}]} for i in range(0, len(text), 37))
            for _ in observe(chunks, alerts.append, relations=True, scene_text=True):
                pass
            strong = [a for a in alerts if a.get("minimum", a.get("minimum_text")) == 3072]
            end_period = period(text) if tokens == 4096 else 0
            require(end_period == int(call["repeat_period_at_limit"] or 0), "terminal mismatch")
            yield dict(frame=call["frame"], first_run=first, attempt=key, stage=call["stage"],
                       outcome=call["outcome"], duration_s=call["duration_s"], tokens=tokens,
                       end_period=end_period, chars=len(text),
                       kind=strong[0]["kind"] if strong else "-", at=strong[0]["at"] if strong else 0)


def group(rows):
    def seconds(rr):
        return sum((Decimal(x["duration_s"]) for x in rr), Decimal(0)).quantize(Decimal(".001"))
    periodic = [r for r in rows if int(r["end_period"])]
    cap = [r for r in rows if int(r["tokens"]) == 4096]
    accepted = [r for r in rows if r["outcome"] == "ok"]
    early = [r for r in periodic if 0 < int(r["at"]) < int(r["chars"])]
    left = [100*(1-int(r["at"])/int(r["chars"])) for r in early]
    return dict(first_run=rows[0]["first_run"], last_run=rows[-1]["first_run"],
                calls=len(rows), request_s=seconds(rows), ok=len(accepted),
                ok_strong=sum(bool(int(r["at"])) for r in accepted),
                at_cap=len(cap), cap_s=seconds(cap), periodic=len(periodic),
                periodic_s=seconds(periodic), early_periodic=len(early),
                median_left_pct=round(median(left), 3) if left else "-",
                early_cap=sum(0 < int(r["at"]) < int(r["chars"]) for r in cap),
                strong_other=sum(int(r["at"]) > 0 and r["outcome"] != "ok"
                                 and int(r["tokens"]) != 4096 for r in rows))


def summarize(run, rr):
    require(len(set(r["attempt"] for r in rr)) == len(rr), "duplicated request")
    _, calls = rows(run, 944)
    by_frame = defaultdict(list)
    for r, call in zip(rr, calls, strict=True):
        require(all(r[k] == call[k] for k in ("frame", "attempt", "stage", "outcome", "duration_s"))
                and int(r["tokens"]) == int(call["generated_tokens"] or 0)
                and int(r["end_period"]) == int(call["repeat_period_at_limit"] or 0)
                and 0 <= int(r["at"]) <= int(r["chars"]), "ledger mismatch")
        by_frame[r["frame"]].append(r)
    row, = [r for r in table((HERE.parent/"021/continuations.tsv").read_bytes())
            if r["number"] == "944" and r["run"] == run]
    done = int(row["sealed"])
    require(len(by_frame) == done + int(row["partial_frame"] != "-"), "frame coverage")
    for i, (frame, part) in enumerate(by_frame.items(), 1):
        if i > done:
            require(frame == row["partial_frame"] and len(part) == int(row["calls_in_partial"]), "partial")
        yield dict(index=i, frame=frame, complete=int(i <= done), **group(part))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--download", action="store_true")
    parser.add_argument("--run", default=SNAPSHOT, help="other cumulative 944 run; print only, needs raw archive")
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--frame", help="print one frame, or all when omitted")
    display.add_argument("--total", action="store_true", help="group only completed frames")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target = HERE/"frame-trials.tsv.gz"
    report = HERE/"frame-times.tsv"
    fixed = args.run == SNAPSHOT
    if args.offline or args.download:
        raw = tsv(list(replay(args.run, args.download)))
        if args.write:
            require(fixed, "only the reference run can be saved")
            put(target, raw, compress=True)
        if fixed:
            require(raw == gzip.decompress(target.read_bytes()), "changed alerts")
    else:
        require(fixed and not args.write, "request a replay from an archive")
        raw = gzip.decompress(target.read_bytes())
    trials = table(raw)
    frames = list(summarize(args.run, trials))
    if args.write:
        put(report, tsv(frames))
    if fixed:
        require(tsv(frames) == report.read_bytes(), "changed frame report")
    if args.total:
        sealed = [r for r in frames if r["complete"]]
        ids = {r["frame"] for r in sealed}
        totals = group([r for r in trials if r["frame"] in ids])
        totals.update(frames=len(ids), periodic_frames=sum(r["periodic"] > 0 for r in sealed),
                      frames_with_miss=sum(r["periodic"] > r["early_periodic"] for r in sealed),
                      median_calls=median(r["calls"] for r in sealed),
                      median_request_s=median(r["request_s"] for r in sealed))
        print(tsv([totals]).decode().strip())
    else:
        selected = [r for r in frames if not args.frame or args.frame == r["frame"]]
        require(selected, "no matching frame")
        print(tsv(selected).decode().strip())
