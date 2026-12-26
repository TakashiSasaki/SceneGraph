"""Index one fixed public snapshot for future analysis. Does not read live inference journals."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TAG = "evidence-field-order-20261226"
REV = "6fd55996ad38073f8828b26b2d655e598a019166"
OUT = HERE/"inventory"/TAG
REPORTS = {f"{n:03d}":f"experiments/{n:03d}/"+{2:"FAILURE_ANALYSIS.md",14:"RESULTS_v2.md"}.get(n,"RESULTS.md")
           for n in range(1,17)}


def check(value, why):
    if not value:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args])


def tree():
    check(git("rev-parse","--verify",REV+"^{commit}").decode().strip()==REV, "wrong revision")
    data = git("ls-tree","-r","-z","--long",REV,"--","experiments","reproduce")
    files = {}
    for entry in data.split(b"\0")[:-1]:
        meta, path = entry.decode("utf8").split("\t",1)
        mode, kind, oid, size = meta.split()
        check(kind=="blob" and mode in ("100644","100755") and path not in files, "unexpected entry")
        check(not re.search(r"[\t\n\r]",path), "invalid path")
        p = PurePosixPath(path)
        group = p.parts[1] if p.parts[0]=="experiments" and len(p.parts)>2 else (
            "reproduce" if p.parts[0]=="reproduce" else "experiments")
        check(group in (*REPORTS,"experiments","reproduce"),"unexpected group")
        files[path] = dict(group=group,path=path,extension=p.suffix or "-",bytes=int(size),git_blob=oid)
    check(set(REPORTS.values()) <= files.keys(), "missing numbered result")
    return files


def content(path):
    return git("show",REV+":"+path)


def decode(blob):
    return json.loads(blob)


def tsv(path, delimiter="\t"):
    return list(csv.DictReader(io.StringIO(content(path).decode("utf-8-sig")),delimiter=delimiter))


def encode(xs):
    f = io.StringIO()
    w = csv.DictWriter(f,fieldnames=list(xs[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(xs)
    return f.getvalue().encode()


def checksums(directory, hashes):
    for name,digest in hashes.items():
        data = content(directory+"/"+name)
        check(sha256(data).hexdigest()==digest, "receipt differs "+name)


def keyed(rows,key):
    data = {r[key]:r for r in rows}
    check(len(data)==len(rows),"duplicate "+key)
    return data


def coverage():
    src = "experiments/015/replication/reports/checked-v3"
    receipt = decode(content(src+"/receipt.json"))
    checksums(src,receipt["files"])
    a = keyed(tsv("experiments/015/coverage_plan/requirements.tsv"), "key")
    b = keyed(tsv(src+"/status.tsv"), "key")
    check(len(a)==717 and a.keys()==b.keys() and not receipt["unassigned"], "015 joins")
    check(Counter(r["status"] for r in b.values())==receipt["by_status"], "015 statuses")
    results = []
    for key, rule in a.items():
        data = b[key]
        incomplete = data["status"]=="incomplete"
        if incomplete:
            check(all(int(data[k])==0 for k in ("planned","not_started","not_planned","running")),
                  "unfinished tasks require their own status")
        results.append(dict(experiment="015",id=key,population=rule["phase"],family=rule["family"],
                            option=rule["condition"],status=data["status"],evidence=src+"/status.tsv"))
    src = "experiments/016/coverage_plan/reports/progress-06/12"
    checksums(src,decode(content(src+"/checksums.json")))
    c = keyed(tsv("experiments/016/conditions.tsv"),"condition_id")
    d = keyed(tsv(src+"/ledger.tsv"),"condition_id")
    check(len(c)==501 and c.keys()==d.keys(),"016 joins")
    for key,rule in c.items():
        data = d[key]
        check(all(data[k]==v for k,v in rule.items()),"016 scope drift")
        results.append(dict(experiment="016",id=key,population=rule["split"],family=rule["stage"],
                            option=rule["variant"],status=data["判定06"],evidence=src+"/ledger.tsv"))
    return results


def labels():
    totals = {}
    for n,fields in {"011":["target_objects_identified_yes_no_uncertain","relationship_correct_yes_no_uncertain"],
                     "012":["with_count_objects","with_count_relation","without_count_objects","without_count_relation"]}.items():
        rows = tsv(f"experiments/{n}/review.csv",",")
        totals[n] = dict(rows=len(rows),any_marked=sum(any(x[k].strip() for k in fields) for x in rows))
    return totals


def reports(index):
    counts = defaultdict(Counter)
    for r in index.values():
        tally = counts[r["group"]]
        tally.update(dict(files=1,bytes=r["bytes"],markdown=int(r["extension"]==".md")))
    groups = [dict(group=k,entry=REPORTS.get(k,"experiments/PROGRESS.md" if k=="experiments" else "reproduce/README.md"),
                   **counts[k]) for k in (*REPORTS,"experiments","reproduce")]
    check(all(r["entry"] in index for r in groups),"missing entry")
    return groups


def products():
    files = tree()
    groups = reports(files)
    cols = coverage()
    # Report families overlap. These catalogue entries do not count independent runs.
    cases = decode(content("experiments/014/analysis_v2.json"))
    check(len(cases["summary"])==12 and all(v["images"]==40 for v in cases["summary"].values()),"014 scope")
    data = decode(content("reproduce/assets.json"))
    packages = [dict(name=k,release=x["release"],files=x["files"],bytes=x["bytes"],
                     expanded=x["expanded"],sha256=x["sha256"]) for k,x in sorted(data["files"].items())]
    check(set(data["groups"]["all"])==set(data["files"]) and len(packages)==94, "release coverage")
    files_raw = encode(list(files.values()))
    tabs = {"files.tsv.gz":gzip.compress(files_raw,mtime=0),"groups.tsv":encode(groups),
            "documents.tsv":encode([r for r in files.values() if r["extension"]==".md"]),
            "conditions.tsv":encode(cols),"packages.tsv":encode(packages)}
    summary = dict(revision=REV,tag=TAG,files=len(files),git_bytes=sum(x["bytes"] for x in files.values()),
                   groups=len(groups),review_fields=labels(),methods_014=len(cases["summary"]),
                   status={k:dict(Counter(row["status"] for row in cols if row["experiment"]==k)) for k in ("015","016")},
                   zip_files=len(packages),release_count=len({r["release"] for r in packages}),
                   sha256={k.removesuffix(".gz"):sha256(files_raw if k.endswith(".gz") else blob).hexdigest()
                           for k,blob in tabs.items()})
    tabs["receipt.json"] = (json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    return tabs



def verify_index():
    """Quick, completely offline consistency checks; no original files are required."""
    proof = decode((OUT/"receipt.json").read_bytes())
    check(proof["revision"]==REV and proof["tag"]==TAG and proof["groups"]==18, "wrong snapshot")
    tables = {}
    for k,h in proof["sha256"].items():
        check(k in {"files.tsv","groups.tsv","documents.tsv","packages.tsv","conditions.tsv"},"unknown table")
        data = (gzip.decompress((OUT/(k+".gz")).read_bytes()) if k=="files.tsv" else (OUT/k).read_bytes())
        check(sha256(data).hexdigest()==h, "index drift "+k)
        tables[k] = list(csv.DictReader(io.StringIO(data.decode()),delimiter="\t"))
    files = keyed(tables["files.tsv"],"path")
    check(len(files)==proof["files"]==31182 and sum(int(r["bytes"]) for r in files.values())==proof["git_bytes"],
          "snapshot file count")
    check(set(REPORTS.values())<=files.keys() and len(tables["groups.tsv"])==18, "report coverage")
    check(tables["documents.tsv"]==[r for r in files.values() if r["extension"]==".md"], "document index")
    check(len(keyed(tables["packages.tsv"],"name"))==proof["zip_files"]==94, "archive count")
    checks = tables["conditions.tsv"]
    check(len(checks)==1218, "missing registered rows")
    for n,count in (("015",717),("016",501)):
        scope = keyed([r for r in checks if r["experiment"]==n],"id")
        check(len(scope)==count and Counter(r["status"] for r in scope.values())==proof["status"][n],
              "coverage rows "+n)
    print(len(files),"Git entries,",len(tables["documents.tsv"]),"documents,",len(checks),"ledger rows verified")


def main(save):
    if save:
        OUT.mkdir(exist_ok=True,parents=True)
    for k,v in products().items():
        dest = OUT/k
        if save and not dest.exists():
            with dest.open("xb") as f:
                f.write(v)
        raw = dest.read_bytes()
        check((gzip.decompress(raw)==gzip.decompress(v)) if k.endswith(".gz") else raw==v, "changed "+k)
    print("Verified",REV,"experiments 001-016, 717 + 501 registered rows, 94 ZIP references")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true",help="write missing files for the pinned snapshot")
    mode.add_argument("--index-only",action="store_true",help="verify the portable tables only")
    args = cli.parse_args()
    if not args.index_only:
        main(args.save)
    verify_index()
