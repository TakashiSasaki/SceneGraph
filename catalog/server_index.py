"""Reconcile archived server starts, ready intervals, and point samples across dated snapshots."""
from collections import Counter, defaultdict
from statistics import median
import re

from server_capture import MODELS, stamp, check

TOTALS = "samples sum_gpu zero_gpu high_gpu peak_mib peak_c min_c".split()
ENDS = "first_line last_line max_gap_us".split()
BANDS = ("under_1m","1m_to_10m","10m_to_1h","1h_and_up")
LABELS = ("1分未満","1分以上10分未満","10分以上1時間未満","1時間以上")
GAPS = ("same_run_same_model","same_run_switch","new_run_same_model","new_run_switch")
STATES = ("serving","serving-other","startup","startup-other","between","outside")


def number(row,*fields):
    for k in fields:
        check(str(row[k]).isdecimal(),"invalid "+k)
        row[k] = int(row[k])


def valid(r):
    number(r,*TOTALS)
    n = r["samples"]
    check(n>0 and r["high_gpu"]+r["zero_gpu"]<=n and
          90*r["high_gpu"]+(n-r["zero_gpu"]-r["high_gpu"])<=r["sum_gpu"]<=
          89*(n-r["zero_gpu"])+11*r["high_gpu"] and r["min_c"]<=r["peak_c"]<=130,
          "inconsistent GPU samples")


def metrics(items):
    n = sum(k["samples"] for k in items)
    have = [k for k in items if k["samples"]]
    return dict(samples=n,mean_gpu=f'{sum(k["sum_gpu"] for k in have)/n:.3f}' if n else "-",
                zero_gpu=sum(k["zero_gpu"] for k in have) if n else "-",
                high_gpu=sum(k["high_gpu"] for k in have) if n else "-")


def clock(r):
    return r["ready_us"] + r["service_us"]


def ratio(part,total):
    return f"{100*part/total:.4f}" if total else "-"


def seconds(us):
    return f"{us/1e6:.3f}" if us is not None else "-"


def band(w):
    return BANDS[sum(clock(w)>=x*10**6 for x in (60,600,3600))]


def totals(group,device,model,duration):
    ready = [r["ready_us"] for r in group]
    total = sum(clock(r) for r in group)
    return dict(device=device,model=model,duration=duration,sessions=len(group),
                total_s=seconds(total),ready_s=seconds(sum(ready)),startup_pct=ratio(sum(ready),total),
                median_ready_s=seconds(median(ready) if ready else None),
                slowest_s=seconds(max(ready,default=None)),sampled=sum(r["samples"]>0 for r in group),
                max_gap_s=seconds(max([r["max_gap_us"] for r in group if r["samples"]],default=None)),
                **metrics(group))


def timestamp(a,b):
    return round((stamp(b)-stamp(a)).total_seconds()*1e6)


def artifact(z,h,packages):
    check(z in packages and re.fullmatch("[a-f0-9]{64}",h),"missing archive or checksum")


