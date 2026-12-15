"""CPU-only recomputation of bin_media candidates and a label/annotation-blind decision manifest."""
import argparse
import os
from pathlib import Path
import sys
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import rules
HERE = Path(__file__).resolve().parent
EXP = HERE.parent
MEDIA = EXP/"bin_media"
sys.path.insert(0,str(MEDIA))
import bin_eval as be
from bin_probe import digest, lines, sha, packed, read, need, ROOT

DATASETS = ("wisdom","armbench")
INPUTS = ("R2-D","R2-low")
LOCK = HERE/"decisions-v1"


def fixed(folder,files,save=False):
    need(folder.parent == HERE and folder.resolve() == folder, "outside bin_counts")
    if save and not folder.exists():
        folder.mkdir(exist_ok=False)
        for name,data in files.items():
            with (folder/name).open("xb") as f:
                f.write(data)
    need(folder.is_dir() and set(files) == {p.name for p in folder.iterdir()} and
         all((folder/k).resolve() == folder/k and (folder/k).read_bytes() == v for k,v in files.items()),
         "different or missing output "+folder.name)


def reduce(row):
    need(row["outcome"] == "ok" and row["count"] == len(row["nodes"])
         and len({n["id"] for n in row["nodes"]}) == row["count"], "failed/repeated prediction")
    # Neither labels, image identity nor source corpus is an argument to the filters.
    projected = [{k:n[k] for k in ("bbox","score")} for n in row["nodes"]]
    policies = rules.POLICIES if row["condition"] in INPUTS else ("original",)
    for policy in policies:
        trace = rules.choose(projected,policy)
        keep = trace["selected"]
        need(sorted(keep+[d["index"] for d in trace["removed"]]) == list(range(len(projected))),
             "not a partition")
        selected = [row["nodes"][k] for k in keep]
        plan = dict(id=row["id"],condition=row["condition"],policy=policy,task=row["task_id"],
                    before=digest(row["nodes"]),after=digest(selected),trace=trace)
        yield plan,dict(row,nodes=selected,count=len(keep))


def generate(save=False):
    entries,prior,plans,proof = [],{},{},{}
    for tag in DATASETS:
        plans[tag] = be.planning(tag)
        run = plans[tag]["run"]
        raw,proof[tag] = be.before(MEDIA/".local/runs"/run,plans[tag])
        need(len(raw) == len(plans[tag]["sources"])*3, "source inventory")
        prior[tag] = raw
        for row in raw:
            for plan,selected in reduce(row):
                entries.append((dict(plan,source=tag),selected))
    need(len(entries) == len({(r["id"],r["condition"],r["policy"]) for r,_ in entries})
         == 30*(2*len(rules.POLICIES)+1), "missing trial")
    data = lines(r for r,_ in entries)
    code = [HERE/"rules.py", HERE/"freeze.py", MEDIA/"bin_eval.py", MEDIA/"bin_probe.py",MEDIA/"source.py",
            EXP/"rack_eval/archive.py",EXP/"local_compare/records.py",EXP/"recognition.py"]
    meta = dict(post_hoc=True, development=True, no_new_inference=True, label_blind=True,
                primary=rules.PRIMARY, options=rules.POLICIES, count=len(entries), source=proof,
                settings=dict(large=rules.LARGE,small=rules.SMALL,contained=rules.CONTAINED,
                              min_children=rules.MIN_CHILDREN), digest=digest(data),
                code={p.relative_to(ROOT).as_posix():sha(p) for p in code})
    fixed(LOCK,{"manifest.json":packed(meta)+b"\n","decisions.jsonl":data},save)
    return entries,prior,plans,meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    receipt = generate(parser.parse_args().save)[-1]
    print("Frozen decisions",receipt["count"],receipt["digest"])
