"""Print a read-only progress snapshot from committed rows even within a long image or model stage."""
from collections import Counter
import csv
from datetime import datetime,timezone,timedelta
import json
import math
import os
from pathlib import Path
import sys

import dispatch as d

ROOT = d.ROOT
EXP = Path(__file__).resolve().parent
QUEUE = EXP/"development-01.txt"
JOBS = ROOT/".local/scenegraph-jobs"/QUEUE.stem
JST = timezone(timedelta(hours=9))


def rows(file):
    if file.exists():
        with file.open("rb") as f:
            for raw in f:
                if raw.endswith(b"\n"):
                    yield json.loads(raw)


def stamp(utc):
    if not utc:
        return "?"
    return datetime.fromisoformat(utc).astimezone(JST).strftime("%m/%d %H:%M:%S")


def gpu_status(folder,check,now=None):
    """Summarize device samples from this invocation only, never infer load from requests."""
    if check.get("event")!="start" or not check.get("utc"):
        return
    start=datetime.fromisoformat(check["utc"])
    now=now or datetime.now(JST)
    samples=[]
    skipped=0
    for r in rows(folder/"gpu.jsonl"):
        if r.get("stage")!=check["stage"]:
            continue
        try:
            when=datetime.fromisoformat(r["utc"])
            if not start<=when<=now:
                continue
            if r.get("fields")!=["MiB","percent","C"]:
                raise ValueError
            memory,load,temp=map(int,r["values"].split(","))
            if memory<0 or not 0<=load<=100:
                raise ValueError
        except (KeyError,ValueError,TypeError,AttributeError):
            skipped+=1
            continue
        samples.append((when,load,temp))
    if not samples:
        if skipped:
            print(f"GPU 有効な測定なし（除外{skipped:,}件）")
        return
    recent=[u for t,u,_ in samples if now-t<=timedelta(minutes=5)]
    last=max(t for t,_,_ in samples)
    age=(now-last).total_seconds()
    mean=sum(u for _,u,_ in samples)/len(samples)
    zero=sum(u==0 for _,u,_ in samples)
    window=f"{sum(recent)/len(recent):.1f}%（{len(recent)}回）" if recent else "測定なし"
    print(f"GPU {check['stage']} 測定平均 {mean:.1f}%（{len(samples):,}回）  直近5分 {window}"
          f"  0%の測定 {zero:,}/{len(samples):,}回  最高{max(c for _,_,c in samples)}℃  最終測定{age:.0f}秒前"
          +("（更新を要確認）" if age>30 else "")+(f"  除外{skipped:,}件" if skipped else ""))


def server_status(folder,check,now=None):
    """Report observed starts and ready times in the current invocation only."""
    if check.get("event")!="start" or not check.get("utc"):
        return
    now=now or datetime.now(JST)
    start=datetime.fromisoformat(check["utc"])
    launched=0
    seconds=[]
    for path in sorted((folder/"servers").glob("*/start.json")):
        try:
            when=datetime.fromisoformat(d.read(path)["utc"])
            if not start<=when<=now:
                continue
            launched+=1
            ready=d.read(path.with_name("ready.json"))
            elapsed=float(ready["seconds"])
            if (when<=datetime.fromisoformat(ready["utc"])<=now and
                    math.isfinite(elapsed) and elapsed>=0):
                seconds.append(elapsed)
        except (OSError,ValueError,TypeError,KeyError):
            continue
    if launched:
        evidence=f"受付まで計{sum(seconds):.2f}秒" if seconds else "受付記録なし"
        print(f"現段階のサーバー起動 {launched}回  受付記録 {len(seconds)}/{launched}  {evidence}")


def stage_transition(phase,queued_at,checks,latest,now=None):
    """Keep queue startup and journal verification separate from model readiness."""
    now=now or datetime.now(JST)
    queued=datetime.fromisoformat(queued_at)
    if phase=="verify":
        print("verify は画像から関係を推論する工程です。")
    for row in reversed(checks):
        if row.get("stage")!=phase or row.get("event")!="start":
            continue
        try:
            start=datetime.fromisoformat(row["utc"])
            if not queued<=start<=now:
                continue
        except (ValueError,TypeError,KeyError):
            continue
        print(f"工程起動から段階開始の記録まで {(start-queued).total_seconds():,.1f}秒"
              "（事前の照合を含む。モデルの起動は別計測）")
        return start
    if now>=queued:
        sealed=[r for r in latest.values() if r.get("state") in ("finished","reused")]
        files=sum(len(r.get("output_artifact_ids",[])) for r in sealed)
        print(f"段階開始の記録前  工程起動から {(now-queued).total_seconds():,.0f}秒"
              f"  照合対象の既存記録 {len(sealed):,}件、出力参照 {files:,}件（照合の完了数は不明）")
    return None


