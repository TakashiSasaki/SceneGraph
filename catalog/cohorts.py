"""Trace the same source image across published evaluation cohorts.

Exact bytes, decoded RGB and exact crop bytes are separate key spaces.
A row here documents an input or source association, never a successful
prediction. Generic scenario labels are not identities.
"""
import csv
import io
import itertools
import json
import re
from collections import defaultdict

E = "experiments/"
P = E + "016/"
R = "reproduce/inventory/"
FORMATS = {
    "001": ("pilot", "最初の36画像", "ファイル"),
    "002": ("failure", "001のQwen出力を監査", "001のID照合"),
    "003": ("base", "全景40枚の基準", "ファイル"),
    "004": ("follow", "003の追加条件", "ファイル"),
    "005": ("bbox", "枠と位置の提示", "003のID照合"),
    "006": ("overlap", "2候補の表示", "003のID照合"),
    "007": ("qsize", "別サイズのQwen", "003のID照合"),
    "008": ("crop", "2〜4個を切り出す", "画像と切り出し"),
    "009": ("yesno", "物体組を質問", "ファイル"),
    "010": ("wording", "質問方向の変更", "003のID照合"),
    "011": ("with-count", "物体数ありの自由文", "画像と切り出し"),
    "012": ("no-count", "物体数なしの自由文", "画像と切り出し"),
    "013": ("three", "3モデルの検出", "003のID照合"),
    "014": ("pipelines", "関係候補ペア", "画像と切り出し"),
}
SETS = {
    "dev8": ("batches", "015 開発の先行8枚", "015/dataset/dev8.jsonl"),
    "dev40": ("dev", "015 開発40枚", "015/dataset/dev40.jsonl"),
    "test60": ("test", "015 独立60枚", "015/dataset/images.jsonl"),
    "public": ("public", "公開写真の基本入力", "016/inputs/public.jsonl"),
    "objects56": ("photos", "収納用品の第1群", "016/objects_media/images.jsonl"),
    "objects60": ("replica", "収納用品の第2群", "016/objects_replica/media/images.jsonl"),
    "arm": ("bin", "箱の中の同型品", "016/bin_media/inputs/armbench.jsonl"),
    "wisdom": ("bin", "重なった日用品", "016/bin_media/inputs/wisdom.jsonl"),
    "wisdom2": ("count-repeat", "別20配置を2視点で撮影", "016/bin_counts/holdout/inputs.jsonl"),
    "dense": ("dense", "高密度の合成箱と対照", "016/dense_media/inputs.jsonl"),
    "books": ("book", "本棚とケース", "016/books_media/inputs.jsonl"),
    "rack": ("rack", "倉庫のラック", "016/rack_media/inputs.jsonl"),
    "panel": ("panel", "収納8場面の24枚", "016/still_storage/panel/inputs.jsonl"),
    "script": ("script", "台本の登録入力", "016/inputs/synthetic.jsonl"),
    "head": ("wrist", "頭部映像の入力", "016/storage_media/inputs.jsonl"),
    "wrist10": ("wrist", "手首の補助入力10枚", "016/storage_media/wrist_inputs.jsonl"),
    "combined": ("timeline", "時系列の頭部44枚・手首15枚", "016/storage_media/sample_frames.jsonl"),
    "nested": ("nested", "開封の代表30コマ", "016/nested_media/sample_frames.jsonl"),
    "household": ("home", "日用品の可視マスクを持つ24枚", "016/household_media/inputs.jsonl"),
    "scene": ("scene", "AIが参照を置いた公開36コマ", "016/independent_media/scene_probe/inputs/independent.jsonl"),
    "action": ("action", "開発25動画の全登録コマ", "016/perception_media/inputs.jsonl"),
    "valid": ("action-valid", "検証25動画の全登録コマ", "016/perception_valid/media/inputs.jsonl"),
    "tum": ("frames", "TUMのK2コマ", "016/inputs/tum.jsonl"),
    "ego": ("frames", "EgoVizのK2コマ", "016/inputs/ego.jsonl"),
}
LEGACY = [E + "001/" + f for f in ("core_real_manifest.json", "extra_real_manifest.json",
                                   "images/synthetic/manifest.json", "images/synthetic3d/manifest.json")]
EARLY = {k: E + k + "/" + (
    "images.jsonl" if k in ("003", "004") else "groups.jsonl" if k in ("008", "009", "011", "012")
    else "pairs.jsonl" if k == "014" else "analysis.json") for k in FORMATS if k not in ("001", "002")}
AUDIT = E + "002/audit/saved-output-audit.json"
VIEWS = R + "render-v1/direct/scenes.json.gz"
GRID = P + "render3d_eval/fixed/r22-v1/inputs.jsonl"
REQUERY = {"ego": R + "requery/box/inputs.tsv.gz", "tum": R + "requery/desk/inputs.tsv.gz"}


def sources():
    return (set(LEGACY) | set(EARLY.values()) | {AUDIT, VIEWS, GRID} | set(REQUERY.values()) |
            {E + value[-1] for value in SETS.values()} |
            {P + title + "_frames.jsonl" for title in ("tum", "ego")})


