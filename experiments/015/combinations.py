"""Experiment 015. Additional detector/VLM combinations, with no annotations read here."""
from __future__ import annotations

import collections
import contextlib
import itertools
import functools
import io
import math

from PIL import Image

import detector as d
import detector_extras as dx
import sg_log
import vision
from catalog import EXTRAS


def _read(source):
    data = (sg_log.ROOT / source["path"]).read_bytes()
    if sg_log.digest(data) != source["sha256"]:
        raise ValueError(f"Changed image {source['id']}")
    return data


def _subset(t02_ids):
    if t02_ids is not None:
        return set(t02_ids)
    return {x["id"] for x in sg_log.stream_rows(sg_log.HERE / "dataset/dev8.jsonl")}


def match(left, right, *, conflict=False):
    """Maximize match count, then total IoU, then earliest ID assignment. Pools <=12."""
    left = sorted(left, key=lambda n: (n["id"], n["uid"]))
    right = sorted(right, key=lambda n: (n["id"], n["uid"]))
    threshold = .8 if conflict else .5
    options = [[(j, overlap) for j, b in enumerate(right)
                if (a["label"] != b["label"]) == conflict
                and (overlap := d.iou(a["bbox"], b["bbox"])) >= threshold]
               for a in left]

    @functools.lru_cache(maxsize=None)
    def solve(i, mask):
        if i == len(left):
            return 0, 0., ()
        solutions = [solve(i + 1, mask)]
        for j, overlap in options[i]:
            if not mask & (1 << j):
                count, score, pairs = solve(i + 1, mask | (1 << j))
                solutions.append((count + 1, score + overlap, ((i, j), *pairs)))
        return min(solutions, key=lambda item: (-item[0], -item[1], item[2]))

    return [(left[i], right[j]) for i, j in solve(0, 0)[2]]


def _collision(a, b, threshold):
    return a["label"] == b["label"] and d.iou(a["bbox"], b["bbox"]) >= threshold


def merge(base, extra, threshold=.80, count=None):
    kept, log = list(base), []
    for row in extra:
        same = next((n for n in kept if _collision(n, row, threshold)), None)
        item = {"uid": row["uid"], "rank": len(log) + 1}
        if same:
            item.update(reason="overlap", suppressed_by=same["uid"],
                        iou=d.iou(same["bbox"], row["bbox"]))
        elif count is not None and len(kept) - len(base) >= count:
            item["reason"] = "limit"
        else:
            kept.append(row)
            item["reason"] = "included"
        log.append(item)
    return kept, log


def alternate(first, second, k):
    taken, trace = [], []
    sides = [iter(first), iter(second)]
    while len(taken) < k:
        before = len(taken)
        for side in (0, 1):
            for node in sides[side]:
                duplicate = next((a for a, s in taken
                                  if s != side and _collision(a, node, .8)), None)
                if duplicate:
                    trace.append(dict(uid=node["uid"], suppressed_by=duplicate["uid"],
                                      iou=d.iou(node["bbox"], duplicate["bbox"])))
                    continue
                taken.append((node, side))
                break
            if len(taken) == k:
                break
        if len(taken) == before:
            break
    return [node for node, _ in taken], trace


def _pair_hash(ident, pair):
    return sg_log.digest([ident, sorted([[n["label"], n["bbox"]] for n in pair])])


def _paired(nodes):
    return list(itertools.combinations(nodes, 2))


def _rank_pairs(ident, nodes):
    return sorted(_paired(nodes), key=lambda p: _pair_hash(ident, p))


def _key(pair):
    return tuple(sorted(n["uid"] for n in pair))


def nearest(ident, nodes, size):
    w, h = size
    centers = {node["uid"]: (w * (node["bbox"][0] + node["bbox"][2]) / 2,
                             h * (node["bbox"][1] + node["bbox"][3]) / 2)
               for node in nodes}
    selected = {}
    for n in nodes:
        options = sorted((b for b in nodes if b["uid"] != n["uid"]),
                         key=lambda b: (math.dist(centers[n["uid"]], centers[b["uid"]]),
                                        _pair_hash(ident, (n, b))))
        for b in options[:3]:
            selected[_key((n, b))] = (n, b)
    return [pair for pair in _paired(nodes) if _key(pair) in selected]


