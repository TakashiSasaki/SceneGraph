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


FRAMES = P + "frame_inputs/reports/inputs.jsonl.gz"
BRIDGE = P + "i5_bridge/reports/pilot-v1/frames.jsonl"
DEADLINE = P + "k2_deadline/plan/inputs.jsonl.gz"
RETAKES = P + "revisit/registration.json"
MEDIA = P + "independent_media/"
VIDEO = "catalog/src/video_frames.tsv"
UNBOX = P + "nested_video/index/frames.json.gz"
REGISTERED = MEDIA + "sample_frames.jsonl"
SELECTIONS = ["K0", "K1", "K1_equal", "K2", "K3", "K4"]

def sources():
    return (set(LEGACY) | set(EARLY.values()) | {AUDIT, VIEWS, GRID} | set(REQUERY.values()) |
            {FRAMES, BRIDGE, DEADLINE, RETAKES, UNBOX, REGISTERED} |
            {E + value[-1] for value in SETS.values()} |
            {P + title + "_frames.jsonl" for title in ("tum", "ego")})


def verify(ok, key):
    if not ok:
        raise ValueError("input lineage: " + str(key))


def inventory(blobs, extra, retakes, video_frames):
    types = FORMATS.copy()
    grouped = defaultdict(list)

    def rows(path):
        return (json.loads(line) for line in blobs[path].splitlines() if line)

    def put(key, path, seq, image, digest, crop="-", rgb="-", clip="-", frame="-",
            t_ms="-", selection="-", k4="-"):
        verify(digest != "-" or rgb != "-", (key, image))
        for x in (digest, crop, rgb):
            verify(x == "-" or re.fullmatch("[0-9a-f]{64}", x), (key, image))
        grouped[key].append(dict(cohort=key, row=seq, image=str(image), sha256=digest, crop_sha256=crop,
                                 rgb_sha256=rgb, clip=str(clip), frame=str(frame), source=path,
                                 t_ms=t_ms, selection=selection, k4_order=k4))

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
            frame = item.get("frame_id", item.get("frame", "-"))
            clips = item.get("clip_id", item.get("clip", "-"))
            args = dict(rgb=rgb[frame] if rgb else item.get("rgb_sha256", "-"), clip=clips, frame=frame,
                        t_ms=item.get("t_ms", item["t_us"] / 1000 if "t_us" in item else "-"))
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
            put(key, path, i, frame, r["png"], rgb=r["rgb"], clip=frame.split(":")[0], frame=frame,
                t_ms=r["milliseconds"])

    # Video IDs in the extraction tables need not be the ones exposed to a model.
    types["revisit"] = ("revisit", "再訪・入れ替えの合成160枚", "配布した検出入力")
    specs = {x["id"]: x for x in json.loads(blobs[RETAKES])["frames"]}
    base_images = {r["image"]: r["sha256"] for r in grouped["render"]}
    verify(len(specs) == 160 and set(specs) == {y["id"] for y in retakes}, "retake source")
    for n, item in enumerate(retakes, 1):
        spec = specs[item["id"]]
        verify(all(str(spec[k]) == item[k] for k in ("clip_id", "t_ms", "frame_id")), item["id"])
        if spec["visit"] == "baseline":
            verify(item["sha256"] == base_images[spec["source_t0"]], item["id"])
        put("revisit", "catalog/src/retakes.tsv", n, item["id"], item["sha256"],
            clip=item["clip_id"], frame=item["frame_id"], t_ms=item["t_ms"], selection=spec["visit"])

    types["tum-all"] = ("frames", "TUMの全登録コマ", "元動画の復号台帳")
    types["ego-all"] = ("frames", "EgoVizの全登録コマ", "元動画の復号台帳")
    types["deadline"] = ("rank", "締切以前の再選定に追加したコマ", "抽出用部分集合")
    types["bridge"] = ("bridge", "TUMの索引から再検索候補を抽出", "再検索候補")
    source_ids = {}
    for n, r in enumerate(rows(FRAMES), 1):
        item = r["frame_id"]
        verify(item not in source_ids and set(r["selected"]) <= set(SELECTIONS), item)
        verify(("K4" in r["selected"]) == (r["k4_order"] is not None), item)
        source_ids[item] = r
        put(r["dataset"] + "-all", FRAMES, n, item, r["sha256"], rgb=r["rgb_sha256"],
            clip=r["clip_id"], frame=item, t_ms=r["t_ms"], selection=" ".join(r["selected"]),
            k4="-" if r["k4_order"] is None else r["k4_order"])
    for key, path in [("deadline", DEADLINE), ("bridge", BRIDGE)]:
        for n, r in enumerate(rows(path), 1):
            if key == "deadline" and r["mode"] != "additional":
                continue
            item = r["frame_id"]
            ref = source_ids[item]
            verify(all(r[k] == ref[k] for k in ("rgb_sha256", "clip_id", "t_ms")), item)
            digest = r["sha256"] if key == "deadline" else r["png_sha256"]
            put(key, path, n, item, digest, rgb=r["rgb_sha256"], clip=r["clip_id"], frame=item,
                t_ms=r["t_ms"])
    for key in ("tum", "ego", "tum-q03", "ego-q03"):
        for item in grouped[key]:
            ref = source_ids[item["frame"]]
            verify(ref["rgb_sha256"] == item["rgb_sha256"], item["frame"])
            if key in ("tum", "ego"):
                verify("K2" in ref["selected"] and ref["sha256"] == item["sha256"], item["frame"])

    types["video"] = ("probes", "公開11本の毎秒検索", "復号RGBのみ")
    types["unbox"] = ("unbox", "開封3本の動画検索", "復号RGBのみ")
    for key, path in [("video", VIDEO), ("unbox", UNBOX)]:
        for n, r in enumerate(video_frames if path == VIDEO else json.loads(blobs[path]), 1):
            put(key, path, n, r["key"], "-", rgb=r["rgb_sha256"], clip=r["clip_id"],
                frame=r["number"], t_ms=r["t_ms"])
    types["media"] = ("media", "公開11本の参照36コマ", "元の時刻と復号RGB")
    for n, r in enumerate(rows(REGISTERED), 1):
        put("media", REGISTERED, n, r["frame_id"], r["photo_sha256"], rgb=r["rgb_sha256"],
            clip=r["clip_id"], frame=r["frame_id"], t_ms=r["t_ms"])
    # Relate coded scene inputs to the original frame even if IDs and timestamps differ.
    originals = {x["sha256"]: x for x in grouped["media"]}
    for r in grouped["scene"]:
        r["rgb_sha256"] = originals[r["sha256"]]["rgb_sha256"]

    def values(key, field):
        return {r[field] for r in grouped[key]} - {"-"}

    stats, overlap = [], []
    check_values = {
        "001": (36, 36, 34), "002": (72, 36, 34), "003": (40, 40, 40),
        "011": (342, 40, 40), "012": (342, 40, 40), "014": (1102, 40, 40),
        "dev8": (8, 8, 8), "dev40": (40, 40, 40), "test60": (60, 60, 60),
        "render": (144, 144, 144), "r22": (6, 6, 6), "panel": (24, 24, 24),
        "tum-all": (8903, 8903, 8903), "ego-all": (7959, 7959, 7959), "revisit": (160, 160, 160),
        "video": (3089, 3089, 0), "unbox": (1353, 1353, 0), "deadline": (189, 189, 189)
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
        return f"{c:,}" if c else "—"
    lines = ["# 同じ画像を何度使ったか", "",
             "[問いの目次](README.md) ｜ [動画の6選択法](sampling.md) ｜ [画像群別](cohorts.tsv) ｜ [全組の交差](overlap.tsv) ｜ "
             "[出典と画像IDの対応](members.tsv.gz)", "",
             "主な入力台帳と結果表を対象に、登録されたSHA-256が同じものをまとめました。"
             "比較したのはファイル、切り出しファイル、復号したRGBの三つです。"
             "方式や質問を繰り返した回数と、新しく撮影した写真の枚数を区別するために使います。", "",
             "- 001は36件で34種類のファイルです。002の監査72行は同じ36件の出力を使います。",
             "- 003の40枚は015の開発40枚と共通です。011と012はそれぞれ342行ですが、"
             "切り出しファイルは各225種類で、2群とも同じ225種類です。",
             "- 収納の24枚のうち、実写16枚は公開写真10枚、箱2枚、本棚2枚、ラック2枚と共通です。"
             "合成8枚は基本144枚に含まれ、R22の6枚も基本144枚の部分集合です。",
             "- 再訪・入れ替えの合成160枚のうち、初回48枚は基本144枚と共通です。",
             "- 公開11本の参照36コマと毎秒検索の3,089コマで一致するRGBは11種類、"
             "開封の代表30コマと動画検索1,353コマで一致するRGBは10種類です。"
             "近い時刻が正解になる検索では、画素の一致数を正解数に置き換えられません。",
             "- TUMのK2と再検索は共通の30コマで、ファイルの照合値は一致せず、復号後のRGBが一致します。"
             "圧縮形式や保存方法が違うことがあります。判定結果は [再検索の表](../reproduce/inventory/requery/README.md) へ。",
             "- 数が0でも、別視点、同じ被写体、再圧縮、時間的に近い画像、撮影者の重複はあり得ます。"
             "[015の出典と類似画像](../experiments/015/source_overlap/reports/REPORT.md) と "
             "[収納用品の類似画像](../experiments/016/objects_replica/media/duplicates/reports/REPORT.md) も確認してください。", "",
             "## 収録した画像群", "",
             "行数は下記の元資料にある登録・参照行です。検出の成功件数ではありません。ID、画像ファイル、"
             "切り出しは各群の中で重複を除いた数です。IDだけでつないだ実験は003または001の元画像ハッシュを参照し、"
             "新規の入力を別途検証したものではありません。", "",
             "|群|対応する分析|照合の根拠|行|ID|画像ファイル|切り出し|復号RGB|",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for r in stats:
        study = studies[r["study"]]
        lines.append(f'|{r["cohort"]}|[{r["name"]}](series/{study["series"]}.md#{study["id"]})|'
                     f'{r["basis"]}|{r["records"]:,}|{r["ids"]:,}|{show(r["files"])}|{show(r["crops"])}|{show(r["rgbs"])}|')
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
                  "", "動画の全コマ群は保存予定を含む復号台帳です。画像のファイル照合値がない場合はRGBだけを使用します。"
                  "異なるIDや時刻に同じ画素がある場合、RGBの種類数は行数より小さくなります。"
                  "sceneのRGBは元の写真とSHA-256で照合。時刻とIDは各台帳の記載を保持します。",
                  "", "明細の `row` はJSONL・TSVでは先頭データ行を1とします。"
                  "JSONの配列では1始まりの位置です。複数の台帳がある場合は `source` も指定してください。", "",
                  "~~~powershell",
                  "python -X utf8 catalog/query.py overlap --where left=011 --where right=012",
                  "python -X utf8 catalog/query.py members --where cohort=014 --limit 3",
                  "~~~"])
    return "\n".join(lines)


