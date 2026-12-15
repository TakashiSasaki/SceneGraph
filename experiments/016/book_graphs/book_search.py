"""Read-only retrieval. Never load TextOCR references in this module."""
from collections import Counter
import itertools
import math
from pathlib import Path
import re
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
from local_compare.records import Source, base, digest, lines, packed, read, require, sha
from books_media.common import normalize, questions, rows
import book_run

MEDIA = EXP / "books_media"
PLAN = EXP / "measurements" / "book-plan-common.json"
RUN = "book-common-v1"
BASE = [c for c in base.CONDITIONS if not c.startswith("R2")]
METHODS = [*BASE, "OCR", *(c + "+OCR" for c in BASE)]
EPS = 1e-12


def valid(b):
    return (len(b) == 4 and all(type(x) in (float, int) and math.isfinite(x) for x in b)
            and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1)


def area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def intersection(a, b):
    return (max(0, min(a[2], b[2]) - max(a[0], b[0]))
            * max(0, min(a[3], b[3]) - max(a[1], b[1])))


def includes(box, word):
    return intersection(box, word) / area(word) >= .6 - EPS


def matches(s, term):
    # Split on punctuation, including an underscore. Do not break 12 or abc2 into 2.
    return term in re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", s).casefold())


def prepare():
    cfg = read(PLAN)
    require(book_run.sampling("common") == cfg and book_run.run_id("common") == RUN, "book plan drift")
    require(len(BASE) == 12 and len(set(METHODS)) == 25, "condition drift")
    frozen = read(MEDIA / "frozen.json")
    for n in ("inputs.jsonl", "questions.tsv", "ranks.jsonl", "common.py", "ocr.json.gz", "rank.py"):
        require(frozen[n] == sha(MEDIA/n), "legacy OCR drift " + n)
    images = rows(MEDIA / "inputs.jsonl")
    photos = {r["id"]: s["id"] for r, s in zip(images, cfg["photos"], strict=True)}
    require(len(photos) == 8 and all(v == f"photo_{k}_00000000" for k,v in photos.items()), "photo map")
    terms = questions()
    require(len(set(terms.values())) == 23, "changed query grouping")
    duplicates = [[q for q,t in terms.items() if t == term]
                  for term,count in Counter(terms.values()).items() if count > 1]
    code = [HERE / "book_search.py", HERE / "evaluate.py", EXP / "local_compare/records.py",
            EXP / "recognition.py", EXP / "book_run.py", EXP.parent / "015/vision.py"]
    return dict(version=1, run=RUN, conditions=BASE, methods=METHODS, tasks=8*len(BASE),
                questions=terms, identical_terms=duplicates, images=photos, rankings=len(terms)*len(METHODS),
                source_plan=sha(PLAN), selection="fixed_" + digest(cfg)[:20],
                ocr=sha(MEDIA / "frozen.json"), code={p.name:sha(p) for p in code},
                coverage=.6, large_image_fraction=.5, broad_factor=25,
                graph_field="text", diagnostic_field="label", ocr_method="all")


def ocr_predictions(plan):
    out = {}
    for r in rows(MEDIA/"ranks.jsonl"):
        if r["method"] != "all":
            continue
        q = r["id"]
        require(q not in out, "duplicate OCR row")
        for w in r["ranked"]:
            require(w["image"] in plan["images"] and valid(w["bbox"]) and math.isfinite(w["conf"])
                    and normalize(w["raw"]) == plan["questions"][q], "bad OCR candidate")
        out[q] = r["ranked"]
    require(set(out) == set(plan["questions"]), "missing OCR row")
    for duplicate in plan["identical_terms"]:
        require(all(out[a] == out[b] for a,b in itertools.pairwise(duplicate)), "same term, different OCR")
    return out


def validate_source(src, plan):
    cfg = read(PLAN)
    require(src.name == RUN and src.cfg["dataset"] == "books" and src.cfg["selection"] == plan["selection"]
            and src.cfg["conditions"] == cfg["conditions"] and src.cfg["sources"] == cfg["photos"]
            and src.cfg["queries"] == cfg["queries"], "not the frozen book-common-v1 run")
    for name in ("recognition.py", "vision.py"):
        require(src.cfg["code"][name] == plan["code"][name], "recognition code drift " + name)
    expected = {c+"/"+i for c in BASE for i in plan["images"].values()}
    missing = sorted(expected - src.pred.keys())
    require(not missing, f"incomplete export: missing {len(missing)} of {len(expected)}; first {missing[:3]}")


