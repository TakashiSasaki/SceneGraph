"""Blank paperwork for D01-D03. Never infer answers or convert a slot to a completed scene."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
SPLITS = ("development", "independent")
VISITS = ("T0", "T1", "T2")
CHANGES = ("開発・変更手順を記録", "単品移動・同種品入替", "容器・一群の移動", "追加・持出し")
TASKS = ("物品名", "別名・色・用途", "同型品・巻号・型番", "指定時点・隣接",
         "直下の一覧と個数", "再帰的な一覧と個数", "最後の直接観測", "移動前後・変化なし",
         "証拠不足・不明", "全点確認済みの不在")
COLUMNS = {
    "sites": "split scene_id setting scenario planned_change checklist location_group stock_group real_or_mock notes",
    "visits": "scene_id session_id expected recorder clock_origin gaps notes",
    "questions": "scene_id query_id slot task author at_ms scope text paraphrase",
    "answers": "query_id answerability admissible_ids path_or_set count evidence_ids absence_basis notes",
    "review_a": "query_id reviewer decision evidence_ids notes",
    "review_b": "query_id reviewer decision evidence_ids notes",
    "consensus": "query_id adjudicator decision evidence_ids notes",
    "inventory": "scene_id session_id entity_id type label code parent relation state checked_by notes",
    "events": "scene_id session_id start_ms end_ms entity_id event old_parent new_parent observation evidence_ids notes",
    "coverage": "scene_id session_id clip_id start_ms end_ms view notes",
    "evidence": "scene_id session_id evidence_id clip_id start_ms end_ms entity_id parent_id observation bbox_or_mask checked_by notes",
    "playback": "query_id run_id reviewer candidate_rank elapsed_sec evidence_ids decision notes",
}


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def require(test, message):
    if not test:
        raise ValueError(message)


def schedule():
    settings = table(EXP / "coverage_plan/scenes.tsv")
    require([x["id"] for x in settings] == [f"s{i:02}" for i in range(1, 9)], "unexpected scene IDs")
    result = {k: [] for k in COLUMNS}
    for row in settings:
        for k, change in enumerate(CHANGES):
            # No room, object, split or correct answer is encoded in the scene name.
            sid = "p" + sha256(f"016/v1/{row['id']}/{k}".encode()).hexdigest()[:10]
            result["sites"].append(dict(split=SPLITS[int(k > 0)], scene_id=sid, setting=row["id"],
                scenario=row["場面"], planned_change=change, checklist=row["現物照合に必要な記録"]))
            for visit, expected in zip(VISITS, ("初回・全景から内部", "同じ配置・視点変更", change), strict=True):
                result["visits"].append(dict(scene_id=sid, session_id=visit, expected=expected))
            for i, task in enumerate(TASKS, 1):
                qid = f"{sid}-q{i:02}"
                result["questions"].append(dict(scene_id=sid, query_id=qid, slot=str(i), task=task))
                for name in ("answers", "review_a", "review_b", "consensus"):
                    result[name].append(dict(query_id=qid))
    return result


def serialize(columns, rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, columns.split(), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf8")


def templates(destination, create=False):
    data = schedule()
    if create:
        destination.mkdir(parents=True, exist_ok=False)
    for k, rows in data.items():
        body = serialize(COLUMNS[k], rows)
        path = destination / (k + ".tsv")
        if create:
            with path.open("xb") as out:
                out.write(body)
        require(path.read_bytes() == body, f"changed blank template {path.name}")
    print(f"計画枠のみ   配置 {len(data['sites'])}   撮影 {len(data['visits'])}   質問 {len(data['questions'])}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--save", action="store_true")
    group.add_argument("--init", type=Path, metavar="PRIVATE_FOLDER")
    args = cli.parse_args()
    templates(HERE/"blank", args.save)
    if args.init:
        templates(args.init, True)
