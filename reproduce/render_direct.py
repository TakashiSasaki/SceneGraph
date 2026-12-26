"""Verify the two direct-model stages of the 3D study and the separate, later viewpoints."""
import argparse
from collections import Counter
from contextlib import ExitStack, redirect_stdout
import io
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from zipfile import ZipFile

from build_evidence import make, OUT, plain, ROOT, require, sha
from evidence_layout import RENDER_VIEWS
from extend_evidence import extend, read
from restore import catalog, restore
import recognition_archive as archive
from recognition_archive import chain

BASE = ROOT/"experiments/016"
sys.path[:0] = [str(BASE/"render3d_eval"),str(BASE)]
import audit
import extra_views as views
import extra_views_score as more
import find_history
import staged
from sg_log import digest, packed, stream_rows

NORMAL = BASE/".local/render3d-v2"
DIRECT = ["R1-Q","R1-G"]
DINO = ["R2-D","R2-low","R2-cap12","R2-geo"]
INPUTS = "016-render-views"
GROUP = "016-render-direct"


def inputs():
    """Validate all 144 original frame identities and the 54 later views, without loading optional EXR data."""
    entries = [ROOT/f for f in RENDER_VIEWS]
    canonical = NORMAL/"canonical"
    entries += [canonical/k for k in ("inputs.jsonl","receipts.jsonl","complete.json")]
    require(len(set(entries))==len(entries)==225,"wrong view count")
    frames,specs = audit.catalog()
    require(len(frames)==len(specs)==144,"primary inventory")
    seal = read(canonical/"complete.json")
    require(seal["total"]==144 and seal["parent"]==sha(NORMAL/"complete.json") and
            seal["inputs"]==sha(canonical/"inputs.jsonl") and seal["receipts"]==sha(canonical/"receipts.jsonl")
            and seal["code"]==sha(BASE/"render_rest.py"),"wrong primary receipt")
    primary = list(stream_rows(canonical/"inputs.jsonl"))
    receipts = list(stream_rows(canonical/"receipts.jsonl"))
    require([x["id"] for x in primary]==sorted(frames) and len(receipts)==144,"original order")
    for record,receipt in zip(primary,receipts,strict=True):
        uid = record["id"]
        require(receipt==read(NORMAL/(uid+".receipt.json")) and receipt["spec"]==sha(NORMAL/(uid+".json"))
                and receipt["mask"]==sha(NORMAL/(uid+".mask.png")) and receipt["sha256"]==sha(NORMAL/(uid+".png"))
                and all(receipt[k]==record[k] for k in ("id","frame_id","clip_id","t_ms","sha256","path")),
                "original differs from the renderer")
    extra = views.supplemental()
    require(len({x["frame_id"] for x in primary+extra})==198,"mixed primary and supplementary images")
    contexts = [(c,t,len(frames)) for c,t,frames in more.frames("all")]
    require(len(contexts)==len(set((c,t) for c,t,n in contexts))==12 and
            sum(n-2 for c,t,n in contexts)==54,"wrong extra pixel masks")
    print("Matched 144 original images, 54 supplementary images, 12 clip-time groups")
    return entries


def package_inputs():
    paths = inputs()
    make(INPUTS,plain(paths))
    meta = read(OUT/(INPUTS+".json"))
    z = OUT/(INPUTS+".zip")
    require(not z.with_suffix(".review").exists(),"review view inputs")
    restore(z,meta,ROOT,verify=True)
    with ZipFile(z) as f:
        require(json.loads(f.read("index.json"))==[[p.relative_to(ROOT).as_posix(),sha(p),p.stat().st_size]
                                                    for p in paths],"different supplementary input")
    return INPUTS,meta,[GROUP]


