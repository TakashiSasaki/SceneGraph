"""Read-only inventory and SHA-256 checks for the 05 development snapshot."""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent
E = PLAN.parent
ROOT = E.parents[1]
sys.path.insert(0, str(PLAN))
import signals  # Only the old asset inventory, never the queue collector.


def check(value, wanted, what):
    if value != wanted:
        raise ValueError(f"{what}: {value!r} != {wanted!r}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Sources:
    def __init__(self):
        self.index = {}

    def track(self, path, digest, expected=None):
        name = (E / path).resolve().relative_to(ROOT).as_posix()
        if expected is not None:
            check(digest, expected, name)
        check(self.index.setdefault(name, digest), digest, "changed while reading " + name)
        return digest

    def pin(self, path, expected=None):
        return self.track(path, file_hash(E / path), expected)

    def read(self, path, expected=None):
        data = (E / path).read_bytes()
        self.track(path, sha(data), expected)
        return data

    def json(self, path):
        return json.loads(self.read(path))

    def lines(self, path, expected=None):
        return [json.loads(line) for line in self.read(path, expected).splitlines()]

    def table(self, path):
        return list(csv.DictReader(io.StringIO(self.read(path).decode("utf-8-sig")), delimiter="\t"))


def inventory(src):
    base, _ = signals.media(True)
    for name, digest in base["manifests"].items():
        src.pin(name, digest)
    info = base["inventory"]
    recordings = {
        "TUM": info["tum"]["clips"], "EgoViz": info["ego"]["clips"],
        "storage": info["storage"]["recordings"], "external": info["external"]["clips"],
        "YCB": len({v["scene_id"] for v in src.lines("household_media/truth.jsonl")}),
    }
    photos, unique = {}, set()
    for manifest in ("inputs/public.jsonl", "books_media/inputs.jsonl", "rack_media/inputs.jsonl",
                     "bin_media/inputs/wisdom.jsonl", "bin_media/inputs/armbench.jsonl",
                     "bin_counts/holdout/inputs.jsonl"):
        rows = src.lines(manifest)
        photos[manifest] = len(rows)
        root = E / "books_media" if manifest.startswith("books_media") else ROOT
        for row in rows:
            unique.add(src.pin(root / row["path"], row["sha256"]))
    for path in ("books_media/credits.jsonl", "rack_media/credits.jsonl",
                 "bin_media/reference/wisdom.json", "bin_media/reference/armbench.json",
                 "bin_counts/holdout/cohort.json", "bin_counts/holdout/mapping.jsonl"):
        src.pin(path)
    dup = src.json("objects_replica/media/duplicates/reports/summary.json")["source_sha256"]
    for folder, name, count in (("objects_media", "old56", 56), ("objects_replica/media", "new60", 60)):
        rows = src.lines(folder + "/images.jsonl", dup[name]["images_jsonl"])
        credits = src.lines(folder + "/credits.jsonl", dup[name]["credits_jsonl"])
        check((len(rows), len(credits)), (count, count), name)
        check({(x["id"], x["sha256"]) for x in rows},
              {(x["id"], x["sha256"]) for x in credits if x["page_url"] and x["author"]
               and x["dataset_license"] == "https://creativecommons.org/licenses/by/2.0/"}, name)
        photos[folder] = len(rows)
        for row in rows:
            unique.add(src.pin(E / folder / row["path"], row["sha256"]))
    check(len(unique), sum(photos.values()), "unique stand-alone photo hashes")

    nested = src.json("nested_media/verification.json")
    nested_files = src.lines("nested_media/attribution.jsonl", nested["sources"])
    frames = src.lines("nested_media/inputs/nested.jsonl", nested["inputs"])
    src.pin("nested_media/sample_frames.jsonl", nested["schedule"])
    for r in nested_files:
        src.pin(E / "nested_media/.local" / r["file"], r["sha256"])
    for r in frames:
        src.pin(ROOT / r["path"], r["sha256"])
    check({x["clip_id"] for x in frames}, {x["clip_id"] for x in nested_files}, "nested clips")
    recordings["nested"] = len(nested_files)

    pm = E / "perception_media"
    videos = src.json(pm / "fetch_receipt.json")["videos"]
    repro = src.json(pm / "reproduction.json")
    samples = src.lines(pm / "inputs.jsonl", repro["inputs"])
    src.pin(pm / "CREDITS.md")
    sample = src.json(pm / "sampling.json")
    src.pin(pm / ".local/reference.jsonl", sample["reference"])
    ids = set(repro["clips"])
    check(ids, {r["id"] for r in videos}, "download")
    check(ids, {r["clip"] for r in samples}, "samples")
    check(ids, set(sample["selected"]), "selection")
    src.pin(pm / "selected_ids.txt", sample["video_ids"])
    for name, digest in sample["archive"].items():
        src.pin(ROOT / ".local/data/perception016" / name, digest)
    check(len(ids), len(videos), "distinct clips")
    recordings["Perception Test"] = len(ids)
    for v in videos:
        clip = repro["clips"][v["id"]]
        check(src.pin(ROOT / v["path"], v["sha256"]), clip["source"], v["id"])
        src.pin(pm / ".local/pts" / (v["id"] + ".jsonl"), clip["timeline"])
    for row in samples:
        src.pin(pm / row["path"], row["sha256"])
    check((len(samples), sum(r["detection"] for r in samples)), (1204, 620), "Perception Test")

    dense = src.json("dense_media/provenance.json")
    images = src.lines("dense_media/inputs.jsonl", dense["inputs"])
    labels = src.lines("dense_media/reference.jsonl", dense["reference"])
    check({r["id"] for r in images}, {r["id"] for r in labels}, "dense")
    check((len(labels), len({r["id"] for r in images})), (32, 32), "dense records")
    for row in images:
        src.pin(ROOT / row["path"], row["sha256"])
    folder = ROOT / ".local/data/dense016"
    for file, digest in dense["files"].items():
        src.pin(folder / file, digest)
    for r in [dense["table"], *dense["ranges"].values()]:
        src.pin(folder / f"val-{r['start']}-{r['end']}.bin", r["sha256"])
    synthetic = {"synthetic": info["synthetic"]["input"], "render": info["render"]["frames"],
                 "render_later": info["render"]["later"], "dense": len(images)}
    totals = [sum(r.values()) for r in (recordings, photos, synthetic)]
    check(totals, [61, 238, 518], "inventory")
    return dict(recordings=recordings, photos=photos, synthetic=synthetic, totals=totals,
                checked_baseline=base["checked_files"], perception_samples=len(samples),
                perception_decoded=sum(v["frames"] for v in repro["clips"].values()),
                nested_samples=len(frames), visible=sum(len(x["objects"]) for x in labels),
                hidden=sum(len(x["hidden"]) for x in labels),
                dense20=sum(len(x["objects"]) >= 20 for x in labels))
