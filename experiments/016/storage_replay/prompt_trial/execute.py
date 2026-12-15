"""One new chronological prompt on ten original questions. No references or prior answers in this process."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE/".local"/"ordered-v1"
sys.path.insert(0,str(HERE.parents[1]/"storage_media"))
import sequence_qa as qa
from sequence_qa import log,vision

BASE_SHA="e03216caf7b44ccf81214bc8bf1cfc13ab5d12a7b0520924946c0c85f713d728"
QUESTIONS=tuple(f"u{i:02d}-q{j:02d}" for i in range(1,6) for j in (2,3))
CAP=40
PROMPT="""同じ場面の画像を撮影順に読み、最後のコマまでを使って次の質問に日本語で答えてください。
左上から右へ、行末で次の行へ進みます。Fで始まる記号はコマID、Hは頭部、Lは左手首、Rは右手首、sは経過秒です。同時点の別視点は同じ出来事として扱います。
最初に、質問の対象そのものを最後に直接確認できるコマを探します。容器や周囲だけが見える時点とは区別してください。
次に、開閉、移動、出し入れが見える場合は前後のコマを確認します。手に持つことと置いたこと、残った物と取り出した物を区別してください。
evidence_frames には、この判断に必要な対象の直接確認、変化の前後、その後の容器だけの目撃や、確認が途切れる場面のIDを撮影順で挙げてください。該当するものだけを重複なく最大6件。なければ空配列にしてください。
answer では各根拠のコマIDを添えて、何が直接見え、どこから推測か、何が未確認かを簡潔に説明してください。隠れた中身、別の個体との同一性、見えない間の出来事を断定しないでください。
category は質問の答え自体が直接見えるなら visible、移動や対応をたどった探索候補なら inferred、求められた事実を判断できないなら unknown です。最後に見た状況だけが分かり答えは不明なら unknown にします。
position は具体的な場所または探索候補を短く、不明なら空文字にします。JSONだけを出力してください。
質問　{text}"""


def require(ok,message):
    if not ok:
        raise ValueError(message)


def request(model,qid_text,pixels,codes):
    schema=vision.obj(category=vision.enum(qa.STATUS),
                      evidence_frames=vision.arr(vision.enum(list(codes)),min(6,len(codes))),
                      position={"type":"string"},answer={"type":"string"})
    return vision.request(model,PROMPT.format(text=qid_text),pixels,schema)


def jobs():
    folder=qa.location("storage-qa-v1")
    require(log.sha(folder/"tasks.jsonl")==BASE_SHA and
            log.digest(log.read(folder/"config.json"))==log.digest(qa.config()),"original experiment changed")
    # Only the input metadata are retained. No model output, scoring or provisional annotations.
    base={t["task_id"]:t["meta"] for t in log.stream_rows(folder/"tasks.jsonl")}
    prompts,frames=qa.load_inputs()
    questions=[q for q in prompts if q["query_id"] in QUESTIONS]
    require(tuple(q["query_id"] for q in questions)==QUESTIONS,"question filter")
    tasks={}
    for q in questions:
        qid=q["query_id"]
        for view in qa.MODES:
            pixels,codes=qa.panel(qa.select(q,frames,view))
            for model in qa.MODELS:
                old=base["SEQ-"+model+"-"+view+"/"+qid]
                before=qa.make_request(model,q,pixels,codes)
                spec=request(model,q["text"],pixels,codes)
                require(old["codes"]==codes and old["at_ms"]==q["at_ms"]
                        and old["panel_sha256"]==log.digest(pixels) and old["spec_sha256"]==log.digest(before)
                        and all(spec[k]==before[k] for k in before if k!="prompt"),"unmatched input "+qid)
                key=f"ORDER-{model}-{view}/{qid}"
                info=dict(codes=codes,at_ms=q["at_ms"],segment=q["segment"],
                          panel_sha256=log.digest(pixels),spec_sha256=log.digest(spec))
                tasks[key]=(spec,pixels,info)
    require(len(tasks)==len({info["spec_sha256"] for _,_,info in tasks.values()})==CAP,"request count")
    return tasks


def registration(work):
    base=qa.config()
    return dict(**{k:v for k,v in base.items() if k!="task"},task="storage_ordered_v1",cap=CAP,
                prompt=PROMPT,source_tasks=BASE_SHA,program=log.sha(Path(__file__)),
                inputs_by_task={tid:log.digest(meta) for tid,(_,_,meta) in work.items()})


def registered():
    work=jobs()
    cfg=registration(work)
    require(log.digest(cfg)==log.read(HERE/"registration.json")["config_sha256"],"unregistered inputs")
    return cfg,work


def prohibit_retry(journal,tid,spec,pixels,meta,server):
    """Consume the budget at attempt start, even if power loss leaves no reply."""
    attempts=journal.tries.get(tid,[])
    require(len(attempts)<=1,"duplicate earlier attempt")
    if attempts:
        start=attempts[0]
        aid=start["attempt_id"]
        answer=journal.folder/"raw"/aid[:2]/aid/"output.json"
        if aid not in journal.done and not answer.exists():
            log.write(answer,dict(result=None,outcome="interrupted",error="No committed output; cap used",
                                  retryable=False,duration_s=None,request_sha256=start["request_sha256"]))
        if answer.exists():
            require(not log.read(answer)["retryable"],"retryable state not permitted")
    def send(folder):
        require(not attempts and len(journal.tries[tid])==1 and sum(map(len,journal.tries.values()))<=CAP,
                "additional request forbidden")
        try:
            return qa.call(server,folder,spec,pixels,meta["codes"])
        except Exception as exc:
            return dict(_outcome="transport_error",reason=type(exc).__name__)
    journal.execute(tid,spec,send,cacheable=False)
    require(len(journal.tries[tid])==1,"multiple attempts")


def run(stages):
    require(stages and len(set(stages))==len(stages) and set(stages)<={"prepare","Q","G"},"stage")
    cfg,work=registered()
    with log.lock(ROOT/"qa.lock"):
        path=ROOT/"config.json"
        if not path.exists():
            log.write(path,cfg)
        require(log.digest(cfg)==log.digest(log.read(path)),"configuration drift")
        j=log.Journal(ROOT,log.digest(cfg))
        for tid,(_,_,meta) in work.items():
            name,qid=tid.split("/")
            j.plan(tid,name,"sequence_qa",qid,meta=meta)
        require(j.tasks.keys()==work.keys() and j.tries.keys()<=work.keys()
                and all(len(v)==1 for v in j.tries.values()),"unexpected ledger")
        print(j.snapshot(),flush=True)
        for model in stages:
            if model=="prepare":
                continue
            pending=[t for t in work if t.startswith("ORDER-"+model+"-") and
                     j.tasks[t]["state"] in ("planned","running")]
            if not pending:
                continue
            qa.check_server_files(model,cfg)
            with vision.Server(model,ROOT).running() as server:
                for tid in pending:
                    prohibit_retry(j,tid,*work[tid],server)
                    print(tid,j.tasks[tid]["outcome"],flush=True)
                    j.snapshot()
        return j.snapshot()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stages",nargs="+",choices=["prepare","Q","G","check"])
    stages=p.parse_args().stages
    if stages==["check"]:
        cfg,items=registered()
        print(log.digest(cfg),len(items),"requests matched")
    else:
        print(run(stages))
