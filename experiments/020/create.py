"""Build a self-contained Colab script using 019's inference and images."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"019"
sys.path.insert(0,str(PREV))
from build import assemble
from verify import sha, packed, put

MODEL="google/gemma-4-E4B-it"
REV="292a7e278a400932df35f9fd4b1501edd04133a5"
SHAPES={"V6E1":"tpu","V5E1":"tpu","L4":"gpu","T4":"gpu","A100":"gpu","G4":"gpu","NONE":"cpu"}


def once(s,old,new):
    if s.count(old)!=1:
        raise ValueError("different source "+old[:24])
    return s.replace(old,new)


def source(rid, accelerator, kind="full"):
    if not re.fullmatch(r"sg020-[a-z0-9-]{5,44}",rid):
        raise ValueError("invalid ID")
    original=assemble(rid,"None",kind).decode()
    line,body=original.split("\n",1)
    spec=ast.literal_eval(line.removeprefix("SPEC = "))
    spec.update(model=MODEL,model_rev=REV,backend=SHAPES[accelerator],accelerator=accelerator)
    body=once(body, "def task(report):", (HERE/"colab_io.py").read_text(encoding="utf8").strip()+"\n\n\ndef task(report):")
    body=once(body, "assert device in ('cpu', 'tpu')", "assert device in ('cpu', 'tpu', 'gpu')")
    body=once(body,"files = list(Path('/kaggle/input').rglob('model.safetensors'))",
                    "files = [weights_for_colab(report, dev)]")
    body=once(body, "Path('/kaggle/working/result.json')", "Path('/content/'+SPEC['run_id']+'.json')")
    # Exceptions are stored as sanitized class names and frame locations.
    body=once(body, "        raise\n    finally:\n        report.update(finished_utc",
                    "        raise SystemExit(2) from None\n    finally:\n        report.update(finished_utc")
    code=("SPEC = "+ascii(spec)+"\n"+body).encode()
    compile(code,"source.py","exec")
    return code


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("run_id")
    cli.add_argument("accelerator",choices=list(SHAPES))
    cli.add_argument("--kind",choices=("full","control"),default="full")
    cli.add_argument("--out",type=Path,default=HERE.parents[1]/".local/020")
    args=cli.parse_args()
    code=source(args.run_id,args.accelerator,args.kind)
    dest=args.out/args.run_id
    put(dest/'source.py',code)
    request=dict(run_id=args.run_id,accelerator=args.accelerator,kind=args.kind,
                 sha256=sha(code),bytes=len(code),model_rev=REV)
    put(dest/'request.json',packed(request))
    print(json.dumps(request))