def _rebox(nodes, mapping, how):
    result = []
    for a in nodes:
        old = a["bbox"]
        b = mapping.get(a["uid"])
        if b is None:
            result.append(a)
        else:
            box = b["bbox"] if how == "D" else [(x+y)/2 for x, y in zip(old, b["bbox"])]
            result.append(dict(a, bbox=box, before_bbox=old, aligned_uid=b["uid"]))
    return result


def _choose_conflicts(om, conflicts, choices):
    result, log = [], []
    for a in om:
        b = conflicts.get(a["uid"])
        if not b:
            result.append(a)
            continue
        choice = choices[a["uid"]]
        log.append(dict(original=a["uid"], candidate=b["uid"], choice=choice))
        if choice == "M":
            result.append(a)
        elif choice == "D":
            result.append(dict(a, label=b["label"], before_label=a["label"],
                               relabelled_from=b["uid"]))
        elif choice == "distinct":
            result.extend([a, b])
        elif choice != "uncertain":
            raise ValueError(choice)
    return result, log


def _select_names(predictions, names):
    allowed = set(names)
    if not allowed.issubset(d.CLASSES):
        raise ValueError("Unknown class requested")
    subset = [p for p, label in zip(predictions, d.CLASSES, strict=True) if label in allowed]
    labels = [v for v in d.CLASSES if v in allowed]
    if not labels:
        return [], {"labels": [], "logical_queries": 0, "trace": []}
    chosen = d.select(subset, labels)
    if chosen["status"] != "ok":
        raise ValueError("Invalid DINO candidate in class subset")
    indexed = {r["id"]: r for r in chosen["trace"] if r["state"] == "accepted"}
    result = []
    for n in chosen["nodes"]:
        q, index = indexed[n["id"]]["source"]
        result.append(dict(n, origin="D", uid=f"D-name/{labels[q]}/{index}"))
    return result, dict(labels=labels, logical_queries=len(labels), trace=chosen["trace"])


def _local_candidate(original, local_nodes, rect, size, method):
    log = []
    for n in local_nodes:
        if n["label"] != original["label"]:
            continue
        mapped = dx._mapped(n["bbox"], rect, size)
        overlap = d.iou(original["bbox"], mapped)
        log.append(dict(node=n, bbox=mapped, iou=overlap))
    eligible = [row for row in log if row["iou"] >= .5]
    if method == "M":
        eligible.sort(key=lambda r: -r["iou"])
    chosen = eligible[0] if eligible else None
    node = original if chosen is None else dict(original, bbox=chosen["bbox"],
                                              before_bbox=original["bbox"])
    return node, {"uid": original["uid"], "rect": list(rect), "candidates": log,
                  "chosen": chosen["node"]["id"] if chosen is not None else None}


def _unmatched(om, dinos):
    found = {a["uid"] for a, b in match(om, dinos)}
    return [a for a in om if a["uid"] not in found]


def _dkey(ident, m, node):
    return f"combo/H09/D/{m}/{ident}/{node['id']}"


def _sources(m, ident):
    return [f"{m}/objects/{ident}", f"D00/{ident}"]


def _valid_parents(j, tids):
    return [t for t in dict.fromkeys(tids) if j.tasks.get(t, {}).get("outcome") == "ok"]


def _require_closed(j, tids):
    for tid in tids:
        if tid not in j.tasks or j.tasks[tid]["state"] in ("planned", "running"):
            raise ValueError("Finish prerequisite before combinations: " + tid)


def local_d(j, sources):
    """Final CUDA stage in a dedicated process. Requires D00 and both OM outputs."""
    import graphs
    import run_detector
    model = None

    def load():
        nonlocal model
        if model is None:
            model = d.Detector()
            j.append("detector_environment", **model.environment)
        return model

    for record in sources:
        ident = record["id"]
        _require_closed(j, [f"D00/{ident}", f"Q/objects/{ident}", f"G/objects/{ident}"])
        pools = graphs.pools(j, ident)
        raw = _read(record)
        jobs = []
        for m in "QG":
            om, dinos = pools.get("O"+m), pools.get("D")
            if om is None or dinos is None:
                continue
            for node in _unmatched(om, dinos):
                crop, rect, _ = vision.crop(raw, [node], .20)
                question = f"a {node['label']}."
                tid = _dkey(ident, m, node)
                j.plan(tid, f"H09-{m}-D", "dino_query", ident, parents=_sources(m, ident),
                       meta={"rect": rect, "uid": node["uid"], "query": question,
                             "image_sha256": sg_log.digest(crop)})
                jobs.append((tid, crop, question))
        for tid, crop, question in jobs:
            run_detector._query(j, load, tid, crop, question, crop=True)
        print("H09 local D", ident, len(jobs), flush=True)
        j.snapshot()
    return j.snapshot()


