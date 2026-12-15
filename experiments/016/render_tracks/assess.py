"""Post-hoc evaluation. The inventory, mask and world coordinates are only read here."""
from collections import Counter, defaultdict
import argparse
import gzip
import json
from pathlib import Path
import math
import sys

import predict
from predict import HERE, EXP, ROOT, digest, packed, read, require, sha
sys.path.insert(0, str(EXP / "render3d_eval"))
import reference as ref
import scoring

TARGET = {"item", "container"}
GROUPS = ("storage", "item", "container", "focus")


def groups(point):
    result = {"storage", point["role"]} if point["role"] in TARGET else set()
    if point.get("focus"):
        result.add("focus")
    return result


def locate(frame, observed, status):
    """Use every visible reference in one global assignment, including non-target furniture."""
    require(all(frame["source"][k] == observed[k] for k in ("sha256","id","t_ms","clip_id","frame_id")),
            "different render image")
    objects = list(frame["objects"].values())
    visible = [n for n in objects if n["pixels"]]
    nodes = observed["nodes"]
    assignment = scoring.assignment(nodes, visible)
    spec = read(ref.DATA / (observed["id"] + ".json"))
    anchors = {}
    for kind, index, xyz, size, _, orientation, _ in spec["parts"]:
        if index and kind != "text":
            anchors.setdefault(index, (xyz, [kind, size, orientation]))
    rows = {}
    for obj in objects:
        key = obj["id"]
        n = assignment.get(key)
        idx = obj["index"]
        xyz, shape = anchors[idx]
        pixels = scoring.mask_hits(frame["mask"], n["bbox"], idx) if n else None
        rows[key] = dict(frame=observed["id"], t=observed["t_ms"], outcome=status,
                         role=obj["role"], category=obj["category"], focus=key == "focus",
                         parent=obj["parent"], xyz=xyz, anchor_shape=shape,
                         pixels=obj["pixels"], closed_by=obj["closed_ancestors"],
                         event=n["uid"] if n else None, label=n["label"] if n else None,
                         iou=scoring.iou(n["bbox"], obj["bbox"]) if n else None,
                         support=pixels, mask_index=idx,
                         alternatives=sum(scoring.iou(n["bbox"], g["bbox"]) >= .5 for g in visible) if n else 0)
    return rows


def displaced(left, right):
    require(left["anchor_shape"] == right["anchor_shape"], "anchor shape changed")
    return math.dist(left["xyz"], right["xyz"]) > 1e-6


def transitions(rows):
    seen = [i for i,r in enumerate(rows) if r["pixels"]]
    for i,j in zip(seen,seen[1:]):
        a,b = rows[i], rows[j]
        middle = rows[i+1:j]
        tags = ["all", "short" if b["t"] - a["t"] <= predict.tracking.WINDOW else "long"]
        if middle:
            tags += ["reappeared", "closed_gap" if any(t["closed_by"] for t in middle) else "other_gap"]
        if any(displaced(u,v) for u,v in zip(rows[i:j], rows[i+1:j+1])):
            tags.append("moved")
            if not displaced(a,b):
                tags.append("out_and_back")
        else:
            tags.append("stationary")
        if a["parent"] != b["parent"]:
            tags.append("parent_changed")
        if a["outcome"] != "ok" or b["outcome"] != "ok":
            status = "unavailable"
        elif a["event"] and b["event"]:
            status = "matched"
        elif a["event"]:
            status = "last_missing"
        elif b["event"]:
            status = "first_missing"
        else:
            status = "neither_matched"
        yield dict(before=a["frame"], after=b["frame"], elapsed_ms=b["t"]-a["t"],
                   left=a["event"], right=b["event"], gap_frames=len(middle), status=status, tags=tags)


