"""Separate r22 reports for staged.py and extended.py. No inference or edits to the parent runs."""
import argparse
from collections import Counter, defaultdict
import gzip
import io
from pathlib import Path
import re
from PIL import Image

from reference import HERE, EXP, ROOT, RUNS, Archive, base, catalog, digest, lines, packed, read, require, sample, sha, write
from records import staged
import extended
from scoring import norm, score
from audit import SCRIPTS, paired, summarize

FAMILIES = {
    "staged": {"render-stage-Q-v1":"Q", "render-stage-G-v1":"G"},
    "extended": {f"render-{k}-v1":k for k in ("single","tile","repeat")},
}
EXTRA = [Path(__file__),EXP/"staged.py",EXP/"extended.py",EXP/"render_variants.py"]


def validate(name, family, man, pilot, selector):
    mode = FAMILIES[family].get(name)
    require(mode and man["run_id"] == name and man["experiment"]=="016" and man["split"]=="exploratory",
            "not a supported exploratory run in this family")
    cfg = man["config"]
    require(digest(cfg)==man["config_sha256"] and cfg["dataset"]=="render3d" and cfg["selection"]==selector
            and cfg["sources"]==pilot["sources"] and cfg["weights"]==pilot["assets"], "wrong pilot or model")
    if family=="staged":
        require(man.get("program")=="staged" and cfg.get("mock") is False and cfg["model"]==mode
                and cfg["modes"]==list(staged.MODES) and cfg["conditions"]==
                [staged.condition(mode,k) for k in staged.MODES], "not the expected staged suite")
    else:
        require(cfg.get("mode")==mode and cfg["vocabulary"]==list(extended.VOCAB)
                and cfg["conditions"]==list(extended.variants(mode)), "wrong extended suite")
    return cfg


def bind(name, family, pilot):
    folder = EXP/"runs"/name
    man = read(folder/"manifest.json")
    selector = "pilot_" + sha(EXP/"render_variants.py")[:16]
    cfg = validate(name, family, man, pilot, selector)
    for file in (folder/"recipe").glob("*.py"):
        require(sha(file)==cfg["code"][file.name], "changed archived recipe")
    path = folder/"predictions.jsonl"
    arc = Archive(folder) if path.exists() and path.stat().st_size else None
    if arc:
        require(all(r["id"] in arc.sources and r["condition"] in cfg["conditions"] for r in arc.pred.values()),
                "foreign prediction")
    return cfg, arc


def repeat_request(condition, raw):
    m = condition.split("-")[1]
    req = base.v.request(m,base.DESCRIBE,raw) if condition.startswith("R0") else base.graph_request(m,raw)
    if condition.endswith("brief"):
        req["prompt"] += " Be concise. Mention each item and each relationship only once."
    else:
        req["settings"].update(repeat_penalty=1.10,repeat_last_n=128)
    return req