def _questions(ident, m, raw, om, dinos):
    for a, b in match(om, dinos, conflict=True):
        for variant, pair in (("select", [a, b]), ("select-reverse", [b, a])):
            image, rect, boxes = vision.crop(raw, pair)
            candidates = [{"id": letter, "label": n["label"], "bbox": box}
                          for letter, n, box in zip("AB", pair, boxes)]
            text = ("The two candidates refer to nearly the same area. Return the ID with the "
                    "correct label if both refer to one object, distinct if two objects are present, "
                    "or uncertain. Coordinates are normalized xyxy. Candidates: "
                    + sg_log.packed(candidates).decode())
            schema = vision.obj(choice=vision.enum(["A", "B", "distinct", "uncertain"]))
            yield (f"H06/{variant}/{a['id']}", vision.request(m, text, image, schema), image,
                   "resolve", {"rect": rect, "candidates": [n["uid"] for n in pair]})
    for node in dinos:
        image, rect, boxes = vision.crop(raw, [node], .20)
        opts = [*vision.CLASSES, "none", "uncertain"]
        text = (f"Classify the object in the normalized xyxy box {boxes[0]}. "
                f"Choose one of: {', '.join(opts)}. Use none if no listed object is there, "
                "uncertain if ambiguous.")
        schema = vision.obj(label=vision.enum(opts))
        yield (f"H07/{node['id']}", vision.request(m, text, image, schema), image,
               "classify", {"rect": rect, "uid": node["uid"]})
    text = (f"List once each visible class from: {', '.join(vision.CLASSES)}. "
            "Return an empty list if none are visible. Do not guess.")
    schema = vision.obj(labels=vision.arr(vision.enum(vision.CLASSES), len(vision.CLASSES)))
    yield ("H08/names", vision.request(m, text, raw, schema), raw, "class_names", {})
    for node in _unmatched(om, dinos):
        image, rect, _ = vision.crop(raw, [node], .20)
        order = "xmin,ymin,xmax,ymax" if m == "Q" else "ymin,xmin,ymax,xmax"
        label = node["label"]
        text = (f"Detect up to 12 distinct visible instances of {label}. "
                f"Give each bbox as integer [{order}] coordinates from 0 to 1000 relative "
                "to this image. Return an empty nodes array if absent.")
        schema = vision.obj(nodes=vision.arr(vision.obj(
            label=vision.enum([label]),
            bbox={"type": "array", "items": {"type":"integer"}, "minItems":4, "maxItems":4}), 12))
        yield (f"H09/{node['id']}", vision.request(m, text, image, schema), image,
               "objects", {"rect": rect, "uid": node["uid"]})


def _ask(j, server, m, record, raw, om, dinos):
    ident = record["id"]
    jobs = list(_questions(ident, m, raw, om, dinos))
    ids = {}
    for key, spec, image, stage, meta in jobs:
        tid = f"combo/{m}/{ident}/{key}"
        ids[key] = tid
        j.plan(tid, key.split("/")[0], stage, ident, parents=_sources(m, ident),
               meta=dict(meta, image_sha256=spec["image_sha256"]))
    for key, spec, image, stage, meta in jobs:
        def call(folder):
            if meta.get("rect"):
                sg_log.write(folder/"crop.jpg", image)
            return server().call(folder, spec, image, stage)
        j.execute(ids[key], spec, call)
    return ids


