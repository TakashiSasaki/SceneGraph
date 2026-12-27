"""Bundle the full synthetic recognition run without overwriting the earlier detector snapshot."""
import argparse
from collections import Counter
import json
from pathlib import Path

import diagram_trials as d
from recognition_archive import chain,package_records
from restore import catalog,require,sha
from extend_evidence import dispatch_slice,extend
from tum_lookup import write_or_verify,unique
from tum_stage_archive import ready


NAME="synthetic-all-v1"
JOB=["recognize",NAME,"synthetic","all","Q","G","verifyQ","verifyG"]
TAG="evidence-diagram-trials-20261228"


def validate(folder,offline):
    require(folder in (d.SOURCE,d.FULL) and NAME==folder.name and sha(folder/"manifest.json")==d.base.SHA_REG,
            "wrong source")
    jobs=list(d.complete(folder/"checks.jsonl"))
    require([(r["stage"],r["event"])for r in jobs]==[(k,t)for k in ("prepare","D",*d.ORDERS)
            for t in ("start","end")],"unfinished run")
    servers=[p.parent for p in (folder/"servers").glob("*/start.json")]
    require(Counter(p.name[0]for p in servers)=={"Q":2,"G":2}and
            all(all((p/f).is_file()for f in ("ready.json","stop.json","props.json"))for p in servers),
            "missing server log")
    summary=json.loads((folder/"summary.json").read_bytes())
    require(summary["logical_tasks"]==6048 and summary["first_open"]is None and
            summary["attempts"]==summary["attempt_ends"],"open attempts")
    chain.replay(folder,pixels=True,offline=offline,checkpoint=("synthetic",288))
    recorded=unique(list(d.complete(folder/"predictions.jsonl")),"condition","frame_id")
    prior=d.read_rows(d.base.DEST,"predictions")
    for phase in d.ORDERS:
        write_or_verify(d.DEST/phase,d.freeze(folder,phase),False)
        prior+=d.read_rows(d.DEST/phase,"predictions")
    require(len(recorded)==4608==len(prior)and unique(prior,"condition","frame_id")==recorded,
            "stage outputs differ")
    print("4 stages, 4 services, 4,608 predictions, 1,440 detector arrays and 288 PNGs verified")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--output",type=Path,help="maintainer only, check the original and make a new package")
    opt=p.parse_args()
    if not opt.output:
        validate(d.FULL,opt.offline)
        return
    current=catalog()
    require(not opt.output.exists()and not any(x["release"]==TAG for x in current["files"].values()),
            "already packaged")
    validate(d.SOURCE,True)
    packs=list(package_records(d.SOURCE,"016-snapshots"))
    require({p[0]for p in packs}=={"016-snapshot-"+NAME,"016-snapshot-"+NAME+"-logs"},"snapshot names")
    validate(d.FULL,True)
    packs.append(ready("dispatch-468-468",dispatch_slice(468,468,JOB),"logs"))
    with opt.output.open("x",encoding="utf8",newline="\n")as f:
        json.dump(extend(current,TAG,packs),f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
