"""Standalone inference. Only stage D starts a detector. No cohort mapping or mask is read here."""
import argparse
from pathlib import Path
from cohort import (HERE,ROOT,MEDIA,RGB,INPUTS,need,read,packed,lines,sha,digest,stream_rows,
                    unchanged,source_row,fixed)
import bin_probe as probe

SOURCE = "a1d74e39d0193db2fbaba13daa4ffe96fd7ce752f287b1e0332d8d0edce771f8"
PREVIOUS_PLAN = "712c549acea56b0c030c761204d796ba8ba6562730fdeae700cd4df82e0926e7"
ASSETS = "1f9ed8453f365c2a84e50fd2c85076c9ba7afff84413be4c3667704bb31bf7ec"
NAME = "bin-wisdom-transfer-v2"
DEST = HERE/".local/runs"/NAME
PLAN = HERE/"plan-v2.json"


def validate(row):
    need(set(row)==probe.FIELDS,"unexpected inference metadata")
    file = ROOT/row["path"]
    need(file.resolve()==file and file.parent==RGB and file.suffix==".png" and
         source_row(file.read_bytes())==row,"bad input binding")
    with probe.Image.open(file) as im:
        need(im.format=="PNG" and im.mode=="RGB","different encoding")
        im.verify()


def planning(save=False):
    unchanged()
    old = read(MEDIA/"plans/wisdom.json")
    need(digest(old)==PREVIOUS_PLAN and all(sha(ROOT/k)==v for k,v in old["code"].items())
         and old["queries"]==list(probe.r.VOCAB) and old["conditions"]==probe.CODES
         and old["detector"]==sha(MEDIA.parent.parent/"001/results/dino-smoke/model.json"),
         "changed baseline")
    need(INPUTS==INPUTS.resolve() and sha(INPUTS)==SOURCE,"unexpected input manifest")
    rows = list(stream_rows(INPUTS))
    need(len(rows)==len({r["id"] for r in rows})==len({r["sha256"] for r in rows})==40
         and not {s["sha256"] for s in rows}&{s["sha256"] for s in old["sources"]},"input coverage")
    for row in rows:
        validate(row)
    files = [HERE/"cohort.py",Path(__file__).resolve()]
    cfg = dict(old,run=NAME,dataset="bin-wisdom-transfer",source_digest=SOURCE,selection="dev-"+SOURCE[:16],
               sources=rows,queries_total=len(rows)*len(old["queries"]),
               code={**old["code"],**{p.relative_to(ROOT).as_posix():sha(p) for p in files}})
    fixed(PLAN,packed(cfg)+b"\n",save)
    return cfg


def launch(cfg):
    import os,sys
    need("archive" not in sys.modules and os.environ.get("CUDA_VISIBLE_DEVICES") not in ("","-1"),
         "GPU is disabled in this process")
    need(cfg==planning() and DEST==DEST.resolve(),"wrong run configuration")
    # Same locking, manifest and task execution as bin_probe.run, in a separate run directory.
    with probe.lock(ROOT/".local/scenegraph.gpu.lock"),probe.lock(DEST/"writer.lock"):
        config = dict(cfg,assets=probe.r.check_model_files())
        need(digest(config["assets"])==ASSETS,"changed assets")
        info = dict(schema_version=1,run_id=NAME,experiment="016",split="development",
                    config_sha256=digest(config),config=config)
        fixed(DEST/"sources.jsonl",lines(dict(schema_version=1,run_id=NAME,**s) for s in cfg["sources"]),True)
        fixed(DEST/"conditions.jsonl",lines(dict(schema_version=1,run_id=NAME,condition=c) for c in probe.CODES),True)
        for path in cfg["code"]:
            fixed(DEST/"recipe"/Path(path).name,(ROOT/path).read_bytes(),True)
        manifest = DEST/"manifest.json"
        if manifest.exists():
            actual = read(manifest)
            need(all(actual[k]==v for k,v in info.items()),"different prior configuration")
        else:
            probe.write(manifest,dict(info,created=probe.utc()))
        probe.execute(probe.Journal(DEST,digest(config)),cfg,probe.r.monitor)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("plan","check","D"))
    opt = p.parse_args()
    cfg = planning(opt.stage=="plan")
    print(NAME,len(cfg["sources"]),"images",cfg["queries_total"],"D queries",
          len(cfg["sources"])*len(probe.CODES),"outputs",digest(cfg),flush=True)
    if opt.stage=="D":
        launch(cfg)
