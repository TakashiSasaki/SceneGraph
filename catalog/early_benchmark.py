"""Map early result files to shared images, preserving split, unit and provenance."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import PurePosixPath as P
from early_capture import (BASE, DATA, ORIGINAL, COLUMNS, NAMES, read_examples, sources,
                           require, text_rows)

STUDIES = dict(zip([f"{i:03}" for i in range(1,15)],
                   "pilot failure base follow bbox overlap qsize crop yesno wording with-count no-count three pipelines".split()))
ANNOTATIONS = "experiments/003/annotations.jsonl"
INDEX = "experiments/003/images.jsonl"
OTHERS = "experiments/015/dataset/"
PHASES = ("smoke", "dev8", "dev40", "test")
PHASE_DATA = {k: "experiments/015/measurements/"+k+"-v1.json" for k in PHASES}
ANALYSES = {f"{i:03}": f"experiments/{i:03}/analysis.json" for i in range(4,14)}
ANALYSES.update({"003":"experiments/003/analysis/per-image.jsonl", "014":BASE+"analysis_v2.json"})
NEEDED = {"experiments/008/groups.jsonl", ANNOTATIONS, INDEX, "experiments/004/annotations.jsonl", OTHERS+"images.jsonl",
          OTHERS+"evaluation/annotations.jsonl", OTHERS+"evaluation/dev40-annotations.jsonl",
          *PHASE_DATA.values(), *ANALYSES.values()}
NOTES = {
    "001": "最初の比較。画像単位の処理記録に、起動や計測を繰り返した記録もある。異なる単位の時間を合算しない。",
    "002": "出力上限や文面の診断。入力を限定しているので複数画像に対する精度の推定には使わない。",
    "003": "全景からの直接生成、候補を渡す方式、RelTRを比較。生成上限に達した記録も分母に入れる。",
    "004": "候補数、文面、上限を変えた条件。同じ画像を使った003と独立の標本にはならない。",
    "005": "正解の枠、DINOの枠と枠の表示方法。候補自体を渡した影響を切り分ける。",
    "006": "2候補の条件を揃えて数値と画像上の枠を比較。元の画像と書き込んだ画像のハッシュを区別する。",
    "007": "Qwen4と、004の保存結果を使ったQwen3-VLの比較。Qwen3-VLの出力は再計数しない。",
    "008": "同じ物体組の全景と切り出しを比較。複数の組から得た画像別の結果と要求数を別に読む。",
    "009": "まとめて列挙する方法と述語・方向を個別に問う方法。追加の負例審査の状態に注意。",
    "010": "IDの入替、方向、選択肢の表現を変えた試験。回答の偏りは対象関係の回収率と区別する。",
    "011": "個数を指定した自由記述。ラベルの言及は物体の同一性や関係の正しさを保証しない。",
    "012": "011と同じ切り出しを個数なしで記述。打ち切りを含めて比較する。",
    "013": "指定関係の両端の物体検出。Qwenは004、DINOは003の保存出力を再利用。辺の採点はない。",
    "014": "全方式で004のQwen候補を共用。全景、ペアの切り出し、記述からの抽出を比較。v2を本試験とし、未完の記述に依存する欠測を残す。",
}
ROLES = dict(main="本試験", earlier="以前の設定", probe="診断", control="追加対照", smoke="動作確認")
assert STUDIES.keys() == NOTES.keys()


def capture(files):
    require(text_rows(gzip.decompress(ORIGINAL.read_bytes())) == sources(files), "refresh early_capture.py")
    data = text_rows(gzip.decompress(DATA.read_bytes()))
    require(len({(r["path"],r["part"],r["item"]) for r in data}) == len(data)
            and tuple(data[0]) == COLUMNS, "duplicate record/columns")
    paths = {r["path"]:r for r in data if r["part"] == "-"}
    for r in data:
        path = r["path"]
        require(files[path]["git_blob"] == r["git_blob"] and files[path]["series"] == r["series"], path)
        for name in ("request","response","parent_record"):
            require(r[name] == "-" or r[name] in files, r[name])
        if r["parent_record"] != "-":
            parent = paths[r["parent_record"]]
            require(parent["status"] == "ok" and parent["image_sha256"] == r["image_sha256"] and
                    parent["group"] == r["group"] and parent["model"] == r["candidate"] and
                    r["line_endings"] in {"exact","lf","crlf"}, "changed input " + path)
    return data


def labels(blobs):
    def get(path):
        return {x["id"]: x for x in read_examples(blobs[path])}
    dev = get(ANNOTATIONS)
    test = get(OTHERS+"evaluation/annotations.jsonl")
    digests = get(INDEX) | get(OTHERS+"images.jsonl")
    require(len(dev) == 40 and len(test) == 60 and len(digests) == 100 and
            len({r["sha256"] for r in digests.values()}) == 100 and not dev.keys() & test.keys(),
            "image cohorts")
    for path in ("experiments/004/annotations.jsonl", OTHERS+"evaluation/dev40-annotations.jsonl"):
        target = get(path)
        require(dev.keys() == target.keys() and
                all(all(target[k][field] == val for field,val in r.items()) for k,r in dev.items()),
                "target definition changed " + path)
    for key, row in (dev | test).items():
        digest = digests[key]
        relative = ("experiments/003/" if key in dev else OTHERS) + digest["path"]
        yield dict(image_id=key, cohort="dev40" if key in dev else "test", group=row["group"],
                   subject=row["subject"]["label"], predicate=row["predicate"], object=row["object"]["label"],
                   image_sha256=digest["sha256"], path=relative, package="git" if key in dev else "test-images",
                   target_source=ANNOTATIONS if key in dev else OTHERS+"evaluation/annotations.jsonl")


def batchkey(r):
    # 010 deliberately crosses the two ID orders and two directions inside each arm.
    return (r["series"], r["purpose"], r["batch"], r["model"], r["mode"],
            r["candidate"] if r["series"] != "010" else "-", r["max_tokens"])


def by_batch(data):
    table = defaultdict(list)
    for r in data:
        table[batchkey(r)].append(r)
    index = Counter()
    for (num, role, folder, model, mode, source, limit), rows in sorted(table.items()):
        index[num] += 1
        token = f"{num}-{index[num]:02d}"
        for r in rows:
            r.update(batch_id=token)
        c = Counter(r["status"] for r in rows)
        yield dict(id=token, series=num, study=STUDIES[num], purpose=ROLES[role], batch=folder,
                   model=model, mode=mode, candidate=source, max_tokens=limit, records=len(rows),
                   source_ids=len({r["image_id"] for r in rows}), source_images=len({r["image_sha256"] for r in rows}),
                   units=" ".join(sorted({r["unit"] for r in rows})),
                   statuses=" ".join(f"{k}={n}" for k,n in sorted(c.items())), note=NOTES[num])


def omitted(data):
    parents = defaultdict(list)
    primary = [r for r in data if r["series"] == "014" and r["purpose"] == "main"]
    for r in primary:
        if r["parent_record"] != "-":
            parents[r["parent_record"]].append(r)
    for r in primary:
        if r["mode"] not in ("description", "describe"):
            continue
        targets = parents[r["path"]]
        names = {NAMES["qwen"], NAMES["gemma"]}
        if r["status"] == "ok":
            require(len(targets) == 2 and {t["model"] for t in targets} == names, r["path"])
            continue
        require(r["status"] == "incomplete" and not targets, "unexpected incomplete parent")
        for model in sorted(names):
            yield dict(series="014", image_id=r["image_id"], candidate=r["model"], model=model,
                       mode="extract_full" if r["mode"] == "description" else "extract_pair",
                       group=r["group"], reason="incomplete_description", parent_record=r["path"])


def other_outcomes(blobs, data):
    by_index = {(r["series"], r["group"]):r for r in data if r["series"] in ("011","012")}
    keys = set()
    for n in ("011","012"):
        for r in json.loads(blobs[ANALYSES[n]])["rows"]:
            key = (n,str(r["group_index"]))
            require(key not in keys, "duplicate group")
            keys.add(key)
            x = by_index[key]
            require((x["image_id"], x["candidate"], x["status"]) == (r["id"], r["source"], r["status"]),
                    "changed description record")
            yield dict(series=n, image_id=r["id"], group=r["group_index"], source=r["source"],
                       count=r["count"], status=r["status"], candidate_both=int(r["candidate_both"]),
                       both_mentioned=r["full_text_both_label_mentions"],
                       first_mentioned=r["first_sentence_both_label_mentions"],
                       uncertainty=r["uncertainty_phrase"], input_sha256=x["input_sha256"], path=x["path"])
    require(keys == by_index.keys(), "description coverage")
    answer = Counter((r["image_id"], int(r["swap"]), int(r["direction"]),
                      "alt" if r["batch"]=="runs-alt" else r["mode"], r["answer"])
                     for r in data if r["series"] == "010")
    original = json.loads(blobs[ANALYSES["010"]])["per_request"]
    require(answer == Counter((r["id"],r["swap"],r["reverse"],r["style"],r["answer"]) for r in original),
            "010 choices")

def arm_group(num, method):
    if num == "003":
        return "direct" if method != "cascade" else "detect-then-judge"
    if num in ("005","006","008","009"):
        return "given-boxes" if method.startswith("oracle") else "proposals"
    if num == "013":
        return "endpoints-only"
    if num == "014":
        return "fixed-Qwen-endpoints"
    return "generated"


def source_rows(data, blobs):
    # A reference can denote an earlier output re-scored here. Do not count it twice.
    groups = list(read_examples(blobs["experiments/008/groups.jsonl"]))
    lookup = defaultdict(list)
    for r in data:
        if r["purpose"] != "main" or r["series"] in {"001","002","010","011","012"}:
            continue
        n, stage, model = r["series"],r["mode"],r["model"]
        image = r["image_id"]
        def record(series, method):
            lookup[(series, image, method)].append(r)
        if n == "003":
            if model == NAMES["dino"]:
                record("013","dino")
            else:
                record(n,"reltr" if model == "RelTR" else stage)
        elif n == "004":
            label = r["batch"].split("/")[-1]
            if label != "dino":
                record(n,label)
            if label == "direct1536":
                record("007","qwen3vl4b")
                record("013","qwen")
        elif n in ("005","006"):
            record(n, stage)
        elif n == "007":
            record(n,"qwen4")
        elif n == "008":
            g = groups[int(r["group"])]
            record(n, f"{g['source']}-{g['count']}-{stage}")
            if g["source"] == "dino":
                record(n,"dino-all-"+stage)
        elif n=="009":
            record(n,r["candidate"] + ("-list" if stage=="list" else "-atomic"))
        elif n=="013":
            record(n,"gemma")
        elif n=="014":
            name = "qwen" if model==NAMES["qwen"] else "gemma"
            if stage in ("direct","choice"):
                record(n,stage+"_"+name)
            elif stage.startswith("extract_"):
                frm = "qwen" if r["candidate"]==NAMES["qwen"] else "gemma"
                record(n,stage.removeprefix("extract_")+"_"+frm+"_to_"+name)
    return lookup


def number(v):
    require(type(v) is bool, "unexpected decision")
    return int(v)


def decisions(data, images, blobs, trial_links):
    evidence = source_rows(data, blobs)
    dev = {k for k,v in images.items() if v["cohort"] == "dev40"}
    for num, path in sorted(ANALYSES.items()):
        if num in ("010","011","012"):
            continue
        doc = blobs[path]
        cases = list(read_examples(doc)) if num == "003" else json.loads(doc)["rows" if num == "004" else "per_image"]
        require(len(cases) == 40 and {x["id"] for x in cases} == dev, num+" image set")
        for pos, row in enumerate(cases,1):
            image = row["id"]
            require(row.get("group",images[image]["group"]) == images[image]["group"], num+" target group")
            for method, v in row["methods"].items():
                both = number(v.get("both_nodes",v.get("both",v.get("candidate_both"))))
                hit = v.get("hit",v.get("relation_recalled",v.get("recalled")))
                reason = v.get("reason", (v.get("details") or {}).get("reason", "-"))
                require((hit is None) == (num == "013"), "unscored relationship " + num)
                linked = evidence[(num, image, method)]
                if num == "014":
                    actual = Counter(r["status"] for r in linked)
                    require(actual == Counter({k:c for k,c in v["output_status"].items() if k!="missing"}),
                            "014 input count " + method + " " + image)
                elif num == "008":
                    require(len(linked) == v["groups"], "008 group count "+method+" "+image)
                elif num == "009":
                    require(len(linked) % (8 if method.endswith("-atomic") else 1) == 0, "009 question count")
                else:
                    require(len(linked) == 1 and v["status"] == linked[0]["status"], num + " output state " + method)
                records = "|".join(r["path"] for r in linked) or "-"
                yield dict(series=num, phase="dev40", image_id=image, method=method,
                           kind=arm_group(num,method), both=both, hit=number(hit) if hit is not None else "-",
                           reverse="-", reason=reason or "-", status=v.get("status","-"),
                           outputs=len(linked), missing=v["output_status"].get("missing",0) if num=="014" else "-",
                           archive_key="-", source=path, row=pos, records=records)

    trials = {(r["key"],r["image_id"]):r for r in trial_links}
    for phase, path in PHASE_DATA.items():
        a = json.loads(blobs[path])
        selected = a["selected"]
        require(a["complete"] and a["phase"] == phase and a["first"]["rows"] == selected["rows"],
                "015 compare first and selected separately " + phase)
        require(len(selected["rows"]) == 36 and selected["rows"].keys() == selected["conditions"].keys(),
                "015 method set")
        for method, items in selected["rows"].items():
            counts = selected["conditions"][method]
            require(len({x["id"] for x in items}) == len(items) == counts["images"] == a["planned_images"]
                    and sum(x["both"] for x in items) == counts["both"]
                    and sum(x["hit"] for x in items) == counts["hits"], "015 counts " + method)
            key = phase + "/" + method
            for pos, v in enumerate(items, 1):
                image = v["id"]
                link = trials[(key,image)]
                require(v["group"] == images[image]["group"] and
                        images[image]["cohort"] == ("test" if phase=="test" else "dev40"),
                        "015 cohort " + image)
                require((link["source"]=="upstream") == (v["state"]=="upstream_failed"), "015 dependency")
                yield dict(series="015", phase=phase, image_id=image, method=method,
                           kind="core", both=number(v["both"]), hit=number(v["hit"]), reverse=number(v["reverse"]),
                           reason="|".join(v["reasons"]) or "-", status=v["state"], outputs=int(bool(link["attempt"])),
                           missing="-", archive_key=key, source=path, row=pos, records="-")


def aggregate(entries):
    groups = defaultdict(list)
    for x in entries:
        groups[(x["series"], x["phase"], x["method"])].append(x)
    for (series,phase,method), rows in sorted(groups.items()):
        require(len({x["image_id"] for x in rows}) == len(rows), "duplicate method-image")
        def total(k):
            return "-" if all(x[k]=="-" for x in rows) else sum(x[k] for x in rows)
        yield dict(series=series, phase=phase, method=method, kind=rows[0]["kind"], images=len(rows),
                   both=total("both"), hit=total("hit"), reverse=total("reverse"), outputs=total("outputs"),
                   missing=total("missing"), **{k:total(k) for k in ORIENTATION}, source=rows[0]["source"])



ORIENTATION = ("forward_only", "both_directions", "reverse_only")
METRICS = {"hit", "both", "reverse", *ORIENTATION}


def compare(rows, images, series, phase, a, b, metric=None):
    require(a != b, "choose two distinct methods")
    metric = metric or ("both" if series == "013" else "hit")
    require(metric in METRICS, "unknown metric")
    left, right = {}, {}
    for r in rows:
        if (r["series"], r["phase"]) != (series,phase) or r["method"] not in (a,b):
            continue
        dest = left if r["method"] == a else right
        require(r["image_id"] not in dest, "duplicate image")
        require(str(r[metric]) in ("0","1"), "metric unavailable for this experiment")
        dest[r["image_id"]] = r
    require(left and left.keys() == right.keys(), "expected two methods from one series and phase")
    for key in sorted(left):
        x, y = left[key], right[key]
        m, n = int(x[metric]), int(y[metric])
        result = ("neither","right_only","left_only","both")[m*2+n]
        meta = images[key]
        yield dict(series=series, phase=phase, metric=metric, left=a, right=b,
                   image_id=key, group=meta["group"], subject=meta["subject"],
                   predicate=meta["predicate"], object=meta["object"], result=result,
                   left_value=m, right_value=n, left_reason=x["reason"], right_reason=y["reason"],
                   left_state=x["status"], right_state=y["status"],
                   left_outputs=x["outputs"], right_outputs=y["outputs"], source=x["source"])


def pair_counts(scores, images):
    from itertools import combinations
    blocks = defaultdict(list)
    for row in scores:
        blocks[(row["series"],row["phase"])].append(row)
    for (s,p), part in sorted(blocks.items()):
        methods = defaultdict(dict)
        for r in part:
            name = r["method"]
            require(r["image_id"] not in methods[name], "duplicate in method " + name)
            methods[name][r["image_id"]] = r
        metric = "both" if s == "013" else "hit"
        for a,b in combinations(sorted(methods),2):
            x, y = methods[a], methods[b]
            require(x.keys() == y.keys() and x.keys() <= images.keys(), "unpaired methods")
            counts = Counter((x[k][metric],y[k][metric]) for k in x)
            require(set(counts) <= {(0,0),(0,1),(1,0),(1,1)}, "nonbinary data")
            yield dict(series=s,phase=p,metric=metric,left=a,right=b,images=len(x),
                       left_hits=counts[1,0]+counts[1,1],right_hits=counts[0,1]+counts[1,1],
                       both=counts[1,1],left_only=counts[1,0],right_only=counts[0,1],
                       neither=counts[0,0],source=part[0]["source"])


def correspondence(data, missing, results):
    by_path = {r["path"]:r for r in data if r["part"] == "-"}
    removed = Counter()
    for r in missing:
        source = "qwen" if r["candidate"] == NAMES["qwen"] else "gemma"
        target = "qwen" if r["model"] == NAMES["qwen"] else "gemma"
        label = r["mode"].removeprefix("extract_")+"_"+source+"_to_"+target
        removed[r["image_id"],label] += 1
    for row in results:
        if row["series"] == "014":
            require(removed.pop((row["image_id"],row["method"]),0) == row["missing"],
                    "missing parent count differs")
        if row["records"] != "-":
            require(all(by_path[p]["image_id"] == row["image_id"] for p in row["records"].split("|")),
                    "score linked to a different image")
    require(not removed, "unpaired missing cases")


def compare_groups(rows, studies):
    names = defaultdict(list)
    for r in rows:
        names[(r["series"],r["phase"])].append(r)
    default_pairs = {
        "003":("direct","cascade"), "004":("direct1536","cascade6"),
        "005":("dino_numeric","dino_overlay"), "006":("oracle_numeric","oracle_overlay"),
        "007":("qwen3vl4b","qwen4"), "008":("dino-all-full","dino-all-crop"),
        "009":("qwen-list","qwen-atomic"), "013":("gemma","qwen"),
        "014":("choice_gemma","choice_qwen"), "015":("A-OQ-PQ","A-OQD-PQ")}
    phases = {"test":"独立60枚","dev40":"開発40枚","dev8":"開発8枚","smoke":"動作確認1枚"}
    for (n, phase), group in sorted(names.items(), key=lambda x:(
            ("015","014","013").index(x[0][0]) if x[0][0] in ("015","014","013") else 3,
            x[0][0], list(phases).index(x[0][1]))):
        a,b = default_pairs[n]
        methods = [r["method"] for r in group]
        require(a in methods and b in methods, "compare defaults")
        study = ({"test":"test","dev40":"dev","smoke":"batches","dev8":"batches"}[phase]
                 if n=="015" else STUDIES[n])
        yield dict(id=n+"-"+phase, study=study, series=n, phase=phase, cohort=phases[phase],
                   name=studies[study]["name"], images=group[0]["images"],
                   methods=" ".join(methods), left=a, right=b, source=group[0]["source"],
                   note=NOTES.get(n,"基本36方式。同じ入力群でも動作確認・開発・独立試験では目的が異なる。"
                                  "同じ対象画像の出力から初回と選択後の集計が一致することを確認した。"))


def collect(files, blobs, trial_links, studies):
    data = capture(files)
    batches = list(by_batch(data))
    pictures = {x["image_id"]: x for x in labels(blobs)}
    for x in pictures.values():
        if x["package"]=="git":
            require(x["path"] in files,x["path"])
    for r in data:
        if int(r["series"]) >= 3 and r["purpose"] != "smoke":
            require(pictures[r["image_id"]]["image_sha256"] == r["image_sha256"], r["path"])
    missing = list(omitted(data))
    described = list(other_outcomes(blobs,data))
    scores = list(decisions(data, pictures, blobs, trial_links))
    require(all(r["study"] in studies for r in batches), "unknown study")
    correspondence(data, missing, scores)
    for r in scores:
        h, v = r["hit"], r["reverse"]
        r.update({k:int((h,v)==pair) if r["series"]=="015" else "-"
                  for k,pair in zip(ORIENTATION, ((1,0),(1,1),(0,1)), strict=True)})
    methods = list(aggregate(scores))
    return dict(early=data, series_batches=batches, missing_sources=missing, descriptions=described,
                pair_counts=list(pair_counts(scores,pictures)),
                scored_images=list(pictures.values()), scores=scores, score_methods=methods, comparisons=list(compare_groups(methods,studies)))
