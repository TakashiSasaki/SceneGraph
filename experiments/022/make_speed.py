"""Build a single-GPU Colab replay from the frozen 017 request sampler and 018 serial code."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
from prepare import PREV, BASE, exact, reference


def build(rid, accelerator="T4"):
    if accelerator not in ("T4","L4"):raise ValueError("unsupported accelerator")
    if not re.fullmatch(r"sg022-fixed-[a-z0-9-]{5,28}",rid):raise ValueError("run ID")
    pins=json.loads((PREV/"records/sg017-assets-20261230-a1/result.json").read_bytes())["outputs"]
    spec=dict(run_id=rid,stage="single",base=BASE,machine_shape=accelerator,platform="colab",
              assets_sha256=pins["manifest_sha256"],server_sha256=pins["binary_sha256"],
              timeout_seconds=2100,enable_internet=True)
    worker=(PREV/"worker.py").read_text(encoding="utf8").split("def launch():")[0]
    worker=exact(worker,'str(exc)[:400]','str(exc).split("https://")[0][:180]')
    worker=exact(worker,"        traceback.print_exc()\n        raise\n",
                 '        traceback.print_tb(exc.__traceback__)\n        print("FAILED",report["error"],flush=True)\n        raise SystemExit(2) from None\n')
    main=reference()
    main=exact(main,'require(count>=1 and all("L4" in n.split() for n in names),"expected L4 hardware")',
               f'require(count==1 and all("{accelerator}" in n.split() for n in names),"expected one {accelerator}")')
    main=exact(main,"Single-device L4 reference",f"Single {accelerator} Colab replay")
    main=exact(main,'marker,=Path("/kaggle/input").rglob("verified-assets.json")','marker=download(root,report)')
    main=exact(main,'pins["linux/llama-server"]=file_hash(server)',
               'pins["linux/llama-server"]=file_hash(server)\n    require(pins["linux/llama-server"]==SPEC["server_sha256"],"server hash")')
    main=exact(main,'startup=load_json(obj.folder/"ready.json")',
               'build=load_json(obj.folder/"props.json")["build_info"],startup=load_json(obj.folder/"ready.json")')
    main=exact(main,'        print("READY",len(selected),flush=True)',
               '        print("READY",len(selected),flush=True)\n        require(all(s["build"].startswith("b13056") for s in out["servers"]),"wrong build")')
    main=exact(main,"def read_requests(cache):","def read_requests(root,cache):")
    main=exact(main,"        pool={k:{} for k in IMAGES}","        direct=full_requests(root,read)\n        pool={k:{} for k in IMAGES}")
    main=exact(main,"return warm,selected","return warm,selected,direct")
    main=exact(main,"warm,selected=read_requests(cache)","warm,selected,direct=read_requests(root,cache)")
    main=exact(main,"        measure(root.parent,target,v,servers,warm,selected,out)",
               "        measure(root.parent,target,v,servers,warm,selected,out)\n        full_measure(root.parent,target,servers,direct,out)")
    body=["SPEC = "+ascii(spec),worker]
    body.extend((PREV/name).read_text(encoding="utf8") for name in ("artifacts.py","gpu_common.py"))
    body.extend([main,(HERE/"single.py").read_text(encoding="utf8")])
    code=("\n".join(body).rstrip()+"\n").encode()
    compile(code,"worker.py","exec")
    return code,dict(spec,sha256=hashlib.sha256(code).hexdigest(),bytes=len(code))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("run_id")
    cli.add_argument("--accelerator",choices=("T4","L4"),default="T4")
    args=cli.parse_args()
    code,spec=build(args.run_id,args.accelerator)
    wd=HERE.parents[1]/".local/022"/args.run_id
    wd.mkdir(parents=True,exist_ok=False)
    (wd/"source.py").write_bytes(code)
    (wd/"request.json").write_bytes((json.dumps(spec,indent=2)+"\n").encode())
    print(json.dumps(spec))
