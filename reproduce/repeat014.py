"""New experiment 014 trials, using the frozen Qwen candidates from 004 and original 014 prompts."""
import argparse
from pathlib import Path
import re
import subprocess
import sys

from models import ROOT, EX, RUNTIME, models, setup
from restore import require, sha
sys.path.insert(0,str(EX/"015"))
from sg_log import digest, lock, packed, read, stream_rows, write

SOURCE = EX/"014"
GEMMA = "Path('C:/LocalLLM/models/gemma-4-E4B-it-Q4_K_M.gguf')"
FULL = "run_full_image_v2.py"
PAIRS = "run_pairs_v2.py"
SCORE = "analyze_v2.py"


def pin(path, raw):
    if not path.exists():
        write(path,raw)
    require(path.read_bytes()==raw,"changed trial input "+str(path))


def prepare(folder,smoke):
    require(folder.resolve()==folder and folder.parents[1]==ROOT,"trial must be a direct child of .local")
    prior = read(SOURCE/"preflight.json")
    require(prior["checks_ok"] and prior["images"]==40 and prior["candidate_pairs"]==1102,
            "different registration")
    setup({"Q","G","runtime"},offline=True)
    require(prior["runtime_sha256"]==sha(RUNTIME/"llama-server.exe"),"server checksum")
    assets = [(p,a) for m,p,a in models() if m in ("Q","G")]
    for old,(path,info) in zip(prior["weights"],assets,strict=True):
        require(old["expected"]==old["actual"]==info["sha256"],"unexpected weights")
        old["path"] = str(path)
    scripts = {}
    for name in (FULL,PAIRS,SCORE):
        # The historical code derives the repository root from H.parents[1].
        # Only replace the one machine-specific executable input in its private copy.
        script = (SOURCE/name).read_text("utf8")
        require(script.count("R=H.parents[1]")==1 and script.count(GEMMA)==int(name!=SCORE),
                "different program layout")
        adjusted = script.replace(GEMMA, "R/'.local/weights/models/gemma-4-E4B-it-Q4_K_M.gguf'").encode()
        compile(adjusted,name,"exec")
        scripts[name] = adjusted
    evidence = dict(scope="first image and pair" if smoke else "40 images and 1102 pairs",
                    preflight=sha(SOURCE/"preflight.json"),pairs=sha(SOURCE/"pairs.jsonl"),
                    scripts={k:dict(original=sha(SOURCE/k),trial=digest(v)) for k,v in scripts.items()},
                    annotations=sha(EX/"003/annotations.jsonl"),aliases=sha(EX/"003/config.json"),
                    image_list=sha(EX/"003/images.jsonl"))
    pin(folder/"repeat.json",packed(evidence)+b"\n")
    pin(folder/"preflight.json",packed(prior)+b"\n")
    pin(folder/"pairs.jsonl",(SOURCE/"pairs.jsonl").read_bytes())
    for n,data in scripts.items():
        pin(folder/n,data)
    known = {}
    for item in prior["dataset"]:
        key = item["id"]
        require(re.fullmatch("[0-9a-f]{16}",key) and key not in known,"bad candidate id")
        require(sha(EX/"003/images"/(key+".jpg"))==item["expected_sha256"]==item["image_sha256"],
                "different image "+key)
        require(sha(EX/"004/runs/direct1536"/(key+"-direct.json"))==item["candidate_sha256"],
                "different frozen objects "+key)
        known[key] = item
    pairs = list(stream_rows(folder/"pairs.jsonl"))
    require(len(known)==40 and len(pairs)==len({p["key"] for p in pairs})==1102,"wrong trial size")
    for item in pairs:
        name = item["crop_path"]
        require(re.fullmatch(r"crops/[a-zA-Z0-9_-]+\.jpg",name) and
                known[item["image_id"]]["image_sha256"]==item["image_sha256"],"bad crop record")
        raw = (SOURCE/name).read_bytes()
        require(digest(raw)==item["crop_sha256"],"different crop "+name)
        pin(folder/name,raw)
    print("verified 40 image and candidate files, 1102 crops, models and staged scripts",folder,flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--smoke",action="store_true",help="Run the first photo and pair only, no aggregate score")
    cli.add_argument("--prepare-only",action="store_true")
    args = cli.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]{1,32}",args.label):
        cli.error("use a new simple label (1 to 32 characters)")
    folder = ROOT/".local"/("repeat-014-"+args.label)
    with lock(folder/"writer.lock"):
        prepare(folder,args.smoke)
        if args.prepare_only:
            return
        with lock(ROOT/".local/scenegraph.gpu.lock"):
            jobs = [(FULL,"--limit","1"),(PAIRS,"--smoke")] if args.smoke else [(FULL,),(PAIRS,),(SCORE,)]
            for script,*flags in jobs:
                subprocess.run([sys.executable,"-B","-X","utf8","-u",str(folder/script),*flags],cwd=ROOT,check=True)
    print("completed",folder)


if __name__=="__main__":
    main()
