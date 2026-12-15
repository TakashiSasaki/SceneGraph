"""Compare journal UTC windows against the attempt function timers. Never adjust either series."""
import argparse
from itertools import groupby
import math

from reduce import Frozen, csv_table, span, require, stage_table, static, target


def breakdown(stage,attempts):
    measured = [a for a in attempts if a["duration_s"] is not None]
    diffs = [(span(a["end"],a["start"])-a["duration_s"],a["attempt_id"],a["task_id"]) for a in measured]
    anomaly = min(diffs,default=(None,None,None))
    return dict(group=stage["group"],stage=stage["stage"],index=stage["index"],pid=stage["pid"],
                start=stage["start"],end=stage["end"],utc_stage_s=stage["elapsed_s"],
                recorded_s=stage["attempt_s"],attempts=len(attempts),unknown=len(attempts)-len(measured),
                utc_attempts_s=math.fsum(span(a["end"],a["start"]) for a in measured),
                shorter_than_timer=sum(x[0]<0 for x in diffs),min_difference_s=anomaly[0],
                min_attempt=anomaly[1],min_task=anomaly[2])


def clocks(data):
    rows = []
    for r in data["runs"].values():
        view = Frozen(r)
        for w in stage_table(view):
            attempts = [a for a in view.by_id.values() if a["stage"]==w["index"]]
            rows.append(breakdown(w,attempts))
    rows.sort(key=lambda r:r["start"])
    intervals = []
    for pid,sequence in groupby(rows,key=lambda w:w["pid"]):
        windows = list(sequence)
        elapsed = span(windows[-1]["end"],windows[0]["start"])
        gaps = [span(b["start"],a["end"]) for a,b in zip(windows,windows[1:])]
        shown = sum(w["utc_stage_s"] for w in windows)
        require(math.isclose(elapsed,shown+sum(gaps),abs_tol=1.e-6), "clock accounting")
        intervals.append(dict(pid=pid,stages=len(windows),start=windows[0]["start"],end=windows[-1]["end"],
                              steps=" ".join(w["group"]+"/"+w["stage"] for w in windows),
                              utc_span_s=elapsed,utc_stages_s=shown,utc_between_stages_s=sum(gaps),
                              negative_intervals=sum(x<0 for x in gaps)))
    return {"clocks.csv":csv_table(rows),"intervals.csv":csv_table(intervals)}


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    for name,buf in clocks(static(args.name)).items():
        file = target(args.name)/name
        if args.save and not file.exists():
            with file.open("xb") as stream:
                stream.write(buf)
        require(file.is_file() and file.read_bytes()==buf,"missing or changed "+name)
    print("checked both clocks")