def inspect(src, condition, ident, photo, raw):
    tid = condition + "/" + ident
    model = condition[-1]
    task = src.tasks[tid]
    require(task["state"] in ("finished", "reused", "upstream_failed")
            and task["condition_id"] == condition and task["unit_id"] == ident
            and task["input_artifact_ids"] == [digest(raw)], "task scope " + tid)
    row = src.row(tid)
    ok = row["outcome"] == "ok"
    desc = condition.startswith("R0")
    origins = {}
    if condition in base.REFINE:
        pool = src.pool(condition, ident, raw)  # replay original requests before assigning origin
        origins = {n["id"]:n["origin"] for n in pool["nodes"]}
    else:
        require(not task["parent_task_ids"] and task["state"] != "upstream_failed", "unexpected parent " + tid)
        if not desc:
            src.verify_parent(tid, raw)
    if not ok:
        require(not row["nodes"] and not row["edges"] and not row["text"], "failed payload " + tid)
    else:
        req, result, ref, _ = src.evidence(tid)
        if desc:
            require(req == base.v.request(model, base.DESCRIBE, raw) and not row["nodes"]
                    and row["text"].strip() and row["text"] == result["text"], "description " + tid)
        else:
            require(not row["text"] and all(valid(n["bbox"]) and isinstance(n["text"], str)
                    for n in row["nodes"]), "box or transcript " + tid)
        if not req.get("no_candidates"):
            choice = read((src.folder / ref).parent / "response.bin")["choices"][0]
            require(result.get("response_sha256") and result["finish_reason"] == choice["finish_reason"] == "stop"
                    and choice["message"]["content"] == result["text"], "response mismatch " + tid)
    empty = ok and not desc and not row["nodes"]
    status = ("empty" if empty else "no_text" if ok and not desc and
              not any(n["text"].strip() for n in row["nodes"]) else row["outcome"])
    return dict(image=photo, condition=condition, task=tid, outcome=row["outcome"], status=status,
                state=task["state"], response=row["source_ref"], parents=task["parent_task_ids"],
                reused_from=task.get("reused_from"), node_count=len(row["nodes"]),
                text=row["text"], nodes=[dict(n, origin=origins.get(n["id"], condition)) for n in row["nodes"]])


def collect(src, plan):
    validate_source(src, plan)
    records = []
    for photo, ident in plan["images"].items():
        raw = src.raw(ident)
        for c in BASE:
            records.append(inspect(src, c, ident, photo, raw))
    require(len(records) == len({r["task"] for r in records}) == plan["tasks"], "incomplete records")
    src.check_pin()
    return records


def graph_regions(nodes, term, ocr):
    # OCR may attach to the smallest predicted graph node that contains >=60% of its predicted word box.
    linked = {}
    for w in ocr:
        options = [n for n in nodes if includes(n["bbox"], w["bbox"])]
        if options:
            key = min(options, key=lambda n:(area(n["bbox"]), n["id"]))["id"]
            linked.setdefault(key, []).append(w)
    hits = []
    for n in nodes:
        direct = matches(n["text"], term)
        attached = linked.get(n["id"], [])
        if direct or attached:
            source = "both" if direct and attached else "ocr_link" if attached else "graph"
            hits.append(dict(id=n["id"], bbox=n["bbox"], label=n["label"], text=n["text"],
                             source=source, origin=n.get("origin"), ocr=attached))
    def key(hit):
        priority = {"both":0, "ocr_link":1, "graph":2}
        return (priority[hit["source"]], -max((w["conf"] for w in hit["ocr"]), default=0),
                area(hit["bbox"]), hit["id"])
    return sorted(hits, key=key)


def rank(method, term, records, words):
    plain = method.removesuffix("+OCR")
    ocr_only = method == "OCR"
    desc = plain.startswith("R0")
    use_ocr = ocr_only or method.endswith("+OCR")
    images = {w["image"] for w in words} if ocr_only else set(records)
    candidates, failures, only_label = [], {}, []
    for photo in sorted(images):
        rec = {} if ocr_only else records[photo]
        if rec and rec["status"] != "ok":
            failures[photo] = rec["status"]
        ocr = [w for w in words if w["image"] == photo] if use_ocr else []
        nodes = rec.get("nodes", [])
        if ocr_only:
            direct = False
            regions = [dict(id=f"{w['pass']}/{w['index']}", bbox=w["bbox"], source="ocr",
                            text=w["raw"], ocr=[w]) for w in ocr]
        elif desc:
            direct = matches(rec["text"], term)
            regions = []
        else:
            direct = any(matches(n["text"], term) for n in nodes)
            only_label.extend([dict(image=photo, node=n["id"], label=n["label"]) for n in nodes
                               if matches(n["label"], term) and not matches(n["text"], term)])
            regions = graph_regions(nodes, term, ocr)
        if not direct and not ocr:
            continue
        score = [3 if direct and ocr else 2 if ocr else 1, max((w["conf"] for w in ocr), default=0)]
        candidates.append(dict(image=photo, score=score, direct=direct, ocr=ocr, regions=regions))
    candidates.sort(key=lambda p:(-p["score"][0], -p["score"][1], p["image"]))
    return dict(method=method, term=term, region_type=None if desc else "ocr" if ocr_only else "graph",
                photos=candidates, label_only=only_label, non_ok=failures)


def rankings(plan, records, ocr):
    grouped = {c:{r["image"]:r for r in records if r["condition"] == c} for c in BASE}
    require(all(set(x) == set(plan["images"]) for x in grouped.values()), "incomplete photos")
    out = [dict(id=q, **rank(m, term, grouped.get(m.removesuffix("+OCR"), {}), ocr[q]))
           for m in METHODS for q,term in plan["questions"].items()]
    require(len(out) == plan["rankings"], "incomplete rankings")
    return out


def retrieve(plan):
    src = Source(RUN)
    records = collect(src, plan)
    ranked = rankings(plan, records, ocr_predictions(plan))
    files = {"evidence.jsonl":lines(records), "rankings.jsonl":lines(ranked)}
    audit = {c:dict(Counter(r["status"] for r in records if r["condition"] == c)) for c in BASE}
    src.check_pin()
    lock = dict(run=RUN, plan=digest(plan), source=src.pin, statuses=audit, rows=len(ranked),
                files={name:digest(data) for name,data in files.items()})
    files["rank-lock.json"] = packed(lock) + b"\n"
    return files
