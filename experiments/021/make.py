"""Build a bounded, single-GPU continuation from the archived 018 notebook and receipts."""
import argparse
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
PREV=EXP/"018/records"
TUM="sg018-stage-tum-20261231-a3"
EGO="sg018-stage-ego-20261230-a2"
SCHEDULE={1363:TUM,944:TUM,1076:EGO}
CARDS=("T4","L4","A100")
WORK=EXP.parent/".local/021"

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def put(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        require(p.read_bytes()==data,"file differs "+p.name)
    else:
        with p.open("xb") as f:f.write(data)

def once(s,a,b):
    require(s.count(a)==1,"unexpected count for "+a[:42])
    return s.replace(a,b)

def build(rid,number,card,work_s,reserve=360,prior=None,reuse=None,checkpoint_every=10,
          gpu_fallbacks=False):
    require(re.fullmatch(r'sg021-[a-z0-9-]{5,44}',rid),"run ID")
    require(type(checkpoint_every) is int and 1<=checkpoint_every<=10,"checkpoint interval")
    require(type(gpu_fallbacks) is bool and (not gpu_fallbacks or (card=="T4" and not reuse)),
            "fallbacks apply to new T4 requests only")
    require(number in SCHEDULE and card in CARDS and 600<=work_s<=34000 and 180<=reserve<=1800,"bounds")
    base=PREV/SCHEDULE[number]
    prev=base
    if prior is not None:
        require(re.fullmatch(r'sg(?:021-|018-stage-(?:tum|ego)-)[a-z0-9-]{5,44}',prior)
                and prior!=rid,"predecessor ID")
        prev=PREV/prior
        if prev!=base and prior.startswith("sg018-"):
            parent=read(prev/"submission.json")["spec"]
            require(parent["run_id"]==prior and number in parent["continuations"] and
                    parent["resume"].get(base.name)==sha((base/"result.json").read_bytes()),
                    "not a direct continuation of the scheduled Kaggle run")
    old=read(base/"submission.json")
    raw=gzip.decompress((base/"source.py.gz").read_bytes())
    require(sha(raw)==old["code_sha256"],"original worker")
    original=old["spec"]
    line,body=raw.decode().split("\n",1)
    require(ast.literal_eval(line.removeprefix('SPEC = '))==original,"specification")
    before=(prev/"result.json").read_bytes()
    p=json.loads(before)
    require(sha(before)==read(prev/"outcome.json")["sha256"] and p["success"] and p["run_id"]==prev.name,
            "resume evidence")
    job,=[x for x in p["outputs"]["staged"] if x["number"]==number]
    require(not job["all_complete"] and p["base"]==original["base"] and
            p["outputs"]["media_sha256"]==original["media_sha256"],"invalid continuation")
    old_job=read(prev/f"stage-{number:04d}.json")
    require(old_job["archive"]==job["archive"] and
            sha((prev/f"stage-{number:04d}.json").read_bytes())==job["receipt_sha256"],"job receipt")
    media=read(PREV/original["media_run"]/"result.json")
    marker=dict(run_id=media["run_id"],files=media["outputs"]["files"])
    versions=read(base/"result.json")["versions"]
    pins={k:versions[k] for k in ("numpy","pillow","requests","torch","transformers")}
    spec=dict(original,run_id=rid,jobs=[number],continuations=[number],resume={p["run_id"]:sha(before)},
              prior_b64=base64.b64encode(before).decode(),media_index=marker,packages=pins,
              machine_shape=card,platform="colab",work_s=work_s,reserve_s=reserve,
              timeout_seconds=work_s+reserve+300)
    # Keep the registered calculation and audit. Only the input transport and VM differ.
    body=once(body,'def launch():','def unused_kaggle_launch():')
    body=once(body,'all({"T4","L4"} & set(n.split()) for n in names)',
              'all(any(k in n.split() for k in ("T4","L4","A100")) for n in names)')
    body=once(body,'1<=len(cards)<=2','len(cards)==1')
    body=once(body,'out["fallback"]=any("T4" in n.split() for n in names)',
              'out["fallback"]=SPEC["machine_shape"] not in names[0].split()')
    if card=="A100" or reuse or gpu_fallbacks:
        body=once(body,'all(any(k in n.split() for k in ("T4","L4","A100")) for n in names)',
                  'allowed_cards(names)')
        body=once(body,'SPEC["machine_shape"] not in names[0].split()','SPEC["machine_shape"]!=gpu_family(names[0])')
        body=(EXP/"018/gpu_choice.py").read_text(encoding="utf8")+"\n"+body
    body=once(body,'mount=Path("/kaggle/input")','mount=restore_work(root,target,report)')
    body=once(body,'extra=av_install(root,wheel)','extra=install_and_check(root,wheel,report)')
    body=once(body,'require(file_hash(lib)==info["files"][lib.name],"codec mismatch")',
              'require(file_hash(lib)==out["zlib_ng"]["library_sha256"],"codec mismatch")')
    # Limit output to safe failure details and retain line numbers for diagnostics.
    body=once(body,'report[\'error\'] = type(exc).__name__ + ": " + str(exc)[:400]',
              'report["error"] = type(exc).__name__ + ": " + str(exc).split("https://")[0][:200]')
    body=once(body,"        traceback.print_exc()\n        raise\n",
              '        traceback.print_tb(exc.__traceback__)\n        print("ERROR",report["error"],flush=True)\n        raise SystemExit(2) from None\n')
    lane=[l for l in body.splitlines() if l.startswith("LANE = ")]
    require(len(lane)==1,"missing lane")
    lane_code=ast.literal_eval(lane[0].split(" = ",1)[1])
    require(sha(lane_code.encode())==read(base/"result.json")["outputs"]["lane_sha256"],"lane identity")
    # Snapshot at a clean frame boundary. Only the final offline replay seals a result.
    lane_code=once(lane_code,'            for _ in frames:', '            for index,_ in enumerate(frames):')
    lane_code=once(lane_code,'                yield next(source)', '''                yield next(source)
                if (index+1)%10==0:
                    step=target/("checkpoint-%04d"%(index+1))
                    step.mkdir()
                    receipt=archive(folder,step)
                    put(step/"receipt.json",receipt)
                    print("CHECKPOINT",index+1,receipt["bytes"],receipt["sha256"],flush=True)''')
    if checkpoint_every!=10:
        lane_code=once(lane_code,"if (index+1)%10==0:",f"if (index+1)%{checkpoint_every}==0:")
    compile(lane_code,"lane.py","exec")
    body=once(body,lane[0],"LANE = "+repr(lane_code))
    rank=(EXP/"017/rank.py").read_text(encoding="utf8")
    codec=rank[rank.index('ZNG_SHA='):rank.index("DECODER =")]
    extra=(HERE/"colab_stage.py").read_text(encoding="utf8")
    if reuse:
        require(re.fullmatch(r'sg021-[a-z0-9-]{5,44}',reuse) and reuse!=rid,"invalid cache source")
        cached=read(PREV/reuse/"result.json")
        outputs=cached["outputs"]
        require(cached["success"] and cached["run_id"]==reuse and outputs["installed"]==pins and
                outputs["pins_sha256"]==p["outputs"]["pins_sha256"],"incompatible cache")
        cached_job=outputs["staged"][0]
        ds=read(PREV/reuse/f"stage-{cached_job['number']:04d}.json")["args"][0]
        spec["reuse"]={"from":reuse,"dataset":ds,"wheels":outputs["wheels"],"zlib_ng":outputs["zlib_ng"]}
        extra+="\n"+(HERE/"reuse.py").read_text(encoding="utf8")
        body=once(body,"mount=restore_work(root,target,report)","mount=restore_cached(root,target,report)")
    body=once(body,'if __name__ == "__main__":',codec+"\n"+extra+'\nif __name__ == "__main__":')
    source=("SPEC = "+ascii(spec)+"\n"+body).encode()
    compile(source,"source.py","exec")
    request=dict(run_id=rid,number=number,accelerator=card,work_s=work_s,reserve=reserve,
                 previous=prev.name,prior_frames=job["records"]//2,frames=job["frames"],
                 name=job["archive"]["name"],sha256=sha(source),bytes=len(source),
                 timeout_seconds=spec["timeout_seconds"],lane_sha256=sha(lane_code.encode()))
    if reuse:request["reuse"]=reuse
    if gpu_fallbacks:request["fallback_specs"]=list(CARDS[1:])
    if checkpoint_every!=10:request["checkpoint_every"]=checkpoint_every
    return source,request

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("run_id")
    cli.add_argument("number",type=int,choices=SCHEDULE)
    cli.add_argument("card",choices=CARDS)
    cli.add_argument("--work",type=int,required=True)
    cli.add_argument("--reserve",type=int,default=360)
    cli.add_argument("--prior")
    cli.add_argument("--gpu-fallbacks",action="store_true",
                     help="new T4 request with L4 and A100 alternatives, including suffixed A100 model names")
    cli.add_argument("--checkpoint-every",type=int,default=10,help="save a cumulative snapshot after 1 to 10 new frames")
    cli.add_argument("--reuse",help="Colab run that supplied the verified cache on this same VM")
    cli.add_argument("--out",type=Path,default=WORK)
    a=cli.parse_args()
    data,r=build(a.run_id,a.number,a.card,a.work,a.reserve,a.prior,a.reuse,a.checkpoint_every,a.gpu_fallbacks)
    put(a.out/a.run_id/"source.py",data)
    put(a.out/a.run_id/"request.json",(json.dumps(r,indent=2)+"\n").encode())
    print(json.dumps(r))