def sampling(members):
    groups = defaultdict(list)
    for r in members:
        if r["cohort"] in ("tum-all", "ego-all"):
            key = r["cohort"].removesuffix("-all")
            for level in ((key, r["clip"]), (key, "all"), ("all", "all")):
                groups[level].append(r)
    result = []
    for (dataset, clip), entries in sorted(groups.items()):
        sets = {k: {x["frame"] for x in entries if k in x["selection"].split()} for k in SELECTIONS}
        verify(len(sets["K3"]) == len(entries), clip)
        verify(sets["K2"] == sets["K4"] == sets["K0"] | sets["K1"], clip)
        verify(len(sets["K1"]) == len(sets["K1_equal"]), clip)
        if clip != "all":
            ids = [x["k4_order"] for x in entries if x["k4_order"] != "-"]
            verify(len(set(ids)) == len(sets["K4"]), clip)
        for left, right in itertools.combinations(SELECTIONS, 2):
            a, b = sets[left], sets[right]
            result.append(dict(dataset=dataset, clip=clip, left=left, right=right,
                               n_left=len(a), n_right=len(b), shared=len(a & b),
                               only_left=len(a - b), only_right=len(b - a), union=len(a | b)))
    return result


def sample_overview(rows):
    text = ["# 同じ動画から選ぶコマの違い", "",
            "[全入力の交差表](cohorts.md) ｜ [収録別の数](sampling.tsv) ｜ [全コマの出典](members.tsv.gz) ｜ "
            "[元の計画](../experiments/016/frame_mix/README.md) ｜ "
            "[元画質の検査](../experiments/016/frame_inputs/README.md)", "",
            "14動画の全16,862コマで選択フラグを読み、同一収録の同一コマを突き合わせました。"
            "このページで示すのは入力の違いです。認識の完了件数、検索精度、独立した物品の数とは区別してください。", "",
            "- K0は毎秒、K1は変化点、K1_equalはK1と同じ枚数の等間隔、K2はK0とK1の和集合、K3は全コマです。",
            "- K4はK2と同じ集合を別の順で処理します。認識をやり直した際の変化や処理順の影響はこの対で確認します。",
            "- 同じ枚数での選び方はK1とK1_equalで比較します。両方で選ばれたコマと片側だけのコマを区別し、"
            "同じ収録の同じ質問で候補と順位の差を見ます。", "",
            "|収録|左|右|左の枚数|右の枚数|共通|左だけ|右だけ|重複除外|",
            "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        if r["clip"] == "all" and (r["dataset"] == "all" or (r["left"], r["right"]) in
                                   (("K0", "K1"), ("K1", "K1_equal"), ("K2", "K4"))):
            text.append("|" + "|".join([r["dataset"], r["left"], r["right"]] +
                                        [f"{n:,}" for n in list(r.values())[4:]]) + "|")
    text += ["", "## 締切と検索範囲", "",
             "[途中の時刻での再選定](../experiments/016/k2_deadline/README.md) は、"
             "全期間から選んだコマを時刻で切る条件と、締切までのコマだけで選び直す条件を分けます。"
             "照合した追加189枚はTUM 63枚とEgoViz 126枚で、すべてK3の中にあります。"
             "[質問後の再検索](../reproduce/inventory/requery/README.md) は別の比較です。", "",
             "## 特定の録画を取り出す", "",
             "~~~powershell",
             "python -X utf8 catalog/query.py sampling --where clip=ego_7115c084e3af",
             "python -X utf8 catalog/query.py members --where cohort=tum-all --where clip=freiburg1_desk "
             "--columns clip,frame,t_ms,selection,k4_order --limit 5", "~~~", "",
             "列 selection の空白区切りの値が各コマの所属です。k4_order は元の台帳の値です。"
             "時刻や画像を再確認するときは clip と frame の組、または source と row の組を使います。"
             "all 行は小計と総計なので再加算しないでください。"]
    return "\n".join(text)
