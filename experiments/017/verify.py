"""Check the portable 017 receipts using only the standard library, without executing archived code."""
import argparse
import base64
import csv
import gzip
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE="11aa2981e1d88035c622c7130c95bafbed791b61"


def check(cond,reason):
    if not cond:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def unpack(path,expected):
    data=gzip.decompress(path.read_bytes())
    check(sha(data)==expected,"wrong digest "+path.name)
    return json.loads(data)


def tables(name):
    with (HERE.parents[1]/"catalog"/(name+".tsv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def packages(out,names):
    expected={r["package"]:r["sha256"] for r in tables("packages") if r["package"] in names}
    check(set(expected)==set(names) and out["archives"]==expected,"release inputs")


def interval(start,end,duration,label):
    elapsed=(datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()
    check(elapsed>=0 and duration>=0 and abs(elapsed-duration)<1,label)


def phase_times(rows,start,end,outer):
    previous=datetime.fromisoformat(outer["started_utc"])
    for r in rows:
        check(previous<=datetime.fromisoformat(r[start]),"phase order")
        interval(r[start],r[end],r["seconds"],"phase duration")
        previous=datetime.fromisoformat(r[end])
    check(previous<=datetime.fromisoformat(outer["finished_utc"]),"phase end")


def verify_assets(folder,out):
    p=(folder/"verified-assets.json").read_bytes()
    mapping=json.loads(p)
    check(sha(p)==out["manifest_sha256"] and set(mapping)==set(out["times"]) and
          sum(v["size"] for v in mapping.values())==out["bytes"]==10816179518 and
          len(mapping)==out["count"]==14 and out["version_exit"]==0 and "13056" in out["version"],
          "assets")
    with (HERE.parent/"analysis/model-files.tsv").open(encoding="utf-8-sig") as f:
        original={r["key"]:r["sha256"] for r in csv.DictReader(f,delimiter="\t")
                  if r["model"] in {"Qwen3-VL 4B","Gemma 4 E4B","Grounding DINO Tiny"}}
    check(len(original)==12 and original=={k:v["sha256"] for k,v in mapping.items()
                                          if not k.startswith("runtime/")},"original model pins")


def verify_devices(folder,terminal,report):
    out=report["outputs"]
    check(terminal["metadata_verified"] or (not terminal["inputs_match"] and
          terminal["inputs_match_without_kernel_versions"]),"uncertain input")
    parent=terminal["input_record"]
    check(Path(parent).name==parent and parent.startswith("sg017-assets-"),"asset reference")
    source=folder.parent/parent
    check(read(source/"submission.json")["stage"]=="assets" and verify(source)=="verified","assets receipt")
    expected={k:r["sha256"] for k,r in read(source/"verified-assets.json").items()}
    expected["linux/llama-server"]=read(source/"result.json")["outputs"]["binary_sha256"]
    pins=(folder/"pins.json").read_bytes()
    check(sha(pins)==out["pins_sha256"] and json.loads(pins)==expected and
          terminal["verified_file_hashes"]==len(expected)==15,"file pins")
    devices=report["device"]
    check(isinstance(devices,list) and len(devices)==2 and all("T4" in n for n in devices),
          "two Tesla T4s")
    check([(s["model"],s["gpu"]) for s in out["servers"]]==[("Q",0),("G",1)] and
          all(0<s["loaded"]<=s["total"] and s["startup"]["seconds"]>=0 for s in out["servers"]),
          "server placement")


def verify_rank(report):
    out=report["outputs"]
    packages(out,{"016-requery-media","k2-videos-tum","k2-detector-tum"})
    check(out["frames"]==1185 and "REPLAY 1185" in out["decode_log"] and
          "raw files checked 53424 of 53424" in "\n".join(out["restoration"]) and
          out["zlib_ng"]["version"]=="2.3.3" and out["decoder"]=="19.1.0","restore")
    phases=out["phases"]
    check([r["number"] for r in phases]==[473,474,475,476],"registered jobs")
    known={int(r["number"]):r for r in tables("queue")}
    for r in phases:
        row=known[r["number"]]
        check(r["command"]==row["command"] and r["exit"]==0,"job "+row["number"])
    phase_times(phases,"started","finished",report)
    idx=out["index"]
    ranks=out["rank"]
    check((idx["images"],idx["partitions"],idx["rows"])==(1185,336,12000) and
          ranks["rows"]==1920 and ranks["tasks"]==ranks["attempts"]>0 and out["encoder_files"]==15 and
          set(out["files"])=={"index.zip","rank.zip","evidence.zip"},"TUM coverage")


def verify_pairs(scores,rows,ref,stats):
    fields=("hit","both","endpoints","reverse","e","normal_empty","missing")
    def selected(data):
        groups=data["selected"]["rows"]
        items={(name,r["id"]):{k:r[k] for k in fields} for name,group in groups.items() for r in group}
        check(len(groups)==36 and all(len(g)==8 for g in groups.values()) and
              len(items)==288,"dev8 evaluations")
        return items
    before,after=selected(ref),selected(scores)
    keys=set()
    for row in rows:
        key=(row["condition"],row["image"])
        check(key not in keys and key in before and key in after and
              row["source"]==before[key] and row["kaggle"]==after[key],"changed score or duplicate")
        keys.add(key)
    check(keys==before.keys()==after.keys() and len(keys)==stats["graphs"]==288,"dev8 coverage")
    check(stats["all_fields_match"]==sum(before[k]==after[k] for k in keys) and
          stats["per_field_match"]=={f:sum(before[k][f]==after[k][f] for k in keys) for f in fields},
          "paired totals")


def verify_gpu(folder,report):
    out=report["outputs"]
    phases=out["stages"]
    check([r["stage"] for r in phases]==["D","Q","G","linksQ","linksG","assemble"] and
          all(r["ok"] for r in phases),"core stages")
    phase_times(phases,"started_utc","finished_utc",report)
    stats=out["evaluation"]
    scores=unpack(folder/"scores.json.gz",stats["scores_sha256"])
    pairs=unpack(folder/"pairs.json.gz",stats["pairs_sha256"])
    ref=read(HERE.parent/"015/measurements/dev8-v1.json")
    check(scores["complete"] and scores["planned_images"]==8 and scores["planned_graphs"]==288 and
          scores["pending_graphs"]==0 and all(scores[k]==ref[k] for k in ("annotation_sha256","aliases_sha256")),
          "evaluation")
    verify_pairs(scores,pairs,ref,stats)
    summary=out["summary"]
    check(summary["first_open"] is None and summary["run_id"]==folder.name and
          summary["attempts"]==summary["attempt_ends"] and out["archive"]["name"]=="dev8.zip",
          "GPU journal")
    check(summary["states"]["finished"]==summary["attempts"] and
          sum(summary["states"].values())==summary["logical_tasks"]==sum(summary["outcomes"].values())
          and summary["outcomes"]=={"ok":summary["logical_tasks"]} and
          set(summary["states"])<={"finished","reused"},"task outcomes")


def verify_trace(trace,raw,out):
    blocks,rows=trace["blocks"],trace["rows"]
    check(len(rows)==out["calls"]==len(raw)==258 and len(blocks)==out["blocks"]==17 and
          dict(Counter(r["outcome"] for r in rows))==out["outcomes"],"trace coverage")
    order=[(-1,"warmup")]+[(i,m) for i in range(8) for m in
                           (("parallel","serial") if i%2 else ("serial","parallel"))]
    check([(b["block"],b["mode"]) for b in blocks]==order,"order changed")
    stop=0.
    for b in blocks:
        mode=b["mode"]
        i=b["block"]
        spans=b["spans"]
        check(b["order"]==("GQ" if i>=0 and (i//2)%2 else "QG") and
              stop<=b["begin_s"]<b["end_s"] and abs(b["end_s"]-b["begin_s"]-b["seconds"])<1e-6 and
              set(spans)==set("QG"),"block time")
        overlap=max(0.,min(s["end_s"] for s in spans.values())-max(s["begin_s"] for s in spans.values()))
        check(abs(overlap-b["overlap_s"])<1e-6 and (overlap>0)==(mode=="parallel"),"overlap")
        stop=b["end_s"]
        for m in "QG":
            subset=[r for r in rows if (r["block"],r["mode"],r["model"])==(i,mode,m)]
            check([r["position"] for r in subset]==([8] if i<0 else list(range(8))),"block requests")
            last=spans[m]["begin_s"]
            check(last>=b["begin_s"] and spans[m]["end_s"]<=stop,"server span")
            for r in subset:
                check(last<=r["begin_s"]<r["end_s"]<=spans[m]["end_s"] and
                      0<r["http_s"]<=r["end_s"]-r["begin_s"]+1e-4,"HTTP timing")
                last=r["end_s"]
    for m in ("serial","parallel","warmup"):
        check(abs(sum(b["seconds"] for b in blocks if b["mode"]==m)-out["timing"][m])<1e-6,"total time")
    seen={}
    attempts=set()
    for r,line in zip(rows,raw,strict=True):
        data=base64.b64decode(line,validate=True)
        check(sha(data)==r["response"],"response SHA")
        if r["outcome"]=="ok":
            v=json.loads(data)
            check(v["choices"][0]["finish_reason"]==r["finish"]=="stop" and v["usage"]==r["usage"]
                  and isinstance(json.loads(v["choices"][0]["message"]["content"])["edges"],list),
                  "response metadata")
        check(r["task"].startswith("link/"+r["model"]+"/P/"+r["image"]+"/"),"pair task")
        key=(r["block"],r["position"])
        check(seen.setdefault(key,(r["payload"],r["image"]))==(r["payload"],r["image"]),"input changed")
        attempts.add((r["model"],r["task"],r["attempt"],r["payload"]))
    check(len(set(seen.values()))==len(seen)==65 and len({v[1] for v in seen.values()})==8 and
          len(attempts)==130,"pair coverage")


def verify_speed(folder,out):
    packages(out,{"dev8-v1-"+k for k in ("raw","records","crops")})
    trace=unpack(folder/"trace.json.gz",out["trace_sha256"])
    responses=(folder/"responses.b64.gz").read_bytes()
    check(sha(responses)==out["responses_sha256"],"raw responses")
    verify_trace(trace,gzip.decompress(responses).splitlines(),out)


def static(data,reference,expected):
    scores={(k,r["id"]):r for k,group in reference["selected"]["rows"].items() for r in group}
    keys=set()
    for row in data:
        key=(row["condition"],row["image"])
        check(key not in keys and key in scores,"unexpected or repeated score")
        keys.add(key)
        for k in ("endpoints","both","hit","reverse","e"):
            check(row[k]==scores[key][k],"score differs "+str((key,k)))
    check(len(keys)==expected and keys==scores.keys(),"coverage")
    return len(keys)


def verify_cpu(folder,output):
    n=0
    for label,expected in [("dev40-v1",1440),("test-v1",2160)]:
        data=gzip.decompress((folder/(label+".json.gz")).read_bytes())
        out=output[label]
        check(sha(data)==out["sha256"] and out["matched"]==expected,"score file")
        ref=read(HERE.parent/"015/measurements"/(label+".json"))
        p=HERE.parents[1]/"reproduce/graphs"/(label+".jsonl.gz")
        check(sha(p.read_bytes())==out["source_sha256"],"wrong graphs")
        n+=static(json.loads(data),ref,expected)
    counts=output["nested"]["counts"]
    check([counts[k] for k in ("n","ok","hits")]==[432,44,0] and
          n+counts["n"]==output["matched"]==4032,"CPU coverage")
    print("  verified static rows",n,"nested report",counts["n"])


def verify(folder):
    s=read(folder/"submission.json")
    env=read(folder/"environment.json")
    check(s["run_id"]==folder.name and s["base"]==BASE,"submission")
    check(datetime.fromisoformat(s["submitted"])<=datetime.fromisoformat(s["accepted"]) and
          s["version"]==1 and s["timeout_seconds"]>0,"invalid receipt")
    attached=s["stage"] in {"gpu","speed","cache"}
    if (folder/"environment-later.json").exists():
        later=read(folder/"environment-later.json")
        check(not env["docker_image"] and later["docker_image"] and
              later==dict(env,docker_image=later["docker_image"]),"runtime metadata")
    if (folder/"early-status.json").exists():
        early=read(folder/"early-status.json")
        check(early["scheduler_status"]=="RUNNING" and early["source_match"] and
              early["settings_match"] and early["accelerator_flags_match"],"early status")
        interval(s["accepted"],early["observed_at"],early["seconds_since_acknowledgement"],"early clock")
    check(s["attached_notebooks"]==int(attached) and env["enable_gpu"]==attached and
          not env["enable_tpu"] and s["machine_shape"]==("NvidiaTeslaT4" if attached else "None"),
          "accelerator request")
    check(env["is_private"] and s["private"] and env["machine_shape"]==s["machine_shape"] and
          env["enable_internet"]==s["enable_internet"],"environment")
    buf=gzip.decompress((folder/"worker.py.gz").read_bytes())
    check(sha(buf)==s["code_sha256"] and len(buf)==s["code_bytes"],"source hash")
    if not (folder/"terminal.json").is_file():
        check(not (folder/"result.json").exists(),"result without status")
        return "submitted"
    terminal=read(folder/"terminal.json")
    check(terminal["source_match"] and terminal["settings_match"] and terminal["accelerator_flags_match"],
          "Kaggle settings")
    if not terminal["verified"]:
        check(not (folder/"result.json").exists(),"unverified result")
        if terminal.get("failure_verified"):
            b=(folder/"failure.json").read_bytes()
            failed=json.loads(b)
            check(not failed["success"] and failed["run_id"]==folder.name and
                  failed["base"]==BASE and sha(b)==terminal["sha256"] and len(b)==terminal["bytes"],
                  "wrong failure record")
            return "failed (record verified)"
        return "unverified"
    raw=(folder/"result.json").read_bytes()
    check(terminal["scheduler_status"]=="COMPLETE" and sha(raw)==terminal["sha256"]
          and len(raw)==terminal["bytes"],"result hash")
    report=json.loads(raw)
    check(report["run_id"]==folder.name and report["base"]==BASE and report["success"]
          and report["machine_shape"]==s["machine_shape"],"report")
    interval(report["started_utc"],report["finished_utc"],report["elapsed_s"],"runtime")
    check(datetime.fromisoformat(terminal["observed_at"])>=datetime.fromisoformat(report["finished_utc"]),
          "result before completion")
    out=report["outputs"]
    if attached:
        verify_devices(folder,terminal,report)
    else:
        check(report["device"]=="cpu" and terminal["metadata_verified"] and not env["enable_gpu"],"CPU")
    if s["stage"]=="cpu":
        verify_cpu(folder,out)
    elif s["stage"]=="assets":
        verify_assets(folder,out)
    elif s["stage"]=="gpu":
        verify_gpu(folder,report)
    elif s["stage"]=="rank":
        verify_rank(report)
    elif s["stage"] in ("speed","cache"):
        verify_speed(folder,out)
        if s["stage"]=="cache":
            cache=out["cache"]
            files=read(folder.parent/terminal["input_record"]/"verified-assets.json")
            check({k:r["bytes"] for k,r in cache["files"].items()}==
                  {k:r["size"] for k,r in files.items() if k.endswith(".gguf")} and
                  sum(r["bytes"] for r in cache["files"].values())==cache["required"]==9301006176,
                  "local model staging")
    else:
        raise ValueError("missing stage verification")
    return "verified"


def replay_counts(report,rows,archive):
    """Check internal consistency without requiring the same PC floating-point behavior."""
    totals=report["totals"]
    nonempty=sum(r["regions"]>0 for r in rows)
    check(report["archive_sha256"]==archive and totals["queries"]==len(rows)
          and totals["candidates"]==sum(r["regions"] for r in rows)
          and totals["nonempty"]==nonempty,"ranking replay reference")
    for m in ("e5","siglip"):
        check(0<=report["max_abs_difference"][m]<=report["absolute_tolerance"]==1e-6
              and 0<=totals[m+"_exact_values"]<=totals["candidates"],"ranking score tolerance")
    for m in ("e5","siglip","fusion"):
        a=report["matching_top"][m]
        full=totals[m+"_order"]-(len(rows)-nonempty)
        check(nonempty==a["nonempty"] and 0<=full<=a["top3_order"]<=a["top1"]<=a["top1_frame"]<=nonempty
              and a["top3_order"]<=a["top3_set"]<=nonempty and full<=a["top5_set"]<=nonempty,
              "top agreement")
        for field,metric in [("first_changes","top1"),("top5_set_changes","top5_set")]:
            changes=[c for c in report[field] if c["method"]==m]
            valid={(r["condition"],r["level"],r["query_id"]) for r in rows}
            keys={(c["condition"],c["level"],c["query"]) for c in changes}
            check(len(keys)==len(changes)==nonempty-a[metric] and keys<=valid,"changed candidates")


def verify_analysis(folder,stage):
    """Cross-check the compact files. Original archives are an additional, independent check."""
    if stage=="rank":
        from inspect_tum import summarize,questions,tables as review_tables
        def data(name):
            raw=gzip.decompress((folder/(name+".jsonl.gz")).read_bytes())
            return [json.loads(line) for line in raw.splitlines()]
        a,b=data("index"),data("ranks")
        q=questions()
        for rows,fields,n in [(a,("query_id","sample","condition","level"),12000),
                              (b,("query_id","condition","level"),1920)]:
            check(len(rows)==len({tuple(r[k] for k in fields) for r in rows})==n and
                  {r["query_id"] for r in rows}==q.keys(),"question keys")
        out=read(folder/"result.json")["outputs"]
        summary=read(folder/"summary.json")
        check(all(summary[k]==v for k,v in summarize(a,b).items()) and
              summary["encoder"]["batches"]==out["rank"]["tasks"],"TUM statistics")
        for name,data in review_tables(a,b).items():
            check((folder/name).read_bytes()==data,"TUM table "+name)
        for suffix,version in (("213","2.1.3"),("254","2.5.4")):
            report=read(folder/("replay-numpy"+suffix+".json"))
            check(report["runtime"]["numpy"]==version,"replay environment")
            replay_counts(report,b,out["files"]["rank.zip"]["sha256"])
        check(all(r["last_seen_ms"] is None or r["last_seen_ms"]<=q[r["query_id"]]["at_ms"] for r in a),
              "future frame in index")
        for r in b:
            check(all(t["t_ms"] is None or t["t_ms"]<=q[r["query_id"]]["at_ms"] for t in r["top"].values()),
                  "future frame in ranking")
        print("  verified compact TUM records",len(a),len(b))
    if stage=="gpu":
        from compare_dev8 import pairing,speed,graphs,review_rows
        totals=read(folder/"timing.json")
        rows=json.loads(gzip.decompress((folder/"calls.json.gz").read_bytes()))
        scores=json.loads(gzip.decompress((folder/"pairs.json.gz").read_bytes()))
        paired=pairing(rows["pc"],rows["kaggle"])
        stats,cases=graphs(rows["pc"],rows["kaggle"],scores)
        check(paired==rows["pairs"] and speed(paired)==totals["matched"] and
              stats==totals["graphs"] and cases==rows["graphs"],"derived GPU figures")
        check(review_rows(folder,cases)==(folder/"graphs.tsv").read_bytes(),"review table differs")
        for side in ("pc","kaggle"):
            check(Counter(r["stage"] for r in rows[side])=={s:t["attempts"] for s,t in totals[side].items()},
                  "stage attempts")
            for name,stage in totals[side].items():
                attempts=[r for r in rows[side] if r["stage"]==name]
                check(stage["outcomes"]==dict(Counter(r["outcome"] for r in attempts)) and
                      stage["attempt_s"]==sum(r["seconds"] for r in attempts) and
                      stage["http_s"]==sum(r["http_s"] for r in attempts if r["http_s"] is not None),
                      "stage outcomes and durations")
        check(len(rows["kaggle"])==read(folder/"result.json")["outputs"]["summary"]["attempts"],
              "GPU journal count")
        print("  verified graph pairs",len(cases),"unique matched HTTP requests",len(paired))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--complete",action="store_true",help="require a verified result for each study stage")
    args=p.parse_args()
    stages=set()
    for folder in sorted((HERE/"records").glob("sg017-*")):
        status=verify(folder)
        print(folder.name,status)
        if status=="verified":
            stage=read(folder/"submission.json")["stage"]
            stages.add(stage)
            if args.complete:
                verify_analysis(folder,stage)
    check("cpu" in stages,"no CPU reference")
    if args.complete:
        check(stages=={"cpu","assets","gpu","rank","speed","cache"},"missing verified results")
        from compare_loading import compare
        check(read(HERE/"records/loading.json")==compare(),"speed comparison")
        print("  both T4 crossover trials and timings verified")


if __name__=="__main__":
    main()