def detector_status(folder,check,now=None):
    if check.get("stage")!="D" or check.get("event")!="start" or not check.get("utc"):
        return
    now=now or datetime.now(JST)
    start=datetime.fromisoformat(check["utc"])
    loaded=[]
    for r in rows(folder/"model.jsonl"):
        if r.get("model")!="Grounding DINO Tiny":
            continue
        try:
            when=datetime.fromisoformat(r["utc"])
            elapsed=float(r["environment"]["load_seconds"])
            if start<=when<=now and math.isfinite(elapsed) and elapsed>=0:
                loaded.append(elapsed)
        except (KeyError,TypeError,ValueError):
            continue
    if loaded:
        print(f"現段階のDINO読み込み {len(loaded)}回  計{sum(loaded):.2f}秒")


def recent_attempt_lines(path, budget=16*1024*1024, block=1024*1024):
    """Walk complete JSONL rows backwards, keeping a fragment across block boundaries."""
    if block<=0 or budget<0:
        raise ValueError("invalid read window")
    with path.open("rb") as f:
        end=f.seek(0,os.SEEK_END)
        floor=max(0,end-budget)
        fragment=b""
        while end>floor:
            start=max(floor,end-block)
            f.seek(start)
            data=f.read(end-start)+fragment
            end=start
            # Hold the first (possibly partial) line until its beginning is found.
            split=data.find(b"\n")+1
            if not split:
                fragment=data
                continue
            fragment=data[:split]
            for raw in reversed(data[split:].splitlines(keepends=True)):
                if raw.endswith(b"\n"):
                    yield raw
        if floor:
            f.seek(floor-1)
            if f.read(1)!=b"\n":
                return
        if fragment.endswith(b"\n"):
            yield fragment


def relationship_time(folder, remaining, latest, now=None):
    """Estimate only the initial passes. Separate means by mode, never extrapolate unmeasured modes."""
    pending={k:v for k,v in remaining.items() if v>0}
    path=folder/"attempts.jsonl"
    if not pending or not path.exists():
        return
    check=next(reversed(list(rows(folder/"checks.jsonl"))),{})
    if check.get("stage")!="verify" or check.get("event")!="start" or not check.get("utc"):
        return
    start=datetime.fromisoformat(check["utc"])
    now=now or datetime.now(JST)
    # A bounded sample of selected attempts, including invalid and truncated answers.
    measured={k:[] for k in pending}
    seen=set()
    newest=None
    for raw in recent_attempt_lines(path):
        if b"/relationships/" not in raw:
            continue
        a=json.loads(raw)
        task=a.get("task_id","")
        parts=task.split("/")
        if (len(parts)!=4 or parts[0] not in pending or parts[1]!="relationships" or
                not parts[2].isdecimal() or a.get("event")!="end" or task in seen):
            continue
        selected=latest.get(task,{})
        if (selected.get("state")!="finished" or not a.get("attempt_id") or
                selected.get("selected_attempt_id")!=a["attempt_id"]):
            continue
        try:
            when=datetime.fromisoformat(a["utc"])
            duration=float(a["duration_s"])
            if not start<=when<=now or not math.isfinite(duration) or duration<=0:
                continue
        except (ValueError,TypeError,KeyError):
            continue
        group=measured[parts[0]]
        if len(group)>=100:
            continue
        seen.add(task)
        group.append(duration)
        newest=max(when,newest) if newest else when
        if all(len(v)>=100 for v in measured.values()):
            break
    if (not newest or now-newest>timedelta(minutes=5) or any(len(v)<20 for v in measured.values())):
        return
    estimate=sum(pending[k]*sum(v)/len(v) for k,v in measured.items())
    minutes=math.ceil(estimate/60)
    duration=f"{minutes//60}時間{minutes%60:02}分" if minutes>=60 else f"{minutes}分"
    print(f"  初回判定の残り処理時間の目安 約{duration}"
          f"（方式別に直近計{len(seen)}組、再分割・再確認・採点を除く）")


def pid_status(pid):
    if not pid or os.name!="nt":
        return "?"
    import ctypes as c
    from ctypes import wintypes as w
    lib = c.WinDLL("kernel32",use_last_error=True)
    lib.OpenProcess.argtypes = (w.DWORD,w.BOOL,w.DWORD)
    lib.OpenProcess.restype = w.HANDLE
    lib.GetExitCodeProcess.argtypes = (w.HANDLE,c.POINTER(w.DWORD))
    lib.CloseHandle.argtypes = (w.HANDLE,)
    handle = lib.OpenProcess(0x1000,False,pid)
    if not handle:
        return "終了" if c.get_last_error()==87 else "未確認"
    try:
        code = w.DWORD()
        if lib.GetExitCodeProcess(handle,c.byref(code)):
            return "稼働" if code.value==259 else "終了"
        return "未確認"
    finally:
        lib.CloseHandle(handle)


