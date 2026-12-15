"""Replay without altering a snapshot. Associations are tuples in memory and JSON arrays on disk."""
import argparse
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import temporal_probe as probe

def verify(path,data):
    if path.read_bytes()!=probe.packed(data)+b"\n":
        raise ValueError("original bytes differ "+str(path))
    return path.name

def main(stem,full):
    checked={}
    def check(path,data):
        name=verify(path,data)
        if name in checked:
            raise ValueError("duplicate verification")
        checked[name]=probe.sha(path)
    with patch.object(probe,"preserve",check):
        probe.main(stem,full)
    if len(checked)!=(17 if full else 11):
        raise ValueError("wrong number of files")
    print("Verified identical bytes:",len(checked),probe.digest(checked))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    main(a.run,a.full)
