"""Connect each pre-registered R1 record to an image and an executable run."""
import csv
import gzip
import io
import os
from pathlib import Path
import sys
from functools import lru_cache
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP), str(EXP/"frame_inputs")]
# scan_inputs constrains CPU-only scans. Do not pass those settings to llama-server.
with patch.dict(os.environ, {}):
    from replay_inputs import packets, catalog, schedule, frames, METHODS
from recognition import digest, packed, sha, read, ROOT, write

BOX = "ego_7115c084e3af"
PARTS = ("k2", "equal", "rest", "shuffle")
KINDS = ("one-global", "staged-global", "staged-local")


@lru_cache(maxsize=1)
def groups():
    by = {}
    for r in catalog()[1]:
        by.setdefault((r["dataset"], r["clip_id"]), []).append(r)
    return by


def part(row, method):
    if method == "K4":
        return "shuffle"
    if "K2" in row["selected"]:
        return "k2"
    return "equal" if "K1_equal" in row["selected"] else "rest"


def choose(dataset, clip, block):
    rows = groups()[dataset, clip]
    if block not in PARTS:
        raise ValueError("invalid block")
    method = "K4" if block == "shuffle" else "K3"
    return [r for r in schedule(rows, method) if part(r, method) == block]


def video(dataset, clip):
    source = read(EXP/(dataset+"_sources.json"))
    item, = [v for v in source["clips"] if v["clip_id"] == clip]
    if item["sha256"] != catalog()[0]["clips"][clip]["sha256"]:
        raise ValueError("wrong video")
    return item


def location(dataset, clip, block, model, kind):
    if kind not in KINDS or model not in ("Q", "G") or block not in PARTS:
        raise ValueError("illegal registration")
    if kind != "one-global":
        return EXP/"frame_stage"/"runs"/f"fs-v1-{dataset}-{clip}-{block}-{model}"
    if block == "k2":
        return EXP/"runs"/("box-k2-v1" if clip == BOX else dataset+"-k2-v1")
    if block != "shuffle" and clip == BOX:
        return EXP/"runs"/"box-gap-v1"
    return HERE/"runs"/f"fo-v1-{dataset}-{clip}-{block}-{model}"


def arm(model, kind):
    return f"R1-{model}" + ("" if kind == "one-global" else "-"+kind)


def metadata(r):
    return dict(id=r["frame_id"].replace(":", "_"), frame_id=r["frame_id"], clip_id=r["clip_id"],
                sha256=r["sha256"], path=r["path"], t_ms=r["t_ms"], time_s=(r["t_ms"]-r["offset_ms"])/1000)


def matrix():
    with (EXP/"conditions.tsv").open(encoding="utf8", newline="") as f:
        declared = {r["condition_id"] for r in csv.DictReader(f, delimiter="\t")
                    if r["split"]=="development" and r["stage"]=="record" and r["recognition"]=="R1"}
    used = set()
    for (dataset, clip), rows in groups().items():
        for method in METHODS:
            for seq, row in enumerate(schedule(rows, method)):
                block = part(row, method)
                for model in "QG":
                    for kind in KINDS:
                        key = f"development/record/{method}/R1/{model}-{kind}/-/-"
                        if key not in declared:
                            raise ValueError("undeclared "+key)
                        used.add(key)
                        yield (key, dataset, clip, seq, row["frame_id"], row["sha256"], block,
                               location(dataset, clip, block, model, kind).relative_to(EXP).as_posix(),
                               arm(model, kind)+"/"+row["frame_id"].replace(":", "_"))
    if declared != used:
        raise ValueError("missing conditions "+str(declared-used))


def save_or_compare(path, content, save):
    if save and not path.is_file():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(content)
    if content != path.read_bytes():
        raise ValueError("changed "+path.name)


def freeze(save):
    dest = HERE/"registration"
    src = io.BytesIO()
    counts, tasks = {}, {}
    with gzip.GzipFile(fileobj=src, mode="wb", mtime=0, compresslevel=4) as z:
        z.write(b"condition_id\tdataset\tclip_id\tposition\tframe_id\timage_sha256\tblock\trun\ttask_id\n")
        for entry in matrix():
            z.write(("\t".join(map(str, entry))+"\n").encode())
            key, name, clip, seq, fid, content, block, folder, tid = entry
            unique = folder, tid
            if tasks.setdefault(unique, (name, clip, fid, content)) != (name, clip, fid, content):
                raise ValueError("collision")
            counts[key] = counts.get(key, 0)+1
    if len(counts) != 36 or len(tasks) != (16862+2100)*6:
        raise ValueError("unexpected number of frames")
    metrics = dict(counts=counts, logical=sum(counts.values()), unique_records=len(tasks),
                   input_lock=sha(EXP/"frame_inputs/reports/lock.json"),
                   matrix_sha256=digest(src.getvalue()), split_sha256=sha(Path(__file__)))
    save_or_compare(dest/"schedules.tsv.gz", src.getvalue(), save)
    save_or_compare(dest/"summary.json", packed(metrics)+b"\n", save)
    print(len(counts), metrics["logical"], metrics["unique_records"], metrics["matrix_sha256"])


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    freeze(p.parse_args().save)