def count(title,group,expanding=False,expected=None):
    if not group and not expected:
        return
    state = Counter(t["state"] for t in group)
    closed = [t for t in group if t["state"] not in ("planned","running")]
    n,goal = len(closed),len(group)
    if expected is not None and goal!=expected:
        stats=f"終端 {n:,}/{expected:,}  登録 {goal:,}/{expected:,}" + ("（登録中）" if goal<expected else "（件数要確認）")
    elif expanding:
        stats=f"現時点の終端 {n:,}  登録 {goal:,}（追加あり）"
    else:
        stats=f"{n:,}/{goal:,} ({100*n/goal:.1f}%)  残り {goal-n:,}"
    outcomes=Counter(t.get("outcome") or t["state"] for t in closed if t.get("outcome")!="ok")
    detail="  "+" ".join(f"{k}={v}" for k,v in sorted(outcomes.items())) if outcomes else ""
    print(f"{title}  {stats}  再利用 {state['reused']:,}  正常以外 {sum(outcomes.values()):,}{detail}")


def image_counts(folder, log, stages):
    """Count only complete, per-image log messages for the active invocation."""
    manifest=folder/"manifest.json"
    if not (log.is_file() and manifest.is_file()):
        return {}
    ids={r["id"] for r in d.read(manifest)["config"]["sources"]}
    marked={s:set() for s in stages if s in ("soloQ","soloG","combineQ","combineG")}
    with log.open("rb") as f:
        for raw in f:
            if not raw.endswith(b"\n"):
                continue
            tokens=raw.decode("utf-8","replace").split()
            if tokens[:2]==["Solo","inference"] and len(tokens)==5:
                stage="solo"+tokens[2]
            elif tokens[:1]==["Combinations"] and len(tokens)==4:
                stage="combine"+tokens[1]
            else:
                continue
            if stage in marked and tokens[-2] in ids and tokens[-1].isdigit():
                marked[stage].add(tokens[-2])
    return {s:(len(done),len(ids)) for s,done in marked.items()}


def extra_status(folder, e):
    stage_list=e["job"][3:]
    checks=[r for r in rows(folder/"checks.jsonl") if r.get("stage") in stage_list and
            datetime.fromisoformat(r["utc"])>=datetime.fromisoformat(e["utc"])]
    if not checks and e["event"]=="start":
        print("今回の段階は開始記録前。台帳の読み込み・保存結果の照合中は、直近の要求に前工程が表示されます。")
    if "log" in e:
        counts=image_counts(folder,JOBS/e["log"],stage_list)
        for stage,(done,total) in counts.items():
            if done or any(r["stage"]==stage for r in checks):
                print(stage,"今回のログで処理終了を確認した画像",str(done)+"/"+str(total))


def core_stage(folder):
    check=next(reversed(list(rows(folder/"checks.jsonl"))),None)
    if not check or not check.get("stage"):
        return None,None
    name=check["stage"]
    print("直近の段階",name,check.get("event",""),stamp(check.get("utc")))
    if check.get("event")!="start" or name not in ("linksQ","linksG"):
        return None,None
    # graphs.infer snapshots after registering every image, before opening its model.
    summary=folder/"summary.json"
    t=d.read(summary).get("utc") if summary.is_file() else None
    expanding=not t or datetime.fromisoformat(t)<datetime.fromisoformat(check["utc"])
    if expanding:
        print("関係判定の要求を登録中。登録終了まで合計は未確定です。")
    return "link/"+name[-1]+"/",expanding


def link_images(group):
    ids={x["unit_id"] for x in group if x.get("unit_id")}
    pending={x["unit_id"] for x in group if x.get("unit_id") and x["state"] in ("planned","running")}
    if ids:
        print(f"  全判定が終了した対象画像 {len(ids-pending)}/{len(ids)}枚（前段の欠測を含む）")


