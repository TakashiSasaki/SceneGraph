"""Freeze the four original R5 runs and the separately versioned storage layer."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"resources_check"))
import pre_d
from measure import WARNINGS,lines
from crops import (Index,LIMIT,digest,encoded,require,fingerprint,regular,directory,publish,probe)

PINS = {
    "ego-k2-r5-G-v2":"ad4fe70721a34eea88bce4e4b4479f052eba3310253a50ac477aca0feba03023",
    "ego-k2-r5-Q-v2":"410884b8da3f7dcba0efba9815e5ff6fd35c10249b84ac620e4fd7ba4ab1336d",
    "tum-k2-r5-G-v2":"9e1822fd8b4d2878616c04bb6204126d83bb58131a5c9a1e0c93a0fa9b0f0fa5",
    "tum-k2-r5-Q-v2":"c718a3f8d3106416a86185f06778ae1f2398e450ef441b2014fbd87103a9f360"
}
REGISTRATION = HERE/"registration.json"


def design():
    scripts = [HERE/file for file in ("policy.py","crops.py","run.py","check.py")]
    scripts += [EXP/"resources_check"/name for name in ("pre_d.py","measure.py")]
    return dict(version=1,stage="D",writers=["run_detector._query/sg_log.write"],
                file="raw/<prefix>/<attempt>/crop.jpg",link_limit=LIMIT,
                fallback="abort",compare="sha256 and exact bytes",scope="one run",
                implementation={p.relative_to(EXP).as_posix():fingerprint(p) for p in scripts},
                runs={name:dict(manifest=pin,config=digest(encoded(pre_d.config(name))))
                      for name,pin in PINS.items()})


def folder_of(name):
    require(name in PINS,"not an approved K2 R5 run")
    root = EXP/"runs"/name
    directory(root)
    regular(root/"manifest.json")
    require(fingerprint(root/"manifest.json")==PINS[name],"incorrect original manifest")
    return root


def settings(name):
    folder = folder_of(name)
    registration = design()
    require(REGISTRATION.read_bytes()==encoded(registration)+b"\n","unregistered storage policy or script change")
    cfg = pre_d.config(name)
    marker = dict(run=name,scope="stage_v2/D",original=registration["runs"][name],
                  policy_sha256=fingerprint(REGISTRATION))
    return folder,cfg,marker


def ledger_rows(path):
    # Unlike the standard Journal opener this view never truncates a partial line.
    n = len(WARNINGS)
    for row,_ in lines(path):
        yield row
    require(n==len(WARNINGS),"partial ledger: "+path.name)


def started(folder):
    def has(name,test):
        return any(test(row) for row in ledger_rows(folder/(name+".jsonl")))
    return (has("checks",lambda x:x.get("stage")=="D") or
            any(has(name,lambda x:x["task_id"].startswith(("dino/","r5-pool/")))
                for name in ("tasks","attempts","artifacts")))


def marker_check(folder,side,marker,activate=False):
    require(side.resolve()==side,"redirected storage log directory")
    receipt = side/"activation.json"
    body = encoded(marker)+b"\n"
    if os.path.lexists(receipt):
        directory(side)
        regular(receipt)
        require(receipt.read_bytes()==body,"storage activation drift")
        return True
    require(not started(folder),"D already started without the matching storage policy")
    if activate:
        side.mkdir(parents=True,exist_ok=True)
        probe(side,folder)
        publish(receipt,body)
    return activate


def audit(folder,marker):
    index = Index(folder)
    def records(k):
        return ledger_rows(folder/(k+".jsonl"))
    uncommitted = index.restore(records("attempts"),records("artifacts"),marker["original"]["config"])
    return index,uncommitted


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("op",choices=("freeze","verify"))
    a = p.parse_args()
    if a.op=="freeze":
        require(not os.path.lexists(REGISTRATION),"registration is immutable")
        for name in PINS:
            require(not started(folder_of(name)),"not an unused D stage")
        publish(REGISTRATION,encoded(design())+b"\n")
    for name in PINS:
        root,cfg,marker = settings(name)
        side = HERE/".local"/name
        armed = marker_check(root,side,marker)
        index,missing = audit(root,marker)
        print(json.dumps(dict(**marker,active=armed,inputs=len(cfg["sources"]),
                              uncommitted=missing,stats=index.summary(pre_d.cluster_size())),sort_keys=True))


if __name__=="__main__":
    main()
