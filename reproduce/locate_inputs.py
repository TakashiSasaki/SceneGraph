"""Freeze question-only candidate groups from the saved, deduplicated 24-photo DINO graphs."""
from collections import Counter
import gzip
import json
import sys

from cpu_fixed import ROOT, EX, HERE, log, payload_sha, require
from storage_case import metric
import vision as v

STUDY = EX / "016"
S = STUDY / "still_storage"
SOURCE = STUDY / "revisit/labels/photos/expanded"
COMPACT = STUDY / "scope_grid/dedup/photos"
DIR = HERE / "cases/location"
PLAN = DIR / "design.json"
CONDITION = "one-20-best-budget-relations"
MODELS = ("G", "Q")
FORMS = ("labels", "ids")
NONE = "none"
PARENT = ("inside", "on", "part_of", "located_in")
sys.path.insert(0, str(S/"vocabulary"))
import relations

SOURCES = [
    S/"panel/inputs.jsonl", S/"panel/catalog.jsonl", S/"panel/selection.json",
    S/"evaluation/queries.jsonl", S/"evaluation/reference.jsonl", S/"evaluation/lock.json",
    SOURCE/"graphs.jsonl.gz", SOURCE/"source.json",
    COMPACT/"graphs.jsonl.gz", COMPACT/"generation.json", COMPACT/"cases.jsonl.gz", COMPACT/"proof.json",
]


def checked_rows(path, digest):
    records = list(log.stream_rows(path))
    require(log.digest(records) == digest, "changed rows "+path.name)
    return records


def inputs():
    panel = log.read(S/"panel/selection.json")
    lock = log.read(S/"evaluation/lock.json")
    require(log.sha(SOURCE/"graphs.jsonl.gz") == log.read(SOURCE/"source.json")["files"]["graphs.jsonl.gz"]
            and log.sha(COMPACT/"graphs.jsonl.gz") == log.read(COMPACT/"generation.json")["hash"],
            "changed graph evidence")
    photos = {x["id"]: x for x in checked_rows(S/"panel/inputs.jsonl", panel["inputs"])}
    catalog = {x["id"]: x for x in checked_rows(S/"panel/catalog.jsonl", panel["metadata"])}
    # Remove evaluation-only fields before any selection, image processing or prompting.
    queries = {x["image"]: {k: x[k] for k in ("ja", "label", "code", "hint")}
               for x in checked_rows(S/"evaluation/queries.jsonl", lock["queries"]) if x["kind"] == "where"}
    with gzip.open(SOURCE/"graphs.jsonl.gz") as f:
        graphs = {x["id"]: x for x in map(json.loads, f) if x["condition"] == CONDITION}
    with gzip.open(COMPACT/"graphs.jsonl.gz") as f:
        compact = {x["task"].split("/")[1]: x for x in map(json.loads, f)
                   if x["task"].startswith(CONDITION+"/") and x["task"].endswith("/types")}
    require(set(photos) == set(catalog) == set(queries) == set(graphs) == set(compact) ==
            {f"p{i:02d}" for i in range(1, 25)}, "missing panel row")
    panel = {}
    for i, photo in photos.items():
        g, c = graphs[i], compact[i]
        require(log.digest(g) == c["source"] and g["image"] == photo["sha256"] and
                g["outcome"] == "ok", "wrong DINO graph "+i)
        by_id = {n["id"]: n for n in g["nodes"]}
        ns = [by_id[key] for key in c["ids"]]
        edges = relations.spatial(ns)[0]
        require(len(ns) == len(set(c["ids"])) and c["edges"] == edges and
                log.digest(dict(g, nodes=ns, edges=edges)) == c["result"], "changed subset "+i)
        panel[i] = dict(query=queries[i], photo=photo, medium=catalog[i]["medium"],
                        scene=catalog[i]["scene"], nodes=ns, edges=edges, graph=c["result"])
    return panel


def photo_bytes(photo):
    path = ROOT / photo["path"]
    require(path.resolve() == path and path.is_relative_to(ROOT), "bad photo path")
    raw = path.read_bytes()
    require(log.digest(raw) == photo["sha256"], "different image "+photo["id"])
    return raw


def neighbors(n, nodes, edges, adjacent):
    """Use only geometry, the detector and the question's relation family."""
    x, y, r, b = n["bbox"]
    prior = {e["object_id"] for e in edges if e["subject_id"] == n["id"] and
             (e["predicate"] == "left_of" if adjacent else e["predicate"] in PARENT)}

    def key(d):
        a, t, u, z = d["bbox"]
        if adjacent:
            plausible = d["label"] == "book" and a+u > x+r
            delta = abs(a-r)+abs(t+z-y-b)/2
            rank = (0 if plausible else 1, delta, 0)
        else:
            prop = relations.possible(n, d)
            area = relations.area(d["bbox"])
            if prop is not None:
                rank = (prop[0], prop[1], area)
            else:
                holder = d["label"] in relations.CONTAINERS | relations.SUPPORTS | {"room", "rack", "bookshelf"}
                delta = abs(a+u-x-r)+abs(t+z-y-b)
                rank = (4 if holder else 5, delta, area)
        return (d["id"] not in prior, *rank, d["id"])
    return [d["id"] for d in sorted(nodes, key=key) if d["id"] != n["id"]][:3]


