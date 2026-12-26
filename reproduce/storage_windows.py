"""Post-hoc breakdown by eligible frames. Reads fixed scores, never changes the retrieval protocol."""
import argparse
from collections import defaultdict
import csv
from fractions import Fraction
import gzip
from io import StringIO
from restore import ROOT, require

OUT = ROOT/"reproduce/inventory/storage-v1"
COUNTS = ("direct_candidate","top1","top3","all5","abstain")


def uniform(row,k):
    """Probability that the one specified frame is among the first k under a uniform shuffle."""
    n = int(row["eligible"])
    require(n>0 and k>0,"invalid selection size")
    return Fraction(min(k,n)*int(row["direct_eligible"]),n)


def build():
    with gzip.open(OUT/"detail.tsv.gz","rt",encoding="utf8",newline="") as f:
        rows = list(csv.DictReader(f,delimiter="\t"))
    with (OUT/"scores.tsv").open(encoding="utf8",newline="") as f:
        original = {(x["scope"],x["method"]):x for x in csv.DictReader(f,delimiter="\t")}
    by_query,groups = {},defaultdict(list)
    for row in rows:
        key = row["scope"],row["query"]
        obs = row["eligible"],row["direct_eligible"],row["all_eligible"]
        require(by_query.setdefault(key,obs)==obs,"denominator varies by method")
        groups[row["scope"],row["method"]].append(row)
    require(len(rows)==2550 and len(by_query)==30 and len(groups)==len(original)==170,"study size")
    result = []
    for key,block in sorted(groups.items()):
        scope,method = key
        require(len({x["query"] for x in block})==len(block)==15,"incomplete pairing")
        require(all(sum(int(x[k]) for x in block)==int(original[key][k]) for k in COUNTS),"total drift")
        for label,a in (("all",block),("up_to_3",[r for r in block if int(r["eligible"])<=3]),
                        ("over_3",[r for r in block if int(r["eligible"])>3])):
            require(len(a)=={"all":15,"up_to_3":5,"over_3":10}[label],"window count")
            record = dict(scope=scope,subset=label,method=method,n=len(a),
                          **{k:sum(int(r[k]) for r in a) for k in COUNTS})
            for k in (1,3):
                record[f"uniform_{k}"]=round(float(sum(uniform(r,k) for r in a)),6)
            result.append(record)
    data = StringIO()
    writer = csv.DictWriter(data,list(result[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
    return data.getvalue().encode()


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    path = OUT/"window_sizes.tsv"
    blob = build()
    if cli.parse_args().save and not path.exists():
        with path.open("xb") as f:
            f.write(blob)
    require(path.read_bytes()==blob,"post-hoc diagnostic differs")
    print("Verified 2550 rows, 170 full totals and 510 window-size summaries")
