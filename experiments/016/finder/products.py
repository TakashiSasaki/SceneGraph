"""Read the original household majority-crop decisions. No evaluation annotations or inference."""
from collections import Counter
import base64
import gzip
import hashlib
import json
from pathlib import Path


EXP = Path(__file__).resolve().parents[1]
ROOT = EXP.parents[1]
RECHECK = EXP / "runs/household-recheck-v1"
DINO = EXP / "runs/household-oneproduct-v1"
PHOTO = EXP / "runs/household-rank-solo-v1"
VOTE = EXP / ".local/household-search-vote-v1"
EVIDENCE = VOTE / "answers.json"
MODEL = "DINO固定枠・切り出し多数決（Gemma・Qwen・SigLIP）"
HOLD = "商品名保留"


def _check(ok, message):
    if not ok:
        raise ValueError("日用品の記録が一致しません　" + message)


def _bytes(path, expected):
    data = path.read_bytes()
    _check(hashlib.sha256(data).hexdigest() == expected, path.name)
    return data


def _json(path, expected):
    return json.loads(_bytes(path, expected))


def _digest(obj):
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def _names(vocabulary):
    questions = _json(EXP / "measurements/household-questions.json",
                      "f15d629406b1dee556a7a26f4b9b1fa82e7d82daf3bcec4044d1c87c55bc2d94")["questions"]
    _check(len(questions) == 21 and vocabulary[-2:] == ["other", "uncertain"], "商品カタログ")
    names = {}
    for i, (en, question) in enumerate(zip(vocabulary[:-2], questions, strict=True), 1):
        _check(question["id"] == i, "商品番号")
        ja = [question[k].removeprefix("どの映像で、").removesuffix("が写っていますか？")
              for k in ("text", "alternate")]
        names[en] = list(dict.fromkeys([*ja, en, *(x.split("の")[0] for x in ja if "の" in x)]))
    return names


def _images():
    blob = _bytes(EXP / "household_media/inputs.jsonl",
                  "bf7b5b4a678e964354b8ce2c16f7052401c8932d26e6352d54b2aec523be5c57")
    frames = {}
    for r in map(json.loads, blob.splitlines()):
        path = ROOT / r["path"]
        _check(path.resolve() == ROOT / ".local/data/household016/rgb" / (r["id"] + ".png")
               and r["frame_id"].replace(":", "_") == r["id"], "画像パス")
        _bytes(path, r["sha256"])
        frames[r["frame_id"]] = r
    _check(len(frames) == 24, "入力コマ数")
    return frames


def _scores(votes):
    # The I2 photo channel is the single SigLIP vote. A tied maximum is not a vote.
    files = _json(PHOTO / "frozen.json", votes["vectors"])["files"]
    regions = _json(PHOTO / "regions.json",
                    "8f5bff8e99e17b27e464dbf4b8a9f872ed5a3fc7ff73876324b33686b984ed67")
    scores = {}
    for file in files.values():
        if file["condition"] != "oneproduct/R2-D":
            continue
        data = _bytes(PHOTO / file["path"], file["sha256"])
        for r in map(json.loads, gzip.decompress(data).splitlines()):
            if (r["level"], r["alternate"]) != ("I2", 0):
                continue
            for i, _, _, score, _ in r["scores"]:
                seen = scores.setdefault(i, {})
                _check(r["query"] not in seen and regions[i]["clip"] == file["clip"], "SigLIPの対応")
                seen[r["query"]] = score
    _check(len(scores) == 467 and all(len(s) == 21 for s in scores.values()), "SigLIPの枠数")
    return regions, scores


def _visual_vote(item, photo, regions, scores, products):
    i = photo["index"]
    r = regions[i]
    values = [scores[i][q] for q in range(1, 22)]
    _check(r["condition"] == "oneproduct/R2-D" and r["fid"] == item["frame"] and r["key"] == item["node"]
           and r["bbox"] == item["bbox"] and r["ref"] == item["source"] and r["image_sha256"] == item["image"]
           and values == photo["similarities"], "写真と候補枠")
    best = max(values)
    label = products[values.index(best)] if values.count(best) == 1 else None
    _check(label == photo["name"], "SigLIPの票")
    return label


def _payload(request):
    # Reconstruct the submitted JSON locally from the original crop and prompt.
    sha = request["image_sha256"]
    _check(len(sha) == 64 and set(sha) <= set("0123456789abcdef"), "切り出しの識別子")
    image = _bytes(RECHECK / "images" / (sha + ".jpg"), sha)
    url = "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")
    content = [dict(type="image_url", image_url=dict(url=url)), dict(type="text", text=request["prompt"])]
    payload = dict(model="local", messages=[dict(role="user", content=content)], **request["settings"])
    if request["schema"]:
        payload["response_format"] = dict(type="json_schema", json_schema=dict(name="scene", schema=request["schema"]))
    return _digest(payload)