def bind(cid, frames, rows):
    """Physical identity uses clip + inventory ID, never the frame-local mask index."""
    histories, mapping = defaultdict(list), {}
    observations = {n["uid"]:n for f in frames for n in f["nodes"]}
    require(len(observations) == sum(len(f["nodes"]) for f in frames), "duplicate event")
    for f, reference in zip(frames, rows, strict=True):
        require(set(reference) == set(rows[0]), "inconsistent physical inventory")
        for key, point in reference.items():
            identity = cid + "/" + key
            histories[identity].append(point)
            event = point["event"]
            if event:
                require(event not in mapping and observations[event]["frame"] == f["frame_id"]
                        and point["pixels"] > 0 and point["outcome"] == "ok", "invalid assignment")
                mapping[event] = identity
    target = {}
    for key, history in histories.items():
        if history[0]["role"] not in TARGET:
            continue
        movement = []
        for a,b in zip(history,history[1:]):
            if displaced(a,b):
                movement.append(dict(before=a["frame"], after=b["frame"], parent_changed=a["parent"] != b["parent"],
                                     visible_before=bool(a["pixels"]), visible_after=bool(b["pixels"])))
        target[key] = dict(groups=sorted(groups(history[0])), observations=history,
                           movements=movement, transitions=list(transitions(history)))
    return dict(target=target, mapping=mapping, events=observations)


def ceilings(truth):
    """An identity oracle restricted to assigned detections, and the visibility ceiling."""
    table = defaultdict(Counter)
    for obj in truth["target"].values():
        obs = obj["observations"]
        for role in obj["groups"]:
            cell = table[role]
            n = sum(bool(p["pixels"]) for p in obs)
            k = sum(bool(p["event"]) for p in obs)
            cell.update(physical=1, visible_ids=int(n>0), located_ids=int(k>0), repeated_visible_ids=int(n>1),
                        repeated_located_ids=int(k>1), frames=len(obs), visible=n, located=k,
                        failed_visible=sum(p["outcome"]!="ok" and bool(p["pixels"]) for p in obs),
                        closed_hidden=sum(not p["pixels"] and bool(p["closed_by"]) for p in obs),
                        no_mask_support=sum(p["support"]==0 for p in obs),
                        ambiguous=sum(p["alternatives"]>1 for p in obs),
                        moves_observed_or_hidden=len(obj["movements"]),
                        moves_visible_endpoints=sum(m["visible_before"] and m["visible_after"] for m in obj["movements"]))
            for pair in obj["transitions"]:
                for tag in pair["tags"]:
                    z = table[role+"/"+tag]
                    z["visible_pairs"] += 1
                    z[pair["status"]] += 1
    table["detections"].update(predicted=len(truth["events"]), located_any_role=len(truth["mapping"]),
                               unknown=len(truth["events"])-len(truth["mapping"]))
    return table


