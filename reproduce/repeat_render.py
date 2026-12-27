"""Run all 198 public PNGs under a fresh name, reusing model loads across the view groups."""
import argparse
from contextlib import ExitStack,redirect_stdout
import io
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import render_refine as m
from render_refine import BASE,ROOT,HERE,DEST,require,read,packed,q,obs,check_or_save
sys.path.insert(0,str(BASE/"render3d_eval"))
import audit
import extra_views
import extra_views_score as supplemental
import recognition as net

ORDER=("D","Q","G","verifyQ","verifyG")
METHODS=m.ALL


def locations(label):
    require(re.fullmatch("[a-z][a-z0-9-]{0,23}",label),"short lowercase trial label required")
    folder=BASE/"runs"/("repeat-render-"+label)
    target=ROOT/".local/render-repeats"/label
    for p in (folder,target):
        require(p.resolve()==p and p.is_relative_to(ROOT),"redirected folder")
    return folder,target


def validate_steps(stages,prior):
    completed=[x["stage"]for x in prior if x["event"]=="end"]
    require(tuple(completed)==ORDER[:len(completed)] and stages and
            list(stages)==list(ORDER[len(completed):len(completed)+len(stages)])and
            ("D"not in stages or len(stages)==1),"run D separately, then only the remaining stages")


def inputs():
    frames,specs=audit.catalog()
    main=[audit.sample(frames[k],specs[k])["source"]for k in sorted(frames)]
    other=extra_views.supplemental()
    known=read(BASE/"render3d_eval/reports/detectors-144-v1/summary.json")["inputs"]
    require(len(main)==144 and len(other)==54 and len({r["id"]for r in main+other})==198 and
            all(known[x["id"]]["image"]==x["sha256"]for x in main)and
            set(net.CONDITIONS)==set({"R0-Q","R0-G",*METHODS}),"fixed inputs or graph methods changed")
    print("Verified 144 primary images and 54 additional images")
    return main,other


def run(label,stages):
    folder,_=locations(label)
    log=folder/"checks.jsonl"
    prior=list(q.stream_rows(log))if log.is_file()else []
    validate_steps(stages,prior)
    main,other=inputs()
    import infer
    import torch
    require(torch.cuda.is_available(),"a CUDA environment is required for a new inference")
    infer.portable()
    args=argparse.Namespace(run=folder.name,stages=stages,dataset="render3d",
                            selection="repeat_198_"+net.digest(main+other)[:16])
    with patch.object(net,"sources",lambda dataset,selection:main+other):
        net.run(args)


def original_order(answers):
    """Keep clip order within the three archived groups when ranking all conditions together."""
    groups=[v[1] for v in q.SETS.values()]+[m.METHODS]
    require([k for group in groups for k in group]==METHODS,"unexpected study order")
    index={k:i for i,group in enumerate(groups) for k in group}
    return sorted(answers,key=lambda row:index[row["condition"]])


def scores(primary,extra):
    refs={c:q.search.reference(c)for c in q.CLIPS}
    require(q.encode(refs)==q.blobs(DEST/"reference.json.gz"),"reference changed")
    plan=q.search.spec(METHODS,"all")
    with TemporaryDirectory()as scratch,ExitStack()as stack:
        tmp=Path(scratch)
        folder=tmp/"search3d-repeat"
        stack.enter_context(redirect_stdout(io.StringIO()))
        stack.enter_context(patch.object(q.search,"HERE",tmp))
        stack.enter_context(patch.object(q.search,"graph",lambda clip,k:primary[clip][k]))
        q.search.rank(plan,folder)
        q.validate(folder,plan)
        stack.enter_context(patch.object(q.search,"reference",lambda c:refs[c]))
        q.search.score(plan,folder)
        answers=list(q.stream_rows(folder/"assessments.jsonl"))
        qfiles={name:(folder/name).read_bytes() for name in ("plan.json","complete.json","assessments.jsonl")}
    def load(run,method,clip):
        require(run in m.NAMES,"unexpected run")
        return (extra if run==m.NAMES[2]else primary)[clip][method]
    with patch.object(supplemental,"load_run",load):
        data=supplemental.measure("all",METHODS)
    detail,summary,pairs=q.summaries(original_order(answers),METHODS,q.registration())
    qfiles.update({"extra.json":packed(data)+b"\n","questions.tsv.gz":m.table(detail),
                   "summary.tsv":m.table(summary),"pairs.tsv.gz":m.table(pairs)})
    return qfiles