def inventory(source,packages,journals):
    paths = {r["path"].rsplit("/",1)[0]:r for r in journals}
    by_id = defaultdict(list)
    unique = set()
    for r in source("server_windows"):
        root,sid = r["root"],r["server"]
        check(root in paths and (root,sid) not in unique and paths[root]["name"]==r["name"] and
              re.fullmatch("[QG]-[a-f0-9]{12}",sid) and MODELS[sid[0]]==r["model"] and
              r["ngl"] in ("0","99"),"unregistered server window")
        unique.add((root,sid))
        for kind in ("start","ready","stop"):
            artifact(r[kind+"_zip"],r[kind+"_sha256"],packages)
        number(r,"ready_us","service_us","samples")
        check(r["ready_us"]>0 and abs(timestamp(r["start"],r["ready"])-r["ready_us"])<=1000000 and
              r["service_us"]>0 and timestamp(r["ready"],r["stop"])==r["service_us"],"duration mismatch")
        if r["gpu_zip"]!="-":
            artifact(r["gpu_zip"],r["gpu_sha256"],packages)
        else:
            check(r["gpu_sha256"]=="-" and not r["samples"],"untethered samples")
        if r["samples"]:
            number(r,*ENDS)
            valid(r)
            check(r["first_line"]>0 and r["last_line"]-r["first_line"]+1==r["samples"] and
                  stamp(r["ready"])<=stamp(r["first_utc"])<=stamp(r["last_utc"])<=stamp(r["stop"])
                  and 0<r["max_gap_us"]<=r["service_us"] and r["stage"]!="-","GPU timeline")
        else:
            check(all(r[k]=="-"for k in ENDS+TOTALS[1:]+["stage","first_utc","last_utc"]),"missing is not zero")
        by_id[sid].append(r)
    sessions = []
    for sid,items in sorted(by_id.items()):
        current = [r for r in items if paths[r["root"]]["selected"]]
        check(len(current)==1,"server needs one current snapshot "+sid)
        row, = current
        j = paths[row["root"]]
        fields = set(row)-{"root","start_zip","ready_zip","stop_zip","gpu_zip","gpu_sha256"}
        check(all(j["registration_sha256"]==paths[a["root"]]["registration_sha256"] and
                  all(a[k]==row[k] for k in fields) for a in items),"duplicate server changed")
        sessions.append(dict(study=j["study"],registration_sha256=j["registration_sha256"],copies=len(items),
                             device="GPU" if row["ngl"]=="99" else "CPU",family=sid[0],
                             duration=band(row),server_s=seconds(clock(row)),ready_s=seconds(row["ready_us"]),
                             startup_pct=ratio(row["ready_us"],clock(row)),mean_gpu=metrics([row])["mean_gpu"],**row))
    return sorted(sessions,key=lambda r:stamp(r["start"]))


def readings(source,packages,sessions):
    monitors = {}
    for r in source("server_monitors"):
        artifact(r["package"],r["sha256"],packages)
        number(r,"lines","kept")
        check(r["root"] not in monitors and r["lines"]>=r["kept"],"duplicate sample source")
        monitors[r["root"]]=r
    gpu = [r for r in sessions if r["device"]=="GPU"]
    gpu_map = {r["server"]:r for r in gpu}
    spans = {(a["server"],b["server"]):[] for a,b in zip(gpu,gpu[1:])}
    for row in sessions:
        rec = monitors.get(row["root"])
        check((row["gpu_sha256"]=="-" and not rec) or
              (rec and row["gpu_sha256"]==rec["sha256"] and row["gpu_zip"]==rec["package"] and
               (not row["samples"] or row["last_line"]<=rec["lines"])),"wrong monitor")
    used = Counter()
    last = Counter()
    parts = defaultdict(list)
    own = defaultdict(list)
    for r in source("server_segments"):
        valid(r)
        number(r,"first","last")
        root,p = r["root"],r["part"]
        check(root in monitors and p in STATES and last[root]<r["first"]<=r["last"]<=monitors[root]["lines"]
              and r["last"]-r["first"]+1==r["samples"],"sample line range")
        last[root]=r["last"]
        used[root]+=r["samples"]
        a,b = r["before"],r["after"]
        t0,t1 = stamp(r["first_utc"]),stamp(r["last_utc"])
        check(t0<=t1,"reversed sample range")
        if p=="between":
            check((a,b) in spans and stamp(gpu_map[a]["stop"])<t0<=t1<stamp(gpu_map[b]["start"]),"wrong gap")
            spans[a,b].append(r)
        elif p=="outside":
            check(a==b=="-" and (t1<stamp(gpu[0]["start"]) or t0>stamp(gpu[-1]["stop"])),"wrong outer sample")
        else:
            check(b=="-" and a in gpu_map,"unknown session")
            row = gpu_map[a]
            if p.startswith("serving"):
                check(stamp(row["ready"])<=t0<=t1<=stamp(row["stop"]),"outside service")
                if p=="serving":
                    own[a].append(r)
            else:
                check(stamp(row["start"])<=t0<=t1<stamp(row["ready"]),"outside startup")
        parts[p].append(r)
    check(all(used[k]==m["kept"]for k,m in monitors.items()),"monitor count")
    for k,r in gpu_map.items():
        actual = own[k]
        check(r["samples"]==sum(x["samples"]for x in actual),"session coverage")
        if actual:
            check(all(r[f]==sum(x[f]for x in actual) for f in ("zero_gpu","high_gpu","sum_gpu")) and
                  min(stamp(x["first_utc"]) for x in actual)==stamp(r["first_utc"]) and
                  max(stamp(x["last_utc"]) for x in actual)==stamp(r["last_utc"]) and
                  r["stage"]=="|".join(sorted({x["stage"]for x in actual})),"session evidence mismatch")
    coverage = [dict(part=p,segments=len(parts[p]),**metrics(parts[p]))for p in STATES]
    return gpu,spans,coverage