def initial_groups(folder, cfg, latest, estimate=True):
    """Count first calls from fixed pools; split calls are not known in advance."""
    batch=cfg.get("batch")
    modes=cfg.get("modes",[])
    if not isinstance(batch,int) or batch<1 or not modes:
        return
    if not set(modes)<={"r1-global","r1-local","r5-global","r5-local","reading","ocr-reading"}:
        return
    limits={}
    for prefix in ("r1","r5"):
        relevant=[m for m in modes if m.startswith(prefix+"-")]
        if not relevant:
            continue
        for src in cfg["sources"]:
            key=src["id"]
            pool=latest.get(prefix+"-pool/"+key,{})
            attempt=pool.get("selected_attempt_id","")
            if (pool.get("state")!="finished" or pool.get("outcome")!="ok" or
                    not isinstance(attempt,str) or len(attempt)!=32 or
                    any(c not in "0123456789abcdef" for c in attempt)):
                return
            try:
                nodes=d.read(folder/"raw"/attempt[:2]/attempt/"output.json")["result"]["nodes"]
            except (OSError, ValueError, KeyError, TypeError):
                return
            if not isinstance(nodes,list):
                return
            for mode in relevant:
                limits[mode,key]=(len(nodes)+batch-1)//batch
    total=sum(limits.values())
    if not total:
        return
    base=extra=0
    remaining=Counter()
    for (mode,_),n in limits.items():
        remaining[mode]+=n
    for k,t in latest.items():
        if t["stage"]!="relationships":
            continue
        parts=k.split("/")
        if len(parts)!=4 or parts[1]!="relationships":
            return
        mode,_,number,image=parts
        indices=number.split(".")
        if not indices[0].isdecimal() or int(indices[0])>=limits.get((mode,image),0):
            return
        if t.get("state") not in ("finished","reused"):
            continue
        if len(indices)>1:
            extra+=1
        else:
            base+=1
            remaining[mode]-=1
    print(f"  関係の初回判定 {base:,}/{total:,}組 ({100*base/total:.1f}%)  残り {total-base:,}組"
          f"  再分割の追加判定 {extra:,}件終了（失敗を含む、再確認は別）")
    if estimate:
        relationship_time(folder,remaining,latest)


def completed_result(folder, latest, key):
    """Read only the result selected by a finished checkpoint, never an open attempt."""
    row = latest.get(key, {})
    aid = row.get("selected_attempt_id")
    if (row.get("state") not in ("finished", "reused") or row.get("outcome") != "ok" or
            not isinstance(aid, str) or len(aid) != 32 or any(c not in "0123456789abcdef" for c in aid)):
        return None
    path = folder/"raw"/aid[:2]/aid/"output.json"
    try:
        if path.resolve() != path.absolute():
            return None
        result = d.read(path)["result"]
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return result if isinstance(result, dict) else None


def initial_inventory(folder, latest, stage, images):
    """Count fixed first visits separately from the open-ended subregion tree."""
    if stage not in ("objects", "grounding") or not images or len(set(images)) != len(images):
        return
    detector = stage == "grounding"
    limits = {}
    for image in images:
        marker = ("r5-words/" if detector else "areas/")+image
        checkpoint = completed_result(folder, latest, marker)
        if not checkpoint or not isinstance(checkpoint.get("rects"), list):
            return
        names = checkpoint.get("names") if detector else [None]
        if not isinstance(names, list):
            return
        limits[image] = len(checkpoint["rects"]), len(names)
    total = sum(a*b for a, b in limits.values())
    if not total:
        return
    seen = False
    base = split = split_done = 0
    for key, row in latest.items():
        if row.get("stage") != stage:
            continue
        parts = key.split("/")
        if parts[-1] not in limits:
            continue
        seen = True
        if len(parts) != (4 if detector else 3) or parts[0] != ("dino" if detector else "objects"):
            return
        indices = parts[-2].split(".")
        primary = [parts[1], indices[0]] if detector else [indices[0], "0"]
        if (not all(s.isascii() and s.isdecimal() and len(s) <= 9 and str(int(s)) == s for s in primary)
                or any(x not in ("0", "1", "2", "3") for x in indices[1:])
                or any(int(x) >= bound for x, bound in zip(primary, limits[parts[-1]]))):
            return
        closed = row.get("state") in ("finished", "reused")
        if len(indices) == 1:
            base += int(closed)
        else:
            split += 1
            split_done += int(closed)
    if not detector and not seen:
        return
    label = "DINO 全画像の領域と照会語の組" if detector else f"物品列挙 {images[0]} の元領域"
    print(f"  {label}  初回終了 {base:,}/{total:,}  再分割分は終了 {split_done:,}・登録 {split:,}件"
          "（上限・失敗含む。追加あり）")


def staged_status(folder, latest, phase, estimate=True):
    """Use the same per-image completion markers as 016/staged.pending."""
    if not (folder/"manifest.json").exists():
        print("段階別の入力を準備中")
        return
    cfg = d.read(folder/"manifest.json")["config"]
    images = [s["id"] for s in cfg["sources"]]
    conditions = cfg["conditions"]
    def done(key, image, record=False):
        t = latest.get(key+"/"+image,{})
        return t.get("state") in ("finished","reused") and (
            t.get("stage")=="record" if record else t.get("outcome")=="ok")
    def ready(image):
        if phase=="propose":
            return done("proposed",image)
        if phase in ("D","project"):
            return done("r5-pool",image)
        return bool(conditions) and all(done(k,image,True) for k in conditions)
    pending = [i for i in images if not ready(i)]
    print(f"段階別 {phase}  工程を終えた画像 {len(images)-len(pending)}/{len(images)}",
          "次の未完了 "+pending[0] if pending else "全画像が終端")
    if phase=="verify":
        count("最終記録",[latest[k+'/'+i] for k in conditions for i in images if k+'/'+i in latest],
              expected=len(images)*len(conditions))
    for k,title in (("zones","区画"),("objects","物品列挙"),("names","照会語"),("grounding","DINO"),
                    ("relationships","関係"),("review","再確認"),("read","文字")):
        for_stage = [x for x in latest.values() if x["stage"]==k]
        count(title+"（累計）",for_stage,True)
        if phase=="propose" and k=="objects" and pending:
            initial_inventory(folder,latest,k,pending[:1])
        if phase=="D" and k=="grounding":
            initial_inventory(folder,latest,k,images)
        if phase=="verify" and k=="relationships":
            initial_groups(folder,cfg,latest,estimate)