def extended_output(arc, row, raw):
    """Recompute the detector postprocess or decode the unmodified repeat response."""
    condition, ident = row["condition"],row["id"]
    mode = arc.cfg["mode"]
    tid = row["task_id"]
    if mode=="repeat":
        req, obj, _, _ = arc.evidence(tid)
        require(req == repeat_request(condition,raw),"repeat prompt")
        if row["outcome"]=="ok":
            require(bool(obj.get("response_sha256")),"missing repeat raw")
            if condition.startswith("R0"):
                require(obj["text"]==row["text"],"caption drift")
            else:
                expected = base.decode(condition.split("-")[1],obj["data"])
                require(all(obj[k]==expected[k] for k in expected),"repeat decode")
        return
    parents = arc.tasks[tid]["parent_task_ids"]
    groups, expected = defaultdict(list), []
    regions = list(extended.regions(raw)) if mode=="tile" else [(0,None,raw)]
    for k,rect,data in regions:
        queries = [v+"." for v in extended.VOCAB] if mode=="single" else base.VOCAB
        for query in queries:
            parent = f"d/{ident}/{len(expected)}"
            expected.append(parent)
            req,obj,_,_ = arc.evidence(parent)
            require(req["image_sha256"]==digest(data) and req["query"]==query, "wrong detector request")
            if arc.tasks[parent]["outcome"]=="ok":
                require(obj["query"]==query and obj["image_sha256"]==req["image_sha256"]
                        and obj["raw_sha256"],"wrong raw detector output")
                groups[k].append(obj)
    require(parents==expected, "different detector scope or order")
    if row["outcome"]=="upstream_failed":
        require(any(arc.tasks[p]["outcome"]!="ok" for p in parents),"unexplained detector failure")
    elif row["outcome"]=="ok":
        req, obj, _, _ = arc.evidence(tid)
        require(req == dict(condition=condition,inputs=[arc.tasks[p]["response_artifact_id"] for p in parents]),
                "wrong detector reduction")
        result = (extended.tile_output(groups,condition,[r for _,r,_ in regions]) if mode=="tile" else
                  extended.single_output(groups[0],.20 if condition.endswith("low") else .30,"fixed" in condition))
        require(result==obj,"irreproducible detector postprocess")


def lineage(arc, tid, raw, staged_run):
    """Check all ordinary and failed dependencies. Stage reducers store additional dependency IDs in meta."""
    seen, trail, token = set(),set(),{}
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    whole = [0,0,*im.size]
    digests = {tuple(whole):digest(raw)}

    def visit(t):
        if t in seen:
            return
        require(t not in trail,"cyclic task graph")
        trail.add(t)
        entry = arc.tasks[t]
        require(entry["unit_id"]==arc.tasks[tid]["unit_id"],"dependency belongs to another image")
        deps = entry["meta"].get("dependencies",entry["parent_task_ids"])
        require(set(entry["parent_task_ids"])<=set(deps),"undeclared parent")
        for p in deps:
            visit(p)
        if entry["state"]=="upstream_failed":
            token[t] = digest(entry)
        else:
            req,obj,_,_ = arc.evidence(t)
            if staged_run:
                if "output_sha256" in req:
                    require(req["dependencies"]=={p:arc.tasks[p].get("response_artifact_id") for p in deps}
                            and (entry["outcome"] in ("interrupted","failed") or digest(obj)==req["output_sha256"]),
                            "changed staged reducer")
                elif "image_sha256" in req:
                    rect = req.get("rect",entry["meta"].get("rect",whole))
                    x,y,r,b = rect
                    require(0<=x<r<=im.width and 0<=y<b<=im.height,"bad dependency crop")
                    if tuple(rect) not in digests:
                        digests[tuple(rect)] = digest(staged.dx._region(im,rect))
                    require(req["image_sha256"]==digests[tuple(rect)], "different staged image bytes")
                    if entry["outcome"]=="ok":
                        require(obj.get("raw_sha256") or obj.get("response_sha256"), "no raw evidence")
                else:
                    require(req.get("image")==digest(raw) and "ocr" in req,"unknown staged task")
            token[t]=digest([entry,[arc.art[a]["sha256"] for a in entry["output_artifact_ids"]]])
        seen.add(t)
        trail.remove(t)
    visit(tid)
    return token,Counter(arc.tasks[t].get("outcome",arc.tasks[t]["state"]) for t in seen)


