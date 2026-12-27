"""Create a separate repeat with the synthetic PNGs and score each closed prefix independently."""
import argparse
import re
import sys

import diagram_trials as d

BASE=d.base
ORDER=("D",*d.ORDERS)


def locations(label):
    d.check(re.fullmatch("[a-z][a-z0-9-]{0,23}",label),"use a short lowercase trial label")
    path=BASE.EX/"runs"/("repeat-synthetic-"+label)
    target=BASE.ROOT/".local/diagram-repeats"/label
    for folder in (path,target):
        d.check(folder.resolve()==folder and folder.is_relative_to(BASE.ROOT),"redirected run")
    return path,target


def schedule(label,stages,prior):
    folder,_=locations(label)
    d.check(bool(stages) and all(k in ORDER for k in stages) and ("D"not in stages or len(stages)==1),
            "run D separately, then Q G verifyQ verifyG")
    done=list(dict.fromkeys(x["stage"]for x in prior if x["event"]=="end"))
    d.check(tuple(done)==ORDER[:len(done)],"different stage order in previous trial")
    start=ORDER.index(stages[0])
    d.check(start==len(done) and tuple(stages)==ORDER[start:start+len(stages)],"specify the next stage(s) only")
    return argparse.Namespace(run=folder.name,dataset="synthetic",selection="all",stages=list(stages))


def frames():
    sys.path[:0]=[str(BASE.EX),str(BASE.EX.parent/"015")]
    import recognition
    records=recognition.sources("synthetic","all")
    d.check(len(records)==288 and records==BASE.lines(BASE.EX/"inputs/synthetic.jsonl"),"source plan changed")
    d.check(set(recognition.CONDITIONS)==set(BASE.METHODS)|set(d.selected("verifyG")),"conditions")
    print("288 PNG files and 16 conditions verified")
    return records


def run(label,stages):
    folder,_=locations(label)
    log=folder/"checks.jsonl"
    prior=list(d.complete(log))if log.is_file()else []
    opt=schedule(label,stages,prior)
    frames()
    import infer
    import recognition
    import torch
    d.check(torch.cuda.is_available(),"run recognition under a CUDA environment")
    infer.portable()
    recognition.run(opt)


def predictions(rows,name,phase,sources):
    methods=(*BASE.METHODS,*(d.selected(phase)if phase!="D"else []))
    data={k:{}for k in methods}
    seen=d.unique(rows,"condition","frame_id")
    for src in sources:
        for method in methods:
            fid=src["frame_id"]
            row=seen.pop((method,fid),None)
            d.check(row and row["run_id"]==name and row["task_id"]==method+"/"+src["id"] and
                    row["outcome"] in ("ok","invalid","truncated","upstream_failed")and
                    all(row[key]==src[key]for key in ("frame_id","clip_id","sha256","t_ms","time_s","id")),
                    "incomplete or mixed trial")
            d.check(row["outcome"]=="ok"or not any(row[x]for x in ("text","nodes","edges")),"failed row has data")
            data[method][fid]=row
    d.check(not seen and len(sources)==288,"unexpected extra trial records")
    return data


def score(label,phase):
    path,target=locations(label)
    rows=list(d.complete(path/"checks.jsonl"))
    done=list(dict.fromkeys(x["stage"]for x in rows if x["event"]=="end"))
    expected=ORDER[:ORDER.index(phase)+1]
    d.check(tuple(done[:len(expected)])==expected,"finish the requested stages before scoring")
    fixed=d.fixed_reference()
    sources=[r for r in fixed[1].values()]
    data=predictions([r for r in d.complete(path/"predictions.jsonl")
                      if r["condition"] in BASE.METHODS or phase!="D"and r["condition"] in d.selected(phase)],
                     path.name,phase,sources)
    fs,_,objects,truth,questions,answers,_=fixed
    diag,queries,matches=d.measure(fs,truth,questions,answers,data,trial=path.name)
    units=list(d.interval_records(fs,objects,data,matches))
    pairs=list(d.overlap_pairs(data,units,matches,objects,complete_grid=True))
    detail=list(d.search_rows(data,queries,questions))
    outputs={"intervals.tsv.gz":d.tsv(units),"pairs.tsv":d.tsv(pairs),
             "search.tsv":d.tsv(list(d.search_summary(detail,diag))),
             "questions.tsv":d.tsv(detail),"search-pairs.tsv":d.tsv(list(d.search_pairs(detail))),
             "matches.jsonl.gz":d.ev.pack(matches),"queries.jsonl.gz":d.ev.pack(queries)}
    if phase!="D":
        labels=list(d.caption_mentions(data,truth,diag))
        outputs.update({"mentions.tsv.gz":d.tsv(labels),"caption-names.tsv":d.tsv(list(d.caption_summary(labels)))})
    d.write_or_verify(target/phase,outputs,True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("inputs")
    r=sub.add_parser("run")
    r.add_argument("label")
    r.add_argument("stages",nargs="+",choices=ORDER)
    sc=sub.add_parser("score")
    sc.add_argument("label")
    sc.add_argument("phase",choices=ORDER)
    opt=p.parse_args()
    if opt.action=="run":
        run(opt.label,opt.stages)
    elif opt.action=="score":
        score(opt.label,opt.phase)
    else:
        frames()
