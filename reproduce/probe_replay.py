"""Offline replay of 36-frame and one-Hz retrieval, including optional views."""
import argparse
import json
import os
import subprocess
import sys

from restore import ROOT, require, sha

EXP = ROOT / "experiments/016"
MEDIA = EXP / "independent_media"
RUNS = MEDIA / "probe_eval/runs"
REPORTS = {
    "chunks-v1": "a080d48a963a845db2a819fd58bc46caf8f4d0987d5a8150b753bfb9a7c26aaf",
    "translation-rank-v1": "402e974bb4b06c82722d7140ae134d49ed77f82419d87a75df932af3f2d94c90",
    "translation-rank-long-v1": "5b1ba02e5d30ce52c3e16f99f11cd0cfff0f2724aa81f05360f69184ac2aa3d4",
    "video-search-v1": "12e1ceb95dea2fb0407cce5fe7c7fd5cce59a3d13cb2b957876d36166005b469",
    "video-search-long-v1": "d93f143f046b6362f185ff97b9fd936ad5722c4402ed5ecc7d06671b7debe16f",
}
CHECKS = (
    ("independent_media/acquire.py", "--check"),
    ("independent_media/probe_eval/protocol.py", "--check"),
    ("independent_media/probe_eval/score.py", "probe-v1"),
    ("probe_segments.py", "score", "chunks-v1"),
    ("probe_translated_rank.py", "score", "translate-probe-v1", "translation-rank-v1"),
    ("probe_translated_rank.py", "score", "translate-long-v1", "translation-rank-long-v1"),
    ("probe_video_rank.py", "score", "video-search-v1"),
    ("probe_video_rank.py", "score", "video-search-long-v1", "--translations", "translation-rank-long-v1"),
)
VIEWS = (
    ("probe_view.py", "translation-rank-long-v1", "experiments/016/.local/probe-view-long-v1"),
    ("video_thumbs.py",),
    ("video_view.py", "video-search-long-v1", "experiments/016/.local/video-view-v1"),
)
OUTPUTS = {
    EXP / ".local/probe-view-long-v1/index.html": "7765e6eb8e2309945f8b7e67cb9313e3c6f8556511d9ad913101e3cd17a8e676",
    EXP / ".local/video-view-v1/index.html": "2ccffabbc9161094f2c38f13fef53a446c70e13276cf4b120186c7d04452e75b",
    RUNS / "video-index-v1/thumbnails/done.json": "12ee723668de071e206058458de880a2d06a3c8b459d3ad84e79116275efa128",
}


def confirm(path, digest):
    require(path.is_file() and sha(path) == digest, "missing or different " + str(path))


def run(cmd, verbose):
    print(" ".join(cmd), flush=True)
    # Independent processes preserve the original 128- and 512-token settings.
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    args = [sys.executable, "-B", "-X", "utf8", "-u", str(EXP / cmd[0]), *cmd[1:]]
    result = subprocess.run(args, cwd=ROOT, env=env, stdout=None if verbose else subprocess.PIPE)
    if result.returncode and result.stdout:
        print(result.stdout.decode("utf8", errors="replace"))
    result.check_returncode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--views", action="store_true", help="decode the index again and rebuild both local pages")
    parser.add_argument("--verbose", action="store_true", help="show output from individual scoring scripts")
    args = parser.parse_args()
    for name, digest in REPORTS.items():
        confirm(EXP / "measurements" / (name + ".json"), digest)
    confirm(RUNS / "probe-v1/evaluation.json", "589800eb04fbc2129edd96457f6022bc18c72712b81885576a8b3936f2225411")
    for cmd in CHECKS:
        run(cmd, args.verbose)
    names = ["probe-v1", *REPORTS]
    counts = []
    for name in names:
        path = RUNS / name
        if name.startswith("video-") or name == "probe-v1":
            with (path/"rankings.jsonl").open("rb") as f:
                counts.append(sum(1 for _ in f))
        else:
            counts.append(len(json.loads((path/"ranking.json").read_bytes())))
    require(counts == [648,360,288,288,432,432], "incomplete rank tables")
    print("Verified", dict(zip(names,counts,strict=True)), "total", sum(counts))
    if args.views:
        for cmd in VIEWS:
            run(cmd, args.verbose)
        for path, digest in OUTPUTS.items():
            confirm(path,digest)
            print("Verified", path.relative_to(ROOT), digest)


if __name__ == "__main__":
    main()
