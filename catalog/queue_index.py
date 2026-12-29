"""Link the common 015/016 dispatch list to its public, chronological log partitions."""
import ast
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
import gzip
import json
import re

from queue_capture import DEST,require,sha

PLAN="experiments/development-01.txt"
DISPATCH="experiments/dispatch.py"
TUM_FINAL="reproduce/inventory/direct-replies/tum/closed/dispatch.json.gz"
TUM_SUMMARY=TUM_FINAL.replace("dispatch.json.gz","summary.json.gz")
NEEDED={PLAN,DISPATCH,TUM_FINAL,TUM_SUMMARY}


def final_tum(runs):
    row,=[r for r in runs if r["latest"] and r["path"]=="experiments/016/runs/tum-k2-v1/summary.json"]
    return row

PATTERN=re.compile(r"dispatch-(?:(\d+)-)?(\d+)")
EMPTY="-"


def entries(blobs):
    """Read the dispatcher's alias table as data. Never import or execute a job."""
    names,=[ast.literal_eval(n.value) for n in ast.parse(blobs[DISPATCH]).body
            if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
            and n.targets[0].id=="PROGRAMS"]
    for line,raw in enumerate(blobs[PLAN].decode("utf8").splitlines(),1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        job=raw.split()
        script=names.get(job[0],job[0])
        require(re.fullmatch(r"01[56]/[a-zA-Z0-9_./-]+\.py",script) and ".." not in script,"bad program")
        yield line, job, "experiments/"+script


def job_key(job,digest):
    return sha(json.dumps([job,digest],sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8"))


def part_range(name):
    match=PATTERN.fullmatch(name)
    require(match,"unexpected dispatch ZIP "+name)
    first,last=match.groups()
    return int(first or 1),int(last)


def observations(proof,assets,indices):
    require(set(proof)=={k for k in assets if k.startswith("dispatch-")},"missing dispatch archive")
    previous=0
    for package in sorted(proof,key=part_range):
        row=proof[package]
        ref=indices[package]
        index=row["index"].encode("utf8")
        spec=assets[package]
        require(sha(index)==ref["index_sha256"] and spec["sha256"]==ref["archive_sha256"],
                "different dispatch index "+package)
        table=json.loads(index)
        paths={f:(h,n) for f,h,n in table}
        require(len(paths)==len(table)==spec["files"],"repeated or missing file")
        first,last=part_range(package)
        require(first==previous+1<=last,"missing or overlapping log segment")
        prefix=".local/replay-logs/development-01-"+("through-" if first==1 else str(first)+"-")+str(last)+"/"
        events=row["events"].encode("utf8")
        require(paths.pop(prefix+"events.jsonl",None)==(sha(events),len(events)),"wrong recorded events")
        used=set()
        for lineno,line in enumerate(events.splitlines(),1):
            e=json.loads(line)
            if e["event"] in ("waiting_gpu","paused","drained"):
                yield package,lineno,e,None
                continue
            require(e["event"] in ("start","error","done"),"unrecognised event")
            idx=int(e["log"].split("-")[0])
            require(first<=idx+1<=last and e["log"]==f"{idx:03d}-"+e["key"][:10]+".log",
                    "invalid log name "+e["log"])
            logfile=prefix+e["log"]
            used.add(logfile)
            yield package,lineno,e,(logfile,*paths[logfile])
        require(all(p in used or package=="dispatch-349" and p.startswith(prefix+"014-") and
                    p.endswith(".log") for p in paths),"unexplained extra log")
        previous=last


def final_records(payload,plan):
    """The last command and pause were archived directly in Git, after the ZIP series."""
    saved=json.loads(payload)
    for name in ("events","log"):
        require(sha(saved[name].encode("utf8"))==saved[name+"_sha256"],"different TUM "+name)
    events=[json.loads(line) for line in saved["events"].splitlines()]
    require([e["event"] for e in events]==["start","error","start","done","paused"],
            "missing TUM restart or pause")
    for i,e in enumerate(events,1):
        pause=e["event"]=="paused"
        r=plan[472 if pause else 471]
        require(classify(e,r)=="exact","TUM event differs from planned command")
        log=None
        if not pause:
            require(e["log"]==saved["log_name"]=="471-"+e["key"][:10]+".log","wrong TUM log")
            log=(e["log"],saved["log_sha256"],len(saved["log"].encode("utf8")))
        yield "git-tum-472",i,e,log


def calendar(iso):
    t=datetime.fromisoformat(iso)
    require(t.utcoffset()==timedelta(0),"missing UTC offset")
    return t


def classify(event,plan_row):
    if event["key"]==plan_row["dispatch_sha256"]:
        require(" ".join(event["job"])==plan_row["command"],"same key with a different command")
        return "exact"
    return "other_key" if " ".join(event["job"])==plan_row["command"] else "other_command"


def attempts(records,plan):
    """Log numbers are reused. Preserve errors without attaching them to unrelated commands."""
    opened=None
    previous=None
    done=0
    history=[]
    notes=[]
    for package,number,e,log in records:
        phase=e["event"]
        t=calendar(e["utc"])
        require(not previous or t>=previous,"dispatch clock moved backwards")
        previous=t
        if phase in ("paused","waiting_gpu","drained"):
            require(opened is None,"pause inside a job")
            notes.append(dict(event=phase,utc=e["utc"],package=package,line=number,dispatch_sha256=e["key"],
                              command=" ".join(e.get("job",[])) or EMPTY))
            continue
        if phase=="start":
            require(opened is None,"simultaneous dispatch")
            opened=(package,number,e)
            continue
        require(opened and opened[0]==package,"missing start")
        _,begin,old=opened
        require(all(e[k]==old[k] for k in ("job","key","pid","log")) and
                (phase=="done")== (e["exit"]==0),"inconsistent exit evidence")
        opened=None
        position=1+int(e["log"].split("-")[0])
        require(position==done+1<=len(plan),"unexpected dispatch position")
        found=classify(e,plan[position-1])
        if phase=="done":
            require(found=="exact","done command or Git script hash differs")
            done+=1
        duration=t-calendar(old["utc"])
        history.append(dict(attempt=len(history)+1,number=position,match=found,event=phase,
                            start_utc=old["utc"],end_utc=e["utc"],elapsed_s=f"{duration.total_seconds():.6f}",
                            exit=e["exit"],command=" ".join(e["job"]),dispatch_sha256=e["key"],package=package,
                            start_line=begin,end_line=number,log=log[0],log_sha256=log[1],log_bytes=log[2]))
    require(not opened and done and history[-1]["event"]=="done","unfinished segment")
    return history,notes


def plan_rows(blobs,mapping,studies,questions):
    qids={r["id"] for r in questions}
    require(all(r["study"] in studies and r["question"] in qids for r in mapping),"unknown analysis route")
    require(len({r["name"] for r in mapping})==len(mapping),"duplicate dispatch group")
    options=defaultdict(list)
    checks={}
    for line,job,script in entries(blobs):
        if script not in checks:
            checks[script]=sha(blobs[script])
            for rule in mapping:
                if any(fnmatchcase(script[12:-3],k) for k in rule["scripts"].split()):
                    options[script].append(rule)
        arg=" ".join(job[1:])
        hits=[r for r in options[script] if any(fnmatchcase(arg,p) for p in r["arguments"].split("|"))]
        require(len(hits)==1,"missing or ambiguous route "+" ".join(job))
        target=hits[0]
        yield dict(line=line,series=script[12:15],group=target["name"],study=target["study"],
                   question=target["question"],command=" ".join(job),script=script,script_sha256=checks[script],
                   dispatch_sha256=job_key(job,checks[script]))


def collect(blobs,source,assets,questions,studies):
    mapping=source("queue_routes")
    plan=list(plan_rows(blobs,mapping,studies,questions))
    require(len(plan)==len({r["dispatch_sha256"] for r in plan})==len({r["command"] for r in plan}),"duplicate jobs")
    proof=json.loads(gzip.decompress(DEST.read_bytes()))
    idx={r["package"]:r for r in source("archive_indices")}
    records=list(observations(proof,assets,idx))+list(final_records(blobs[TUM_FINAL],plan))
    history,notes=attempts(records,plan)
    successful={r["number"]:r for r in history if r["event"]=="done"}
    require(len(successful)==max(part_range(k)[1]for k in proof)+1,"unaccounted range")
    errors=Counter(r["number"] for r in history if r["event"]=="error" and r["match"]=="exact")
    queue=[]
    groups=defaultdict(list)
    for i,r in enumerate(plan,1):
        ref=successful.get(i,{})
        row=dict(number=i,state="完了記録あり" if ref else "完了記録なし",**r,
                 errors_same_key=errors[i],**{k:ref.get(k,EMPTY)
                 for k in ("start_utc","end_utc","elapsed_s","package","log","start_line","end_line")})
        queue.append(row)
        groups[row["group"]].append(row)
    summary=[]
    for rule in mapping:
        group=rule["name"]
        members=groups[group]
        closed=[r for r in members if r["package"]!=EMPTY]
        require(members,"empty dispatch group "+group)
        summary.append(dict(group=group,series=members[0]["series"],study=rule["study"],question=rule["question"],
                        planned=len(members),closed=len(closed),unpublished=len(members)-len(closed),
                        first=members[0]["number"],last=members[-1]["number"],
                        next_number=members[len(closed)]["number"] if len(closed)<len(members) else EMPTY,
                        success_s=f"{sum(float(r['elapsed_s']) for r in closed):.3f}" if closed else EMPTY))
    require(all(len({r["series"] for r in block})==1 for block in groups.values()),"mixed experiment group")
    return dict(queue=queue,queue_groups=summary,queue_attempts=history,queue_events=notes)


def page(d,studies,clean,study_link):
    queue=d["queue"]
    groups=d["queue_groups"]
    history=d["queue_attempts"]
    errors=[r for r in history if r["event"]=="error"]
    done=len(history)-len(errors)
    when=calendar(history[-1]["end_utc"]).astimezone(timezone(timedelta(hours=9)))
    counts=Counter(r["match"]for r in errors)
    success_s=sum(float(r["elapsed_s"]) for r in history if r["event"]=="done")
    failed_s=sum(float(r["elapsed_s"]) for r in errors)
    lines=["# どの工程まで公開記録を確認できるか","",
           "[問いから探す](questions.md) ｜ [結果カタログ](README.md) ｜ [実行元の予定表](../"+PLAN+") ｜ "
           "[工程ごとの完了記録](queue.tsv) ｜ [目的別集計](queue-groups.tsv) ｜ "
           "[開始と終了](queue-attempts.tsv) ｜ [一時停止など](queue-events.tsv)","",
           f"**予定{len(queue):,}工程のうち、公開ZIPとGitで完了を確認したのは{done:,}工程です。** "
           f"最後に収録した終了は{when:%Y年%m月%d日 %H時%M分} JST。"
           "実験015・016の共通実行リストだけが対象です。001〜014、単独実行、集計後の追試は[全体の索引](README.md#series)を参照してください。","",
           f"{len(groups)}分類のうち{sum(not g['unpublished']for g in groups)}分類は全工程、"
           f"{sum(bool(g['unpublished'] and g['closed'])for g in groups)}分類は一部の工程で完了を確認しました。"
           f"成功した処理の開始から終了までの合計は{success_s/3600:,.2f}時間、"
           f"失敗した{len(errors)}回は{failed_s/60:,.1f}分です。"
           "停止中の時間や処理の切り替えを除き、モデル読み込み・推論・採点・照合を含みます。GPUの稼働時間とは区別します。","",
           "|対象|予定|完了記録あり|完了記録なし|完了分の時間|","|---|---:|---:|---:|---:|"]
    lines[6:6] = ["**今回の区切り**　[工程472の記録](../reproduce/inventory/direct-replies/tum/closed/README.md)でTUMの再判定まで終了しました。"
                  f"次の工程に入る前に停止し、残り{len(queue)-done:,}工程は保留としました。"
                  "全工程の消化を分析の前提にしません。"
                  " [直接生成の比較](questions.md#tum-both-graphs) ／ [再判定と未送信](../reproduce/inventory/direct-replies/tum/rechecks/README.md)","",
                  "**中断を含む時間**　工程472はQwenの直接生成を終え、Gemmaの開始時に空き容量の検査で中断しました。"
                  "このため、下記の失敗時間にも採用した出力の生成時間が含まれます。"
                  "再開後の成功分だけでは工程全体の負荷を表せません。",""]
    for series in ("015","016"):
        entries=[r for r in queue if r["series"]==series]
        ready=[r for r in entries if r["package"]!=EMPTY]
        seconds=sum(float(r["elapsed_s"])for r in ready)
        lines.append(f"|実験{series}|{len(entries):,}|{len(ready):,}|{len(entries)-len(ready):,}|{seconds/3600:,.2f}時間|")
    lines.extend(["","- **完了記録あり**　開始と終了が同じコマンド、実行キー、プロセス、ログ名に対応し、終了値が0の工程です。"
                  "認識が成功した数や正解数は各結果表で調べます。",
                  "- **完了記録なし**　収録時点では終了を裏付けるログを公開していません。別の工程や単独の実行ですでに一部の結果がある場合もあります。"
                  "停止前後の記録は[進捗の末尾](../experiments/PROGRESS.md)に残しています。",
                  "- **分析の入口**　関連する問いと資料を案内します。個々の行がリンク先の表を直接生成したとは限りません。"
                  "複数回の集計・検算、同じ画像を使う条件を独立した評価標本に数えないでください。",
                  "- **工程番号**　先頭が1です。ログ名の先頭は0です。同じ番号が過去の別の計画にも使われます。"
                  "完了状況は番号だけで決めず、[実行器](../"+DISPATCH+")と同じく引数と実行スクリプトのSHA-256を照合します。",
                  "", "## 目的別に調べる","",
                  "残る工程の多い順です。「次」はその分類で完了記録がない最初の工程番号です。"
                  "1工程の所要時間には大きな差があるため、件数の割合から残り時間を推定しないでください。","",
                  "|対象と分析手順|完了 / 予定|次|調べる資料|","|---|---:|---:|---|"])
    for g in sorted(groups,key=lambda r:(-r["unpublished"],r["first"])):
        link=f"[{clean(g['group'])}](questions.md#{g['question']})"
        n=g["next_number"]
        step=EMPTY if n==EMPTY else f"[{n}](../{PLAN}#L{queue[n-1]['line']})"
        lines.append(f"|{g['series']} {link}|{g['closed']} / {g['planned']}|{step}|{study_link(studies[g['study']])}|")
    statuses={"exact":"同じ実行キー","other_key":"引数は同じ、実行キーが別","other_command":"別のコマンド"}
    lines.extend(["","## 途中のエラーの確認","",
                  f"同じ実行キーで終了値0を確認したものが{counts['exact']}回、同じ引数でキーが異なるものが{counts['other_key']}回、"
                  f"同じ番号が別のコマンドに振られたものが{counts['other_command']}回です。"
                  "後の2種類から、失敗した元の条件をそのまま再実行したとは判断できません。"
                  "ログが同じときは開始と終了の行番号で試行を区別します。","",
                  "|番号|現在の予定との関係|終了値|失敗時のコマンド|公開記録と終了行|",
                  "|---:|---|---:|---|---|"])
    for r in errors:
        lines.append(f"|{r['number']}|{statuses[r['match']]}|{r['exit']}|`{clean(r['command'])}`|"
                     f"{r['package']} の {r['end_line']} 行|")
    lines.extend(["","## 手元での抽出例","",
                  "実行の成否を調べるときは `queue-attempts` を使います。条件ごとの回答状態や未出力は"
                  "[画像別の記録](records.md)と[推論履歴](journals.md)を参照してください。","",
                  "~~~powershell",
                  "python -X utf8 catalog/query.py queue-groups --where question=sampling --columns group,closed,planned,next_number",
                  "python -X utf8 catalog/query.py queue --where question=grid --limit 5 --columns number,state,command,package",
                  "python -X utf8 catalog/query.py queue-attempts --where event=error --columns number,match,command,log,end_line",
                  "~~~","",
                  "[再検証手順](METHOD.md) ｜ [配布ZIP](packages.tsv) ｜ [実行スクリプトから問いへの対応](src/queue_routes.tsv)"])
    return "\n".join(lines)