def _variants(j, ident, m, pools, answers, size, t02):
    """Generate candidate sets. Each item records its dependency list and selection trace."""
    om, dinos, union = pools["O"+m], pools["D"], pools["O"+m+"+D"]
    deps = _sources(m, ident)
    specs = {}

    def add(family, variant, nodes, *, log=None, parents=(), mode="P", pairs=None, static=None):
        code = f"{family}-{m}-{variant}"
        if variant not in EXTRAS[family].split():
            raise ValueError(code)
        common = [] if family == "T02" and not variant.endswith("D") else deps
        specs[code] = dict(nodes=nodes, log=log or [], mode=mode, pairs=pairs, static=static,
                           parents=list(dict.fromkeys([*common, *parents])))

    for limit in (1, 2, 4):
        nodes, log = merge(om, dinos, count=limit)
        add("H03", f"plus{limit}", nodes, log=log)
    for threshold in (50, 80, 95):
        nodes, log = merge(om, dinos, threshold/100)
        add("H03", f"iou{threshold}", nodes, log=log)

    aligned = match(om, dinos)
    mapping = {a["uid"]: b for a, b in aligned}
    reverse = {b["uid"]: a for a, b in aligned}
    alignment = [dict(left=a["uid"], right=b["uid"], iou=d.iou(a["bbox"], b["bbox"]))
                 for a, b in aligned]
    add("H04", "keepM", [a for a in om if a["uid"] in mapping], log=alignment)
    add("H04", "keepD", [b for b in dinos if b["uid"] in reverse], log=alignment)
    for how in ("D", "mean"):
        nodes = _rebox(om, mapping, how)
        add("H05", how+"-recrop", nodes, log=alignment)
        original = f"graph/A-O{m}-P{m}/{ident}"
        add("H05", how+"-static", nodes, log=alignment, static=original, parents=[original])

    conflicts = {a["uid"]: b for a, b in match(om, dinos, conflict=True)}
    for method in ("preferM", "preferD", "select", "select-reverse"):
        choices, parents = {}, []
        for a in om:
            if a["uid"] not in conflicts:
                continue
            if method.startswith("prefer"):
                choices[a["uid"]] = method[-1]
                continue
            tid = answers[f"H06/{method}/{a['id']}"]
            parents.append(tid)
            result = j.result(tid)
            if result is None:
                continue
            choice = result["data"]["choice"]
            if choice in ("A", "B"):
                choice = ("MD" if method == "select" else "DM")["AB".index(choice)]
            choices[a["uid"]] = choice
        nodes, log = (_choose_conflicts(om, conflicts, choices)
                      if len(choices) == len(conflicts) else (None, []))
        add("H06", method, nodes, log=log, parents=parents)

    agreement, revised, parents, audit = [], [], [], []
    for b in dinos:
        tid = answers[f"H07/{b['id']}"]
        parents.append(tid)
        result = j.result(tid)
        if result is None:
            continue
        label = result["data"]["label"]
        audit.append(dict(uid=b["uid"], before=b["label"], after=label))
        if label == b["label"]:
            agreement.append(b)
        if label in d.CLASSES:
            revised.append(dict(b, label=label, before_label=b["label"]))
    add("H07", "agreement", agreement, log=audit, parents=parents)
    add("H07", "reclassify", revised, log=audit, parents=parents)

    predictions = [j.result(f"D00/{ident}/{i}") for i in range(10)]
    for method in ("names", "OM"):
        names_id = answers["H08/names"]
        result = j.result(names_id)
        names = ([n["label"] for n in om] if method == "OM"
                 else result["data"]["labels"] if result is not None else [])
        nodes, log = _select_names(predictions, names)
        add("H08", method, nodes, log=log, parents=[] if method == "OM" else [names_id])

    for how in ("D", "M"):
        nodes, log, parents = [], [], []
        for a in om:
            if a["uid"] in mapping:
                nodes.append(a)
                continue
            tid = _dkey(ident, m, a) if how == "D" else answers[f"H09/{a['id']}"]
            parents.append(tid)
            if tid not in j.tasks or j.result(tid) is None:
                continue
            value = j.result(tid)
            if how == "D":
                value = d.select([value], [a["label"]], cap=None)
                if value["status"] != "ok":
                    log.append(dict(uid=a["uid"], invalid=value["invalid"]))
                    continue
            rect = j.tasks[tid]["meta"]["rect"]
            updated, event = _local_candidate(a, value["nodes"], rect, size, how)
            nodes.append(updated)
            log.append(event)
        add("H09", how, nodes if len(nodes) == len(om) else None, log=log, parents=parents)

    for family, branch, variant in (("D07","D07-full-tiles","tiles"), ("D03","D03-020","low")):
        tid = f"{family}/{ident}"
        output = j.result(tid) if tid in j.tasks else None
        variant_rows = output[branch] if output is not None else None
        if variant_rows is None or variant_rows["status"] != "ok":
            add("H10", variant, None, parents=[tid])
            continue
        extra = [dict(n, origin=branch, uid=branch + "/" + n["id"]) for n in variant_rows["nodes"]]
        nodes, log = merge(om, extra)
        add("H10", variant, nodes, log=log, parents=[tid])

    close = nearest(ident, union, size)
    ranked = _rank_pairs(ident, union)
    add("H12", "nearest", union, pairs=close)
    add("H12", "random", union, pairs=ranked[:len(close)])
    add("H12", "source", union)

    k = min(6, len(om), len(dinos))
    for method, left, right in (("OM", om, []), ("D", dinos, []),
                                ("OM-first", om, dinos), ("D-first", dinos, om)):
        nodes, log = alternate(left, right, k)
        add("BUD1", method, nodes, log=dict(k=k, excluded=log, shortage=k-len(nodes)), mode="PF")
    count = min(15, *(math.comb(len(nodes), 2) for nodes in (om, dinos, union)))
    for method, nodes in (("OM", om), ("D", dinos), ("union", union)):
        add("BUD2", method, nodes, log=dict(b=count), pairs=_rank_pairs(ident, nodes)[:count])

    if t02:
        for order in ("QG", "GQ"):
            a, b = (pools["O"+model] for model in order)
            parents = [f"{order[0]}/objects/{ident}", f"{order[1]}/objects/{ident}"]
            if a is None or b is None:
                for variant in (order, order+"D"):
                    add("T02", variant, None, parents=parents)
                continue
            mixed, first = merge(a, b)
            add("T02", order, mixed, log=first, parents=parents)
            expanded, second = merge(mixed, dinos)
            add("T02", order+"D", expanded, log=first+second, parents=parents)
    return specs


