"""Replay the registered 3D retrieval queries without a GPU, pretrained weights or image files."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, redirect_stdout
import csv
import gzip
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from restore import ROOT, require, sha

BASE = ROOT/"experiments/016"
DEST = ROOT/"reproduce/inventory/render-v1"
sys.path.insert(0,str(BASE))
import render_search as search
import find_history
from render_search import packed, read, digest, stream_rows

SETS = {"dino":("search3d-all-d-v1",["R2-D","R2-geo","R2-low","R2-cap12"]),
        "direct":("search3d-all-direct-v1",["R1-Q","R1-G"])}
CLOCK = [0,700,60000,60700,120000,120700]
SCENES = ("shelf","box","room","desk","bookshelf","warehouse","boxes","nested")
CLIPS = {f"r{i+1:02d}":SCENES[i//3] for i in range(24)}
ACTS = {"identity":("name","alias","mark","location","last"),"sets":("direct","recursive"),
        "move":("move",),"uncertain":("absence_check","gap","closed")}
COUNTS = {"identity":5,"sets":2,"move":1,"uncertain":2}
METRICS = {"identity":("item_1","item_3","when_1","when_3","exact_1","exact_3"),
           "sets":("set_top1","set_any"),"move":("endpoint_both",),"uncertain":("offered",)}
FORMS = ("queries","paraphrases")


def check_or_save(path,raw,save):
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(gzip.compress(raw,compresslevel=6,mtime=0) if path.suffix==".gz" else raw)
    require(blobs(path)==raw,"different "+path.name)


def blobs(path):
    raw = path.read_bytes()
    return gzip.decompress(raw) if path.suffix==".gz" else raw


def registration():
    """The same queries and code used for the earlier D-only study. Never use answers at ranking time."""
    sets = {k:dict(name=name,plan=search.spec(conditions,"all")) for k,(name,conditions) in SETS.items()}
    queries = {}
    for form in FORMS:
        items = list(stream_rows(search.QUERIES/(form+".jsonl")))
        keys = {x["query_id"]:(x["segment"],x["at_ms"]) for x in items}
        require(len(keys)==len(items)==240 and Counter(x[0] for x in keys.values())==
                {c:10 for c in CLIPS} and Counter(x[1] for x in keys.values())==
                {700:78,30000:9,60700:39,120700:114},"wrong query clocks")
        queries[form] = keys
    require(queries["queries"]==queries["paraphrases"],"different query IDs")
    prior = BASE/"measurements"/(SETS["dino"][0]+".json")
    return dict(sets=sets,clips=CLIPS,clock=CLOCK,levels=[1,2,3,4],original_questions=240,
                controls=sha(prior),answers=sha(search.QUERIES/"script_answers.jsonl"),
                history=sha(BASE/"find_history.py"),queries=queries["queries"],metrics=METRICS)


def source_arrays(conditions):
    refs = {c:search.reference(c) for c in CLIPS}
    # Preserve node insertion order in addition to checking the canonical scene hashes.
    graphs = {c:{k:search.graph(c,k) for k in conditions} for c in CLIPS}
    return refs,graphs


def encode(obj):
    return (json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def check_frames(graphs,refs,conditions):
    require(set(graphs)==set(refs)==set(CLIPS),"wrong collection")
    known = read(BASE/"render3d_eval/reports/detectors-144-v1/summary.json")["inputs"]
    require(len(known)==144,"wrong number of registered source frames")
    for c,scene in graphs.items():
        require(set(scene)==set(conditions) and len(refs[c])==6,"missing condition or frame")
        hashes = set()
        for method,frames in scene.items():
            require([x["t_ms"] for x in frames]==CLOCK and {x["frame_id"] for x in frames}==refs[c].keys(),
                    "wrong time or reference")
            for number,x in enumerate(frames):
                require(x["id"]==f"{c}_{number:08d}" and known[x["id"]]["image"]==x["sha256"] and
                        x["clip_id"]==c and x["condition"]==method and
                        x["run_id"]==("render-pilot-v1" if c=="r22" else "render-v1") and
                        x["t_ms"]==refs[c][x["frame_id"]]["time"],"wrong scene source")
                hashes.add((x["frame_id"],x["sha256"]))
        require(len(hashes)==6,"different photos across conditions")


def validate(folder,plan):
    require(read(folder/"plan.json")==plan,"changed plan")
    seal = read(folder/"complete.json")
    require(seal["plan"]==sha(folder/"plan.json") and len(seal["files"])==len(plan["conditions"])*24
            and all(sha(folder/f"{clip}_{c}.jsonl")==seal["files"][f"{clip}_{c}.jsonl"]
                    for clip in CLIPS for c in plan["conditions"]),"incomplete frozen ranking")
    return folder/"assessments.jsonl"


def reproduce(which,source,save):
    name,conditions = SETS[which]
    plan = search.spec(conditions,"all")
    target = DEST/which
    refs_file = DEST/"reference.json.gz"
    graph_file = target/"scenes.json.gz"
    expected = BASE/"measurements"/(name+".json")
    if save or source:
        with ExitStack() as stack:
            if source:
                stack.enter_context(patch.object(find_history,"HERE",ROOT/".local/recognition-016"))
            refs,graphs = source_arrays(conditions)
        check_or_save(refs_file,encode(refs),save)
        check_or_save(graph_file,encode(graphs),save)
    refs,graphs = (json.loads(blobs(p)) for p in (refs_file,graph_file))
    check_frames(graphs,refs,conditions)
    # Freeze each ranking, then use the script answers. The temporary output cannot replace an experiment.
    with TemporaryDirectory() as scratch,ExitStack() as stack:
        tmp = Path(scratch)
        folder = tmp/name
        stack.enter_context(patch.object(search,"HERE",tmp))
        stack.enter_context(patch.object(search,"graph",lambda clip,k:graphs[clip][k]))
        stack.enter_context(redirect_stdout(io.StringIO()))
        search.rank(plan,folder)
        results = validate(folder,plan)
        stack.enter_context(patch.object(search,"reference",lambda c:refs[c]))
        search.score(plan,folder)
        require((tmp/"measurements"/expected.name).read_bytes()==expected.read_bytes(),
                "different search score "+name)
        raw = results.read_bytes()
        if save:
            recorded = BASE/".local"/name
            require(validate(recorded,plan).read_bytes()==raw and
                    sha(folder/"complete.json")==sha(recorded/"complete.json"),"new ranking differs from recorded")
        for f in ("complete.json","plan.json"):
            check_or_save(target/f,(folder/f).read_bytes(),save)
        check_or_save(target/"assessments.jsonl.gz",raw,save)
    return [json.loads(x) for x in raw.splitlines()]


def group_of(task):
    kind, = [k for k,v in ACTS.items() if task in v]
    return kind


def paired(x,y,metric):
    require(x.keys()==y.keys() and x,"unpaired query")
    a = {k for k,r in x.items() if r[metric]}
    b = {k for k,r in y.items() if r[metric]}
    return dict(n=len(x),both=len(a&b),only_a=len(a-b),only_b=len(b-a),neither=len(x)-len(a|b),
                b_minus_a=len(b)-len(a))


def summaries(results,methods,protocol):
    buckets = defaultdict(lambda:defaultdict(dict))
    detail = []
    questions = {}
    for r in results:
        c,form,level,task = (r[k] for k in ("condition","form","level","task"))
        scope = group_of(task)
        k = r["id"]
        require(questions.setdefault(k,task)==task,"changed task type")
        require(r["clip"]==protocol["queries"][k][0] and c in methods and form in FORMS and
                level in range(1,5) and r["state"] in ("unknown","candidate","unsupported") and
                type(r["failed"]) is int and 0<=r["failed"]<=6,"unexpected answer")
        flags = {key:int(bool(r[key])) for key in METRICS[scope] if key!="offered"}
        require(all(isinstance(r[key],bool) for key in flags),"bad outcome flag")
        flags["offered"] = int(bool(r["proposed"]))
        flags.update(upstream=int(r["failed"]>0),unavailable=int(r["state"]=="unsupported"),
                     unknown=int(r["state"]=="unknown"))
        for scene in ("all",CLIPS[r["clip"]]):
            records = buckets[form,level,scope,scene][c]
            require(k not in records,"duplicate query")
            records[k] = flags
        detail.append(dict(condition=c,form=form,level=level,id=k,task=task,scene=CLIPS[r["clip"]],
                           state=r["state"],failed_frames=r["failed"],proposed=r["proposed"],**flags))
    require(len(detail)==len(methods)*1920 and len(buckets)==2*4*4*9 and
            questions.keys()==protocol["queries"].keys(),"incomplete set")
    overall,pairs = [],[]
    for (form,level,scope,scene),group in sorted(buckets.items()):
        require(group.keys()==set(methods),"missing method")
        base = dict(scene=scene,form=form,level=level,group=scope)
        for i,c in enumerate(methods):
            data = group[c]
            require(len(data)==COUNTS[scope]*(24 if scene=="all" else 3),"wrong group size")
            totals = Counter()
            for row in data.values():
                totals.update(row)
            overall.append(dict(**base,condition=c,n=len(data),**totals))
            for other in methods[i+1:]:
                for key in METRICS[scope]:
                    pairs.append(dict(**base,a=c,b=other,metric=key,**paired(data,group[other],key)))
    return detail,overall,pairs


def table(rows):
    out = io.StringIO()
    cols = list(dict.fromkeys(k for row in rows for k in row))
    w = csv.DictWriter(out,fieldnames=cols,delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dino-only",action="store_true",help="earlier four detection conditions only")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--source",action="store_true",help="also check the restored runs and frame records")
    modes.add_argument("--save",action="store_true",help="maintainer only, verify the original ranking and store once")
    modes.add_argument("--register",action="store_true",help="maintainer only, fix the comparison protocol")
    args = cli.parse_args()
    protocol = registration()
    check_or_save(DEST/"protocol.json",packed(protocol)+b"\n",args.register)
    if args.register:
        return
    results,methods = [],[]
    for which,(_,conditions) in SETS.items():
        if which=="direct" and args.dino_only:
            continue
        batch = reproduce(which,args.source,args.save)
        results.extend(batch)
        methods.extend(conditions)
        print("Replayed",which,len(batch),"rankings and scores")
    detail,overall,pairs = summaries(results,methods,protocol)
    if not args.dino_only:
        for k,t in (("questions.tsv.gz",detail),("summary.tsv",overall),("pairs.tsv.gz",pairs)):
            check_or_save(DEST/k,table(t),args.save)
    print(len(detail),"questions by method, form and level,",len(overall),"summaries,",len(pairs),"paired rows")


if __name__=="__main__":
    main()
