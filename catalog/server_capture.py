"""Check archived llama.cpp lifetimes and sampled GPU use, without extracting any files."""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from journal_check import SRC, blob, check, digest, source

MODELS = {"Q":"Qwen3VL-4B-Instruct-Q4_K_M.gguf", "G":"gemma-4-E4B-it-Q4_K_M.gguf"}
FILES = ("start.json", "ready.json", "stop.json")


def stamp(t):
    v = datetime.fromisoformat(t)
    check(v.tzinfo is not None and not v.utcoffset(), "timestamps must use UTC")
    return v


def sources(directory, full=False):
    """Use each ZIP central directory once. Pin both the index and every interesting member."""
    kept = {}
    for spec in source("archive_indices"):
        name = spec["package"]
        path = directory / (name+".zip")
        if full:
            with path.open("rb") as f:
                check(hashlib.file_digest(f,"sha256").hexdigest() == spec["archive_sha256"], name)
        with ZipFile(path) as z:
            index = z.read("index.json")
            check(digest(index) == spec["index_sha256"], "unexpected index "+name)
            for k, h, n in json.loads(index):
                if not (k.endswith("/gpu.jsonl") or ("/servers/" in k and k.endswith(FILES))):
                    continue
                if k in kept:
                    check(kept[k][:2] == (h,n), "conflicting log "+k)
                    continue
                b = z.read("sha256/"+h)
                check(len(b) == n and digest(b) == h, "invalid member "+k)
                kept[k] = (h,n,name,b)
    return kept


def sample_rows(raw, run):
    check(not raw or raw.endswith(b"\n"),"incomplete samples")
    prev = None
    seq = []
    for line in raw.splitlines():
        v = json.loads(line)
        t = stamp(v["utc"])
        check(v["run_id"] == run and v["fields"] == ["MiB","percent","C"]
              and v["stage"] and (prev is None or prev < t), "wrong or unordered GPU sample")
        mem, percent, temp = map(int,v["values"].split(","))
        check(mem >= 0 and 0 <= percent <= 100 and 0 <= temp <= 130, "invalid GPU reading")
        seq.append((t, v["stage"], mem, percent, temp))
        prev = t
    return seq


def samples(seq, ready, stop):
    """Associate by directory and UTC interval. No extrapolation from point samples."""
    inside = [(i,*x) for i,x in enumerate(seq,1) if ready <= x[0] <= stop]
    keys = "first_line last_line first_utc last_utc max_gap_us sum_gpu zero_gpu high_gpu peak_mib peak_c min_c".split()
    if not inside:
        return dict(stage="-",samples=0,**{key:"-" for key in keys})
    stage = {x[2] for x in inside}
    bounds = [ready] + [x[1] for x in inside] + [stop]
    gap = max(round((b-a).total_seconds()*1e6) for a,b in zip(bounds,bounds[1:]))
    return dict(stage="|".join(sorted(stage)), samples=len(inside),
                first_line=inside[0][0],last_line=inside[-1][0],
                first_utc=inside[0][1].isoformat(),last_utc=inside[-1][1].isoformat(),
                max_gap_us=gap, sum_gpu=sum(x[4] for x in inside),
                zero_gpu=sum(x[4]==0 for x in inside), high_gpu=sum(x[4]>=90 for x in inside),
                peak_mib=max(x[3] for x in inside), peak_c=max(x[5] for x in inside),
                min_c=min(x[5] for x in inside))


def make(folder, logs, seq):
    root, sid = folder.rsplit("/servers/",1)
    check(re.fullmatch("[QG]-[a-f0-9]{12}",sid),"unexpected server name")
    name = root.rsplit("/",1)[-1]
    launch, ready, stop = [json.loads(logs[folder+"/"+k][3]) for k in FILES]
    cmd = launch["cmd"]
    def option(k):
        check(cmd.count(k)==1, "wrong launch option count "+k)
        return cmd[cmd.index(k)+1]
    model = option("-m").replace("\\","/").rsplit("/",1)[-1]
    ngl = option("-ngl")
    check(model==MODELS[sid[0]] and ngl in ("99","0") and option("-c")=="8192" and
          (ngl=="0")==("--no-mmproj-offload" in cmd)==(launch.get("device")=="cpu"),
          "unregistered configuration")
    a,b,c = (stamp(v["utc"]) for v in (launch,ready,stop))
    startup = round(ready["seconds"]*1e6)
    delta = round((b-a).total_seconds()*1e6)
    check(a<=b<c and startup>0 and abs(startup-delta)<=1000000,"invalid time order or clock mismatch")
    row = dict(root=root,name=name,server=sid,model=model,ngl=ngl,start=launch["utc"],ready=ready["utc"],
               stop=stop["utc"],exit=stop["exit"],ready_us=startup,service_us=round((c-b).total_seconds()*1e6))
    for key, filename in zip(("start","ready","stop","gpu"),
                             [folder+"/"+k for k in FILES]+[root+"/gpu.jsonl"],strict=True):
        item = logs.get(filename)
        row[key+"_zip"] = item[2] if item else "-"
        row[key+"_sha256"] = item[0] if item else "-"
    return dict(**row,**samples(seq,b,c))