def readings(unit,prediction):
    """A text region is not an object box. Report string evidence and exact mask center separately."""
    if prediction is None or prediction["outcome"]!="ok":
        return Counter(), []
    codes = defaultdict(list)
    for k,o in unit["objects"].items():
        if o["code"]:
            codes[norm(o["code"])].append(k)
    by_index = {obj["index"]:k for k,obj in unit["objects"].items()}
    mask = unit["mask"]
    h,w = mask.shape
    visible = {k for keys in codes.values() for k in keys if unit["objects"][k]["pixels"]}
    counts = Counter(visible_coded=len(visible),regions=len(prediction["nodes"]))
    origin = set()
    evidence = []
    for n in prediction["nodes"]:
        l,t,r,b = n["bbox"]
        require(0<=l<r<=1 and 0<=t<b<=1, "bad text box")
        x,y = int((l+r)*w/2),int((t+b)*h/2)
        parent = by_index.get(int(mask[min(h-1,y),min(w-1,x)]))
        text = norm(n.get("text"))
        targets = codes.get(text,[])
        if n.get("partial"):
            state = "partial"
        elif not text:
            state = "empty"
        elif not targets:
            state = "not_in_inventory"
        elif parent in targets:
            state = "exact_center"
            origin.add(parent)
        elif not visible.intersection(targets):
            state = "hidden_only"
        else:
            state = "center_elsewhere"
        counts[state] += 1
        evidence.append(dict(id=n["id"],text=n.get("text"),bbox=n["bbox"],partial=n.get("partial"),
                             center_id=parent,targets=targets,status=state))
    counts["distinct_center_hits"]=len(origin)
    return counts, evidence


def evaluate(family, names, snapshot=None):
    require(names and len(names)==len(set(names)) and all(k in FAMILIES[family] for k in names),"mixed suites")
    prior = read(EXP/"runs"/RUNS[0]/"manifest.json")
    pilot = prior["config"]
    require(prior["config_sha256"]==digest(pilot) and [q["id"] for q in pilot["sources"]]==
            [f"r22_{k:08d}" for k in range(6)], "wrong r22 baseline")
    frames, specs = catalog()
    units = {s["id"]:sample(frames[s["id"]],specs[s["id"]]) for s in pilot["sources"]}
    require(all(s == units[s["id"]]["source"] for s in pilot["sources"]), "wrong r22 image")
    batches, config, selection = {}, {}, {}
    text_results = {}
    for name in names:
        cfg, arc = bind(name,family,pilot)
        config[name]=digest(cfg)
        for c in cfg["conditions"]:
            require(c not in batches,"condition collision")
            rows = batches[c] = []
            is_reading = c.endswith("-reading")
            for ident,unit in units.items():
                tid = c+"/"+ident
                evidence = {}
                pred = None
                if arc and tid in arc.pred and (snapshot is None or tid in snapshot):
                    pred = arc.row(tid)
                    raw = arc.raw(ident)
                    token,states = lineage(arc,tid,raw,family=="staged")
                    if family=="extended":
                        extended_output(arc,pred,raw)
                    selection[tid] = digest([pred,token])
                    evidence.update(source_ref=pred["source_ref"],dependency_outcomes=states,
                                    attempts_checked=len(token))
                    if pred["outcome"]=="incomplete":
                        evidence["incomplete"] = arc.evidence(tid)[1].get("incomplete",[])
                if is_reading:
                    counts, read_log = readings(unit,pred)
                    text_results.setdefault(c,Counter()).update(counts)
                    evidence.update(text_regions=read_log)
                    row = dict(outcome=pred["outcome"] if pred else "pending",ready=False)
                else:
                    row = score(unit,pred)
                row.update(meta=unit["meta"],condition=c,run=name,task_id=tid,**evidence)
                rows.append(row)
    if snapshot is not None:
        require(selection==snapshot,"changed snapshot")
    graphs = {k:v for k,v in batches.items() if k not in text_results}
    states = {c:Counter(r["outcome"] for r in rows) for c,rows in batches.items()}
    summary = dict(family=family,runs=names,config=config,selected=selection,
                   recipe={p.relative_to(ROOT).as_posix():sha(p) for p in [*SCRIPTS,*EXTRA]},
                   receipts={i:u["receipt_sha256"] for i,u in units.items()},status=states,reading=text_results,
                   results={c:summarize(v) for c,v in graphs.items()},paired=paired(graphs))
    return summary,batches


