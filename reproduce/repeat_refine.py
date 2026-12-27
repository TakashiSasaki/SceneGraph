"""Repeat the public still refinement experiment with the pinned 38 images under a fresh label."""
import argparse
from itertools import combinations

import still_refine as m
import repeat_still38 as base
from tum_lookup import check,tsv,write_or_verify

STAGES=("D","Q","G","verifyQ","verifyG")


def schedule(label,stages):
    run=base.labels(label)["base"]
    check(stages and tuple(stages)==tuple(x for x in STAGES if x in stages),"duplicate or out-of-order stages")
    check(len(stages)==1 or "D"not in stages,"run D separately")
    return argparse.Namespace(run=run,dataset="public",selection="all",stages=list(stages))


def run(label,stages):
    args=schedule(label,stages)
    import infer
    import torch
    check(torch.cuda.is_available(),"inference requires CUDA")
    infer.portable()
    base.inputs()
    m.model.run(args)


def score(label=None):
    if label is None:
        data=m.inputs()+list(m.s.rows(m.DEST/m.PRED))
        idx=m.validated(data)
        dest=m.DEST/"full"
        save=False
    else:
        folder=base.DIR/base.labels(label)["base"]
        m.export(folder)
        data=list(m.s.rows(folder/"predictions.jsonl"))
        idx=m.validated(data,folder.name)
        dest=m.s.ROOT/".local/refine-repeats"/label
        check(dest.resolve()==dest and dest.is_relative_to(m.s.ROOT),"redirected output")
        save=True
    methods=[k for k in m.TOTAL if not k.startswith("R0")]
    frames,detail=m.flow(idx,m.s.photos())
    # The original ten/eight-condition pilot is a reference group, not an extra repetition.
    gold=m.s.read(m.s.GOLD)
    table=m.s.compute(data,m.TOTAL,gold,list(combinations(methods,2)),compare_release=False)
    table.update({"stages.tsv":tsv(list(m.rollup(frames))),"flow.tsv":tsv(frames),
                  "candidates.tsv.gz":m.candidate_rows(detail),"paired-inputs.tsv":tsv(list(m.duplicated(idx,m.s.photos())))})
    groups={k:m.s.matching(k,idx,m.s.photos(),gold["boxes"],m.s.questions(),gold["absent"],compare_release=False)
            for k in methods}
    table.update(m.parent_tables(idx,groups,(m.s.photos(),gold["boxes"],m.s.questions(),gold["absent"])))
    losses=list(m.explain(idx,gold,[r for k in m.NEW for r in groups[k][3]]))
    table.update({"losses.tsv.gz":tsv(losses),"reasons.tsv":tsv(list(m.reasons(losses))),
                  "phases.tsv":tsv(list(m.portions(groups,idx))),"probe-changes.tsv":tsv(list(m.probe_changes(groups)))})
    if label is None:
        for item in ("flow.tsv","candidates.tsv.gz","paired-inputs.tsv","stages.tsv","reasons.tsv","losses.tsv.gz","probe-changes.tsv",
                     "parent-diffs.tsv","parent-cases.tsv","parent-queries.tsv"):
            write_or_verify(m.DEST,{item:table[item]},False)
        return table
    write_or_verify(dest,table,save)
    return table


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="action",required=True)
    sub.add_parser("inputs")
    sub.add_parser("check")
    q=sub.add_parser("score")
    q.add_argument("label")
    v=sub.add_parser("run")
    v.add_argument("label")
    v.add_argument("stages",nargs="+",choices=STAGES)
    args=cli.parse_args()
    if args.action=="inputs":
        base.inputs()
        check(len(m.TOTAL)==16 and len(m.NEW)==8,"changed refinement")
        print("16 methods on 38 photos, including 8 verification conditions")
    elif args.action=="run":
        run(args.label,args.stages)
    else:
        tables=score(args.label if args.action=="score" else None)
        print(tables["methods.tsv"].decode())
