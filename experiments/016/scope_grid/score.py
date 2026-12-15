"""Audit all saved calls. Compare the 72 paired conditions on the same six images."""
import argparse
from collections import Counter
from functools import lru_cache
import gzip
from pathlib import Path
import sys
from design import HERE,EXP,REG,TRIALS,FRAME_IDS,BY_ID,Trial,s,tsv,require
from grid import register,publish
from project import verify_source,derive

sys.path.insert(0,str(EXP/"stage_audit"))
import replay
sys.path.insert(0,str(EXP/"still_storage"))
import metric
import reference as ref

REPORTS = HERE/"reports"


def compressed(records):
    return gzip.compress(b"".join(s.packed(r)+b"\n" for r in records),compresslevel=9,mtime=0)


def projected(arc,t):
    parent = verify_source(t)
    j = replay.Ledger(arc)
    for row in arc.cfg["sources"]:
        j.frame = replay.Replay(j,arc.cfg,row,arc.raw(row["id"]))
        derive(j.frame,parent)
    for row in arc.cfg["sources"]:
        j.frame = replay.Replay(j,arc.cfg,row,arc.raw(row["id"]))
        j.frame.verify()
    require(j.done==set(j.tasks)==set(arc.tasks),"not fully replayed "+arc.name)
    parent.check_pin()
    arc.check_pin()
    return j.events


@lru_cache(maxsize=1)
def references():
    frames,specs = ref.catalog()
    result = {}
    for i in FRAME_IDS:
        sample = ref.sample(frames[i],specs[i],verify_exr=True)
        visible = {k:n.copy() for k,n in sample["objects"].items() if n["pixels"]}
        for n in visible.values():
            n["box_basis"] = "mask"
            if n["parent"] not in visible:
                n.update(parent=None,relation=None)
        result[i] = dict(id=i,medium="synthetic",scene="nested",nodes=visible,complete=True,
                         words=[],sha256=sample["source"]["sha256"])
    return result


def inspect(arc,t):
    status = s.read(arc.folder/"record_status.json")
    expected = {c+"/"+i for c in arc.cfg["conditions"] for i in FRAME_IDS}
    require(status["pending_records"]==0 and status["exported_records"]==status["planned_records"]==len(expected)
            and set(arc.pred)==expected and Counter(r["outcome"] for r in arc.pred.values())==status["outcomes"],
            "missing final records "+t.name)
    stages = ("project","verify") if t.threshold==30 else ("propose","D","verify")
    checks = list(s.stream_rows(arc.folder/"checks.jsonl"))
    for stage in stages:
        require([e["event"] for e in checks if e["stage"]==stage][-1:]==["end"],"unfinished "+stage)
    events = replay.replay(arc) if t.threshold==20 else projected(arc,t)
    results = []
    for mode,c in zip(t.modes,t.conditions,strict=True):
        for i in FRAME_IDS:
            tid = c+"/"+i
            row = arc.row(tid)
            require(row["sha256"]==references()[i]["sha256"],"wrong frame")
            out = arc.evidence(tid)[1]
            pool = arc.evidence(mode[:2]+"-pool/"+i)[1]
            require(out["observed_candidates"]==len(pool["nodes"]),"pool mismatch")
            assessment = metric.score(row,references()[i],[])
            counts = assessment["counts"]
            counts.update(pooled=len(pool["nodes"]),pre_merge=pool["pre_merge"],
                          incomplete=len(out.get("incomplete",[])),attempted_nodes=len(out.get("nodes",[])))
            results.append(dict(**t.parameters(),mode=mode,**assessment))
    return results,events


def run(t,configs,save):
    arc = replay.Archive(t.folder)
    require(arc.cfg==configs[t.name],"changed registration")
    rows,events = inspect(arc,t)
    directory = REPORTS/t.name
    files = {"results.jsonl.gz":compressed(rows),"events.jsonl.gz":compressed(events)}
    meta = dict(run=t.name,pin=arc.pin,config=arc.fp,verified=True,records=len(rows),tasks=len(events),
                events=Counter(x["outcome"] for x in events),outputs=Counter(r["status"] for r in rows),
                stages=Counter(x["stage"] for x in events),seconds=sum(x["seconds"] or 0 for x in events),
                hashes={k:s.digest(v) for k,v in files.items()})
    files["receipt.json"] = s.packed(meta)+b"\n"
    arc.check_pin()
    for name,data in files.items():
        publish(directory/name,data,save)
    print(t.name,len(rows),len(events),meta["outputs"],flush=True)
    return rows