def order_telemetry(folder,phase,queued_at,now=None):
    """Count model launches across the invocation and sample only the most recent model."""
    if not queued_at:
        return
    start=datetime.fromisoformat(queued_at)
    now=now or datetime.now(JST)
    check=dict(utc=queued_at,event="start")
    server_status(folder,check,now)
    current=None
    for sample in rows(folder/"gpu.jsonl"):
        if sample.get("stage") not in (phase+"/Q",phase+"/G"):
            continue
        try:
            t=datetime.fromisoformat(sample["utc"])
            if start<=t<=now and (current is None or t>=current[0]):
                current=t,sample["stage"]
        except (KeyError,TypeError,ValueError):
            continue
    if current:
        gpu_status(folder,dict(check,stage=current[1]),now)


def order_time(group,model,expected,queued_at,now=None):
    """Use terminal events in this invocation. Reuse and retries are part of elapsed time."""
    if not queued_at or not expected or len(group)!=expected:
        return
    start=datetime.fromisoformat(queued_at)
    now=now or datetime.now(JST)
    pending=0
    times=[]
    for r in group:
        if r["state"] in ("planned","running"):
            pending+=1
            continue
        try:
            t=datetime.fromisoformat(r["utc"])
            if start<=t<=now:
                times.append(t)
        except (KeyError,TypeError,ValueError):
            continue
    if not pending or len(times)<51:
        return
    window=sorted(times)[-201:]
    elapsed=(window[-1]-window[0]).total_seconds()
    if elapsed<=0 or (now-window[-1]).total_seconds()>60:
        return
    n=len(window)-1
    minutes=math.ceil(pending*elapsed/n/60)
    print(f"  {model}の残りの目安 約{minutes}分（直近{n}件、再利用込み、他のモデルと採点を除く）")


def replay_workload(design,sizes,finished):
    """Only count complete runs. A projection can read far more files than task count."""
    if list(finished)!=list(sizes)[:len(finished)]:
        print("登録順と異なるので次の照合対象は不明")
        return
    folder=design.parent.parent/"reports"
    counts={}
    for name,n in sizes.items():
        if Path(name).name!=name or name in ("",".",".."):
            return
        try:
            receipt=json.loads((folder/name/"receipt.json").read_bytes())
        except (OSError,ValueError):
            return
        if not (isinstance(receipt,dict) and receipt.get("run")==name and receipt.get("verified") is True
                and type(receipt.get("tasks")) is int and receipt["tasks"]>=0 and receipt.get("records")==n):
            return
        counts[name]=receipt["tasks"]
    if any(counts[name]!=seen for name,seen in finished.items()):
        print("処理記録の件数が実行別の採点と不一致。ログを要確認")
        return
    print(f"照合済みの実行に含まれる処理記録 {sum(finished.values()):,}/{sum(counts.values()):,}件")
    if len(finished)<len(counts):
        current=list(counts)[len(finished)]
        print(f"次の照合対象 {current}  {counts[current]:,}件  実行ごとに件数を更新")
    else:
        print("全実行の照合済み。工程の終了はキューで確認")


def grid_replay_status(design,log,event,events):
    """A complete stdout line is written after each verified run. Logs append on restart."""
    if not design.is_file() or event.get("event")!="start":
        return
    job=event["job"]
    if sum(x.get("event")=="start" and x.get("log")==event.get("log") for x in events)!=1:
        print("全体の再採点は再開中。以前の実行分と同じログのため今回の件数は未集計")
        return
    sizes=Counter()
    with design.open(encoding="utf8") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            sizes[r["run_id"]]+=int(r["frames"])
    if not sizes:
        return
    finished,graphs={},0
    with log.open("rb") as f:
        for raw in f:
            if not raw.endswith(b"\n"):
                continue
            parts=raw.decode("utf8",errors="replace").split(maxsplit=3)
            if not parts or parts[0] not in sizes:
                continue
            if (len(parts)!=4 or parts[0] in finished or parts[1]!=str(sizes[parts[0]])
                    or not parts[2].isdigit() or not parts[3].startswith("Counter(")):
                print("全体の再採点の記録に重複または件数の差。ログを要確認")
                return
            finished[parts[0]]=int(parts[2])
            graphs+=int(parts[1])
    action="集計を作成" if "--save" in job else "保存済み集計と照合"
    print(f"CPUで全体の再採点（{action}） 実行別の照合 {len(finished)}/{len(sizes)}"
          f"  グラフ {graphs:,}/{sum(sizes.values()):,}  最後に全体の照合あり")
    replay_workload(design,sizes,finished)