def evaluate_links(truth, solution):
    tracks, mapping, events = solution["tracks"], truth["mapping"], truth["events"]
    require(tracks.keys() == events.keys(), "track roster differs")
    # Include all mapped IDs, even if a furniture link contaminates a target trajectory.
    physical = defaultdict(set)
    members = defaultdict(list)
    for event,track in tracks.items():
        members[track].append(event)
        if event in mapping:
            physical[track].add(mapping[event])
    claimed = solution["links"]
    ordered = [sorted(ids,key=lambda x:events[x]["t"]) for ids in members.values()]
    expected = [(a,b) for ids in ordered for a,b in zip(ids,ids[1:])]
    require(sorted(tuple(p) for p in claimed) == sorted(expected)
            and all(events[a]["t"] < events[b]["t"] for a,b in expected), "inconsistent track edges")
    table = defaultdict(Counter)
    traces, ids, decisions = [], [], []
    for a,b in claimed:
        left,right = mapping.get(a),mapping.get(b)
        state = "unknown" if not left or not right else "same" if left == right else "wrong"
        roles = set()
        for key in {left,right}:
            if key in truth["target"]:
                roles.update(truth["target"][key]["groups"])
        gap = events[b]["t"] - events[a]["t"]
        for name in roles|{"any_role"}:
            table[name].update(["links","links_"+state])
            if gap > predict.tracking.WINDOW:
                table[name].update(["joins","joins_"+state])
        traces.append(dict(before=a,after=b,left=left,right=right,state=state,gap_ms=gap))
    for track, ids_in_track in sorted(physical.items()):
        roles = {g for k in ids_in_track if k in truth["target"] for g in truth["target"][k]["groups"]}
        for role in roles:
            table[role].update(tracks_touching=1, mixed_tracks=int(len(ids_in_track)>1))
    for identity, obj in truth["target"].items():
        obs = obj["observations"]
        segments = {tracks[p["event"]] for p in obs if p["event"]}
        dirty = sorted(t for t in segments if len(physical[t]) > 1)
        ids.append(dict(instance=identity, tracks=sorted(segments), mixed=dirty))
        for role in obj["groups"]:
            table[role].update(split_ids=int(len(segments)>1), excess_fragments=max(0,len(segments)-1),
                               mixed_ids=int(bool(dirty)))
        for pair in obj["transitions"]:
            if pair["status"] != "matched":
                continue
            a,b = tracks[pair["left"]],tracks[pair["right"]]
            verdict = "split" if a != b else "mixed" if len(physical[a])>1 else "retained"
            decisions.append(dict(instance=identity,left=pair["left"],right=pair["right"],
                                  tags=pair["tags"],track_before=a,track_after=b,state=verdict))
            for role in obj["groups"]:
                for tag in pair["tags"]:
                    table[role+"/"+tag].update(["matched",verdict])
    return table, dict(links=traces, instances=ids, decisions=decisions)


def accumulate(dest, src):
    for k,v in src.items():
        dest[k].update(v)


def evaluate(data):
    frames, specs = ref.catalog()
    evidence = data["evidence"]
    ref.partition(frames, [(name, [k for k,row in evidence.items() if row["run"]==name])
                           for name in predict.SCOPES[data["scope"]]])
    table = defaultdict(lambda:defaultdict(Counter))
    pins, details = {}, []
    for cid, crew in data["clips"].items():
        local = []
        for f in crew["frames"]:
            k = f["id"]
            sample = ref.sample(frames[k], specs[k])
            local.append(locate(sample, f, evidence[k]["outcome"]))
            pins[k] = [sample["receipt_sha256"], sample["mask_sha256"], specs[k]]
        truth = bind(cid, crew["frames"], local)
        upper = ceilings(truth)
        accumulate(table["upper"], upper)
        detail = dict(clip=cid, upper=upper, mapping=truth["mapping"], target=truth["target"], modes={})
        for m,sol in crew["solutions"].items():
            stats, trace = evaluate_links(truth, sol)
            accumulate(table[m], stats)
            detail["modes"][m] = dict(stats=stats, **trace)
        details.append(detail)
    for mode in predict.MODES:
        for group in GROUPS:
            for tag in ("all","long","short","moved","reappeared","closed_gap","parent_changed"):
                key = group+"/"+tag
                require(table[mode][key]["matched"] == table["upper"][key]["matched"],
                        "different denominators across modes")
    return table, details, pins

