"""Use the existing 3D script to check the form logic without filling any independent row."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from survey import EXP, HERE, VISITS, forest, indexed, question_key, require, schedule
import sys
sys.path.insert(0, str(EXP))
import frames


def digest(blob):
    return sha256(blob).hexdigest()


def check():
    src = EXP / "render3d_queries"
    render = EXP / ".local/render3d-v2"
    hashes = {}
    def records(name):
        data = (src/name).read_bytes()
        hashes[name] = digest(data)
        return [json.loads(row) for row in data.splitlines()]
    inventory = indexed(records("inventory.jsonl"), "segment", "phase")
    questions, para, answers = (indexed(records(name + ".jsonl"), "query_id")
                                for name in ("queries","paraphrases","script_answers"))
    meta = (render/"canonical/inputs.jsonl").read_bytes()
    hashes["render3d-v2/canonical/inputs.jsonl"] = digest(meta)
    canonical = json.loads((render/"canonical/complete.json").read_bytes())
    require(canonical["total"] == 144 and canonical["inputs"] == digest(meta), "canonical source drift")
    inputs = indexed([json.loads(line) for line in meta.splitlines()], "frame_id")
    sites = sorted(set(k for k,_ in inventory))
    require(sites == [f"r{v:02}" for v in range(1,25)] and len(inventory)==72, "script coverage")
    require(questions.keys() == para.keys() == answers.keys()
            == {(f"{s}-q{i:02}",) for s in sites for i in range(1,11)}, "question IDs")
    clips, expected, mapping = [], [], []
    depth, changed = Counter(), Counter()
    for sid in sites:
        revisions = []
        for phase, visit in enumerate(VISITS):
            row = inventory[sid,phase]
            require(row["source"] == "synthetic_script", "unexpected source")
            current = row["objects"]
            depths = forest({k:x["parent"] for k,x in current.items()})
            depth.update(depths.values())
            if phase:
                before = inventory[sid,phase-1]["objects"]
                common = set(before) & set(current)
                diff = {k:sum(before[i][k] != current[i][k] for i in common)
                        for k in ("parent","anchor_xyz","closed")}
                diff["stock"] = len(set(before)^set(current))
                revisions.append(diff)
                for k, v in diff.items():
                    changed[f"t{phase}_{k}_visits"] += int(v != 0)
                    changed[f"t{phase}_{k}_entities"] += v
            clip = dict(clip_id=f"{sid}_{visit}", scene_id=sid, session_id=visit,
                        kind="photos", camera_id="render3d", offset_ms=row["frames"][0]["t_ms"], photos=[])
            for fr in row["frames"]:
                info = inputs[fr["frame_id"],]
                require(info["clip_id"] == sid and info["t_ms"] == fr["t_ms"], "timestamp")
                clip["photos"].append({"path":str((EXP.parent.parent/info["path"]).resolve()),
                                      "sha256":info["sha256"], "relative_ms":fr["t_ms"]-clip["offset_ms"]})
                expected.append((sid,visit,fr["t_ms"],info["sha256"]))
            clips.append(clip)
        mapping.append(dict(segment=sid, t0_to_t1=revisions[0], t1_to_t2=revisions[1]))
    require(len(inputs)==len(expected)==144 and len(clips)==72, "input count")
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "sources.json"
        file.write_text(json.dumps(dict(split="synthetic", clips=clips)),encoding="utf-8")
        actual = [(x["scene_id"],x["session_id"],x["t_ms"],x["photo_sha256"]) for x in frames.catalog(file)]
        require(actual == expected, "decoded manifest differs")
    states = Counter()
    for key, r in answers.items():
        original, alternative = questions[key], para[key]
        require(all(r[k] == original[k] == alternative[k] for k in ("segment","query_id","at_ms"))
                and key == (f"{r['segment']}-q{r['slot']:02}",)
                and question_key(original["text"]) != question_key(alternative["text"]), "wording")
        states[r["script_state"]] += 1
    slots = schedule()
    require(len(slots["sites"])==32 and len(slots["questions"])==320, "wrong blank size")
    return dict(source="synthetic_script", actual_independent_scenes=0, human_decisions=0, frames=len(actual),
                visits=len(clips), inventory_entries=depth.total(), ancestry_depth=dict(sorted(depth.items())),
                question_pairs=len(questions), script_states=states, changes=changed, per_scene=mapping,
                sources=hashes, code={p.name:frames.digest(p) for p in (Path(__file__), HERE/"survey.py",
                         HERE/"schedule.py", EXP/"frames.py")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    opts = cli.parse_args()
    data = check()
    body = (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)+"\n").encode("utf8")
    dest = HERE / "synthetic_check.json"
    if opts.save:
        with dest.open("xb") as out:
            out.write(body)
    require(body == dest.read_bytes(), "synthetic intake drift")
    print(data["source"],data["frames"],data["inventory_entries"],data["question_pairs"],digest(body))
    print(dict(data["changes"]))