def tasks(folder,mode="core",phase=None,subset=None,queued_at=None):
    last = None
    latest = {}
    for x in rows(folder/"tasks.jsonl"):
        if subset is not None and x["task_id"] not in subset:
            continue
        if mode=="order" and x.get("meta",{}).get("phase")!=phase:
            continue
        if mode=="objects" and x["stage"]!=phase:
            continue
        if mode=="inventory" and not x["task_id"].startswith(phase+"-"):
            continue
        latest[x["task_id"]] = x
        last = x
    start=None
    checks=None
    if mode=="order" and queued_at:
        start=datetime.fromisoformat(queued_at)
    if mode=="staged" and queued_at:
        checks=list(rows(folder/"checks.jsonl"))
        start=stage_transition(phase,queued_at,checks,latest)
    active,expanding=None,None
    if mode=="core":
        active,expanding=core_stage(folder)
        for label,prefix in (("Qwen 画像・記述","Q/"),("Gemma 画像・記述","G/"),("DINO 照会・集計","D00/")):
            count(label,[v for k,v in latest.items() if k.startswith(prefix)])
    if mode in ("core","budget"):
        for title,prefix in [("Qwen 関係","link/Q/"),("Gemma 関係","link/G/"),("グラフ","graph/")]:
            group=[v for k,v in latest.items() if k.startswith(prefix)]
            count(title,group,(mode=="budget" and prefix!="graph/") or (prefix==active and expanding))
            if prefix==active and not expanding:
                link_images(group)
    elif mode in ("order","crop"):
        cfg = d.read(folder/"manifest.json")["config"] if (folder/"manifest.json").exists() else {}
        for m in ("Q","G"):
            if mode=="order":
                expected=sum(n for key,n in cfg.get("by_group",{}).items() if key.startswith(phase+"/"+m+"/"))
                group=[x for x in latest.values() if x["meta"]["parent"].startswith((m+"/","link/"+m+"/"))]
                count(phase+" "+m,group,expected=expected or None)
                order_time(group,m,expected,queued_at)
            else:
                count("候補順 "+m,[x for k,x in latest.items() if k.startswith("H05-"+m+"-")],
                      expected=cfg.get("changed_pairs",{}).get(m))
        if mode=="order":
            order_telemetry(folder,phase,queued_at)
    elif mode=="objects":
        count(phase, [v for v in latest.values() if v["stage"]==phase])
    elif mode in ("inventory","vocabulary"):
        cfg=d.read(folder/"manifest.json")["config"] if (folder/"manifest.json").exists() else {}
        n=len(cfg.get("sources",[]))
        if mode=="inventory":
            by={r["task_id"]:r for r in rows(folder/"predictions.jsonl") if r["task_id"] in latest}
            for arm in cfg.get("arms",[]):
                key=phase+"-"+arm
                records=[v for k,v in latest.items() if k.startswith(key+"/")]
                count(key,records,expected=n or None)
                normal=[by[k] for k in by if k.startswith(key+"/") and by[k]["outcome"]=="ok"]
                if normal:
                    print("  保存済み正常グラフ",len(normal),"うち物体なし",sum(not r["nodes"] for r in normal))
        else:
            for key,queries in cfg.get("queries",{}).items():
                count("追加語 "+key,[v for k,v in latest.items() if k.startswith(key+"/")],
                      expected=n*len(queries) or None)
    elif mode=="subset":
        count(folder.name, list(latest.values()),expected=len(subset) if subset else None)
    elif mode=="extra":
        marker=EXP/"015/core_checkpoint/reports"/(folder.name+"-prefix.json")
        seq=d.read(marker.with_name(folder.name+".json"))["event_seq"] if marker.exists() else 0
        count("追加試験の累計", [v for v in latest.values() if v["event_seq"]>seq],True)
    elif mode=="staged":
        staged_status(folder,latest,phase,not queued_at or start is not None)
    elif mode=="scoped":
        planned={x["task_id"] for x in rows(folder/"inventory.jsonl")}
        count("追加試験の出力",[v for k,v in latest.items() if k in planned],expected=len(planned) or None)
        count("出力以外の処理",[v for k,v in latest.items() if k not in planned],True)
    else:
        count("登録済みの処理",list(latest.values()),True)
    if mode=="staged" and queued_at and not start:
        return
    if mode in ("extra","transfer","scoped","staged"):
        if checks is None:
            checks=list(rows(folder/"checks.jsonl"))
        check=next(reversed(checks),None)
        if check and "stage" in check:
            print("直近の段階",check["stage"],check.get("event",""),stamp(check.get("utc")))
            if mode!="staged" or check["stage"]==phase:
                gpu_status(folder,check)
                if mode=="staged":
                    server_status(folder,check)
                    detector_status(folder,check)
    if last and (not start or datetime.fromisoformat(last["utc"])>=start):
        print("直近の要求",stamp(last["utc"]),last["task_id"],last["state"])
    if folder.joinpath("attempts.jsonl").exists():
        # Read a bounded tail and ignore a partially written final line.
        with (folder/"attempts.jsonl").open("rb") as f:
            at = max(0,os.fstat(f.fileno()).st_size-128*1024)
            f.seek(at)
            if at:
                f.readline()
            ends = [json.loads(b) for b in f if b.endswith(b"\n") and b'"event":"end"' in b]
        if start:
            ends=[a for a in ends if datetime.fromisoformat(a["utc"])>=start]
        if subset is not None or mode in ("order","objects","inventory"):
            ends = [a for a in ends if a["task_id"] in latest]
        if ends:
            last = ends[-1]
            print("直近の応答",stamp(last["utc"]),last["task_id"],last["outcome"])


