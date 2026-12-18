"""Report the state of a local survey. No predictions, labels or scores are written."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys
import unicodedata

from schedule import COLUMNS, EXP, HERE, SPLITS, VISITS, require, schedule, table


def indexed(rows, *fields):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        require(all(v is not None and str(v).strip() for v in key) and key not in result, f"missing or duplicate {fields} {key}")
        result[key] = row
    return result


def read_forms(folder):
    data = {}
    for key, expected in schedule().items():
        file = folder/(key + ".tsv")
        rows = table(file)
        with file.open(encoding="utf-8-sig", newline="") as stream:
            require(stream.readline().rstrip("\r\n").split("\t") == COLUMNS[key].split(),
                    f"changed header {key}")
        require(all(set(r) == set(COLUMNS[key].split()) and None not in r.values() for r in rows),
                f"malformed {key}")
        if expected:
            identity = ("scene_id","session_id") if key == "visits" else (
                ("scene_id",) if key == "sites" else ("query_id",))
            present = indexed(rows, *identity)
            require(len(present) == len(expected), f"changed slot count {key}")
            for idx, row in indexed(expected, *identity).items():
                require(idx in present and row.items() <= present[idx].items(), f"changed slot {idx}")
        data[key] = rows
    return data


def exclusive(owners, group, split, label):
    if group:
        require(owners.setdefault(group, split) == split, "split overlap: " + label)


def forest(parents):
    """Count ancestors without assuming a single root or an observed path."""
    depths = {}
    for key in parents:
        node, seen = key, set()
        while node:
            require(node in parents and node not in seen, "missing parent or cycle: " + key)
            seen.add(node)
            node = parents[node]
        depths[key] = len(seen)-1
    return depths


def question_key(value):
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


def clips_from(folder, split, sites, hashes, decode):
    source = folder / split / "sources.json"
    if not source.exists():
        return {}
    obj = json.loads(source.read_text("utf-8-sig"))
    require(obj["split"] == split, "wrong manifest split")
    result = {}
    for row in obj["clips"]:
        sid, phase, cid = (row[k] for k in ("scene_id","session_id","clip_id"))
        require(sites[sid] == split and phase in VISITS and cid and cid not in result, "clip key")
        require(row["kind"] in ("video","photos"), "source kind")
        sources = [row] if row["kind"] == "video" else row["photos"]
        require(sources, "empty source")
        for item in sources:
            h = item["sha256"]
            require(len(h) == 64 and all(c in "0123456789abcdef" for c in h), "source sha256")
            exclusive(hashes, h, split, "media")
        result[cid] = (sid, phase, [])
    if decode and result:
        sys.path.insert(0, str(EXP))
        import frames
        for frame in frames.catalog(source):
            result[frame["clip_id"]][2].append(frame["t_ms"])
        require(all(v[2] for v in result.values()), "undecodable clip")
    return result


def check_interval(row, clips):
    a, b = int(row["start_ms"]), int(row["end_ms"])
    require(a <= b, "inverted time interval")
    if "clip_id" in row:
        sid, phase, times = clips[row["clip_id"]]
        require((sid, phase) == (row["scene_id"], row["session_id"]), "wrong clip or visit")
        if times:
            require(times[0] <= a <= b <= times[-1] and any(a <= t <= b for t in times),
                    "interval does not refer to a decoded frame")


def inspect(folder, decode=False):
    data = read_forms(folder)
    sites = {r["scene_id"]:r["split"] for r in data["sites"]}
    visits = indexed(data["visits"],"scene_id","session_id")
    questions = {r["query_id"]:r for r in data["questions"]}
    answers, a, b, consensus = (indexed(data[k],"query_id")
                                  for k in ("answers","review_a","review_b","consensus"))
    results = {k:Counter() for k in SPLITS}
    for field in ("location_group", "stock_group"):
        owners = {}
        for row in data["sites"]:
            exclusive(owners, row[field], row["split"], field)
        for key in SPLITS:
            results[key][field] = sum(v == key for v in owners.values())
    hashes = {}
    clips = {k:clips_from(folder,k,sites,hashes,decode) for k in SPLITS}
    for split, records in clips.items():
        result = results[split]
        result["planned_sites"] = sum(s == split for s in sites.values())
        result["planned_visits"] = result["planned_sites"] * 3
        result["planned_questions"] = result["planned_sites"] * 10
        result["clips"] = len(records)
        result["frames_decoded"] = sum(len(v[2]) for v in records.values())
        seen = {(sid,t) for sid,t,_ in records.values()}
        result["manifest_visits"] = len(seen)
        result["three_visits"] = sum(all((sid,t) in seen for t in VISITS)
                                     for sid in sites if sites[sid] == split)
    entries = defaultdict(dict)
    actors = {}
    for (sid, phase, key), row in indexed(data["inventory"], "scene_id","session_id","entity_id").items():
        require((sid,phase) in visits, "inventory visit")
        exclusive(actors, key, sites[sid], "entity")
        entries[sid, phase][key] = row["parent"]
    for (sid, phase), parents in entries.items():
        depths = forest(parents)
        results[sites[sid]]["inventory_snapshots"] += 1
        results[sites[sid]]["inventory_entities"] += len(depths)
    for sid, split in sites.items():
        left, right = (entries.get((sid, v)) for v in VISITS[:2])
        if left and right:
            results[split]["inventory_t0_t1"] += 1
            if left != right:
                results[split]["changed_t1_ids_or_parents"] += 1
    evidence = indexed(data["evidence"], "evidence_id")
    for typ in ("coverage", "events", "evidence"):
        for r in data[typ]:
            sid, phase = r["scene_id"], r["session_id"]
            require((sid,phase) in visits, "unknown visit")
            check_interval(r, clips[sites[sid]])
            if typ == "coverage":
                require(r["view"] in ("overview","close","open"), "unknown view")
            if typ == "evidence":
                require(r["observation"] in ("direct","inferred","unknown","absent"), "unknown state")
            results[sites[sid]][typ] += 1

    def check_refs(field, split):
        for eid in field.split():
            require((eid,) in evidence and sites[evidence[eid,]["scene_id"]] == split,
                    "unknown or cross-split evidence")

    for r in data["events"]:
        check_refs(r["evidence_ids"], sites[r["scene_id"]])
    prior = {question_key(json.loads(line)["text"])
             for name in ("queries.jsonl", "paraphrases.jsonl")
             for line in (EXP/"render3d_queries"/name).read_bytes().splitlines()}
    wording = {}
    for qid, r in questions.items():
        split = sites[r["scene_id"]]
        result = results[split]
        for key in ("text", "paraphrase"):
            exclusive(wording, question_key(r[key]), split, "question")
        written = all(r[k].strip() for k in ("text","paraphrase","at_ms","scope","author"))
        if written:
            int(r["at_ms"])
            require(question_key(r["text"]) != question_key(r["paraphrase"]), "same wording " + qid)
            result["questions_with_paraphrase"] += 1
            if any(question_key(r[k]) in prior for k in ("text", "paraphrase")):
                result["matches_existing_synthetic_wording"] += 1
        truth, first, second, joint = [x[qid,] for x in (answers,a,b,consensus)]
        for row in (truth,first,second,joint):
            check_refs(row["evidence_ids"], split)
        state = truth["answerability"]
        if state:
            require(written and state in ("direct","inferred","unknown","absent","ambiguous"), qid)
            if state == "absent":
                require(truth["absence_basis"].strip() and truth["evidence_ids"].strip(),
                        "unverified absence " + qid)
            if r["slot"] == "10":
                require(state == "absent", "slot 10 requires exhaustive inspection")
            if truth["count"]:
                require(int(truth["count"]) >= 0, "negative inventory count")
            result["answerability_entered"] += 1
        if first["reviewer"] and second["reviewer"]:
            require(question_key(first["reviewer"]) != question_key(second["reviewer"]),
                    "same reviewer " + qid)
        if all(item["decision"].strip() and item["reviewer"].strip() for item in (first,second)):
            require(written and state, "review without an answer record")
            result["two_review_entries"] += 1
            if joint["decision"].strip() and joint["adjudicator"].strip():
                result["consensus_entries"] += 1
        else:
            require(not joint["decision"].strip(), "consensus before review " + qid)
    for s in results.values():
        for key in ("inventory_snapshots", "questions_with_paraphrase", "answerability_entered",
                    "two_review_entries", "consensus_entries", "playback_entries"):
            s.setdefault(key, 0)
    for r in data["playback"]:
        split = sites[questions[r["query_id"]]["scene_id"]]
        timer = float(r["elapsed_sec"])
        require(r["run_id"] and r["reviewer"] and r["decision"] and int(r["candidate_rank"]) >= 1
                and math.isfinite(timer) and timer >= 0, "bad playback row")
        check_refs(r["evidence_ids"], split)
        results[split]["playback_entries"] += 1
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, nargs="?", default=HERE/"blank")
    cli.add_argument("--decode", action="store_true", help="verify original hashes and decode clips")
    args = cli.parse_args()
    result = inspect(args.folder, args.decode)
    print(json.dumps(result, sort_keys=True))
    print("入力された欄の照合のみ。現物・正解・審査者の独立性の認定や採点は行いません。")
