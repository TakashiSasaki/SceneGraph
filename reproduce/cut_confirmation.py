"""Index the two independently regenerated encoder jobs, separately from published rankings."""
import argparse
import json

import cut_metrics as cm
from evidence_layout import CUT_RECHECK,CUT_CONTROL
from restore import ROOT,require,sha,destination
from tum_lookup import tsv,write_or_verify

BASE=ROOT/CUT_RECHECK


def checked():
    for k in CUT_CONTROL:
        side=k.rsplit("-",1)[1]
        path,old=cm.case(cm.BOX,1,side)
        folder=BASE/"runs"/k
        fresh=BASE/"reports"/k
        receipt=json.loads((fresh/"receipt.json").read_bytes())
        before=json.loads((path/"receipt.json").read_bytes())
        comparison=json.loads((fresh/"comparison.json").read_bytes())
        require(receipt["name"]==k and comparison["trial"]==k and
                receipt["config_sha256"]==before["config_sha256"] and
                receipt["tasks"]==receipt["attempts"]==before["tasks"] and receipt["rows"]==40,
                "registration or completion differs")
        require(receipt["ledger"]["manifest.json"]==before["ledger"]["manifest.json"]and
                receipt["ledger"]["attempts.jsonl"]!=before["ledger"]["attempts.jsonl"],
                "expected the same inputs in an independent trial")
        require(receipt["files"]==before["files"] and len(receipt["files"])==6 and
                all(sha(fresh/p)==h==sha(path/p)for p,h in receipt["files"].items()),"report differs")
        require(all(sha(folder/p)==h for p,h in receipt["ledger"].items()),"different trial ledger")
        keys=("id","condition","level","method")
        require(len(cm.unique(comparison["details"],*keys))==comparison["total"]==
                comparison["order_equal"]==comparison["top_equal"]==160 and
                all(r["top_same"]and r["order_same"]and r["old_event"]==r["new_event"]and
                    r["old_tie"]==r["new_tie"] for r in comparison["details"]),"different ordering")
        vectors=comparison["vectors"]
        require(all(t["max_abs"]==t["changed_rows"]==0 for t in vectors.values())and
                {k:t["rows"]for k,t in vectors.items()}==json.loads((path/"registry.json").read_bytes())["inputs"],
                "different vectors")
        used={folder/p for p in receipt["ledger"]}|{fresh/p for p in receipt["files"]} | {
            fresh/"receipt.json",fresh/"comparison.json"}
        chosen={r["selected_attempt_id"]for r in cm.data.stream(folder/"tasks.jsonl")if r["state"]=="finished"}
        require(len(chosen)==receipt["tasks"],"incomplete trial")
        for art in cm.data.stream(folder/"artifacts.jsonl"):
            uid=art["attempt_id"]
            file=folder/art["path"]
            require(uid in chosen and file.parent==folder/"raw"/uid[:2]/uid and file not in used and
                    file.stat().st_size==art["size"] and sha(file)==art["sha256"],"different artifact")
            used.add(file)
        require(len(used)==13+len(chosen)*3 and
                used=={p for d in (fresh,folder)for p in d.rglob("*")if p.is_file()and p!=folder/"writer.lock"},
                "extra files in repeat")
        require(all(p==destination(ROOT,p.relative_to(ROOT).as_posix())for p in used),"unexpected repeat path")
        yield dict(trial=BASE.name,source=k,variant=side,batches=receipt["tasks"],
                   texts=vectors["e5"]["rows"],captions=vectors["captions"]["rows"],crops=vectors["images"]["rows"],
                   vectors=sum(x["rows"]for x in vectors.values()),different=0,
                   rankings=comparison["total"],order_equal=comparison["order_equal"],
                   top_equal=comparison["top_equal"],same_files=len(receipt["files"]),
                   original_attempts=before["ledger"]["attempts.jsonl"],
                   fresh_attempts=receipt["ledger"]["attempts.jsonl"],
                   vectors_sha256=receipt["files"]["vectors.npz"],ranks_sha256=receipt["files"]["ranks.jsonl.gz"]),used


def tables():
    table=[r for r,_ in checked()]
    require(len(table)==2 and sum(x["vectors"]for x in table)==132,"repeat scope")
    return {"repeat.tsv":tsv(table)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    a=parser.parse_args()
    write_or_verify(cm.DEST,tables(),a.save)