def selected_images(phase):
    folder=EXP/"016/still_storage/baseline"
    for run in ("public-v1","render-v1","render-pilot-v1"):
        targets={x["task"] for x in rows(folder/"units.jsonl") if x["run"]==run and not x["derived"]
                 and x["condition"].endswith("-"+phase[-1])
                 and x["condition"].startswith("R1-")!=phase.startswith("verify")}
        if targets:
            tasks(EXP/"016/runs"/run,"subset",phase,targets)


def recognition_job(job):
    """Resolve the shared 016 image runs, keeping case-specific plan folders separate."""
    if len(job)<3:
        return
    name=job[1]
    if not name or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in name):
        return
    root=EXP/"016"
    if job[0]=="scene":
        root=root/"independent_media/scene_probe"
    elif job[0]=="016/household_run.py" and name=="common":
        name="household-common-v1"
    elif job[0] not in ("016/storage_run.py","016/render_input.py","016/render_rest.py",
                         "016/extra_views.py","recognize","ego","timeline"):
        return
    phases=[k for k in job[2:] if k in ("D","Q","G","verifyQ","verifyG")]
    if phases:
        return root/"runs"/name,phases


def stage_methods(phase):
    if phase=="D":
        return ("D","R2-D","R2-geo","R2-low","R2-cap12")
    prefixes=("R3","R4","R6-noD","R6-withD") if phase.startswith("verify") else ("R0","R1")
    return tuple(f"{k}-{phase[-1]}" for k in prefixes)


def recognition_status(folder,phases,event,now=None):
    """Estimate only the active stage, using wall times for complete images since its last start."""
    now=now or datetime.now(JST)
    latest={r["task_id"]:r for r in rows(folder/"tasks.jsonl")}
    print("画像認識",folder.name)
    if not latest:
        print("タスク登録前")
        return
    checks=list(rows(folder/"checks.jsonl"))
    queued=datetime.fromisoformat(event["utc"]) if event["event"]=="start" else None
    current=[r for r in checks if queued and r.get("stage") in phases and
             queued<=datetime.fromisoformat(r["utc"])<=now]
    active=current[-1] if current and current[-1]["event"]=="start" else None
    if queued:
        stage_transition(phases[0],event["utc"],checks,latest,now)
    units={t["unit_id"] for t in latest.values()}
    for phase in phases:
        expected=stage_methods(phase)
        groups={i:[] for i in units}
        for key,row in latest.items():
            if key.partition("/")[0] in expected:
                groups[row["unit_id"]].append(row)
        group=[x for records in groups.values() for x in records]
        n=9 if phase=="D" else len(expected)
        count("処理 "+phase,group,expected=len(units)*n)
        done=[]
        for records in groups.values():
            methods=Counter(r["task_id"].partition("/")[0] for r in records)
            if (methods==Counter({k:5 if k=="D" else 1 for k in expected})
                    and all(r["state"] not in ("planned","running") for r in records)):
                done.append(max(datetime.fromisoformat(r["utc"]) for r in records))
        print(f"  全処理が終端した画像 {len(done):,}/{len(units):,}枚")
        if not active or active["stage"]!=phase:
            continue
        start=datetime.fromisoformat(active["utc"])
        finished=sorted(t for t in done if start<=t<=now)[-21:]
        elapsed=(now-start).total_seconds()
        print(f"実行中 {phase}  開始 {stamp(active['utc'])}  経過 {elapsed:,.0f}秒")
        server_status(folder,active,now)
        gpu_status(folder,active,now)
        for r in group:
            if r["state"]=="running" and start<=datetime.fromisoformat(r["utc"])<=now:
                print("処理中",r["task_id"],stamp(r["utc"]))
        if finished:
            print("直近の画像終端",stamp(finished[-1].isoformat()))
        if len(finished)>=6 and now-finished[-1]<=timedelta(minutes=5) and len(done)<len(units):
            seconds=(finished[-1]-finished[0]).total_seconds()/(len(finished)-1)
            if seconds>0:
                print(f"現段階だけの概算 直近{len(finished)-1}枚の間隔 {seconds:.1f}秒/枚"
                      f"  残り約 {seconds*(len(units)-len(done))/60:.1f}分（欠測の終端を含む）")


