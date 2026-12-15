"""Additional single-model controls, X01-X12. Each branch uses one model only."""
from __future__ import annotations

import base64
from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
from itertools import combinations
import io
import json
import time

from PIL import Image, ImageDraw

from catalog import EXTRAS
from combinations import match
from detector import iou
from detector_extras import fixed_pairs, tile_rectangles, _mapped
from graphs import decode, edge_key, make_request, order
from sg_log import ROOT, digest, packed, write
import vision as v


def _condition(family, m, variant):
    if variant not in EXTRAS[family].split():
        raise ValueError((family, variant))
    return f"{family}-{m}-{variant}"


def _model_only(j, tid, m, ident, checked):
    """Check every recorded ancestor, including the actual producer behind a cache hit."""
    if tid in checked:
        return
    row = j.tasks.get(tid)
    if row is None or row["state"] in ("planned", "running"):
        raise ValueError("Complete prior stage first: " + tid)
    if row["unit_id"] != ident:
        raise ValueError("Foreign image in single-model branch: " + tid)
    allowed = (tid.startswith((f"{m}/", f"solo/{m}/"))
               or tid.startswith((f"graph/C-J{m}/", f"graph/C-T{m}/", f"graph/A-O{m}-F{m}/"))
               or tid.startswith((f"link/{m}/F/", f"link/{m}/text/")))
    if not allowed or row["task_id"] != tid:
        raise ValueError("Foreign model or candidate source: " + tid)
    if tid.startswith("link/") and any(not u.startswith("O"+m+"/")
                                       for u in row["meta"].get("display", {}).values()):
        raise ValueError("Foreign displayed candidate: " + tid)
    checked.add(tid)
    for parent in row["parent_task_ids"]:
        _model_only(j, parent, m, ident, checked)
    if row.get("reused_from"):
        _model_only(j, row["reused_from"], m, ident, checked)


