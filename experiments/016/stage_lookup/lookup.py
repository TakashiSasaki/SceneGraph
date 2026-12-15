"""Join verified 016 staged K2 outputs to existing lexical and CPU re-ranking experiments."""
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path
import argparse
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"k2_rank"), str(EXP)]
import run_rank as rank
from sources import source_catalog, compact, require, digest, read, sha, stream_rows
from index_compare import compare as ladder
from stage_audit import replay as audit
from stage_audit.replay import s, Archive

REPORTS = HERE/"reports"
LOCAL = HERE/".local"
MODES = ["r5-global", "r5-local"]
PINNED = ["manifest.json","sources.jsonl","conditions.jsonl","requests.jsonl"]
CASES = {f"{d}-k2-r5-{m}-v2":(d,m,"all") for d in ("ego","tum") for m in "QG"}
CASES.update({f"tum-staged-{m}-v2":("tum",m,"pilot") for m in "QG"})


class Cache(OrderedDict):
    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if len(self)>128:
            self.popitem(last=False)


def registry(name):
    dataset, model, size = CASES[name]
    folder = s.run_path(name)
    man = read(folder/"manifest.json")
    cfg = man["config"]
    modes = MODES if size=="all" else list(s.MODES)
    catalog, meta, questions = source_catalog(dataset)
    inputs = s.base.sources(dataset,size)
    expected = [s.condition(model, k) for k in modes]
    prior = read(s.run_path(dataset+"-pilot-v1")/"manifest.json")
    require(digest(prior["config"])==prior["config_sha256"], "bad pilot manifest")
    require(man["run_id"]==name and man["program"]=="staged" and man["experiment"]=="016" and
            man["split"]=="exploratory" and digest(cfg)==man["config_sha256"] and
            cfg["dataset"]==dataset and cfg["selection"]==size and cfg["model"]==model and
            cfg["mock"] is False and cfg["sources"]==inputs and cfg["conditions"]==expected and
            cfg["modes"]==modes and cfg["steps"]==list(s.ORDER) and cfg["box"]==.2 and
            cfg["tiles"] is False and cfg["max_depth"]==2 and cfg["limit"] is None and cfg["batch"]==12 and
            cfg["weights"]==prior["config"]["assets"], "wrong run "+name)
    scripts = [*s.SCRIPTS,audit.WRAPPER]
    require(cfg["code"]=={p.name:sha(p) for p in scripts}==
            {p.name:sha(folder/"recipe"/p.name) for p in scripts}, "wrong code")
    shared = dict(run_id=name,schema_version=1)
    require(list(stream_rows(folder/"sources.jsonl"))==[dict(**shared,**r) for r in inputs], "source order")
    specs = [dict(**shared,condition=c,mode=k,steps=s.steps([k])) for c,k in zip(expected,modes,strict=True)]
    require(list(stream_rows(folder/"conditions.jsonl"))==specs, "mode order")
    requested = [dict(**shared,task_id=c+"/"+i["id"],unit_id=i["id"],condition=c,state="planned")
                 for i in inputs for c in expected]
    require(list(stream_rows(folder/"requests.jsonl"))==requested, "request order")
    for i in inputs:
        f = meta[i["frame_id"]]
        require(catalog[i["id"]]==i and f["split"]=="development" and f["clip_id"]==i["clip_id"]
                and f["t_ms"]==i["t_ms"], "source metadata")
    clips = Counter(i["clip_id"] for i in inputs)
    require(len(inputs)==(6 if size=="pilot" else 915 if dataset=="ego" else 1185) and
            Counter(q["segment"] for q in questions)=={k:10 for k in clips}, "clip coverage")
    files = {f:sha(folder/f) for f in PINNED}
    return dict(run=name, dataset=dataset, model=model, selection=size, files=files, clips=dict(clips),
                records=len(requested), conditions=expected, search=[c for c in expected
                   if c.endswith(("-global","-local"))], config=man["config_sha256"])


def reference(info):
    if info["selection"]=="all":
        pins = read(HERE/"registered.json")
        require(pins[info["run"]]==info, "R5 registration changed")


def verified(info):
    name = info["run"]
    folder = s.run_path(name)
    reference(info)
    state = read(folder/"record_status.json")
    require(state["pending_records"]==0 and state["planned_records"]==state["exported_records"]==
            info["records"], "unfinished registration")
    checks = list(stream_rows(folder/"checks.jsonl"))
    for stage in s.ORDER:
        require([x["event"] for x in checks if x["stage"]==stage][-1:]==["end"], "stage incomplete")
    arc = Archive(folder)
    arc.verified = Cache()
    require(arc.fp==info["config"] and arc.pin["manifest.json"]==info["files"]["manifest.json"] and
            set(arc.pred)=={c+"/"+i for c in info["conditions"] for i in arc.sources}
            and state["outcomes"]==Counter(x["outcome"] for x in arc.pred.values()), "missing prediction")
    events = audit.replay(arc)
    attempts = list(arc.rows("attempts"))
    require(len({x["attempt_id"] for x in attempts})==len(arc.ends)==len(attempts)/2,"open attempt")
    evidence = []
    for ident in arc.sources:
        for c in info["search"]:
            r = arc.row(c+"/"+ident)
            require(not r["text"], "foreign text")
            evidence.append(compact(r,name))
    arc.check_pin()
    require(all(sha(folder/k)==v for k,v in info["files"].items()),"registration changed during replay")
    phase = Counter((x["stage"]+"/"+x["outcome"]) for x in events)
    return evidence, dict(parent=arc.pin, tasks=len(events), events=digest(events),
                           status=dict(phase), attempts=len(arc.ends))