def verify(ok, key):
    if not ok:
        raise ValueError("input lineage: " + str(key))


def inventory(blobs, extra):
    types = FORMATS.copy()
    grouped = defaultdict(list)

    def rows(path):
        return (json.loads(line) for line in blobs[path].splitlines() if line)

    def put(key, path, seq, image, digest, crop="-", rgb="-", clip="-", frame="-"):
        verify(re.fullmatch("[0-9a-f]{64}", digest), (key, image))
        for x in (crop, rgb):
            verify(x == "-" or re.fullmatch("[0-9a-f]{64}", x), (key, image))
        grouped[key].append(dict(cohort=key, row=seq, image=str(image), sha256=digest, crop_sha256=crop,
                                 rgb_sha256=rgb, clip=str(clip), frame=str(frame), source=path))

    pilot = {}
    for path, prefix in zip(LEGACY, ("", "extra_", "", "3d_")):
        data = json.loads(blobs[path])
        for n, item in enumerate(data["records"] if isinstance(data, dict) else data, 1):
            ident = ("coco_" if item.get("dataset") == "coco2017" else prefix) + str(item["id"])
            verify(ident not in pilot, ident)
            pilot[ident] = item["sha256"]
            put("001", path, n, ident, pilot[ident])
    for n, row in enumerate(json.loads(blobs[AUDIT])["records"], 1):
        put("002", AUDIT, n, row["image_id"], pilot[row["image_id"]])

    original = {row["id"]: row["sha256"] for row in rows(EARLY["003"])}
    for key, path in EARLY.items():
        if path.endswith(".jsonl"):
            data = rows(path)
        else:
            data = json.loads(blobs[path])["per_request" if key == "010" else "per_image"]
        for n, row in enumerate(data, 1):
            image = row.get("image_id", row.get("id"))
            digest = row.get("image_sha256") or row.get("source_sha256") or row.get("sha256") or original[image]
            verify(original[image] == digest, (key, image))
            put(key, path, n, image, digest, row.get("crop_sha256", "-"))

    for key, (study, title, short) in SETS.items():
        path = E + short
        types[key] = study, title, "登録入力"
        if key in ("action", "valid"):
            types[key + "-d"] = study, title.split("の")[0] + "の検出対象", "検出用部分集合"
        rgb = {}
        if key in REQUERY:
            rgb = {r["frame_id"]: r["rgb_sha256"] for r in rows(P + key + "_frames.jsonl")}
        for n, item in enumerate(rows(path), 1):
            frame = item.get("frame_id", "-")
            clips = item.get("clip_id", item.get("clip", "-"))
            args = dict(rgb=rgb[frame] if rgb else item.get("rgb_sha256", "-"), clip=clips, frame=frame)
            put(key, path, n, item["id"], item["sha256"], **args)
            if key in ("action", "valid") and item["detection"]:
                put(key + "-d", path, n, item["id"], item["sha256"], **args)

    types["render"] = ("render", "合成3Dの基本144枚", "R1-Qの入力")
    for clip, bundle in json.loads(blobs[VIEWS]).items():
        for n, f in enumerate(bundle["R1-Q"], 1):
            put("render", VIEWS, f"{clip}/R1-Q/{n}", f["id"], f["sha256"], clip=clip, frame=f["frame_id"])
    types["extra"] = ("render", "同じ配置の追加視点54枚", "公開ZIPの原画")
    for n, image in enumerate(extra, 1):
        put("extra", "catalog/src/extra_views.tsv", n, image["id"], image["sha256"], clip=image["clip_id"])
    types["r22"] = ("grid", "入れ子1配置の6枚", "R22の登録入力")
    for n, raw in enumerate(rows(GRID), 1):
        f = raw["source"]
        put("r22", GRID, n, f["id"], f["sha256"], clip=f["clip_id"], frame=f["frame_id"])
    for name, path in REQUERY.items():
        key = name + "-q03"
        types[key] = "requery", ("机" if name == "tum" else "箱") + "の再検索要求", "複数方式の要求"
        for i, r in enumerate(csv.DictReader(io.StringIO(blobs[path].decode("utf8")), delimiter="\t"), 1):
            frame = r["task"].rsplit("/", 1)[-1]
            put(key, path, i, frame, r["png"], rgb=r["rgb"], clip=frame.split(":")[0], frame=frame)

    def values(key, field):
        return {r[field] for r in grouped[key]} - {"-"}

    stats, overlap = [], []
    check_values = {
        "001": (36, 36, 34), "002": (72, 36, 34), "003": (40, 40, 40),
        "011": (342, 40, 40), "012": (342, 40, 40), "014": (1102, 40, 40),
        "dev8": (8, 8, 8), "dev40": (40, 40, 40), "test60": (60, 60, 60),
        "render": (144, 144, 144), "r22": (6, 6, 6), "panel": (24, 24, 24)
    }
    verify(grouped.keys() == types.keys(), "missing group")
    for key, (study, title, basis) in types.items():
        rows0 = grouped[key]
        counts = len(rows0), len(values(key, "image")), len(values(key, "sha256"))
        if key in check_values:
            verify(check_values[key] == counts, (key, counts))
        stats.append(dict(cohort=key, study=study, name=title, basis=basis,
                          records=counts[0], ids=counts[1], files=counts[2],
                          crops=len(values(key, "crop_sha256")), rgbs=len(values(key, "rgb_sha256")),
                          clips=len(values(key, "clip")), sources=" ".join(sorted(values(key, "source")))))
    for a, b in itertools.combinations(types, 2):
        def matched(field):
            left, right = values(a, field), values(b, field)
            return len(left & right) if left and right else "-"
        overlap.append(dict(left=a, right=b, files=matched("sha256"), crops=matched("crop_sha256"),
                            rgbs=matched("rgb_sha256")))
    return stats, overlap, [x for key in types for x in grouped[key]]


