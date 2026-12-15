r"""DINO単独時点のEgoViz 8枚・箱60枚を退避し、VLM追記後も照合する。

PowerShell from the project root
  & .\.local\sgg-env\Scripts\python.exe -B -X utf8 experiments/016/k2_rank/archive_detector.py save
  & .\.local\sgg-env\Scripts\python.exe -B -X utf8 experiments/016/k2_rank/archive_detector.py verify

save は .local/detector-era-v1/ に当時の2台帳と全要求・応答・配列を独立保存する。
保存後は同名再実行で退避済みのハッシュを調べる。元の2台帳が更新された後は、
退避済みファイルを残したまま verify を使う。Gitには台帳や画像を含めない。
verify は元の2台帳を開かず、当時の全予測と4件の検索結果を --original 相当で調べる。
元の入力画像、別台帳 box-gap-v1、CPUの符号化台帳、当時のコードは別途必要。
モデルの起動は行わない。
"""
import argparse
from contextlib import contextmanager
from unittest.mock import patch

from sources import LOCAL,EXP,enc,read,sha,require,digest,stream_rows
from records import Archive,FILES,staged
from run_rank import REPORTS,frozen,replay
import cut_rank

DEST=LOCAL/"detector-era-v1"
RUNS={"ego-pilot-v1":"ego-v1","box-k2-v1":"box-v1"}
REPORT_NAMES=("ego-v1","box-v1","prefix-v1","causal-v1")
EXTRA=("checks.jsonl","conditions.jsonl","gpu.jsonl","model.jsonl","sources.jsonl","summary.json")


def expected():
    pins={}
    for report in REPORT_NAMES:
        base=REPORTS/report
        receipt=read(base/"receipt.json")
        require(sha(base/"registry.json")==receipt["files"]["registry.json"],"changed registry "+report)
        cfg=read(base/"registry.json")
        require(digest(cfg)==receipt["config_sha256"],"bad registry digest")
        for run,pin in cfg["provenance"]["source_pins"].items():
            if run in RUNS:
                require(set(pin)==set(FILES) and pins.setdefault(run,pin)==pin,"inconsistent parent pins")
    require(pins.keys()==RUNS.keys(),"missing parent pins")
    return pins


def raw_entries(folder):
    seen={}
    for a in stream_rows(folder/"artifacts.jsonl"):
        aid=a["attempt_id"]
        relative=a["path"]
        path=(folder/relative).resolve()
        require(path.parent==folder/"raw"/aid[:2]/aid and path.is_relative_to(folder/"raw")
                and path.relative_to(folder).as_posix()==relative
                and digest([aid,relative])==a["artifact_id"] and relative not in seen,"unsafe/duplicate artifact")
        seen[relative]=a["sha256"]
    require(seen,"no artifacts")
    return seen


def inventory(folder,pin):
    require({k:sha(folder/k) for k in FILES}==pin,"wrong D snapshot "+folder.name)
    files=FILES+EXTRA+(("trajectory.json",) if folder.name=="box-k2-v1" else ())
    entries={k:sha(folder/k) for k in files}
    artifacts=raw_entries(folder)
    for rel,value in artifacts.items():
        require(sha(folder/rel)==value,"artifact mismatch "+rel)
    return dict(files=entries,artifacts=len(artifacts),artifact_index=digest(artifacts),
                raw_bytes=sum((folder/k).stat().st_size for k in artifacts))


def save():
    pins=expected()
    with enc.lock(DEST/"archive.lock"):
        receipt=DEST/"snapshot.json"
        if receipt.exists():
            validate()
            return
        saved={}
        for name,pin in pins.items():
            src=EXP/"runs"/name
            out=DEST/"runs"/name
            before=inventory(src,pin)
            for rel,value in {**before["files"],**raw_entries(src)}.items():
                data=(src/rel).read_bytes()
                require(digest(data)==value,"source changed during copy "+rel)
                frozen(out/rel,data)
            require(inventory(out,pin)==before and inventory(src,pin)==before,"source changed during capture")
            saved[name]=before
            print("frozen",name,before["artifacts"],before["raw_bytes"],flush=True)
        frozen(receipt,dict(utc=enc.utc(),runs=saved))
    validate()


def validate():
    snap=read(DEST/"snapshot.json")
    require(snap["runs"].keys()==RUNS.keys(),"wrong source list")
    for name,pin in expected().items():
        copy=DEST/"runs"/name
        require(inventory(copy,pin)==snap["runs"][name],"changed archive "+name)
        data=Archive(copy)
        checked=0
        for t in data.tasks.values():
            if t["state"] in ("finished","reused"):
                data.evidence(t["task_id"])
                checked+=1
        for tid in data.pred:
            data.row(tid)
        data.check_pin()
        print("checked",name,checked,"selected responses",len(data.pred),"predictions",flush=True)


@contextmanager
def use_snapshot():
    # Recognition reads only through staged.run_path. Redirect those lookups for this process.
    original=staged.run_path
    def archived(name):
        if name in RUNS:
            return DEST/"runs"/name
        require(name=="box-gap-v1","unexpected parent "+name)
        return original(name)
    with patch.object(staged,"run_path",archived):
        yield


def verify():
    validate()
    with use_snapshot():
        for name in REPORT_NAMES:
            if name=="causal-v1":
                cut_rank.verify(name)
            else:
                _,parts,rows=replay(name,original=True)
                print("verified",name,len(parts),len(rows),flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("mode",choices=["save","verify"])
    if cli.parse_args().mode=="save":
        save()
    else:
        verify()