def _dual(server, folder, spec, raw, other):
    """Mirror the ordinary client, while preserving both images in a single request."""
    if (server.m != spec["model"] or spec["image_sha256"] != digest(raw)
            or spec["second_sha256"] != digest(other)):
        raise ValueError("Image or model mismatch")
    content = [{"type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}}
               for data in (raw, other)]
    content.append({"type":"text", "text":spec["prompt"]})
    payload = dict(model="local", messages=[{"role":"user", "content":content}],
                   response_format={"type":"json_schema","json_schema":{"name":"scene",
                                                                        "schema":spec["schema"]}},
                   **spec["settings"])
    wire = packed(payload)
    start = time.perf_counter()
    response = server.client.post(server.url + "/v1/chat/completions", data=wire,
                                  headers={"Content-Type":"application/json"}, timeout=240)
    duration = time.perf_counter() - start
    write(folder / "response.bin", response.content)
    out = dict(server=server.folder.name, http_status=response.status_code, seconds=duration,
               payload_sha256=digest(wire), response_sha256=digest(response.content))
    if not response.ok:
        return dict(out, _outcome="http_error")
    try:
        value = response.json()
        answer = value["choices"][0]
        out.update(usage=value.get("usage"), finish_reason=answer["finish_reason"],
                   text=answer["message"]["content"])
        if out["finish_reason"] != "stop":
            return dict(out, _outcome="truncated")
        out["data"] = json.loads(out["text"])
        if not isinstance(out["data"]["edges"], list):
            raise ValueError("missing edge array")
    except (KeyError, TypeError, ValueError, IndexError) as ex:
        return dict(out, _outcome="invalid", error=str(ex))
    return out


def _graph(nodes, edges=(), issues=(), failed=(), **extra):
    distinct = {}
    for edge in edges:
        distinct.setdefault(edge_key(edge), edge)
    return dict(nodes=nodes, edges=list(distinct.values()), issues=list(issues), failed=list(failed),
                counts=dict(n=len(nodes), p=len(nodes)*(len(nodes)-1)//2, e=len(distinct),
                            missing=len(failed), issues=dict(Counter(x["reason"] for x in issues))),
                **extra)


def _join(graphs, nodes):
    return _graph(nodes, (e for graph in graphs for e in graph["edges"]),
                  [x for graph in graphs for x in graph["issues"]],
                  [x for graph in graphs for x in graph["failed"]])


def _tag(nodes, source):
    return [dict(n, uid=f"{source}/{n['id']}", origin=source) for n in nodes]


def _joint(answer, tid, source):
    if answer is None:
        return _graph([], failed=[tid], unknown_nodes=True)
    try:
        raw = answer["data"]
        nodes = _tag(answer["nodes"], source)
        decoded = decode({"data": raw}, {"display": {n["id"]: n["uid"] for n in nodes}})
        return _graph(nodes, decoded["edges"], decoded["issues"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return _graph([], failed=[tid], unknown_nodes=True)


def _list_to_edge(uid, pred, obj):
    return dict(subject_id=uid, predicate=pred, object_id=obj)


def _decode_answers(nodes, answers):
    edges, issues, failed, decisions = [], [], [], []
    for tid, meta, result in answers:
        if result is None:
            failed.append(tid)
            continue
        if meta.get("question"):
            a, b = meta["direction"]
            pred = meta["predicate"]
            answer = result["data"].get("answer")
            decisions.append(dict(task_id=tid, direction=[a,b], predicate=pred, answer=answer))
            if answer not in meta["options"]:
                issues.append(dict(task_id=tid, reason="invalid_option"))
                continue
            if answer in ("yes", "forward", "both"):
                edges.append(dict(_list_to_edge(a, pred, b), task_id=tid))
            if answer in ("reverse", "both"):
                edges.append(dict(_list_to_edge(b, pred, a), task_id=tid))
        else:
            decoded = decode(result, meta)
            for edge in decoded["edges"]:
                edges.append(dict(edge, task_id=tid))
            issues.extend(dict(issue, task_id=tid) for issue in decoded["issues"])
    return _graph(nodes, edges, issues, failed, decisions=decisions)


def _jpg(image):
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=95, subsampling=0)
    return buf.getvalue()


def _mark_images(raw, rect, boxes):
    with Image.open(io.BytesIO(raw)) as src:
        crop = src.convert("RGB").crop(rect)
    clean = _jpg(crop)
    w, h = crop.size
    draw = ImageDraw.Draw(crop)
    lw = max(1, round(min(w, h) / 200))
    for name, box, color in zip(("A", "B"), boxes, ("#ff8534", "#2bcfff"), strict=True):
        x, y, r, s = [min(length - 1, max(0, round(k*length)))
                      for k, length in zip(box, (w, h, w, h))]
        draw.rectangle((x, y, r, s), outline=color, width=lw)
        draw.text((x+lw, y+lw), name, fill=color, stroke_width=1, stroke_fill="black",
                  font_size=max(12, 5*lw))
    return clean, _jpg(crop)


def _pair_data(ident, raw, nodes, margin=.05):
    ordered = sorted(nodes, key=lambda n: order(ident, n))
    image, rect, boxes = v.crop(raw, ordered, margin)
    labels = [chr(65+i) for i in range(len(nodes))]
    display = {key:n["uid"] for key, n in zip(labels, ordered)}
    rows = [dict(id=key, label=n["label"], bbox=box)
            for key, n, box in zip(labels, ordered, boxes)]
    return image, rows, dict(display=display, rect=rect, margin=margin)


def _edge_spec(m, image, rows, *, location="this crop", intro="", evidence=False,
               reverse_preds=False, extra=""):
    ids = [row["id"] for row in rows]
    predicates = v.PREDS[::-1] if reverse_preds else v.PREDS
    prefix = ("Consider only the two supplied object candidates. " if len(ids) == 2
              else "Consider only the supplied object candidates. ")
    directions = ("Report all visible directed relations between them, considering both directions. "
                  "Use only different candidate IDs. ")
    box_text = f"Their boxes are normalized xyxy relative to {location}. " if "bbox" in rows[0] else ""
    prompt = (intro + prefix + box_text + directions + "Predicates are " + ", ".join(predicates)
              + ". Return an empty edges array when unsupported. Do not guess. " + extra
              + "Candidates: " + packed(rows).decode())
    schema = v.obj(edges=v.edges(ids))
    fields = schema["properties"]["edges"]["items"]
    fields["properties"]["predicate"] = v.enum(predicates)
    if evidence:
        fields["properties"]["evidence"] = {"type":"string"}
        fields["required"].append("evidence")
    return v.request(m, prompt, image, schema)


def _pair_cases(m, ident, raw, pair):
    """Produce aligned perturbations. IDs are mapped back to the same original nodes."""
    image, rows, meta = _pair_data(ident, raw, pair)
    ordered = sorted(pair, key=lambda n: order(ident, n))
    original = [dict(item, bbox=n["bbox"]) for item,n in zip(rows, ordered)]
    yield "X03", "full", "pair", _edge_spec(m, raw, original, location="the full image"), raw, meta
    for margin, variant in ((0., "pad0"), (.05, "pad5"), (.20, "pad20")):
        img, local, details = _pair_data(ident, raw, pair, margin)
        yield "X03", variant, "pair", _edge_spec(m, img, local), img, details
    dual = _edge_spec(m, raw, rows, intro="The first image is the full scene, the second a crop. ",
                      location="the second image")
    dual["second_sha256"] = digest(image)
    yield "X03", "dual", "dual", dual, (raw, image), meta

    clean, marked = _mark_images(raw, meta["rect"], [n["bbox"] for n in rows])
    for variant in ("numeric", "marks", "both"):
        img = clean if variant == "numeric" else marked
        local = [dict(id=n["id"], label=n["label"]) for n in rows] if variant == "marks" else rows
        yield "X04", variant, "pair", _edge_spec(m, img, local), img, meta

    base = _edge_spec(m, image, rows)
    yield "X06", "list", "pair", base, image, meta
    for reverse in (False, True):
        for kind, options in (("direction4", ["forward","reverse","both","none","uncertain"]),
                              ("binary8", ["yes","no","uncertain"])):
            if reverse:
                options = options[::-1]
            for pred in v.PREDS:
                for left, right in ([("A","B"),("B","A")] if kind == "binary8" else [("A","B")]):
                    question = (f"Does {left} have the relation {pred} to {right}? " if kind == "binary8"
                                else f"For {pred}, forward means A to B and reverse means B to A. ")
                    text = ("Consider only these two objects. Boxes are normalized xyxy in the crop. "
                            + question + "Answer with one of " + ", ".join(options) + ". Candidates: "
                            + packed(rows).decode())
                    spec = v.request(m, text, image, v.obj(answer=v.enum(options)))
                    detail = dict(meta, question=kind, predicate=pred, options=options,
                                  direction=[meta["display"][left], meta["display"][right]])
                    family, variant = ("X07","reverse-options") if reverse else ("X06",kind)
                    yield family, variant, "choice", spec, image, detail

    swapped = [dict(n,id=other) for n,other in zip(rows, ("B","A"))]
    reverse_map = dict(zip(("B","A"), meta["display"].values()))
    swap_spec = _edge_spec(m,image,swapped)
    swap_spec["schema"] = base["schema"]
    yield "X07","swap-id","pair",swap_spec,image,dict(meta,display=reverse_map)
    rev = _edge_spec(m, image, rows[::-1])
    rev["schema"] = base["schema"]
    yield "X07","reverse-input","pair",rev,image,meta
    yield "X07","reverse-predicate","pair",_edge_spec(m,image,rows,reverse_preds=True),image,meta
    yield "X08","names","pair",base,image,meta
    definitions = ("Holding requires support by a hand, wearing requires being worn, riding means "
                   "a person riding an animal or bicycle, on means supported by a surface. ")
    yield "X08","definitions","pair",_edge_spec(m,image,rows,extra=definitions),image,meta
    with_reason = _edge_spec(m, image, rows, evidence=True,
                             extra="Give brief visible evidence for each directed relation. ")
    yield "X08","evidence","pair",with_reason,image,meta
    yield "X08","text-only","pair",_edge_spec(m,None,rows),None,meta


class Trial:
    def __init__(self, j, record, m, server):
        self.j, self.record, self.m = j, record, m
        self.ident = record["id"]
        self.raw = (ROOT / record["path"]).read_bytes()
        if digest(self.raw) != record["sha256"]:
            raise ValueError("Image changed " + self.ident)
        self.server = server
        self.checked = set()
        self.obj_id = f"{m}/objects/{self.ident}"
        self.joint_id = f"{m}/joint/{self.ident}"
        self.desc_id = f"{m}/description/{self.ident}"
        self.s2_id = f"graph/A-O{m}-F{m}/{self.ident}"
        self.s6_id = f"graph/C-T{m}/{self.ident}"
        self.data = {}
        self.condition_results = {}
        self.indices = Counter()
        self.om = self.source(self.obj_id)
        self.nodes = _tag(self.om["nodes"], "O"+self.m) if self.om is not None else []
        self.pairs = fixed_pairs(self.ident, self.nodes)

    def source(self, tid):
        if tid not in self.data:
            _model_only(self.j, tid, self.m, self.ident, self.checked)
            self.data[tid] = self.j.result(tid)
        return self.data[tid]

    def call(self, family, variant, stage, spec, image, meta=None, parents=()):
        code = _condition(family, self.m, variant)
        index = self.indices[code]
        self.indices[code] += 1
        tid = f"solo/{self.m}/{self.ident}/{family}/{variant}/{index}"
        spec = dict(spec, source_scope=["single-model", self.m, self.ident])
        if spec["model"] != self.m:
            raise ValueError("Unexpected model")
        if self.server is not None:
            for parent in parents:
                self.source(parent)
            self.j.plan(tid, code, stage, self.ident, parents=parents, inputs=[self.record["sha256"]],
                        meta=meta or {})
            if any(self.data[p] is None for p in parents):
                self.j.skip(tid, "required prediction unavailable")
            else:
                def execute(folder):
                    if stage == "dual":
                        write(folder/"crop.jpg", image[1])
                        return _dual(self.server(), folder, spec, image[0], image[1])
                    if image is not None and image is not self.raw:
                        write(folder/"crop.jpg", image)
                    answer = self.server().call(folder, spec, image, stage)
                    if stage == "plain" and not answer.get("_outcome"):
                        try:
                            answer["data"] = json.loads(answer["text"])
                            answer["nodes"] = v.normalize(self.m, answer["data"], True)
                        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as ex:
                            answer.update(_outcome="invalid", error=str(ex))
                    return answer
                self.j.execute(tid, spec, execute, cacheable=family != "X12")
        row = self.j.tasks.get(tid)
        if row is None:
            raise ValueError("Missing planned extra " + tid)
        if (row["state"] in ("reused", "finished") and
                row["request_sha256"] != digest([self.j.fingerprint, spec])):
            raise ValueError("Request changed since inference " + tid)
        if family == "X12" and (row["state"] == "reused" or row.get("cacheable")):
            raise ValueError("X12 must be an independent request")
        return tid, self.source(tid)

    def finish(self, family, variant, graph, dependencies, sample=False):
        code = _condition(family, self.m, variant)
        if code in self.condition_results:
            raise ValueError("Duplicate condition "+code)
        keys = list(dict.fromkeys(dependencies))
        for key in keys:
            self.source(key)
        if sample:
            graph["sample"] = [[n["uid"] for n in pair] for pair in self.pairs]
            graph["sample_count"] = len(self.pairs)
        self.condition_results[code] = graph
        if self.server is not None:
            return
        parents = [tid for tid in keys if self.j.tasks[tid].get("outcome") == "ok"]
        missing = [tid for tid in keys if self.j.tasks[tid].get("outcome") != "ok"]
        if missing:
            graph["failed"] = sorted(set(graph["failed"]) | set(missing))
            graph["counts"]["missing"] = len(graph["failed"])
        if self.obj_id in missing:
            graph["unknown_nodes"] = True
        graph["source_model"] = self.m
        graph["dependencies"] = keys
        if any(n.get("origin") not in {"O"+self.m, "J"+self.m, code} for n in graph["nodes"]):
            raise ValueError("Mixed origins " + code)
        ident = self.ident
        tid = f"graph/{code}/{ident}"
        keys_meta = [{"task_id": t, "response": self.j.tasks[t].get("response_artifact_id"),
                      "state": self.j.tasks[t]["state"]} for t in keys]
        self.j.plan(tid, code, "graph", ident, parents=parents,
                    inputs=[self.record["sha256"]], meta=dict(missing=missing, model=self.m))
        payload = {"condition": code, "dependencies": keys_meta, "graph_sha256": digest(graph)}
        self.j.execute(tid, payload, lambda folder: graph, cacheable=False)

    def run(self):
        self._joint_variants()
        self._objects()
        self._pair_variants()
        self._groups()
        self._describe()
        self._revision()
        self._length()
        self._repeats()
        expected = {_condition(family, self.m, variant)
                    for family, variants in EXTRAS.items() if family.startswith("X")
                    for variant in variants.split()}
        if set(self.condition_results) != expected:
            raise ValueError(f"Unaccounted conditions: {expected ^ set(self.condition_results)}")

    def _joint_variants(self):
        m = self.m
        prompt, schema = v.detection(m, True)
        source = self.source(self.joint_id)
        self.finish("X01", "schema", _joint(source, self.joint_id, "J"+m), [self.joint_id])
        spec = v.request(m, prompt, self.raw)
        tid, answer = self.call("X01", "plain", "plain", spec, self.raw)
        self.finish("X01", "plain", _joint(answer, tid, "J"+m), [tid])

        text = ("List only visible relationships as directed subject, predicate, object triples. "
                f"Use the classes {', '.join(v.CLASSES)} and predicates {', '.join(v.PREDS)}. "
                "Return an empty triples array if none are clear. Do not guess.")
        triple = v.obj(subject=v.enum(v.CLASSES), predicate=v.enum(v.PREDS), object=v.enum(v.CLASSES))
        first = v.request(m, text, self.raw, v.obj(triples=v.arr(triple, 30)))
        key, result = self.call("X01", "relation-first", "triples", first, self.raw)
        payload = result["data"]["triples"] if result else []
        second = v.request(m, prompt + " Locate the individuals in this proposed list, checking "
                           "the triples against the image. " + packed(payload).decode(), self.raw, schema)
        tid, answer = self.call("X01", "relation-first", "joint", second, self.raw, parents=[key])
        self.finish("X01", "relation-first", _joint(answer, tid, "J"+m), [key,tid])

    def _objects(self):
        m = self.m
        with Image.open(io.BytesIO(self.raw)) as image:
            size = image.size
            rgb = image.convert("RGB")
        self.finish("X02", "single", _graph(self.nodes, unknown_nodes=self.om is None), [self.obj_id])
        prompt, schema = v.detection(m, False)
        for variant in ("per-class", "tiles"):
            selection, refs, candidates, failed = [], [], [], []
            if variant == "per-class":
                requests = []
                for name in v.CLASSES:
                    restricted = deepcopy(schema)
                    restricted["properties"]["nodes"]["items"]["properties"]["label"] = v.enum([name])
                    requests.append((self.raw, prompt.replace(", ".join(v.CLASSES),name), restricted, None))
            else:
                requests = [(_jpg(rgb.crop(rect)), prompt, schema, rect)
                            for rect in tile_rectangles(size)]
                refs.append(self.obj_id)
                candidates.extend((node, self.obj_id) for node in self.nodes)
                if self.om is None:
                    failed.append(self.obj_id)
            for data, text, rule, rect in requests:
                spec = v.request(m, text, data, rule)
                tid, answer = self.call("X02", variant, "objects", spec, data,
                                        {"rect": list(rect) if rect else None})
                refs.append(tid)
                if answer is None:
                    failed.append(tid)
                    continue
                for node in answer["nodes"]:
                    box = _mapped(node["bbox"], rect, size) if rect else node["bbox"]
                    candidates.append((dict(node, bbox=box), tid))
            nodes = []
            code = _condition("X02", m, variant)
            for index, (node, tid) in enumerate(candidates):
                match_id = next((item["uid"] for item in nodes if item["label"]==node["label"]
                                 and iou(item["bbox"],node["bbox"]) >= .80), None)
                keep = not match_id or tid == self.obj_id
                event = dict(task_id=tid, source_id=node["id"], label=node["label"],
                             bbox=node["bbox"], suppressed_by=None if keep else match_id)
                if keep:
                    name = f"n{len(nodes)+1}"
                    event.update(uid=code+"/"+name, within_cap=len(nodes)<12)
                    nodes.append(dict(node, id=name, uid=code+"/"+name, origin=code))
                selection.append(event)
            self.finish("X02", variant, _graph(nodes[:12], failed=failed, trace=selection,
                                               before_cap=len(nodes), unknown_nodes=bool(failed)), refs)

    def _pair_variants(self):
        all_answers = {}
        for pair in self.pairs:
            for family, variant, stage, spec, image, meta in _pair_cases(self.m, self.ident, self.raw, pair):
                tid, result = self.call(family, variant, stage, spec, image, meta, [self.obj_id])
                all_answers.setdefault((family,variant), []).append((tid,meta,result))
        for family in ("X03","X04","X06","X07","X08"):
            for variant in EXTRAS[family].split():
                rows = all_answers.get((family, variant), [])
                if variant == "reverse-options":
                    groups = {question: _decode_answers(self.nodes,
                                [r for r in rows if r[1]["question"] == question])
                              for question in ("direction4", "binary8")}
                    graph = {**groups["direction4"], "binary8": groups["binary8"]}
                else:
                    graph = _decode_answers(self.nodes, rows)
                if variant == "evidence":
                    graph["evidence"] = [
                        dict(task_id=tid, position=i, evidence=item.get("evidence"))
                        for tid,_,result in rows if result is not None
                        for i,item in enumerate(result["data"]["edges"]) if isinstance(item,dict)]
                self.finish(family, variant, graph, [self.obj_id, *(r[0] for r in rows)], sample=True)

    def _groups(self):
        subset = self.nodes[:4]
        graphs, refs = [], [self.obj_id]
        for count in (2,3,4):
            tag = f"group{count}"
            answers = []
            for group in combinations(subset, count):
                raw, rows, meta = _pair_data(self.ident, self.raw, group)
                spec = _edge_spec(self.m, raw, rows)
                tid, result = self.call("X05", tag, "pair", spec, raw, meta, [self.obj_id])
                answers.append((tid,meta,result))
            graph = _decode_answers(subset, answers)
            graph["groups"] = [list(x[1]["display"].values()) for x in answers]
            graph["group_count"] = len(answers)
            keys = [x[0] for x in answers]
            self.finish("X05", tag, graph, [self.obj_id, *keys])
            graphs.append(graph)
            refs.extend(keys)
        self.finish("X05", "union", _join(graphs, subset), refs)


    def _extract(self, family, variant, text_id, answer, group, pair=False):
        if len(group) < 2 or answer is None:
            return None
        if pair:
            _, local, meta = _pair_data(self.ident, self.raw, group)
            text = ("Extract visible directed relationships stated explicitly in this description. "
                    "Match the supplied candidate IDs and their normalized xyxy crop coordinates. "
                    "Give an exact quote from the description for each edge. Return an empty edges "
                    f"array if unsupported or ambiguous. Predicates: {', '.join(v.PREDS)}. Candidates: "
                    + packed(local).decode() + "\nDescription: " + answer["text"])
            spec = v.request(self.m, text, None, v.obj(edges=v.edges(["A","B"], True)))
            meta = dict(meta, description=answer["text"])
        else:
            spec, _, meta = make_request(self.m, self.ident, self.raw, group,
                                         "text", answer["text"])
        tid, result = self.call(family, variant, "text", spec, None, meta, [text_id, self.obj_id])
        return tid, meta, result

    def _describe(self):
        full = self.source(self.s6_id)
        if full is None:
            full = _graph(self.nodes, failed=[self.s6_id])
        self.finish("X09", "full", deepcopy(full), [self.s6_id])
        for variant in ("pair", "count", "guided"):
            rows, refs, failures = [], [self.obj_id], []
            for pair in self.pairs:
                image, candidates, meta = _pair_data(self.ident, self.raw, pair)
                text = v.DESC
                if variant == "count":
                    text = "Focus on two relevant objects. " + text
                if variant == "guided":
                    text = ("Focus on the following two candidates. Their normalized xyxy boxes "
                            "refer to this crop. " + packed(candidates).decode() + ". " + text)
                tid, answer = self.call("X09", variant, "description",
                                        v.request(self.m, text, image), image, meta, [self.obj_id])
                refs.append(tid)
                extraction = self._extract("X09", variant, tid, answer, pair, pair=True)
                if extraction is None:
                    failures.append(tid)
                else:
                    rows.append(extraction)
                    refs.append(extraction[0])
            data = _decode_answers(self.nodes, rows)
            data["not_extracted"] = failures
            self.finish("X09", variant, data, refs, sample=True)

    def _revision(self):
        first = self.source(self.s2_id)
        deps = [self.s2_id]
        if first is None or first.get("failed") or len(self.nodes) < 2:
            self.finish("X10", "revised", _graph(self.nodes, failed=(first or {}).get("failed", [])), deps)
            return
        spec, image, meta = make_request(self.m, self.ident, self.raw, self.nodes, "F")
        remap = {uid:display for display,uid in meta["display"].items()}
        initial = [_list_to_edge(remap[e["subject_id"]], e["predicate"], remap[e["object_id"]])
                   for e in first["edges"]]
        spec["prompt"] += ("\nCheck these proposed edges against the image, keeping object IDs fixed. "
                           "Add omitted edges, delete unsupported ones and correct predicates and "
                           "directions. Return the final edge list. " + packed(initial).decode())
        tid, answer = self.call("X10", "revised", "F", spec, image, meta, deps)
        data = _decode_answers(self.nodes, [(tid, meta, answer)])
        base_keys = set(map(edge_key, first["edges"]))
        keys = set(map(edge_key, data["edges"]))
        if answer is not None and not first.get("failed"):
            data["added"] = [list(k) for k in sorted(keys - base_keys)]
            data["removed"] = [list(k) for k in sorted(base_keys - keys)]
            data["reversed"] = [list(k) for k in sorted(keys-base_keys)
                                if (k[2], k[1], k[0]) in base_keys-keys]
            data["changed_predicate"] = [list(k) for k in sorted(keys-base_keys)
                                         if any(k[0]==a and k[2]==b for a,_,b in base_keys-keys)]
        self.finish("X10", "revised", data, [*deps,tid])

    def _length(self):
        prompt, schema = v.detection(self.m, True)
        for variant in EXTRAS["X11"].split():
            joint = variant.startswith("joint")
            text = prompt if joint else v.DESC
            if variant.endswith("-short"):
                text += " Be concise. Avoid repetition."
            settings = {"max_tokens": 1536 if variant.endswith("1536") else 4096}
            if variant.endswith("-penalty"):
                settings.update(repeat_penalty=1.10, repeat_last_n=128)
            if variant.endswith("4096"):
                tid = self.joint_id if joint else self.desc_id
                answer = self.source(tid)
            else:
                spec = v.request(self.m, text, self.raw, schema if joint else None, **settings)
                tid, answer = self.call("X11", variant, "joint" if joint else "description",
                                        spec, self.raw)
            refs = [tid]
            if joint:
                graph = _joint(answer, tid, "J"+self.m)
            else:
                refs.append(self.obj_id)
                extracted = self._extract("X11", variant, tid, answer, self.nodes)
                graph = _decode_answers(self.nodes, [extracted] if extracted else [])
                if extracted:
                    refs.append(extracted[0])
            graph["requested_settings"] = settings
            graph["text_outcome"] = self.j.tasks[tid].get("outcome")
            if answer is not None:
                words = answer["text"].split()
                grams = Counter(tuple(words[i:i+8]) for i in range(max(0, len(words)-7)))
                graph["words"] = len(words)
                graph["repeated_8grams"] = sum(n-1 for n in grams.values())
                graph["usage"] = answer.get("usage")
            self.finish("X11", variant, graph, refs)

    def _repeats(self):
        prompt, schema = v.detection(self.m, True)
        for variant in EXTRAS["X12"].split():
            method, name = variant.split("-")
            options = ({"temperature": .2, "seed": 20261200+int(name[-2:])}
                       if name.startswith("seed") else {})
            if method == "S1":
                spec = v.request(self.m, prompt, self.raw, schema, **options)
                tid, answer = self.call("X12", variant, "joint", spec, self.raw,
                                        {"replicate": name})
                data = _joint(answer, tid, "J"+self.m)
                self.finish("X12", variant, data, [tid])
            else:
                answers = []
                for pair in self.pairs:
                    spec, image, meta = make_request(self.m, self.ident, self.raw, list(pair), "P")
                    spec["settings"].update(options)
                    meta["replicate"] = name
                    tid, result = self.call("X12", variant, "P", spec, image, meta, [self.obj_id])
                    answers.append((tid,meta,result))
                data = _decode_answers(self.nodes, answers)
                self.finish("X12", variant, data, [self.obj_id, *(x[0] for x in answers)], sample=True)


def majority(graphs, fixed_nodes=False):
    """Align runs sequentially so a missing first run does not veto runs two and three."""
    representatives = []
    votes = Counter()
    alignment = []
    for idx, graph in enumerate(graphs):
        nodes = graph["nodes"]
        if fixed_nodes:
            if idx == 0:
                representatives = list(nodes)
            elif nodes != representatives:
                raise ValueError("Changed S3 candidates")
            mapping = {n["uid"]: n["uid"] for n in nodes}
        else:
            # Match against all representatives, one per object per repeat.
            # Limit second side of matching to this run's at most twelve nodes.
            aligned = match(representatives, nodes)
            mapping = {now["uid"]: ref["uid"] for ref, now in aligned}
        unmatched = []
        for node in nodes:
            if node["uid"] not in mapping:
                name = f"r{idx+1}/" + node["uid"]
                representatives.append(dict(node, uid=name))
                mapping[node["uid"]] = name
                unmatched.append(node["uid"])
        local = {(mapping[a], pred, mapping[b]) for a,pred,b in map(edge_key, graph["edges"])}
        votes.update(local)
        alignment.append(dict(mapping=mapping, new=unmatched, failed=graph["failed"],
                              translated=[list(x) for x in sorted(local)]))
    majority_edges = [_list_to_edge(a,r,b) for (a,r,b),n in sorted(votes.items()) if n >= 2]
    return _graph(representatives, majority_edges, alignment=alignment,
                  failed=[x for g in graphs for x in g["failed"]],
                  votes=[dict(edge=list(k), count=v) for k,v in sorted(votes.items())])


def _save_repeats(trial):
    for method in ("S1","S3"):
        for regime, labels in (("fixed",("fixed1","fixed2","fixed3")),
                               ("sampled",("seed08","seed09","seed10"))):
            codes = [f"X12-{trial.m}-{method}-{tag}" for tag in labels]
            tasks = [f"graph/{code}/{trial.ident}" for code in codes]
            key = f"consensus/X12-{trial.m}-{method}-{regime}/{trial.ident}"
            trial.j.plan(key, f"X12-{trial.m}-{method}-{regime}", "majority", trial.ident, parents=tasks)
            req = {"references": [trial.j.tasks[t]["response_artifact_id"] for t in tasks],
                   "votes_required": 2}
            trial.j.execute(key, req,
                            lambda folder: majority([trial.condition_results[c] for c in codes],
                                                    fixed_nodes=method=="S3"), cacheable=False)


def infer(j, sources, m):
    if m not in ("Q", "G"):
        raise ValueError(m)
    with ExitStack() as stack:
        instance = None
        def server():
            nonlocal instance
            if instance is None:
                instance = stack.enter_context(v.Server(m, j.folder).running())
            return instance
        for record in sources:
            trial = Trial(j, record, m, server)
            trial.run()
            print("Solo inference", m, trial.ident, sum(trial.indices.values()), flush=True)
            j.snapshot()
    return j.snapshot()


def assemble(j, sources):
    for record in sources:
        for m in "QG":
            trial = Trial(j, record, m, None)
            trial.run()
            _save_repeats(trial)
            print("Solo assembly", m, trial.ident, len(trial.condition_results), flush=True)
        j.snapshot()
    return j.snapshot()