def markdown(summary):
    rows = ["# 3Dの派生条件　" + summary["family"], "",
        "対象はr22の6画像。元の認識条件と合算しない。正常に出力された画像だけを位置評価に用いる。"
        "未出力・中間失敗・異常応答と、有効な空配列を分ける。", "",
        "|条件|成功|未出力|失敗|成功空|候補数|位置／可視|物品位置／可視|種類一致|コード一致|直接辺一致|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c,s in summary["status"].items():
        o = summary["results"].get(c)
        nums = ["—"]*7
        if o and s["ok"] and not c.startswith("R0-"):
            a,b = o["groups"]["all"],o["groups"]["item"]
            nums = [o["counts"]["empty_success"],o["counts"]["predictions"],f"{a['matched']}/{a['eligible']}",
                    f"{b['matched']}/{b['eligible']}",a["named"],a["code_exact"],a["edge_correct"]]
            if c.startswith("R2-"):
                nums[-2:] = ["対象外","対象外"]
        rows.append(f"|{c}|{s['ok']}|{s['pending']}|{6-s['ok']-s['pending']}|"+"|".join(map(str,nums))+"|")
    if summary["reading"]:
        rows += ["", "## 文字領域", "", "文字領域は物体の外接矩形と比較しない。"
                 "非部分読取でtextが印字と一致し、領域中心の画素がその物体の可視マスク上にある場合を数える。"
                 "この分母は文字が読めたかを保証しない。", "",
                 "|条件|領域|一部読取|空|対応物体数／可視のコード付き物体|文字一致で中心が他所|",
                 "|---|---:|---:|---:|---:|---:|"]
        for c,n in summary["reading"].items():
            if summary["status"][c]["ok"]:
                rows.append(f"|{c}|{n['regions']}|{n['partial']}|{n['empty']}|{n['distinct_center_hits']}/"
                            f"{n['visible_coded']}|{n['center_elsewhere']}|")
    rows += ["", "R0の自由文は位置判定の対象外。R2の単語別・タイル条件はコードと直接辺を出力しない。"
             "未出力を含む途中の報告では後続の結果を混ぜず、保存時点の行を指定して再計算する。", "",
             "[集計・条件間の共通成功画像比較](summary.json)　[個別証拠](records.jsonl.gz)", ""]
    return "\n".join(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=FAMILIES)
    p.add_argument("--runs",nargs="+")
    p.add_argument("--require-complete",action="store_true")
    a=p.add_mutually_exclusive_group()
    a.add_argument("--save")
    a.add_argument("--check")
    args=p.parse_args()
    tag = args.save or args.check
    if tag:
        require(re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",tag),"unsafe name")
        dest = HERE/"reports"/tag
    if args.check:
        require(not args.family and not args.runs,"replay the saved suite")
        old=read(dest/"summary.json")
        summary,batches=evaluate(old["family"],old["runs"],old["selected"])
    else:
        require(args.family,"choose --family staged or extended")
        summary,batches=evaluate(args.family,args.runs or list(FAMILIES[args.family]))
    if args.require_complete:
        require(all(not s["pending"] for s in summary["status"].values()),"pending rows")
    report=markdown(summary)
    print(report)
    if not tag:
        return
    files={"REPORT.md":report.encode(),"records.jsonl.gz":gzip.compress(
        lines(r for rows in batches.values() for r in rows),compresslevel=6,mtime=0)}
    summary["sha256"]={k:digest(v) for k,v in files.items()}
    files["summary.json"]=packed(summary)+b"\n"
    if args.save:
        require(summary["selected"],"no published rows to save")
        dest.mkdir(parents=True,exist_ok=False)
        for k,v in files.items():
            write(dest/k,v)
    else:
        require(all(sha(dest/k)==digest(v) for k,v in files.items()),"changed report")
        print("Verified",len(files),"files")


if __name__=="__main__":
    main()
