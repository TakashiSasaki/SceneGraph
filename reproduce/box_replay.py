"""Rebuild box indexes from frozen evidence. The default mode only needs files in Git."""
import argparse
from unittest.mock import patch

import box_history as box
import box_orders as orders
from tum_lookup import check,write_or_verify
from pilot_replay import compare,rank


def blocked(*args,**kwargs):
    raise RuntimeError("replay cannot load a model or generate new vectors")


def replay(detector=False,raw=False,original=False,saved_box=False):
    source=box.SOURCE
    name=box.BASELINE.name if detector else box.RUN
    dest=orders.LEX_OLD if detector else box.LEX
    if saved_box:
        check(detector and raw,"use --saved-box only with the raw detector control")
        folder=box.ego.EX/"k2_rank/.local/detector-era-v1/runs"/source
    elif original or detector:
        folder=box.ego.EX/"runs"/source
    else:
        folder=box.prior.FROZEN/source

    def locate(n):
        check(n==source and folder.resolve()==folder,"wrong source folder")
        return folder

    with patch.object(compare.records.staged,"run_path",locate),patch.object(rank,"build",blocked), \
         patch.object(rank.enc,"init_models",blocked):
        cfg,groups,ranked=rank.replay(name,original=raw)
        conditions=2 if detector else 16
        check(cfg["provenance"]["source"]==source and len(groups)==conditions and len(ranked)==20*conditions,
              "unexpected ranking task count")
        print(name,len(ranked)*4,"orders checked",flush=True)
        if raw:
            import compare_k4
            parts,answers,summary=compare.evaluate("box",True) if detector else compare_k4.evaluate("box")
            for key,data in (("indexes",parts),("questions",answers)):
                compare.save_or_check(dest/(key+".jsonl.gz"),compare.records.lines(data),False)
            compare.save_or_check(dest/"summary.json",compare.packed(summary)+b"\n",False)
            check(len(parts)==(8 if detector else 56) and len(answers)==(320 if detector else 2000),
                  "incomplete lexical replay")
            print(source,len(parts),"indexes and",len(answers),"keyword answers checked",flush=True)
            if not detector:
                write_or_verify(box.DEST,{box.PRED:box.export(folder)},False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--detector",action="store_true",help="earlier detector-only control and its own journal")
    p.add_argument("--raw",action="store_true",help="also check detector, VLM, query and vector provenance")
    p.add_argument("--original",action="store_true",help="use the development PC's current recognition folder")
    p.add_argument("--saved-box",action="store_true",help="use the archived D-only stage on the original workstation")
    opts=p.parse_args()
    check(not opts.original or opts.raw and not opts.detector,"--original requires --raw without --detector")
    replay(opts.detector,opts.raw,opts.original,opts.saved_box)
