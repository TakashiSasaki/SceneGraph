"""Rebuild jobs 762–765 from the tracked box graphs and response references, without a GPU."""
import gzip
import json

from capture import ROOT, RECORDS, read, require, sha
from replay_search import assess, BOX, EXP
from stage_assess import result_hashes

FOLDER = EXP / "frame_one" / "reports" / BOX
BASE = ROOT / "reproduce/inventory/box-history/predictions.jsonl.gz"
GAP = RECORDS / "pc-482" / "closed"
K2_SHA = "8fc3569baf413ebe5fc29657b7ce0db182ba506ee66d5b7626895d339392029f"


def unpack(path):
    return gzip.decompress(path.read_bytes())


def inputs():
    frames = [f for f in assess.stream_rows(EXP / "ego_frames.jsonl") if f["clip_id"] == BOX]
    questions = [q for q in assess.stream_rows(EXP / "queries/ego.jsonl") if q["segment"] == BOX]
    require(len(frames) == len({f["frame_id"] for f in frames}) == 570 and
            len(questions) == len({q["query_id"] for q in questions}) == 10, "incomplete inputs")
    sets = [{f["frame_id"] for f in frames if k in f["selected"]}
            for k in ("K0", "K1", "K1_equal", "K2")]
    k0, k1, equal, k2 = sets
    require(list(map(len, sets)) == [19, 45, 45, 60] and k0 | k1 == k2 and
            len(k1 & equal) == 8 and len(equal - k2) == 37, "changed sampling")
    return frames, questions, k2, equal - k2


def gap_references(model, needed):
    refs = {}
    for path in sorted(GAP.parent.glob(model + "-*.jsonl.gz")):
        with gzip.open(path, "rb") as fp:
            for r in map(json.loads, fp):
                t = r["task"]
                fid = t["unit_id"].replace(BOX + "_", BOX + ":")
                if fid not in needed or t["condition_id"] != "R1-" + model:
                    continue
                item, = [a for a in r["trials"][-1]["artifacts"]
                         if a["metadata"]["artifact_id"] == t["response_artifact_id"]]
                a = item["metadata"]
                require(fid not in refs and a["kind"] == "response" and a["task_id"] == t["task_id"]
                        and a["attempt_id"] == t["selected_attempt_id"] and
                        sha(item["text"].encode()) == a["sha256"], "changed response")
                refs[fid] = [t["task_id"], "runs/box-gap-v1/" + a["path"], a["sha256"], t["outcome"]]
    require(refs.keys() == needed, "missing complement responses")
    return refs


def replay(model, frames, questions, k2, extra):
    cond = "R1-" + model
    dest = FOLDER / cond / "equal"
    result_hashes(ROOT, dest.relative_to(ROOT), "ego")
    result_hashes(ROOT, (dest.parent / "base").relative_to(ROOT), "ego")
    refs = json.loads(unpack(dest.parent / "base/sources.json.gz"))["False"]
    require(refs.keys() == k2, "changed K2 input")
    refs.update(gap_references(model, extra))
    require(json.loads(unpack(dest / "sources.json.gz")) == {"False": refs, "True": {}},
            "wrong selected records")
    clocks = {f["frame_id"]: f["t_ms"] for f in frames}
    graphs = {}
    for path, digest, name, wanted in (
            (BASE, K2_SHA, "box-k2-v1", k2),
            (GAP / "predictions.jsonl.gz", read(GAP / "receipt.json")["prediction_sha256"],
             "box-gap-v1", extra)):
        raw = unpack(path)
        require(sha(raw) == digest, "wrong prediction snapshot")
        for p in map(json.loads, raw.splitlines()):
            fid = p["frame_id"]
            if p["condition"] != cond or fid not in wanted:
                continue
            task, source, output, status = refs[fid]
            require(fid not in graphs and p["run_id"] == name and p["clip_id"] == BOX and
                    p["t_ms"] == clocks[fid] and p["outcome"] == status and
                    p["task_id"] == task == cond + "/" + fid.replace(":", "_") and
                    "runs/" + name + "/" + p["source_ref"] == source, "wrong frame, time or source")
            graphs[fid] = dict(p, source_ref=source, output_sha256=output)
    require(graphs.keys() == refs.keys(), "missing graphs")
    stats, answers, times = [], {}, []
    for method in assess.PHASES["equal"]:
        for mode in ("features", "independent"):
            row, group = assess.analyze(frames, graphs, method, mode, questions)
            stats.append(row)
            answers[method + "/" + mode] = group
            times.append(dict(method=method, association=mode,
                              **{q["query_id"]: a["ranked"][0]["last_seen_ms"] if a["ranked"] else "-"
                                 for q, a in zip(questions, group, strict=True)}))
    require(len(stats) == 8 and assess.encode(stats) == (dest / "metrics.tsv").read_bytes()
            and assess.packed(answers) == unpack(dest / "answers.json.gz")
            and assess.encode(times) == (dest / "last_ms.tsv").read_bytes(), "search replay differs")
    print(cond, len(graphs), "graphs,", len(stats), "settings,",
          sum(map(len, answers.values())), "answers verified")


if __name__ == "__main__":
    args = inputs()
    for m in "QG":
        replay(m, *args)
