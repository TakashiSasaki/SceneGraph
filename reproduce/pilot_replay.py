"""Reconstruct the eight-frame EgoViz lexical indexes and CPU rankings from authenticated records."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import sys
from unittest.mock import patch

import ego_lookup as e

SNAPSHOTS=e.EX.parents[1]/".local/recognition-016/runs"
sys.path[:0]=[str(e.EX/"index_compare"),str(e.EX/"k2_rank")]
import compare
import run_rank as rank


def replay(original=False):
    def locate(name):
        e.check(name==e.SOURCE,"different run "+name)
        return SNAPSHOTS/name
    with nullcontext() if original else patch.object(compare.records.staged,"run_path",locate):
        indexes,answers,summary=compare.evaluate("ego",False)
        for name,data in (("indexes",indexes),("questions",answers)):
            compare.save_or_check(e.LEX/(name+".jsonl.gz"),compare.records.lines(data),False)
        compare.save_or_check(e.LEX/"summary.json",compare.packed(summary)+b"\n",False)
        config,groups,ranked=rank.replay(e.NEW.name,original=True)
    e.check(config["provenance"]["source"]==e.SOURCE and len(indexes)==112 and len(answers)==4000
            and len(groups)==128 and len(ranked)==2560,"pilot size")
    print(e.SOURCE,len(answers),"lexical rows,",len(ranked),"rank rows,",len(ranked)*4,"orders")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original",action="store_true",help="use local production journals")
    replay(p.parse_args().original)