def contrasts(rows):
    lookup = {(r["model"],r["tiles"],r["max_depth"],r["box"],r["mode"],r["id"]):r for r in rows}
    require(len(lookup)==len(rows)==432,"missing cell")
    result = []
    for key,r in lookup.items():
        m,t,d,b,mode,i = key
        settings = []
        if d>0:
            settings.append(("depth",m,t,d-1,b,mode))
        if t:
            settings.append(("tiles",m,0,d,b,mode))
        if b=="0.30":
            settings.append(("threshold",m,t,d,"0.20",mode))
        if mode.endswith("local"):
            settings.append(("local",m,t,d,b,mode.replace("local","global")))
        if mode.startswith("r5-") and b=="0.20":
            settings.append(("R5",m,t,d,b,mode.replace("r5-","r1-")))
        if m=="G":
            settings.append(("model", "Q",t,d,b,mode))
        for axis,*prior in settings:
            a = lookup[(*prior,i)]
            delta = dict(axis=axis,id=i,base=a["run_id"],original=a["condition"],other=r["run_id"],
                         condition=r["condition"],from_status=a["status"],to_status=r["status"])
            for k in ("pooled","pre_merge","nodes","duplicate_boxes","other_parent","incomplete","multiple"):
                delta[k+"_delta"] = r["counts"][k]-a["counts"][k]
            for k in ("matched","typed","hit"):
                x,y = [{o["id"] for o in item["objects"] if o.get(k)} for item in (a,r)]
                delta[k+"_gain"] = len(y-x)
                delta[k+"_loss"] = len(x-y)
                delta[k+"_gained"] = ",".join(sorted(y-x)) or "-"
                delta[k+"_lost"] = ",".join(sorted(x-y)) or "-"
            result.append(delta)
    return result


def summary(rows):
    records = []
    for t in TRIALS:
        for mode,c in zip(t.modes,t.conditions,strict=True):
            cells = [r for r in rows if r["run_id"]==t.name and r["condition"]==c]
            require(len(cells)==6,"incomplete cell "+c)
            total = Counter()
            for x in cells:
                total.update(x["counts"])
            counts = {k:total[k] for k in ("ok","nodes","pooled","pre_merge","ref","box","typed","edges",
                     "refs_typed","hits","other_parent","multiple","duplicate_boxes","incomplete","attempted_nodes")}
            counts["position_matches"] = counts.pop("box")
            records.append(dict(**t.parameters(),mode=mode,condition=c,**counts))
    return records


def finish(rows,save):
    summary_rows = summary(rows)
    pairs = contrasts(rows)
    lines = ["# 入れ子1配置、6視点・時点での処理範囲の影響","",
        "[全72条件](summary.tsv) ・ [同一画像の獲得と喪失](contrasts.tsv)","",
        "モデル、タイル、深さ、しきい値、最終判定範囲のうち1因子だけを切り替えた対を集計。"
        "同じ6枚を繰り返しており、各行を独立標本としていない。R5は自由語からの再検出と判定方式がR1と異なる。"
        "未完の画像も分母に残し、部分結果は別列。","","|変更|画像対|種類まで合う物体の増・減|関係の増・減|",
        "|---|---:|---:|---:|"]
    for axis in ("tiles","depth","threshold","local","R5","model"):
        xs = [x for x in pairs if x["axis"]==axis]
        def count(k):
            return sum(x[k] for x in xs)
        lines.append(f"|{axis}|{len(xs)}|+{count('typed_gain')} / −{count('typed_loss')}|"
                     f"+{count('hit_gain')} / −{count('hit_loss')}|")
    for f,b in (("summary.tsv",tsv(summary_rows)),("contrasts.tsv",tsv(pairs)),
                ("REPORT.md",("\n".join(lines)+"\n").encode())):
        publish(REPORTS/f,b,save)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",choices=["all",*BY_ID])
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    configs = register()
    if args.run!="all":
        run(BY_ID[args.run],configs,args.save)
    else:
        rows = [r for t in TRIALS for r in run(t,configs,False)]
        finish(rows,args.save)


if __name__=="__main__":
    main()
