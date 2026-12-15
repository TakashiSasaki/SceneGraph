"""Rank original unboxing photographs without answer timestamps or per-query video restrictions."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import gzip
import json
import re
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
MEDIA = EXP / "nested_media"
sys.path[:0] = [str(EXP / x) for x in ("index_compare","nested_media","local_compare")]
import compare as replay
import nested_run
from records import Archive, Source, require, read, sha, base, digest, packed, stream_rows, lines

QUESTION_HASH = "cfd949dfb3cc0aa12c9af825f6458fa6be56f1063f4d3256d213454b7bd86272"
KEYS = {
    "端末": (("折りたたみ端末", "スマートフォン"), ("phone","mobile","cellphone","smartphone")),
    "説明書": (("白い説明書","小冊子"), ("leaflet","manual","booklet","paper","document","guide")),
    "ゲーム機": (("ゲーム機",), ("console","playstation","ps vita","psvita","handheld")),
    "接続": (("接続ケーブル","黒いコード"), ("cable","cord","connector","wire")),
    "計測": (("巻きケーブル","計測コード"), ("probe","cable","wire","cord")),
    "輪": (("色付きリング","色かの輪","色付きの輪"), ("ring","band","o-ring")),
}
WRAP = ("box","wrapper","bag","packaging","package","packet","envelope","wrapping","pouch",
        "case","carton","sleeve","container","wrap","foam")
INTENT = ("どの包み","包みはどれ","どの入れ物","入っていそうな袋","隠れていそうな梱包材")
UNRESOLVED = ("どこへ置い","置き先","しまった","何個","総数")
POLICIES = ("literal", "names", "attribute", "container")
SCOPES = ("library", "clip", "prefix")
CONTROL = ("first","recent")


class NestedSource(Source):
    def __init__(self):
        Archive.__init__(self, MEDIA / "runs" / nested_run.NAME)
        require(self.cfg["dataset"]=="nested" and self.cfg["queries"]==base.VOCAB and
                read(self.folder/"manifest.json")["split"]=="development", "not the registered development data")
        self.checked_parents = set()


def parse(text):
    matches = [k for k,(ja,en) in KEYS.items() if any(label in text for label in ja)]
    # Prefer the main object in a question about its whereabouts.
    if "置き先" in text and "スマートフォン" in text:
        matches = ["端末"]
    require(len(matches)==1, "ambiguous subject "+text)
    kind = "unresolved" if any(t in text for t in UNRESOLVED) else (
        "container" if any(t in text for t in INTENT) else "object")
    return matches[0], kind


def terms(text):
    t = unicodedata.normalize("NFKC",text).casefold()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def phrases(words, text):
    hay = terms(text)
    return sorted({needle for word in words if (needle:=terms(word)) and
                   re.search(r"(?:^| )"+re.escape(needle)+r"(?:es|s)?(?:$| )",hay)})


def path(item, nodes, edges):
    if item is None:
        return [], "caption"
    ids = {str(n["id"]):n for n in nodes}
    if len(ids) != len(nodes):
        return [], "nonunique_id"
    current = str(item["id"])
    seen = {current}
    route = []
    while True:
        parents = [e for e in edges if str(e["subject_id"])==current and
                   e["predicate"] in ("on","inside","part_of","located_in")]
        if len(parents)!=1:
            return route, "multiple" if parents else "end"
        edge, = parents
        current = str(edge["object_id"])
        if current not in ids or current in seen:
            return route, "missing" if current not in ids else "cycle"
        seen.add(current)
        parent = ids[current]
        route.append(dict(id=current,name=parent["label"],relation=edge["predicate"],
                          basis=edge.get("basis","model"),bbox=parent["bbox"]))


def evidence(row, req, rule):
    if row["outcome"]!="ok":
        return []
    selected = []
    caption = row["condition"].startswith("R0")
    for obj in ([None] if caption else row["nodes"]):
        label = row["text"] if caption else obj["label"]
        fields = "" if caption else " ".join(str(obj.get(k,"")) for k in ("text","color","title"))
        route, status = path(obj,row["nodes"],row["edges"])
        rich = rule in ("attribute","container")
        attr = fields+" "+label if rich else label
        full = phrases([req["literal"]], attr)
        known = phrases(req["cues"], attr) if rule!="literal" else []
        broad = phrases(KEYS[req["target"]][1], attr) if rule!="literal" else []
        score = 3 if full else 2 if known else int(bool(broad))
        # A package by itself is a lead for review only. It never establishes its contents.
        linked = bool(route and status=="end" and route[0]["relation"]=="inside"
                      and phrases(WRAP,route[0]["name"]))
        packaging = rule=="container" and req["intent"]=="container"
        wrap = phrases(WRAP,attr) if packaging else []
        if packaging:
            if not wrap and not (linked and score):
                continue
            key = [int(linked and bool(score)),int(bool(wrap)),score]
        else:
            if not score:
                continue
            key = [score]
        selected.append(dict(frame_id=row["frame_id"],t_ms=row["t_ms"],clip_id=row["clip_id"],
            task=row["task_id"],source=row["source_ref"],score=key,object_id=obj["id"] if obj else None,
            label=obj["label"] if obj else None,bbox=obj.get("bbox") if obj else None,
            full=full,cues=known,broad=broad,wrap=wrap,route=route,route_status=status,
            container_lead=packaging))
    return selected


def read_queries():
    qfile = MEDIA/"queries.jsonl"
    require(sha(qfile)==QUESTION_HASH, "question drift")
    qs = list(stream_rows(qfile))
    require(len(qs)==len({q["id"] for q in qs})==12, "question count")
    requests = []
    for q in qs:
        for form in ("text","alternate"):
            target,intent = parse(q[form])
            require(parse(q["text"]) == (target,intent), "paraphrase changed routing")
            requests.append(dict(id=q["id"],form=form,question=q[form],target=target,intent=intent,
                                 literal=q["name_en"],cues=q["cues_en"]))
    return requests


def load_outputs(conditions, frames):
    src = NestedSource()
    require(src.sources == {f["id"]:f for f in frames}, "wrong set of observations")
    outputs = defaultdict(list)
    tasks = {}
    for ident in sorted(src.sources):
        raw = src.raw(ident)
        for c in conditions:
            if c in ("R2-low","R2-cap12"):
                row = src.row(c+"/"+ident)
                parents = src.tasks[row["task_id"]]["parent_task_ids"]
                require(parents==[f"D/{ident}/{j}" for j in range(len(base.VOCAB))], "different D inputs")
                if row["outcome"]=="ok":
                    results = [src.evidence(t)[1] for t in parents]
                    args = dict(threshold=.20) if c=="R2-low" else dict(cap=12)
                    require(row["nodes"]==base.detector_nodes(results,**args)[0] and not row["edges"],
                            "detector postprocessing changed")
            else:
                row = replay.verified(src,ident,c,raw)
            outputs[c].append(row)
        for tid in sorted(set(src.verified) | {c+"/"+ident for c in conditions}):
            task = src.tasks[tid]
            tasks[tid] = digest([task,src.ends.get(task.get("selected_attempt_id")),
                                [src.art[a] for a in task.get("output_artifact_ids",[])],src.pred.get(tid)])
        src.verified.clear()
    src.check_pin()
    return outputs, tasks


def order(candidates, scope, restriction=None, control=None):
    require(scope in SCOPES and (scope=="library")== (restriction is None), "scope mismatch")
    items = []
    for hit in candidates:
        if scope!="library":
            if hit["clip_id"]!=restriction["clip_id"]:
                continue
            if scope=="prefix" and hit["t_ms"]>restriction["cutoff_ms"]:
                continue
        items.append(hit)
    # Never compare timestamps across separate clocks.
    if control:
        require(scope!="library","no global timeline")
        items.sort(key=lambda h:h["t_ms"],reverse=control=="recent")
    else:
        items.sort(key=lambda h:([-x for x in h["score"]],h["frame_id"],str(h["object_id"])))
    return items


def rank(frames, outputs, requests):
    restricted = {q["id"]:dict(clip_id=q["clip_id"],cutoff_ms=q["cutoff_ms"])
                  for q in stream_rows(MEDIA/"queries.jsonl")}
    minimal = [{k:f[k] for k in ("clip_id","frame_id","t_ms")} for f in frames]
    for req in requests:
        candidates = {(c,rule):[h for r in rs for h in evidence(r, req, rule)]
                      for c,rs in outputs.items() for rule in POLICIES}
        for scope in SCOPES:
            mask = None if scope=="library" else restricted[req["id"]]
            if scope!="library":
                for ctrl in CONTROL:
                    yield dict(req,scope=scope,condition="clock",rule=ctrl,
                               hits=order(minimal,scope,mask,ctrl))
            for (cond,rule),items in candidates.items():
                yield dict(req,scope=scope,condition=cond,rule=rule,hits=order(items,scope,mask))


def score(rows):
    qs = {q["id"]:q for q in stream_rows(MEDIA/"queries.jsonl")}
    total = defaultdict(Counter)
    cases = []
    for row in rows:
        q = qs[row["id"]]
        status = q["status"]
        refs = set(q["visible_frames"]+q["parent_frames"])
        require(bool(refs)==(status!="unknown"),"missing anchors")
        hits = list(dict.fromkeys(h["frame_id"] for h in row["hits"]))
        where = next((i+1 for i,h in enumerate(hits) if h in refs),None)
        first = row["hits"][0] if hits else {}
        tie = set(h["frame_id"] for h in row["hits"] if h.get("score")==first.get("score"))
        if row["condition"]=="clock":
            tie = set(hits[:1])
        eligible = status!="unknown"
        flags = dict(n=1,returned=int(bool(hits)),tied=int(len(tie)>1))
        if eligible:
            flags.update(top1=int(where==1),top3=int(where is not None and where<=3),
                         best_tie=int(bool(tie & refs)),all_tied_relevant=int(bool(tie) and tie<=refs))
        # A candidate frame never substantiates the manual events, count or physical identity.
        name = "/".join(row[k] for k in ("scope","condition","rule","form"))+"/"+status
        total[name].update(flags)
        cases.append(dict(id=row["id"],group=name,refs=sorted(refs),top=hits[:3],
                          rank=where,first_ties=sorted(tie),flags=flags))
    return dict(total), cases


def freeze(p, data, save):
    if save and not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open("xb") as handle:
            handle.write(gzip.compress(data,mtime=0) if p.suffix==".gz" else data)
    raw = gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes()
    require(data==raw,"changed output "+str(p))


def plan(kind):
    conditions = tuple(c for c in base.CONDITIONS if kind=="all" or c.startswith("R2-"))
    frames = nested_run.checked()
    requests = read_queries()
    spec = dict(code=sha(Path(__file__)),sources={p.name:sha(p) for p in [
        Path(replay.__file__),Path(base.__file__),Path(nested_run.__file__),
        EXP/"local_compare/records.py",MEDIA/"inputs/nested.jsonl",MEDIA/"queries.jsonl"]},
        conditions=conditions,policies=POLICIES,requests=requests,scopes=SCOPES,
        controls=CONTROL,planned=len(requests)*(len(SCOPES)*len(conditions)*len(POLICIES)+4))
    return spec, frames


def run(kind,step,save):
    spec,frames = plan(kind)
    planfile = HERE/"plans"/(kind+".json")
    freeze(planfile,packed(spec)+b"\n", save and step=="plan")
    if step=="plan":
        print(kind,spec["planned"],digest(spec))
        return
    output = HERE/"reports"/(kind+"-v1")
    outputs,tasks = load_outputs(spec["conditions"],frames)
    rows = list(rank(frames,outputs,spec["requests"]))
    require(len(rows)==spec["planned"],"plan drift")
    raw = lines(rows)
    freeze(output/"tasks.json",packed(tasks)+b"\n",save and step=="rank")
    freeze(output/"observations.jsonl.gz",lines(r for rs in outputs.values() for r in rs),save and step=="rank")
    freeze(output/"rankings.jsonl.gz",raw,save and step=="rank")
    if step=="score":
        metrics, cases = score(rows)
        summary = dict(design=digest(spec),run=nested_run.NAME,rankings=digest(raw),n=len(rows),
            outcomes={c:Counter(r["outcome"] for r in rs) for c,rs in outputs.items()},
            metrics=metrics,scope="Development only. AI timing references, not physical inventory or human labels.")
        freeze(output/"summary.json",packed(summary)+b"\n",save)
        freeze(output/"cases.jsonl.gz",lines(cases),save)
    print(kind,step,len(rows),digest(raw))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("kind",choices=["d","all"])
    cli.add_argument("step",choices=["plan","rank","score"])
    cli.add_argument("--save",action="store_true")
    run(**vars(cli.parse_args()))