def _crop_vote(model, key, wire, previous, manifest):
    tid = model + "-crop/" + key
    r = wire[tid]
    source = previous[tid]
    aid = r["attempt"]
    _check(all(source[k] == r[k] for k in ("attempt", "ref", "status", "answer"))
           and r["ref"] == f"raw/{aid[:2]}/{aid}", "元の切り出し判定")
    folder = RECHECK / r["ref"]
    request = json.loads((folder / "input.json").read_bytes())
    result = json.loads((folder / "output.json").read_bytes())
    reply = _json(folder / "response.bin", r["response"])["choices"][0]
    _check(request["model"] == model and request["settings"]["max_tokens"] == 512
           and result["request_sha256"] == _digest([manifest["config_sha256"], request])
           and result["outcome"] == r["status"]
           and result["result"]["payload_sha256"] == r["wire"] == _payload(request)
           and result["result"]["response_sha256"] == r["response"]
           and (reply["finish_reason"] == "stop") == (r["status"] == "ok"), "元のサーバー応答")
    answer = json.loads(reply["message"]["content"])["answer"] if r["status"] == "ok" else None
    _check(answer == r["answer"], "切り出しの選択肢")
    return answer, request["image_sha256"], r["status"]


def _ranked(names):
    # Check accepted products against the *unscored* search export, retaining every other proposal too.
    blob = _bytes(VOTE / "rankings.jsonl",
                  "4e878215af16464a4a358226d954f454ddead75ebf6f229b681bdcb059d29935")
    accepted = {}
    for row in map(json.loads, blob.splitlines()):
        if (row["condition"], row["mode"]) != ("majority-crop", "product"):
            continue
        for hit in row["hits"]:
            key = hit["frame"].replace(":", "_") + "-" + hit["key"]
            _check(key not in accepted and hit["label"] == list(names)[row["query"] - 1], "検索結果の重複")
            accepted[key] = hit
    return accepted


def _majority(votes, catalog):
    counts = Counter(v for v in votes if v in catalog)
    product = next((k for k, n in counts.items() if n >= 2), None)
    if product:
        return product, f"{counts[product]}票一致"
    return None, "票割れ" if sum(counts.values()) >= 2 else "有効票不足"


def rows():
    """Yield the 150 fixed DINO regions only after every prediction has been verified."""
    manifest = _json(RECHECK / "manifest.json",
                     "45fac81874d15577352704e6607b5c4553ccab2c3b6d1811bc1e335c53d04138")
    cfg = manifest["config"]
    _check(_digest(cfg) == manifest["config_sha256"], "設定")
    names = _names(cfg["vocabulary"])
    votes = _json(EVIDENCE, "1b8327a8a001126426f0908403fce2bd77fb28340e4d2c1d17dbe7057482efac")
    legacy = _json(EXP / ".local/household-search-recheck-v1/recheck.json", votes["decisions"])
    _check(legacy["config"] == manifest["config_sha256"] and len(votes["wire"]) == 600, "方針A")
    images = _images()
    regions, scores = _scores(votes)
    ranked = _ranked(names)
    candidates = {}
    result = []
    seen = set()
    for item in cfg["items"]:
        key = item["region"]
        frame = images[item["frame"]]
        box = item["bbox"]
        _check(key not in seen and key == frame["id"] + "-" + item["node"] and item["image"] == frame["sha256"]
               and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1, "枠と画像の対応")
        seen.add(key)
        if item["source"] not in candidates:
            data = _json(DINO / item["source"], item["proof"])
            candidates[item["source"]] = {n["id"]: n["bbox"] for n in data["result"]["nodes"]}
        _check(candidates[item["source"]][item["node"]] == box, "DINOの代表枠")
        s = _visual_vote(item, votes["photos"][key], regions, scores, cfg["vocabulary"][:21])
        g, g_image, g_status = _crop_vote("G", key, votes["wire"], legacy["votes"], manifest)
        q, q_image, _ = _crop_vote("Q", key, votes["wire"], legacy["votes"], manifest)
        _check(g_image == q_image, "異なる切り出し")
        product, why = _majority((s, g, q), names)
        hit = ranked.pop(key, None)
        _check((hit is None and product is None) or (hit is not None and hit["label"] == product
               and hit["box"] == box and hit["time"] == frame["t_ms"] and hit["clip"] == frame["clip_id"]),
               "多数決と検索結果")
        words = names[product][:] if product else ["保留", "未確定", why]
        extra = "。Gemmaは打ち切り" if g_status == "truncated" else ""
        result.append(dict(family="日用品", model=MODEL, clip=frame["clip_id"], frame=item["frame"],
                           t=frame["t_ms"], label=words[0] if product else HOLD, words=words,
                           path=frame["path"], sha256=frame["sha256"], boxes=[box], route=[],
                           note=f"{key}　{why}{extra}。21商品からの推定。実物の所在は未確認。",
                           evidence=EVIDENCE.relative_to(ROOT).as_posix()))
    _check(len(result) == 150 and seen == set(votes["photos"]) and not ranked, "候補数")
    yield from result