def candidates(row):
    q, ns = row["query"], row["nodes"]
    ranked = metric.rank_query(ns, q["label"], q["code"], q["hint"])
    targets = ranked[:3]
    adjacent = "右隣" in q["ja"]
    objects = {n["id"]: n for n in ns}
    groups = {k: neighbors(objects[k], ns, row["edges"], adjacent) for k in targets}
    ids = list(dict.fromkeys(targets+[d for group in groups.values() for d in group]))
    require(len(ids) <= 12 and NONE not in ids, "unexpected candidate scope")
    return dict(ranked=ranked, groups=groups, shown=ids, adjacent=adjacent)


def request(model, form, subjects, item, row, raw):
    ids = item["shown"]
    by_id = {n["id"]: n for n in row["nodes"]}
    candidates = [dict(id=k, label=by_id[k]["label"], xyxy=[round(x, 5) for x in by_id[k]["bbox"]])
                  for k in ids]
    q = row["query"]
    require(form in FORMS and model in MODELS and subjects and set(subjects) <= set(ids), "bad request")
    props = {}
    instruction = ""
    if form == "labels":
        label = v.obj(id=v.enum(ids), label={"type": "string"})
        props["a_labels"] = dict(v.arr(label, len(ids)), minItems=len(ids))
        instruction = ("Before the link, return each supplied ID once in a_labels, with a short nonempty "
                       "English object name. Use unknown if unclear. ")
    if item["adjacent"]:
        predicates = ["left_of"]
        relation = "Choose the book immediately to the right. The queried book is left_of it. "
    else:
        predicates = list(PARENT)
        relation = ("Choose only the directly visible immediate parent, never an ancestor. "
                    "Use inside for containment, on for support, part_of for structural membership, "
                    "located_in for a location. ")
    prompt = ("Answer the Japanese question using the full image and the supplied detections. "
              "Boxes are normalized xyxy. The queried item is the subject. "
              "Choose at most one visible subject from "+log.packed(subjects).decode()+". "
              +relation+"The d_object_id must differ from b_subject_id. Do not infer hidden contents. "
              "If unsure about the parent or neighbor, set c_predicate and d_object_id to none. "
              "If the queried item cannot be identified, return none for all three link fields. "
              +instruction+"Question: "+q["ja"]+" Candidates: "+log.packed(candidates).decode())
    props.update(b_subject_id=v.enum(subjects+[NONE]), c_predicate=v.enum(predicates+[NONE]),
                 d_object_id=v.enum(ids+[NONE]))
    require(list(props) == sorted(props), "wire form would reorder subject and object")
    return v.request(model, prompt, raw, v.obj(**props))


def design(panel):
    """Assign each of 192 cells to an actual request, a shared request or a missing subject."""
    cases = {}
    photos = {}
    for i, row in sorted(panel.items()):
        photos[i] = photo_bytes(row["photo"])
        cases[i] = dict(image=row["photo"]["sha256"], graph=row["graph"], **candidates(row))
    jobs, logical, unique = {}, [], {}
    for model in MODELS:
        for i, item in cases.items():
            for width in (1, 3):
                selected = item["ranked"][:width]
                for form in FORMS:
                    key = f"{model}/{width}/{form}/{i}"
                    task = None
                    if selected:
                        raw = photos[i]
                        spec = request(model, form, selected, item, panel[i], raw)
                        payload = payload_sha(spec, raw)
                        task = unique.setdefault((model, payload), key)
                        if task == key:
                            meta = dict(task=key, model=model, subjects=selected, form=form, photo=i,
                                        image=item["image"], payload=payload, spec=log.digest(spec))
                            jobs[key] = (meta, spec, raw)
                        else:
                            first, old, _ = jobs[task]
                            require(old == spec and first["photo"] == i and first["subjects"] == selected
                                    and first["form"] == form, "invalid sharing")
                    logical.append(dict(cell=key, model=model, width=width, form=form, photo=i, task=task))
    require(len(logical) == 192 and {r["task"] for r in logical if r["task"]} == jobs.keys(), "missing cells")
    frozen = dict(source=CONDITION+"/types", cases=cases, cells=logical, calls=[m for m, _, _ in jobs.values()])
    return frozen, jobs


def validate(data, meta, case):
    """Reject malformed rows and inconsistent abstention. Never repair an invalid link."""
    require(isinstance(data, dict), "non-object")
    fields = {"b_subject_id", "c_predicate", "d_object_id"}
    if meta["form"] == "labels":
        fields.add("a_labels")
        labels = data.get("a_labels")
        require(isinstance(labels, list) and all(isinstance(r, dict) and set(r) == {"id", "label"}
                and isinstance(r["id"], str) and isinstance(r["label"], str) for r in labels), "bad labels")
        require(Counter(r["id"] for r in labels) == Counter(case["shown"]), "missing or repeated id")
        require(all(r["label"].strip() for r in labels), "empty label")
    require(set(data) == fields, "wrong keys")
    child, pred, obj = (data[k] for k in ("b_subject_id", "c_predicate", "d_object_id"))
    require(child in meta["subjects"]+[NONE] and obj in case["shown"]+[NONE], "unknown id")
    require(pred in (["left_of"] if case["adjacent"] else list(PARENT))+[NONE], "unknown predicate")
    if pred == NONE or obj == NONE:
        require(pred == obj == NONE, "partial abstention")
        return dict(subject=None if child == NONE else child, link=None)
    require(child != NONE and child != obj, "self or missing subject")
    return dict(subject=child, link=[child, pred, obj])