def show():
    plan = d.read_plan(QUEUE)
    events = list(rows(JOBS/"events.jsonl"))
    e = events[-1]
    done = {k["key"] for k in events if k["event"]=="done"}
    scripts = {k:d.sha(d.target(k)) for k in {job[0] for job in plan}}
    pending = [j for j in plan if d.digest([j,scripts[j[0]]]) not in done]
    print(datetime.now(JST).strftime("%Y/%m/%d %H:%M:%S JST"),"  工程完了",len(plan)-len(pending),"/",len(plan))
    print("キュー",e["event"],"PID",e["pid"],pid_status(e["pid"]),"  開始・更新",stamp(e["utc"]))
    if (JOBS/"pause").exists():
        print("停止印あり")
    job = e.get("job",[])
    if not job:
        return
    print("工程"," ".join(job))
    if "child" in e:
        print("子PID",e["child"],pid_status(e["child"]))
    observation = recognition_job(job)
    if observation:
        recognition_status(*observation,e)
    elif job[0] in ("core","extra"):
        if job[0]=="extra":
            extra_status(EXP/"015/runs"/job[1],e)
        tasks(EXP/"015/runs"/job[1],job[0])
    elif job[0]=="015/test_extensions/run.py" and job[1]=="run":
        tasks(EXP/"015/runs"/job[3],"scoped")
    elif job[0]=="015/field_order/send_order.py":
        tasks(ROOT/".local/field-order-v1/inference","order",job[1],queued_at=e.get("utc") if e["event"]=="start" else None)
    elif job[:2]==["015/crop_order/run.py","infer"]:
        tasks(ROOT/".local/crop-order-v1/inference","crop")
    elif job[0]=="016/objects_transfer/record.py":
        tasks(EXP/"016/objects_transfer/.local/runs/objects-v1","objects",job[1])
    elif job[0]=="016/objects_transfer/inventory/infer.py" and job[1] in ("Q","G"):
        tasks(EXP/"016/objects_transfer/inventory/.local/objects-inventory-v1","inventory",job[1])
    elif job[:2]==["016/still_storage/vocabulary/detect.py","D"]:
        tasks(EXP/"016/still_storage/.local/runs/missing-v1","vocabulary")
    elif job[0]=="016/still_storage/base_runs.py" and job[1] in ("Q","G","verifyQ","verifyG"):
        selected_images(job[1])
    elif job[0]=="016/still_storage/routed.py" and job[1]!="check":
        tasks(EXP/"016/still_storage/.local/runs/transfer-v1","transfer")
    elif job[0]=="016/still_storage/subject_order/infer.py" and job[1] in ("Q","G"):
        tasks(EXP/"016/still_storage/.local/runs/subject-v1")
    elif (job[0] in ("016/stage_v2.py","016/scope_grid/grid.py") and len(job)==3 and
          job[1] in ("propose","D","verify","project") and Path(job[2]).name==job[2]):
        tasks(EXP/"016/runs"/job[2],"staged",job[1],queued_at=e.get("utc") if e["event"]=="start" else None)
    elif job[0]=="budget":
        root = EXP/"015/runs"/job[2]
        if (root/"manifest.json").exists():
            n = len(d.read(root/"manifest.json")["config"]["conditions"])
            checks = list(rows(root/"checks.jsonl"))
            finished = [r for r in checks if r["event"]=="end"]
            print("単独計時",len(finished),"/",n,"有効な計測",sum(bool(r["valid_for_comparison"]) for r in finished))
            if checks:
                cur = checks[-1]
                print("条件",cur["stage"],cur["event"],stamp(cur["utc"]))
                if cur["event"]=="start" and "folder" in cur:
                    tasks(root/cur["folder"],"budget")
    elif "log" in e and (JOBS/e["log"]).exists():
        f = JOBS/e["log"]
        print("ログ",f.name,"更新",datetime.fromtimestamp(f.stat().st_mtime,JST).strftime("%H:%M:%S JST"))
        if job[:2]==["016/scope_grid/score.py","all"]:
            grid_replay_status(EXP/"016/scope_grid/registration/design.tsv",f,e,events)
    if pending:
        print("次の未完了工程"," ".join(pending[1 if pending[0]==job and e["event"]=="start" and len(pending)>1 else 0]))


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    show()