def evaluate(label=None):
    main,other=inputs()
    main_ids={r["id"]for r in main}
    extra_ids={r["id"]for r in other}
    with m.sources(label is None):
        if label is None:
            sources={name:audit.Source(name)for name in m.NAMES}
        else:
            path,target=locations(label)
            src=audit.Source(path.name)
            require(src.cfg["sources"]==main+other and read(path/"summary.json")["first_open"]is None,
                    "different sources or unfinished repeat")
            sources={name:src for name in m.NAMES}
        require({k:v for s in sources.values()for k,v in s.sources.items()}=={x["id"]:x for x in main+other},
                "different 198-view collection")
        frames,specs=audit.catalog()
        reference,_=obs.evidence(obs.STAGES["dino"],q.SETS["dino"][1])
        control=reference[obs.CONTROL]
        data={obs.CONTROL:{k:y for row in control.values()for k,y in obs.observations(row)}}
        data.update({k:{}for k in METHODS})
        primary,extra={},{}
        for ref in main+other:
            key,clip=ref["id"],ref["clip_id"]
            base=key in main_ids
            require(base!=(key in extra_ids),"overlap between basic and extra views")
            group=(m.NAMES[0]if clip=="r22"else m.NAMES[1])if base else m.NAMES[2]
            s=sources[group]
            if base:
                frame=audit.sample(frames[key],specs[key])
                require(frame["meta"]==control[key]["meta"],"different reference")
            for method in METHODS:
                if base:
                    row,_=audit.prediction(s,frame,method)
                    require(row is not None,"pending view")
                    result=audit.score(frame,row)
                    result["meta"]=frame["meta"]
                    data[method].update(dict(obs.observations(result)))
                else:
                    row=s.row(method+"/"+key)
                require(row["sha256"]==ref["sha256"]and row["t_ms"]==ref["t_ms"]and
                        row["frame_id"]==ref["frame_id"]and row["condition"]==method and
                        row["outcome"] in ("ok","truncated","invalid","upstream_failed"),"wrong frame")
                (primary if base else extra).setdefault(clip,{}).setdefault(method,[]).append(q.find_history.make_scene(row))
        for clip in q.CLIPS:
            require(all([x["t_ms"]for x in primary[clip][k]]==q.CLOCK for k in METHODS),"different clocks")
        totals,pairs=obs.compare(data,METHODS)
        output=scores(primary,extra)
        output["observations.tsv"]=m.table(totals)
        output["observation-pairs.tsv.gz"]=m.table(pairs)
        output["scenes.json.gz"]=q.encode(primary)
    if label is not None:
        for name,content in output.items():
            check_or_save(target/name,content,True)
        print(target)
    else:
        for name in ("summary.tsv","questions.tsv.gz","pairs.tsv.gz","observations.tsv","observation-pairs.tsv.gz"):
            check_or_save(HERE/name,output[name],False)
        import json
        original_answers=[json.loads(line) for group in [*q.SETS,"refine"]
                          for line in q.blobs(DEST/group/"assessments.jsonl.gz").splitlines()]
        reranked=original_order([json.loads(line)for line in output["assessments.jsonl"].splitlines()])
        require(reranked==original_answers,"different ranked evidence")
        data=json.loads(output["extra.json"])
        original=[read(m.view_path(g))for g in (["R2-D","R2-low","R2-cap12","R2-geo"],q.SETS["direct"][1],m.METHODS)]
        by={(r["clip"],r["phase"],r["condition"]):r for group in original for r in group["details"]}
        require(len(data["details"])==len(by)==180 and all(v==by[v["clip"],v["phase"],v["condition"]]
                for v in data["details"]),"different supplemental measurements")
        print("Matched all 14 methods, 26,880 rankings and 180 later-view records including visibility")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest="action",required=True)
    cmd.add_parser("inputs")
    cmd.add_parser("check",help="exercise the repeat scoring path on the three restored runs")
    infer_cmd=cmd.add_parser("run")
    infer_cmd.add_argument("label")
    infer_cmd.add_argument("stages",nargs="+",choices=ORDER)
    cmd.add_parser("score").add_argument("label")
    opt=parser.parse_args()
    if opt.action=="run":
        run(opt.label,opt.stages)
    elif opt.action=="inputs":
        inputs()
    else:
        evaluate(opt.label if opt.action=="score"else None)
