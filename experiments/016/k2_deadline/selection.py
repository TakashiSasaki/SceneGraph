"""Select the K2 frames independently at each question time. No model calls."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import os
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
LOCAL = HERE / ".local"
sys.path[:0] = [str(EXP/"k2_rank"), str(EXP/"frame_inputs")]
from scan_inputs import DATASETS, frames, single_decode, verify_catalog, require
from replay_inputs import catalog, packets
from cut_rank import choose
from sources import ROOT, read, sha, digest, packed, stream_rows
from complement import CLIP as BOX

os.environ["HF_HOME"] = str(LOCAL/"hf")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
CUTS = (1, 2, 3, 4)


def schedules(ref, clip, questions):
    cid = clip["clip_id"]
    end, = {q["at_ms"] for q in questions}
    require(len(questions)==len({q["query_id"] for q in questions})==10 and
            all(q["segment"]==cid for q in questions), "unexpected questions")
    require(ref[0]["t_ms"]==0 and end==ref[-1]["t_ms"] and
            all(r["clip_id"]==cid and r["split"]=="development" for r in ref),
            "bad capture clock")
    for cut in CUTS:
        at = end*cut//4
        prefix = [r for r in ref if r["t_ms"]<=at]
        # 'selected' is used by choose only to describe the old control.
        # Clear every annotation of the full-clip choice for a second, independent replay.
        chosen, detail = choose(prefix, clip, at)
        clean = [dict(r, selected=[], anchor=None, change_top10=None, k4_order=None, trigger=None)
                 for r in prefix]
        require(choose(clean, clip, at)[0]==chosen, "offline flags influenced K2 selection")
        control = {r["frame_id"]:r for r in prefix if "K2" in r["selected"]}
        require((cut!=4 or control==chosen) and max(r["t_ms"] for r in chosen.values())<=at,
                "full K2 mismatch or future frame")
        yield dict(cut=cut, at=at, clip=cid, details=detail, causal=chosen, control=control,
                   queries=[dict(q, at_ms=at) for q in questions])


@lru_cache(maxsize=1)
def inputs():
    metadata, table = catalog()
    index = {x["frame_id"]:x for x in table}
    clips, source, jobs = {}, {}, {}
    for ds in DATASETS:
        queries = list(frames.lines(EXP/"queries"/(ds+".jsonl")))
        grouped = defaultdict(list)
        for r in frames.lines(EXP/(ds+"_frames.jsonl")):
            grouped[r["clip_id"]].append(r)
        for clip in frames.load(EXP/(ds+"_sources.json"))["clips"]:
            cid = clip["clip_id"]
            require(cid not in clips and metadata["clips"][cid]["sha256"]==clip["sha256"],
                    "changed media lock")
            clips[cid] = clip
            source[cid] = grouped[cid]
            qs = [q for q in queries if q["segment"]==cid]
            jobs[cid] = list(schedules(grouped[cid], clip, qs))
    require(len(clips)==14 and len(index)==16862 and BOX in clips, "wrong scope")
    return clips, source, jobs, index


def verify_video():
    """Check each per-frame scalar from pixels once. This touches no predictions."""
    clips, source, _, index = inputs()
    for cid,clip in clips.items():
        with patch.object(frames, "decode", single_decode):
            observed = frames.analyze(EXP, clip, None)
        verify_catalog(source[cid], observed, clip)
        require(all(r["rgb_sha256"]==index[r["frame_id"]]["rgb_sha256"] for r in observed),
                "different catalog pixels")
        print(cid,len(observed),"timestamps, RGB, differences, sharpness and source K2 verified", flush=True)


if __name__=="__main__":
    verify_video()
