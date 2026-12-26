"""Replay the original staged scorer in any checkout. Never launch inference or OCR."""
import argparse
import sys
from unittest.mock import patch

from audit_replay import EXP, HISTORIC_SERVER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",choices=("render","tum"))
    parser.add_argument("--controls",action="store_true",help="check just the baseline evidence")
    parser.add_argument("--lookup", choices=("Q","G","both"), help="TUM pilot search with saved encodings")
    opt = parser.parse_args()
    if opt.lookup:
        if opt.dataset!="tum" or opt.controls:
            parser.error("--lookup requires tum without --controls")
        sys.path.insert(0,str(EXP/"016/stage_lookup"))
        import lookup
        with patch.object(lookup.s.v,"BINARY",HISTORIC_SERVER):
            for m in ("QG" if opt.lookup=="both" else opt.lookup):
                lookup.execute("tum-staged-"+m+"-v2",False)
            # Check the original comparison group from its saved candidate sets and vectors.
            cfg,_,rows=lookup.rank.replay("tum-v1")
            if len(rows)!=2880 or cfg["ground_truth"] or cfg["provenance"]["complete_set"]:
                raise ValueError("wrong TUM comparison group")
            print("previous pilot",len(rows),"ranking inputs")
        return
    sys.path.insert(0,str(EXP/"016/stage_audit"))
    import collect_stage as original
    # The verifier compares the first token of an archived command to an absolute
    # Windows path. Match its original value even in an unrelated working directory.
    with patch.object(original.s.v,"BINARY",HISTORIC_SERVER):
        original.run(opt.dataset,save=False,controls=opt.controls)


if __name__=="__main__":
    main()