def overview(stats, overlaps, studies):
    def show(c):
        return str(c) if c else "—"
    lines = ["# 同じ画像を何度使ったか", "",
             "[問いの目次](README.md) ｜ [画像群別](cohorts.tsv) ｜ [全組の交差](overlap.tsv) ｜ "
             "[出典と画像IDの対応](members.tsv.gz)", "",
             "主な入力台帳と結果表を対象に、登録されたSHA-256が同じものをまとめました。"
             "比較したのはファイル、切り出しファイル、復号したRGBの三つです。"
             "方式や質問を繰り返した回数と、新しく撮影した写真の枚数を区別するために使います。", "",
             "- 001は36件で34種類のファイルです。002の監査72行は同じ36件の出力を使います。",
             "- 003の40枚は015の開発40枚と共通です。011と012はそれぞれ342行ですが、"
             "切り出しファイルは各225種類で、2群とも同じ225種類です。",
             "- 収納の24枚のうち、実写16枚は公開写真10枚、箱2枚、本棚2枚、ラック2枚と共通です。"
             "合成8枚は基本144枚に含まれ、R22の6枚も基本144枚の部分集合です。",
             "- TUMのK2と再検索は共通の30コマで、ファイルの照合値は一致せず、復号後のRGBが一致します。"
             "圧縮形式や保存方法が違うことがあります。判定結果は [再検索の表](../reproduce/inventory/requery/README.md) へ。",
             "- 数が0でも、別視点、同じ被写体、再圧縮、時間的に近い画像、撮影者の重複はあり得ます。"
             "[015の出典と類似画像](../experiments/015/source_overlap/reports/REPORT.md) と "
             "[収納用品の類似画像](../experiments/016/objects_replica/media/duplicates/reports/REPORT.md) も確認してください。", "",
             "## 収録した画像群", "",
             "行数は下記の元資料にある登録・参照行です。検出の成功件数ではありません。ID、画像ファイル、"
             "切り出しは各群の中で重複を除いた数です。IDだけでつないだ実験は003または001の元画像ハッシュを参照し、"
             "新規の入力を別途検証したものではありません。", "",
             "|群|対応する分析|照合の根拠|行|ID|画像ファイル|切り出し|",
             "|---|---|---|---:|---:|---:|---:|"]
    for r in stats:
        study = studies[r["study"]]
        lines.append(f'|{r["cohort"]}|[{r["name"]}](series/{study["series"]}.md#{study["id"]})|'
                     f'{r["basis"]}|{r["records"]:,}|{r["ids"]:,}|{r["files"]:,}|{show(r["crops"])}|')
    lines.extend(["", "## 一致したファイル・画素を持つ組", "",
                  "セルは共通する異なるハッシュの数です。ハッシュを持たない欄は `-` としています。"
                  "同じ1枚を異なる方法で照合するため列同士は加算できません。"
                  "一致のない組を含む全件は [交差表](overlap.tsv) にあります。", "",
                  "|群A|群B|画像ファイル|切り出し|RGB|", "|---|---|---:|---:|---:|"])
    for r in overlaps:
        if any(r[k] not in ("-", 0) for k in ("files", "crops", "rgbs")):
            lines.append("|" + "|".join(map(str, r.values())) + "|")
    lines.extend(["", "## 対象外と参照方法", "",
                  "すべての同一被写体や類似画像を発見する照合ではありません。共通の照合値を取得できた主な群の索引です。"
                  "手首の10枚の補助入力と、時系列59枚に含まれる手首15枚は用途が異なります。"
                  "合成の追加視点は公開ZIP内の原画54枚です。分割領域、マスク画像、再保存版は独立した入力に加えていません。",
                  "", "明細の `row` はJSONL・TSVでは先頭データ行を1とします。"
                  "JSONの配列では1始まりの位置です。複数の台帳がある場合は `source` も指定してください。", "",
                  "~~~powershell",
                  "python -X utf8 catalog/query.py overlap --where left=011 --where right=012",
                  "python -X utf8 catalog/query.py members --where cohort=014 --limit 3",
                  "~~~"])
    return "\n".join(lines)