def capture(logs):
    known = {r["root"] for r in source("archive_registrations")}
    groups = defaultdict(set)
    for k in logs:
        if "/servers/" in k:
            root, _ = k.rsplit("/servers/",1)
            check(root in known,"unregistered server "+k)
            groups[root].add(k.rsplit("/",1)[0])
    result = []
    for root in sorted(groups):
        gpu = logs.get(root+"/gpu.jsonl")
        seq = sample_rows(gpu[3], root.rsplit("/",1)[-1]) if gpu else []
        for folder in sorted(groups[root]):
            result.append(make(folder,logs,seq))
    return result



def durations(values):
    used = [x[3] for x in values]
    return dict(samples=len(values),sum_gpu=sum(used),zero_gpu=used.count(0),
                high_gpu=sum(x>=90 for x in used),peak_mib=max(x[2] for x in values),
                peak_c=max(x[4] for x in values),min_c=min(x[4] for x in values))


def classify(logs, windows):
    """Describe readings between observed servers separately from readings in the requesting run."""
    from bisect import bisect_right
    archives = {r["root"]:r["sha256"] for r in source("archive_registrations")}
    timeline = sorted({(stamp(w["start"]),stamp(w["ready"]),stamp(w["stop"]),w["server"],
                        archives[w["root"]]) for w in windows if w["ngl"]=="99"})
    check(timeline and all(a[2]<=b[0] for a,b in zip(timeline,timeline[1:])),
          "GPU server overlap needs review")
    times = [t[0] for t in timeline]
    monitors = []
    segments = []
    seen = {}
    for path in sorted(logs):
        if not path.endswith("/gpu.jsonl"):
            continue
        root = path.rsplit("/",1)[0]
        reg = archives[root]
        h, size, package, raw = logs[path]
        seq = sample_rows(raw,root.rsplit("/",1)[-1])
        groups = []
        kept = 0
        for i,x in enumerate(seq,1):
            t,stage = x[:2]
            if (reg,t) in seen:
                check(seen[reg,t] == x, "conflicting GPU sample")
                continue
            kept += 1
            seen[reg,t] = x
            j = bisect_right(times,t)-1
            part = "outside"
            left = right = "-"
            if j>=0:
                a,b,c,server,registration = timeline[j]
                if t<=c:
                    part = ("startup" if t<b else "serving") + ("-other" if reg!=registration else "")
                    left = server
                elif j+1<len(timeline):
                    part = "between"
                    left,right = server,timeline[j+1][3]
            group = part,left,right,stage
            if not groups or groups[-1][0]!=group or groups[-1][1]+len(groups[-1][2])!=i:
                groups.append((group,i,[]))
            groups[-1][2].append(x)
        monitors.append(dict(root=root,package=package,sha256=h,lines=len(seq),kept=kept))
        for (part,before,after,stage),first,values in groups:
            segments.append(dict(root=root,first=first,last=first+len(values)-1,
                                 first_utc=values[0][0].isoformat(),last_utc=values[-1][0].isoformat(),
                                 part=part,before=before,after=after,stage=stage,**durations(values)))
    check(sum(r["samples"]for r in segments)==len(seen)==sum(r["kept"]for r in monitors),"sample count")
    return monitors,segments


def run(directory,full=False):
    logs = sources(directory,full)
    servers = capture(logs)
    monitors,segments = classify(logs,servers)
    return dict(server_windows=servers,server_monitors=monitors,server_segments=segments)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archives",type=Path,required=True)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--hash-zips",action="store_true")
    a = cli.parse_args()
    for name,rows in run(a.archives,a.hash_zips).items():
        path = SRC/(name+".tsv")
        raw = blob(rows)
        if a.write:
            path.write_bytes(raw)
        check(path.read_bytes().replace(b"\r\n",b"\n")==raw,"stale "+name)
        print(path.name,len(rows),"rows")