def render(data, table):
    lines = [f"# 016 3D 追跡診断　{data['condition']} / {data['scope']}",
             "",f"{len(data['clips'])}クリップ、{len(data['evidence'])}コマの開発用合成画像。"
             "追跡には検出ラベル・枠、RGB、時刻を使用。照合は物体名を使わず可視マスク外接枠との IoU 0.50 以上。"
             "保持は両端が同じ追跡IDで、その軌跡に別の対応済み個体が含まれない場合。",
             "","## 物理IDを採点側だけで使う上限","",
             "| 対象 | 物理ID | 可視コマ | 対応済みコマ | 2回以上対応したID | 連続する可視対 | 両端対応 | 配置変更 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    names = {"storage":"物品と容器","item":"物品","container":"容器","focus":"注目物（内数）"}
    for name,label in names.items():
        c,t = table["upper"][name], table["upper"][name+"/all"]
        lines.append(f"| {label} | {c['physical']} | {c['visible']} | {c['located']} | "
                     f"{c['repeated_located_ids']} | {t['visible_pairs']} | {t['matched']} | "
                     f"{c['moves_observed_or_hidden']} |")
    d = table["upper"]["detections"]
    lines += ["",f"全{d['predicted']}検出中、家具・部屋を含め{d['located_any_role']}枠が対応。"
              f"{d['unknown']}枠は対応先不明。配置変更は非可視時も含む隣接撮影間の3D座標変化。"
              "両端対応数は対応済み検出に正しい物理IDを供給した場合の上限。実測の追跡法から分けた。",
              "","## 検出からの追跡","",
              "| 手法 | 全役割の直接リンク | 同一 / 別個体 / 不明 | 物品・容器の混在軌跡 | 分裂個体 | 保持 / 混在 / 分離 |",
              "|---|---:|---|---:|---:|---|"]
    for mode in predict.MODES:
        z,s,t = table[mode]["any_role"],table[mode]["storage"],table[mode]["storage/all"]
        lines.append(f"| {mode} | {z['links']} | {z['links_same']} / {z['links_wrong']} / {z['links_unknown']} | "
                     f"{s['mixed_tracks']} | {s['split_ids']} | {t['retained']} / {t['mixed']} / {t['split']} |")
    lines += ["","## 状況別の保持件数","",
              "左から可視対と両端対応の上限、続いて各追跡法の保持件数。分母が0の区分は評価不能。各区分には重複がある。",
              "", "| 場面 | 可視対 | 両端対応 | " + " | ".join(predict.MODES[1:]) + " |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for key,label in [("item/all","物品"),("container/all","容器"),("focus/all","注目物"),
                      ("storage/short","短時間"),("storage/long","長い間隔"),("storage/moved","移動あり"),
                      ("storage/parent_changed","収納先変更"),("storage/reappeared","中間で不可視"),
                      ("storage/closed_gap","閉じた容器内から再出現")]:
        t = table["upper"][key]
        values = " | ".join(str(table[m][key]["retained"]) for m in predict.MODES[1:])
        lines.append(f"| {label} | {t['visible_pairs']} | {t['matched']} | {values} |")
    lines += ["","[方法と制約](../../README.md)を参照。別個体と不明を区別し、不明を成功に含めない。"
              "可視枠との対応が取れない場合は、画像上の真の同一性を判定できない。"]
    return ("\n".join(lines) + "\n").encode()


def reports(data):
    stats, details, pins = evaluate(data)
    report = render(data, stats)
    blob = gzip.compress(b"".join(packed(r) + b"\n" for r in details), mtime=0)
    sources = [Path(__file__).resolve(), Path(ref.__file__), Path(scoring.__file__)]
    summary = dict(scope=data["scope"], condition=data["condition"], predictions=digest(data),
                   reference=digest(pins), outcomes=Counter(v["outcome"] for v in data["evidence"].values()),
                   clips=len(details), frames=len(pins), results=stats,
                   scripts={p.relative_to(ROOT).as_posix():sha(p) for p in sources},
                   details_sha256=digest(blob), report_sha256=digest(report))
    return {"REPORT.md":report, "details.jsonl.gz":blob,
            "summary.json":(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--save")
    action.add_argument("--check")
    args = cli.parse_args()
    name = args.save or args.check
    path = predict.folder(name)
    # Verify the already-published prediction before any inventory or mask file is opened.
    data = predict.verify(name)
    files = reports(data)
    for k,raw in files.items():
        if args.check:
            require((path/k).read_bytes()==raw, "changed report " + k)
        else:
            predict.save(path/k,raw)
    print(name, len(data["evidence"]), digest(files["summary.json"]))


if __name__ == "__main__":
    main()