def _graph(j, code, ident, parents, function, *, meta=None, missing=False, partial=False):
    tid = f"graph/{code}/{ident}"
    unique = list(dict.fromkeys(parents))
    ok = _valid_parents(j, unique)
    available = set(ok)
    failed = [t for t in unique if t not in available]
    info = dict(meta or {}, unavailable=failed)
    j.plan(tid, code, "graph", ident, parents=ok, meta=info)
    if missing or (failed and not partial):
        j.skip(tid, "missing or invalid source for " + code)
        return None
    spec = dict(condition=code, image_id=ident, meta=info,
                references=[j.tasks[t]["response_artifact_id"] for t in ok])
    def compute(folder):
        graph = function()
        graph.setdefault("failed", [])
        counts = graph["counts"]
        n = len(graph["nodes"])
        counts.update(n=n, p=math.comb(n, 2), e=len(graph.get("edges", [])),
                      missing=len(graph["failed"]),
                      issues=dict(collections.Counter(x["reason"] for x in graph["issues"])))
        return graph
    return j.execute(tid, spec, compute, cacheable=False)


def _triple(edge):
    return edge["subject_id"], edge["predicate"], edge["object_id"]


def _dict_edges(keys):
    return [dict(subject_id=a, predicate=r, object_id=b) for a, r, b in sorted(set(keys))]


def _decode(j, jobs, nodes, responses):
    import graphs
    edges, issues, failed = {}, [], []
    counts = collections.Counter()
    for tid, meta in jobs:
        if tid not in responses:
            responses[tid] = j.result(tid)
        response = responses[tid]
        if response is None:
            counts["missing"] += 1
            failed.append(dict(task_id=tid, pair=list(meta["display"].values())))
            continue
        counts["ok"] += 1
        decoded = graphs.decode(response, meta)
        issues.extend(dict(issue, task_id=tid) for issue in decoded["issues"])
        for edge in decoded["edges"]:
            edges.setdefault(_triple(edge), dict(edge, task_id=tid))
    return dict(nodes=nodes, edges=list(edges.values()), issues=issues, counts=dict(counts),
                failed=[row["task_id"] for row in failed],
                missing=failed, requests=[dict(task_id=tid, display=meta["display"])
                                          for tid, meta in jobs])


