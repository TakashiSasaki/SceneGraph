"""Replay the original staged scorer in any checkout. Never launch inference or OCR."""
import argparse
import sys
from unittest.mock import patch

from audit_replay import EXP, HISTORIC_SERVER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",choices=("render","tum"))
    parser.add_argument("--controls",action="store_true",help="check just the baseline evidence")
    opt = parser.parse_args()
    sys.path.insert(0,str(EXP/"016/stage_audit"))
    import collect_stage as original
    # The verifier compares the first token of an archived command to an absolute
    # Windows path. Match its original value even in an unrelated working directory.
    with patch.object(original.s.v,"BINARY",HISTORIC_SERVER):
        original.run(opt.dataset,save=False,controls=opt.controls)


if __name__=="__main__":
    main()