def breaks(gpu,spans):
    rows = []
    for a,b in zip(gpu,gpu[1:]):
        gap = timestamp(a["stop"],b["start"])
        check(gap>=0, "overlapping GPU lifetimes")
        group = (0 if a["registration_sha256"]==b["registration_sha256"] else 2)+(a["family"]!=b["family"])
        data = spans[a["server"],b["server"]]
        stages = Counter()
        for r in data:
            stages[r["stage"]]+=r["samples"]
        rows.append(dict(before=a["server"],after=b["server"],left_run=a["name"],right_run=b["name"],
                         left_model=a["family"],right_model=b["family"],group=GAPS[group],
                         stop=a["stop"],start=b["start"],gap_us=gap,gap_s=seconds(gap),
                         stages="|".join(k+"="+str(stages[k])for k in sorted(stages))or "-",
                         stage_d=stages["D"],**metrics(data)))
    return rows,transitions(rows)


def transitions(rows):
    result = []
    for name in GAPS:
        selected = [x for x in rows if x["group"]==name]
        spans = [x["gap_us"] for x in selected]
        result.append(dict(group=name,pairs=len(selected),median_s=seconds(median(spans) if spans else None),
                           under_5s=sum(x<5000000 for x in spans),total_s=seconds(sum(spans)),
                           longest_s=seconds(max(spans,default=None)),sampled=sum(x["samples"]>0 for x in selected),
                           samples=sum(x["samples"]for x in selected),stage_d=sum(x["stage_d"]for x in selected)))
    return result


def collect(source,packages,journals):
    sessions = inventory(source,packages,journals)
    gpu,spans,coverage = readings(source,packages,sessions)
    gaps,transitions = breaks(gpu,spans)
    bands = []
    for dev in ("GPU","CPU"):
        for m in ("all","Q","G"):
            sel = [r for r in sessions if r["device"]==dev and (m=="all" or m==r["family"])]
            bands.append(totals(sel,dev,m,"all"))
            for key in BANDS:
                bands.append(totals([r for r in sel if r["duration"]==key],dev,m,key))
    return dict(servers=sessions,server_bands=bands,server_gaps=gaps,server_parts=coverage,
                server_transitions=transitions)



def browser(sessions):
    fields = ("server family device stage samples zero_gpu mean_gpu max_gap_us ready_s server_s startup_pct "
              "start stop registration_sha256").split()
    return [{k:r[k] for k in fields} for r in sessions]