def _infer_sets(j, server, m, ident, raw, specs, pool_cache):
    """Expand once per distinct input, and remap results for every logical condition."""
    import graphs
    requests = {}
    derived = {}
    cache = {}
    responses = {}
    for code, opts in specs.items():
        nodes = opts["nodes"]
        parents = opts["parents"]
        if (nodes is None or len(_valid_parents(j, parents)) != len(parents)):
            _graph(j, code, ident, parents, None, missing=True)
            continue
        if opts["static"]:
            def static():
                original = j.result(opts["static"])
                return {**original, "nodes": nodes, "alignment": opts["log"],
                        "frozen_edges_from": opts["static"]}
            _graph(j, code, ident, parents, static)
            continue
        pairs = opts["pairs"] if opts["pairs"] is not None else _paired(nodes)
        todo = [("P", pair) for pair in pairs]
        if opts["mode"] == "PF" and len(nodes) >= 2:
            todo.append(("F", nodes))
        jobs = []
        for method, group in todo:
            signature = sg_log.digest([method, [[n["uid"], n["label"], n["bbox"]] for n in group]])
            if signature not in cache:
                spec, image, meta = graphs.scoped_request(m, ident, raw, list(group), method, None)
                tid = f"combo/{m}/{ident}/relation/{sg_log.digest([method,spec])}"
                cache[signature] = (tid, meta)
                if tid not in requests:
                    requests[tid] = (spec, image, method)
                    j.plan(tid, code, method, ident, parents=parents, inputs=[spec["image_sha256"]],
                           meta=meta)
            tid, meta = cache[signature]
            jobs.append((method, tid, meta))
        derived[code] = jobs
    for tid, (req, image, method) in requests.items():
        def call(folder):
            if method == "P":
                sg_log.write(folder / "crop.jpg", image)
            return server().call(folder, req, image, method)
        responses[tid] = j.execute(tid, req, call)
    for code, jobs in derived.items():
        opts = specs[code]
        nodes = opts["nodes"]

        def collect():
            out = _decode(j, [(t, a) for k, t, a in jobs if k == "P"], nodes, responses)
            out["selection"] = opts["log"]
            if opts["mode"] == "PF":
                out["full"] = _decode(j, [(t, a) for k, t, a in jobs if k == "F"], nodes, responses)
            if code.startswith("H12-") and code.endswith("-source"):
                original = {n["uid"] for n in pool_cache["O"+m]}
                def origin(x):
                    return "OM" if x in original else "D"
                out["edge_origin"] = [dict(edge=edge, subject=origin(edge["subject_id"]),
                                           object=origin(edge["object_id"])) for edge in out["edges"]]
            return out

        parents = [*opts["parents"], *(t for _, t, _ in jobs)]
        _graph(j, code, ident, parents, collect, meta=dict(logical_requests=len(jobs)), partial=True)


def infer(j, sources, m, t02_ids=None):
    """One VLM process per model. Run after core graph assembly, DX, and local_d."""
    import graphs
    if m not in ("Q", "G"):
        raise ValueError(m)
    t02_ids = _subset(t02_ids)
    with contextlib.ExitStack() as stack:
        instance = None

        def server():
            nonlocal instance
            if instance is None:
                instance = stack.enter_context(vision.Server(m, j.folder).running())
            return instance

        for record in sources:
            ident = record["id"]
            _require_closed(j, [f"graph/A-O{m}-P{m}/{ident}", f"D03/{ident}", f"D07/{ident}"])
            pools = graphs.pools(j, ident)
            om, dinos, union = (pools[k] for k in ("O"+m, "D", "O"+m+"+D"))
            if om is None or dinos is None or union is None:
                for family in ("H03", "H04", "H05", "H06", "H07", "H08", "H09",
                               "H10", "H12", "BUD1", "BUD2", "T02"):
                    if family != "T02" or ident in t02_ids:
                        for variant in EXTRAS[family].split():
                            _graph(j, f"{family}-{m}-{variant}", ident, _sources(m, ident),
                                   None, missing=True)
                continue
            _require_closed(j, [_dkey(ident, m, n) for n in _unmatched(om, dinos)])
            raw = _read(record)
            with Image.open(io.BytesIO(raw)) as src:
                size = src.size
            answers = _ask(j, server, m, record, raw, om, dinos)
            specs = _variants(j, ident, m, pools, answers, size, ident in t02_ids)
            _infer_sets(j, server, m, ident, raw, specs, pools)
            print("Combinations", m, ident, len(specs), flush=True)
            j.snapshot()
    return j.snapshot()


def _v_rules(j, ident, pools):
    for field in ("D", "OQ", "OG"):
        nodes = pools.get(field)
        dependency = f"D00/{ident}" if field == "D" else f"{field[-1]}/objects/{ident}"
        outputs = dx.rules([dict(n, id=n["uid"]) for n in nodes]) if nodes is not None else {}
        for family in ("V00", "V01", "V02"):
            def collect():
                data = dict(nodes=nodes, issues=[], counts={"pairs": math.comb(len(nodes), 2)})
                return {**data, **outputs[family]}
            _graph(j, f"{family}-shared-{field}", ident, [dependency], collect, missing=nodes is None)