def connect(info, evidence, pins):
    dataset = info["dataset"]
    catalog, meta, questions = source_catalog(dataset)
    ids = {r["id"] for r in evidence}
    frames = {k:v for k,v in catalog.items() if k in ids}
    expected = set((c,k) for k in frames for c in info["search"])
    require(len(evidence)==len(expected) and {(r["condition"],r["id"]) for r in evidence}==expected and
            all(frames[r["id"]]["frame_id"]==r["frame_id"] and
                r["source_run"]==info.get("runs",{}).get(frames[r["id"]]["clip_id"],info["run"])
                and r["task_id"]==r["condition"]+"/"+r["id"] for r in evidence) and
            Counter(f["clip_id"] for f in frames.values())==info["clips"], "foreign stage record")
    require((frames==catalog)==(info["selection"]=="all"),"wrong K2 coverage")
    files = [EXP/(dataset+"_frames.jsonl"), EXP/(dataset+"_sources.json"), EXP/"inputs"/(dataset+".jsonl"),
             EXP/"queries"/(dataset+".jsonl"), Path(__file__), Path(ladder.__file__), Path(audit.__file__),
             EXP.parent/"015/isolation/replay.py"]
    return dict(dataset=dataset,source=info["run"],local=None,conditions=info["search"],
                complete_set=frames==catalog,catalog_count=len(catalog),registration=info,source_pins=pins,
                expected=dict(Counter(r["clip_id"] for r in catalog.values())),
                catalog={p.relative_to(EXP.parent).as_posix():sha(p) for p in files},frames=frames,
                metadata={r["frame_id"]:meta[r["frame_id"]] for r in frames.values()},
                questions=sorted(questions,key=lambda q:q["query_id"]),observed=evidence)


def lexical(source):
    frames, tables, questions = defaultdict(list),defaultdict(dict),defaultdict(list)
    for f in source["metadata"].values():
        frames[f["clip_id"]].append(f)
    for r in source["observed"]:
        tables[r["frame_id"]][r["condition"]] = dict(r,t_ms=source["metadata"][r["frame_id"]]["t_ms"])
    for q in source["questions"]:
        questions[q["segment"]].append(q)
    rows, indexes = [],[]
    for clip in sorted(frames):
        for c in source["conditions"]:
            p = ladder.partition(clip,frames[clip],tables,c,"K2")
            indexes.append(p)
            rows.extend(ladder.results(p,questions[clip]))
    require(len(rows)==len(source["conditions"])*len(source["questions"])*4, "lexical scope")
    return indexes, rows, ladder.aggregate(rows)


def execute(name, save, info=None, origin=None):
    info = registry(name) if info is None else info
    src = connect(info,*(origin or verified)(info))
    indexes,lex,summary = lexical(src)
    label = name.lower()+"-search"
    path = REPORTS/label
    args = dict(source=name,conditions=info["search"],require_full=src["complete_set"],local=None,midpoint=False)
    aux = {"indexes.jsonl.gz":rank.archive(indexes),"lexical.jsonl.gz":rank.archive(lex),
           "lexical.json":rank.packed(summary)+b"\n"}
    def load(run,conditions,local,full):
        require(run==name and conditions==info["search"] and local is None and full==src["complete_set"],
                "different rank origin")
        return src
    with patch.object(rank,"read_run",load),patch.object(rank,"REPORTS",REPORTS),patch.object(rank,"LOCAL",LOCAL):
        if save:
            for k,v in aux.items():
                rank.frozen(path/k,v)
            if not (path/"receipt.json").exists():
                rank.build(label,args)
        cfg,parts,ranks = rank.replay(label,original=True)
        require(cfg["args"]==args and len(ranks)==len(lex)//2, "rank scope")
    lexical_hits = {(r["question"]["query_id"],r["condition"],"I"+str(r["level"])):
                    [h["entity_id"] for h in r[r["selected"]]["ranked"]] for r in lex if r["level"] in (2,4)}
    for group in parts:
        for row in group["queries"]:
            keys = [group["regions"][i]["entity"] for i in row["lexical"]]
            require(lexical_hits.pop((row["id"],group["info"]["condition"],row["level"]))==keys,
                    "different lexical ordering")
    require(not lexical_hits and all((path/k).read_bytes()==v for k,v in aux.items()), "lexical replay")
    receipt = dict(parent=info["config"],stage=src["source_pins"],lexical=len(lex),rank_queries=len(ranks),
                   files={k:sha(path/k) for k in (*aux,"receipt.json")})
    if save:
        rank.frozen(path/"proof.json",receipt)
    require(read(path/"proof.json")==receipt,"lookup drift")
    print(name,"lexical",len(lex),"I2/I4 rankings",len(ranks),"full K2",src["complete_set"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["register",*CASES])
    parser.add_argument("--save",action="store_true")
    a = parser.parse_args()
    if a.case=="register":
        plans = {n:registry(n) for n,(_,_,size) in CASES.items() if size=="all"}
        if a.save:
            rank.frozen(HERE/"registered.json",plans)
        for p in plans.values():
            reference(p)
            print(p["run"],len(p["clips"]),sum(p["clips"].values()),p["records"])
    else:
        execute(a.case,a.save)


if __name__=="__main__":
    main()