def page(d):
    sessions,bands,gaps = d["servers"],d["server_bands"],d["server_gaps"]
    gpu = [r for r in sessions if r["device"]=="GPU"]
    summary,small,_,_,long = [r for r in bands if r["device"]=="GPU" and r["model"]=="all"]
    n = summary["sessions"]
    copies = sum(x["copies"] for x in sessions)
    first = gpu[0]["start"][:19].replace("T"," ")
    last = gpu[-1]["stop"][:19].replace("T"," ")
    out = ["# Qwen・Gemmaの起動時間と、GPU使用率の観測範囲","",
           "[カタログ](README.md) ｜ [起動ごとの記録](servers.tsv) ｜ [長さ別](server-bands.tsv) ｜ "
           "[前の停止から次の起動まで](server-gaps.tsv) ｜ [交代の内訳](server-transitions.tsv) ｜ "
           "[GPUの記録](server-parts.tsv) ｜ [工程の時間](journals.md)","",
           f"公表済みの実験015・016で、GPUを使う設定で起動した {n} 回を調べました。"
           f"起動してから応答を受け付けるまでの合計は **{summary['ready_s']}秒** で、"
           f"起動から停止までの合計 {summary['total_s']} 秒の **{float(summary['startup_pct']):.2f}%** でした。"
           f"1分未満で終わる {small['sessions']} 回に絞ると **{float(small['startup_pct']):.2f}%**、"
           f"1時間以上の {long['sessions']} 回で **{float(long['startup_pct']):.2f}%** でした。","",
           "モデルを頻繁に切り替える負担は、短い比較と長い推論で分けて調べます。まず同じモデル、同じ実行時間帯に絞り、"
           "同じ入力をまとめられるかを確認します。依存関係のある再確認や別条件で独立に起動する計時試験も含みます。"
           "起動時間すべてを削れるとは限りません。","",
           f"対象は {first} から {last}（UTC）の起動記録です。公開した {copies} 記録から、同一実行の"
           f"過去の保存版との重複 {copies-len(sessions)} 件を除きました。CPU設定 {len(sessions)-n} 回は別に集計しました。"
           "録画の復号、Grounding DINO、検索用のE5・SigLIPはこの起動時間に含めません。"
           "現在のジョブの状態は[進捗](../experiments/PROGRESS.md)と実行記録をご覧ください。","",
           "## 同じ時間帯の実行で比べる","",
           "|実行の長さ・モデル|起動数|起動待ちの合計秒|1回の中央値（秒）|稼働中の起動待ちの割合|GPU標本あり|標本平均|",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for r in bands:
        if r["device"]=="GPU" and (r["model"]=="all" or r["duration"]=="all"):
            label = {"Q":"Qwenのみ","G":"Gemmaのみ","all":"両モデルの合計"}[r["model"]]
            if r["duration"]!="all":
                label = LABELS[BANDS.index(r["duration"])]
            avg = "—" if r["mean_gpu"]=="-" else r["mean_gpu"]+"%"
            out.append(f'|{label}|{r["sessions"]}|{r["ready_s"]}|{r["median_ready_s"]}|{r["startup_pct"]}%|{r["sampled"]}|{avg}|')
    out += ["","Qwen3-VL 4B Instruct と Gemma 4 E4B の Q4_K_M が対象です。起動待ちはプロセスを立ち上げる直前から"
            "ヘルスチェックと設定確認を終えるまでで、重みをファイルから読む部分だけを切り出した値ではありません。"
            "稼働秒数はこの待ち時間と受付開始から停止記録までの合計です。割合は時間の合計同士で求めます。"
            "CPUとGPUの処理は並行した区間があります。全実験の経過時間や方式の速度は、この単純和だけからは分かりません。","",
            "## GPUはどの程度使われたか","",
            f'受付開始後に同じ実行で観測できた {summary["sampled"]} 起動の {summary["samples"]:,} 標本では、'
            f'使用率の平均が **{summary["mean_gpu"]}%**、0% が {summary["zero_gpu"]:,} 標本、'
            f'90%以上が {summary["high_gpu"]:,} 標本でした。残る {n-summary["sampled"]} 起動の使用率は未測定です。'
            f'採取は約5秒おきで、境界を含む最長の観測間隔は {summary["max_gap_s"]} 秒です。'
            "GPU全体の点ごとの値で、処理ごとの占有率やアイドル秒数には換算できません。","",
            "|測定時点|標本数|使用率の平均|0% の標本|90%以上の標本|",
            "|---|---:|---:|---:|---:|"]
    labels = ("受付開始後、同じ実行","受付開始後、別実行で観測","起動中、同じ実行",
              "起動中、別実行で観測","起動と起動の間","最初の起動前か最後の停止後")
    for name,r in zip(labels,d["server_parts"],strict=True):
        avg = "—" if r["mean_gpu"]=="-" else r["mean_gpu"]+"%"
        out.append(f'|{name}|{r["samples"]:,}|{avg}|{r["zero_gpu"]}|{r["high_gpu"]}|')
    out += ["","## モデルを切り替えたときの間隔","",
            "前のサーバーの停止時刻と、次のサーバーを起動した時刻の差です。起動して応答可能になるまでの秒数は別です。"
            "同じ実行かどうかは登録内容のハッシュで区別しました。間に検出器や他の作業が入る場合があります。","",
            "|実行の登録|モデル|隣り合う回数|間隔の中央値（秒）|5秒未満|GPU標本のある区間|",
            "|---|---|---:|---:|---:|---:|"]
    for i,r in enumerate(d["server_transitions"]):
        a,b = ("同じ"if i<2 else "異なる"),("交代"if i%2 else "同じ")
        out.append(f'|{a}|{b}|{r["pairs"]}|{r["median_s"]}|{r["under_5s"]}|{r["sampled"]}|')
    sampled = sum(x["samples"]>0 for x in gaps)
    sampled_d = sum(x["stage_d"] for x in gaps)
    out += ["",f'{len(gaps)} 区間のうちGPU標本を確認できたのは {sampled} 区間です。'
            f'この間に採取した {sum(x["samples"]for x in gaps):,} 標本のうち {sampled_d:,} 件には工程名 D が付いています。'
            "採取のない時間を0%で補っていません。間隔が長いときは [明細](server-gaps.tsv) の "
            "`stages` と [実行順](queue.md) を照合して、間にどんな仕事があったかを確認してください。","",
            "## 照合方法","",
            "- [起動別の記録](servers.tsv)で `root` と `server` を選びます。"
            "`root/servers/server/` 内の `start.json`、`ready.json`、`stop.json` と `root/gpu.jsonl` を使います。"
            "ファイルごとの復元用ZIP名とSHA-256、GPU記録の1始まりの行番号が付いています。"
            "GPU設定は `-ngl 99`、CPU設定は `-ngl 0` かつ画像処理のGPU委譲も解除したものです。",
            "- [過去の保存版を含む全起動](src/server_windows.tsv)では、同じ起動IDの記録を登録・日時・内容で照合します。"
            "同じサーバーに対する再試行を新しい起動とは数えません。[サーバーの終了処理](../experiments/015/vision.py)は"
            "応答処理の後にプロセスの停止を要求するため、終了コード単独で推論の失敗を判定せず、[応答記録](journals.md)を確認します。",
            "- [GPU記録の一覧](src/server_monitors.tsv)と[区間ごとの行番号](src/server_segments.tsv)で、"
            "別の実行に記録された同時刻の観測を区別します。同じ登録・同じ時刻の同じ標本は重複を除きます。"
            "1つの実行を使う場合は `serving` だけを取り出します。CPUの実行中も別の処理がGPUを使う場合があります。",
            "- [再構築手順](METHOD.md)に沿って、公開ZIPを取得した場所を指定します。"
            " `python -B -X utf8 catalog/server_capture.py --archives .local/evidence` でファイル索引と各ログのハッシュを検査し、"
            "同じ入力表を再現します。さらにZIP全体を照合するには `--hash-zips` を付けます。"
            "カタログの検算は `python -B -X utf8 catalog/build.py --check` です。",""]
    return "\n".join(out)


SNAPSHOT = "reproduce/inventory/server-times/"
CUTOFF = "2026-12-26T18:34:47.281492+00:00"


def baseline(d):
    """The Qwen/Gemma activity through the end of box-anchor-v1 is one fixed comparison."""
    cohort = [s for s in d["servers"] if stamp(s["stop"])<=stamp(CUTOFF)]
    check(len(cohort)==291 and len({x["registration_sha256"]for x in cohort})==140,"server cohort")
    rows = [r for r in d["server_gaps"] if stamp(r["start"])<stamp(CUTOFF)]
    gpu = [s for s in cohort if s["device"]=="GPU"]
    check(len(gpu)==268 and len(rows)==267 and gpu[-1]["stop"]==CUTOFF,"GPU cutoff")
    return {"duration.tsv":[totals([r for r in gpu if r["duration"]==k],"GPU","all",k)for k in BANDS],
            "model.tsv":[totals([r for r in cohort if r["device"]==dev and r["family"]==fam],dev,fam,"all")
                         for dev in ("GPU","CPU")for fam in ("Q","G")],
            "transitions.tsv":transitions(rows),
            "total.tsv":[totals(gpu,"GPU","all","all")]}


def verify(d,blobs):
    from journal_check import blob
    for name,data in baseline(d).items():
        check(blobs[SNAPSHOT+name].replace(b"\r\n",b"\n")==blob(data),"server comparison changed "+name)