def _h11(j, ident, m):
    import graphs
    p_d = f"graph/A-D-P{m}/{ident}"
    for method, prefix, ref in (
            ("S1", f"C-J{m}", f"B-J{m}-P{m}"),
            ("S2", f"A-O{m}-F{m}", f"A-O{m}-P{m}")):
        base_id = f"graph/{prefix}/{ident}"
        own_id = f"graph/{ref}/{ident}"
        for mode in ("match", "recheck"):
            parents = [base_id, f"D00/{ident}"]
            if mode == "recheck":
                parents.extend([p_d, own_id])

            def collect():
                source = j.result(base_id)
                dinos = graphs.pools(j, ident)["D"]
                aligned = match(source["nodes"], dinos)
                lookup = {b["uid"]: b for b in dinos}
                mapping = {a["uid"]: b["uid"] for a, b in aligned}
                dino_graph = j.result(p_d) if mode == "recheck" else None
                chosen = set(map(_triple, dino_graph["edges"])) if dino_graph else set()
                kept, dropped = [], []
                checked, failed = set(), set(source["failed"])
                for edge in source["edges"]:
                    a, r, b = _triple(edge)
                    if a not in mapping or b not in mapping:
                        dropped.append(dict(edge=edge, reason="not_aligned"))
                        continue
                    if mode == "recheck":
                        tid = graphs.link_id(m, "P", ident, "D", [lookup[mapping[a]],lookup[mapping[b]]])
                        checked.add(tid)
                        if tid in dino_graph["failed"]:
                            failed.add(tid)
                            dropped.append(dict(edge=edge, reason="missing", task_id=tid))
                            continue
                        if (mapping[a], r, mapping[b]) not in chosen:
                            dropped.append(dict(edge=edge, reason="recheck_not_recovered", task_id=tid))
                            continue
                    kept.append(edge)
                result = dict(nodes=source["nodes"], edges=kept, issues=source["issues"],
                              counts={"input": len(source["edges"]), "retained": len(kept)},
                              failed=sorted(failed), checked=sorted(checked), mapping=mapping, removed=dropped)
                if dino_graph is not None:
                    own = j.result(own_id)
                    result["recheck_counts"] = dino_graph["counts"]
                    result["recheck_issues"] = [x for x in dino_graph["issues"] if x["task_id"] in checked]
                    result["own_recheck"] = _dict_edges(
                        set(map(_triple, source["edges"])) & set(map(_triple, own["edges"])))
                return result

            _graph(j, f"H11-{m}-{method}-{mode}", ident, parents, collect)


def _check_same_pool(graphs):
    def sig(graph):
        return sorted((n["uid"], n["label"], n["bbox"]) for n in graph["nodes"])
    if any(sig(value) != sig(graphs[0]) for value in graphs[1:]):
        raise ValueError("Candidate mismatch for consensus")


def _agreement(left, right):
    a, b = set(map(_triple, left["edges"])), set(map(_triple, right["edges"]))
    return dict(intersection=_dict_edges(a & b), union=_dict_edges(a | b),
                q_only=_dict_edges(a - b), g_only=_dict_edges(b - a),
                per_model_counts={"Q": left["counts"], "G": right["counts"]},
                per_model_issues={"Q": left["issues"], "G": right["issues"]},
                failed=left.get("failed", []) + right.get("failed", []))


def _t02(j, ident):
    for variant in EXTRAS["T02"].split():
        tids = [f"graph/T02-{m}-{variant}/{ident}" for m in "QG"]
        tid = f"consensus/T02-{variant}/{ident}"
        j.plan(tid, "T02-"+variant, "consensus", ident, parents=tids)
        if len(_valid_parents(j, tids)) != len(tids):
            j.skip(tid, "missing T02 graph")
            continue

        def collect(folder):
            graphs = [j.result(t) for t in tids]
            _check_same_pool(graphs)
            return dict(nodes=graphs[0]["nodes"], **_agreement(*graphs))

        j.execute(tid, dict(tasks=tids, operation="intersection_union"), collect, cacheable=False)


