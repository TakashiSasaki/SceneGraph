"""Fixed, image-only R2 CPU pass on the synthetic retake cohort."""
import argparse
from pathlib import Path
import sys

if __name__ == "__main__" and sys.argv[1:] == ["run"]:
    from rv_cpu import prepare
    prepare()

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cpu_detection as cpu
import recognition as r
from render import DESIGN, FOLDER, PARENT, sha, digest, read, save, require

D = ["R2-D", "R2-geo", "R2-low", "R2-cap12"]
SCHEDULE = cpu.HERE / "measurements/revisit-plan-v1.json"
RUN = cpu.HERE / "runs/cpu2-revisit-v1"
FIELDS = ("id", "clip_id", "frame_id", "path", "sha256", "t_ms", "time_s")


def run_id(group):
    require(group == "v1", "wrong cohort")
    return "revisit-v1"


def input_check(row, frame):
    key = frame["id"]
    old = frame["visit"] == "baseline"
    img = ((PARENT / frame["source_t0"]) if old else (FOLDER / key)).with_suffix(".png")
    require(img.resolve().is_relative_to(r.ROOT) and
            set(row) == set(FIELDS) and row["path"] == img.relative_to(r.ROOT).as_posix() and
            all(row[k] == frame[k] for k in ("id", "clip_id", "frame_id", "t_ms")) and
            row["time_s"] == frame["t_ms"]/1000 and row["sha256"] == sha(img),
            "incorrect or non-image input "+key)


def sampling(group):
    proof = read(FOLDER/"complete.json")
    files = {name:sha(FOLDER/name) for name in ("inputs.jsonl", "receipts.jsonl")}
    require(proof["files"] == files and sha(DESIGN) == proof["design"]
            and read(FOLDER/"plan.json") == read(DESIGN), "render not finalized")
    rows = list(r.stream_rows(FOLDER/"inputs.jsonl"))
    require(len(rows) == len({p["id"] for p in rows}) == proof["total"] == 160
            and len({p["sha256"] for p in rows}) == proof["distinct_images"], "image count")
    for row,frame in zip(rows, read(DESIGN)["frames"], strict=True):
        input_check(row,frame)
    require(len(r.VOCAB) == 5 and all(q.count(".") == 10 for q in r.VOCAB), "changed vocabulary")
    return dict(run="cpu2-"+run_id(group), split="synthetic_development", photos=rows,
                conditions=D, queries=r.VOCAB, weights=sha(cpu.ASSETS),
                proof=digest(proof), script=sha(Path(__file__)), startup=sha(HERE/"rv_cpu.py"),
                detection_tasks=800, record_tasks=640)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run"))
    plan = parser.parse_args().action == "plan"
    with cpu.lock(cpu.HERE/"runs"/"cpu-detection.lock"):
        if plan:
            save(SCHEDULE, sampling("v1"))
        cpu.run("revisit", sys.modules[__name__], "v1", plan, cpu.CpuDetector)
        states = {row["task_id"]:row["state"] for row in r.stream_rows(RUN/"tasks.jsonl")}
        requested = {f"D/{p['id']}/{k}" for p in read(SCHEDULE)["photos"] for k in range(5)}
        derived = {c+"/"+p["id"] for p in read(SCHEDULE)["photos"] for c in D}
        require(len(requested) == 800 and len(derived) == 640 and set(states) == requested | derived,
                "incomplete schedule")
        print("requests", len(requested), "records", len(derived), "plan", sha(SCHEDULE))


if __name__ == "__main__":
    main()
