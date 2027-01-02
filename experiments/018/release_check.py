"""Re-check one published ZIP in temporary storage. Does not restore images or update results."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import re
import shutil
import tempfile

import archives
import local_archive
import one_archive
import local_rank_evidence as ranks
import stage_archive
from capture import PREPARED, RECORDS, WORK, read, require


@contextmanager
def downloaded(tag,meta,reserve_mib=0):
    require(re.fullmatch(r"evidence-(?:018|021)-[a-z0-9-]+",tag),"tag")
    name=meta["name"]
    require(re.fullmatch(r"[a-zA-Z0-9_-]+\.zip",name) and
            re.fullmatch("[0-9a-f]{64}",meta["sha256"]),"unsafe archive metadata")
    size=meta["bytes"]
    require(type(size) is int and size>0 and type(reserve_mib) is int and reserve_mib>=0,"size")
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="verify-release-") as tmp:
        cache=Path(tmp).resolve()
        require(cache.parent==WORK.resolve() and not list(cache.iterdir()),"fresh directory")
        require(shutil.disk_usage(cache).free>size+4096+reserve_mib*2**20,"not enough temporary space")
        path=cache/name
        archives.fetch(f"{archives.RELEASES}/{tag}/{name}",path,size,meta["sha256"],False)
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==size and
                archives.file_sha(path)==meta["sha256"],"download verification")
        yield cache


def check(number,run=None,reserve_mib=0):
    if run:
        tag=archives.tag(run)
        folder=RECORDS/run
        require(all((folder/key).is_file() for key in ["pins.json",f"stage-{number:04d}.json",
                f"archive-{number:04d}.json",f"calls-{number:04d}.tsv.gz",f"graphs-{number:04d}.jsonl.gz",
                f"context-{number:04d}.json"]),"missing published stage records")
        _,job,_=stage_archive.pin(run,number)
        with downloaded(tag,job["archive"],reserve_mib) as cache:
            stage_archive.process(run,number,cache=cache,offline=True)
    elif number in one_archive.index():
        ident = f"pc-one-{number}"
        meta = read(RECORDS / ident / "receipt.json")
        require(meta["number"] == number, "wrong direct receipt")
        with downloaded("evidence-018-" + ident, meta["archive"], reserve_mib) as cache:
            one_archive.record(number, cache=cache, offline=True)
    elif number in ranks.RUNS:
        done={n for n,*_ in ranks.collect(ranks.script_jobs())}
        require({number,number+1}<=done,"missing completed CPU rank jobs")
        meta=read(RECORDS/f"pc-{number}"/"receipt.json")
        with downloaded(f"evidence-018-pc-{number}",meta["archive"],reserve_mib) as cache:
            count=ranks.verify_zip(cache/meta["archive"]["name"],meta["ranking"])
            require(count==meta["archive"]["files"],"wrong rank file count")
            print("verified",number,count,meta["archive"]["sha256"])
    else:
        require(number in local_archive.PLANS,"specify a staged run or a PC local comparison number")
        meta=read(RECORDS/f"pc-{number}"/"closed/receipt.json")
        require(meta["number"]==number and meta["run"]==PREPARED[number-1]
                and meta["archive"]["name"]==meta["run"]+".zip","PC receipt")
        with downloaded(f"evidence-018-pc-{number}",meta["archive"],reserve_mib) as cache:
            local_archive.record(number,cache,offline=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number",type=int)
    parser.add_argument("--run",help="staged batch ID, omit for a closed PC job")
    parser.add_argument("--reserve-mib",type=int,default=0,help="additional free space for unrelated work")
    args=parser.parse_args()
    check(args.number,args.run,args.reserve_mib)