def _resolve_disagreements(fq, fg, pq, pg, ident):
    import graphs
    _check_same_pool([fq, fg, pq, pg])
    full = _agreement(fq, fg)
    pairs = _agreement(pq, pg)
    def pair_key(edge):
        return tuple(sorted([edge["subject_id"], edge["object_id"]]))
    dispute = ({pair_key(e) for e in full["q_only"] + full["g_only"]}
               if not full["failed"] else set())
    lookup = {n["uid"]: n for n in fq["nodes"]}
    checked = {graphs.link_id(m, "P", ident, "", [lookup[a], lookup[b]])
               for a, b in dispute for m in "QG"}
    failed = full["failed"] + [t for t in pairs["failed"] if t in checked]
    kept = set(map(_triple, full["intersection"]))
    added = {_triple(e) for e in pairs["intersection"] if pair_key(e) in dispute}
    return dict(nodes=fq["nodes"], edges=_dict_edges(kept | added),
                failed=failed, checked=sorted(checked),
                issues=fq["issues"] + fg["issues"] + [
                    x for x in pq["issues"] + pg["issues"] if x["task_id"] in checked],
                counts=dict(disagreements=len(dispute), logical_rechecks=2 * len(dispute)),
                disputed=[list(k) for k in sorted(dispute)], full=full, pairs=pairs,
                added=_dict_edges(added-kept))


def _t03(j, ident, m):
    for suffix in ("withD", "noD"):
        pool = f"O{m}" + ("D" if suffix == "withD" else "")
        tids = [f"graph/A-{pool}-{method}{model}/{ident}" for method in "FP" for model in "QG"]

        def resolve():
            return _resolve_disagreements(*(j.result(t) for t in tids), ident)

        _graph(j, f"T03-{m}-{suffix}", ident, tids, resolve)
        if suffix == "withD":
            for method, group in (("F", tids[:2]), ("P", tids[2:])):
                def agree():
                    a, b = [j.result(t) for t in group]
                    _check_same_pool([a, b])
                    result = _agreement(a, b)
                    return dict(nodes=a["nodes"], edges=result["intersection"],
                                counts=result["per_model_counts"], issues=a["issues"] + b["issues"],
                                **result)
                _graph(j, f"T03-{m}-{method}-agree", ident, group, agree)


def budget3(measurements, development_ids, m):
    """Compare end-to-end wall times from *isolated*, same-scope benchmark runs only."""
    ids = sorted(development_ids)
    if len(set(ids)) != 8 or len(ids) != 8:
        raise ValueError("BUD3 requires exactly eight distinct development images")
    reference = f"A-O{m}-P{m}"
    eligible = {}
    for item in measurements:
        if (item["model"] != m or not item["isolated"] or not item["includes_startup"]
                or not item["includes_save"] or item["uses_cache"] or sorted(item["ids"]) != ids):
            continue
        seconds = item["seconds"]
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Invalid duration")
        if item["condition_id"] in eligible:
            raise ValueError("Specify one preregistered timing run per condition")
        eligible[item["condition_id"]] = seconds
    result = dict(model=m, ids=ids, reference=reference, seconds=eligible, within_20pct=[])
    if reference not in eligible:
        return {**result, "status": "missing_isolated_S3"}
    ratio = {k: v / eligible[reference] for k, v in eligible.items()}
    valid = sorted(k for k, v in ratio.items() if k != reference and .80 <= v <= 1.20)
    return {**result, "ratio": ratio, "within_20pct": valid,
            "status": "ok" if valid else "no_comparable_condition"}


def assemble(j, sources, t02_ids=None):
    """CPU aggregation only. Run after infer on both Q and G."""
    import graphs
    t02_ids = _subset(t02_ids)
    for record in sources:
        ident = record["id"]
        _require_closed(j, [f"graph/{code}/{ident}" for m in "QG"
                            for code in (f"C-J{m}", f"B-J{m}-P{m}", f"A-D-P{m}",
                                         f"A-O{m}-P{m}", f"A-O{m}-F{m}")])
        _require_closed(j, [f"graph/A-O{origin}{suffix}-{mode}{model}/{ident}"
                            for origin in "QG" for suffix in ("", "D")
                            for mode in "FP" for model in "QG"])
        if ident in t02_ids:
            _require_closed(j, [f"graph/T02-{m}-{v}/{ident}" for m in "QG"
                                for v in EXTRAS["T02"].split()])
        _v_rules(j, ident, graphs.pools(j, ident))
        for m in "QG":
            _h11(j, ident, m)
            _t03(j, ident, m)
        if ident in t02_ids:
            _t02(j, ident)
        j.snapshot()
    return j.snapshot()