def base_ready(d):
    require(d.name in chain.BASE_RUNS,"unknown run")
    expected = 3 if d.name=="render-v1" else 1
    servers = [p.parent for p in (d/"servers").glob("*/start.json")]
    require(Counter(p.name[0] for p in servers)=={"Q":expected,"G":expected} and
            all((p/"stop.json").is_file() and (p/"ready.json").is_file() for p in servers),
            "unclosed generation")
    counts = Counter(x["condition"] for x in stream_rows(d/"predictions.jsonl"))
    expected_counts = {c:chain.BASE_RUNS[d.name][1] for c in chain.r.BASE}
    if d.name=="render-v1":
        # Seven of the original observations were also used in an earlier small verification experiment.
        expected_counts.update({c:7 for c in chain.r.REFINE})
    require(counts==expected_counts,"different stage boundary")
    config = read(d/"manifest.json")["config"]
    if d.name=="extra-views-v1":
        require(config["sources"]==views.supplemental() and read(d/"sampling.json")==dict(
            scope="additional camera positions only",code=sha(BASE/"extra_views.py"),
            images=digest(config["sources"]),parents={k:sha(views.DATA/k/"complete.json") for k in views.GROUPS}),
            "changed supplementary sample")


def compare(original=False,dino=False):
    runs = BASE/"runs" if original else chain.SNAPSHOTS
    require(Path(audit.__file__).resolve()==BASE/"render3d_eval/audit.py","unexpected scoring module")
    with ExitStack() as stack:
        stack.enter_context(patch.object(staged,"run_path",lambda name:runs/name))
        stack.enter_context(patch.object(find_history,"HERE",runs.parent))
        checks = [("detectors-144-v1",list(audit.DETECTORS))]
        if not dino:
            checks.append(("direct-144-v1",DIRECT))
        for label,methods in checks:
            report = read(BASE/"render3d_eval/reports"/label/"summary.json")
            require(report["conditions"]==methods and report["scope"]=="all" and report["intended"]==144
                    and not report["exr_verified"],"different score definition")
            with patch.object(sys,"argv",["audit.py","--check",label,"--require-complete"]),redirect_stdout(io.StringIO()):
                audit.main()
            print("Matched",label,"144 masks with",len(methods),"conditions")
            conditions = DINO if methods==list(audit.DETECTORS) else DIRECT
            path = BASE/"measurements"/("extra-views-all-"+digest(conditions)[:8]+".json")
            measured = more.measure("all",conditions)
            require(path.read_bytes()==packed(measured)+b"\n","extra views differ")
            print("Matched",path.name,len(measured["details"]),"clip-time records")


def package(tag,output):
    before = catalog()
    require(re.fullmatch("evidence-render-direct-[0-9]{8}",tag) and output and not output.exists()
            and tag not in [x["release"] for x in before["files"].values()],"new tag and output required")
    compare(original=True)
    additions = [package_inputs()]
    for name in chain.BASE_RUNS:
        folder = BASE/"runs"/name
        base_ready(folder)
        chain.replay(folder,base=True,pixels=True,offline=True)
        additions.extend(archive.package_records(folder,GROUP))
        base_ready(chain.SNAPSHOTS/name)
    after = extend(before,tag,additions)
    with output.open("x",encoding="utf8",newline="\n") as file:
        json.dump(after,file,indent=2)
        file.write("\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--original",action="store_true",help="inspect the experimental runs in their original location")
    cli.add_argument("--offline",action="store_true",help="require locally cached DINO tokenizer")
    cli.add_argument("--output",type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--frames-only",action="store_true")
    mode.add_argument("--scores-only",action="store_true")
    mode.add_argument("--dino-only",action="store_true")
    mode.add_argument("--tag",help="maintainer only, build the frozen base-stage archives")
    args = cli.parse_args()
    if args.tag:
        package(args.tag,args.output)
        return
    require(not args.output,"unexpected output")
    inputs()
    if args.frames_only:
        return
    if not args.scores_only and not args.dino_only:
        runs = BASE/"runs" if args.original else chain.SNAPSHOTS
        for name in chain.BASE_RUNS:
            if not args.original:
                base_ready(runs/name)
            chain.replay(runs/name,base=True,pixels=True,offline=args.offline)
        chain.replay(runs/"render-pilot-v1",pixels=True,offline=args.offline)
    compare(args.original,args.dino_only)


if __name__=="__main__":
    main()
