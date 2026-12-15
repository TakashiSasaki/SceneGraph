"""Score only the preselected matched proposals and report unsupported boxes separately."""
from collections import Counter,defaultdict
from pathlib import Path
import household_limit as x
from household_limit import read, require, sha, packed, preserve, search


def score():
    rows=x.audit()
    sealed=x.BASE/"audited.json"
    require(read(sealed)==rows,"unsealed audit")
    fixed=x.POOL.parent/"pairs.jsonl"
    seal=read(x.HERE/"measurements/household-search-vote-v1-fixed.json")
    require(seal["matches"]==sha(fixed) and seal["seal"]==sha(x.POOL), "changed positions")
    labels={r["frame"].replace(":","_")+"-"+r["pred"]:r["truth"]
            for r in search.stream_rows(fixed) if r["pred"]}
    require(len(labels)==150,"changed candidate set")
    pool=read(x.POOL)["wire"]
    summary=defaultdict(Counter)
    details=[]
    cases=defaultdict(dict)
    for row in rows:
        k=row["source"]
        cases[k][row["arm"]]=row
    for k,arms in cases.items():
        require(set(arms)==set(x.ARMS),"missing case")
        reference=labels[k.split("/")[1]]
        before=pool[k]
        group=x.stratum(before)
        for arm,r in dict(original=before,**arms).items():
            product=r["answer"] in x.search.PRODUCTS
            good=product and r["answer"]==reference
            detail=dict(source=k,arm=arm,group=group,truth=reference,answer=r["answer"],ref=r["ref"],
                        status=r["status"],auxiliary=r["auxiliary"],correct=good)
            details.append(detail)
            for g in (group,"all"):
                a=summary[g+"/"+arm]
                a["tested"]+=1
                a[r["status"]]+=1
                a["answered_product"]+=int(product)
                a["auxiliary"]+=int(r["auxiliary"])
                a["empty_text"]+=int(r["empty"])
                a["matched"]+=int(bool(reference))
                a["correct"]+=int(good)
                a["wrong"]+=int(product and bool(reference) and not good)
                a["unmatched_returned"]+=int(product and not reference)
                a["different"]+=int((r["status"],r["answer"])!=(before["status"],before["answer"]))
                a["tokens"]+=r["generation"]
                a["seconds"]+=r["seconds"]
    require(len(cases)==24 and len(details)==96 and len(summary)==16, "incomplete analysis")
    output=dict(assignment=sha(fixed),source=sha(x.POOL),new=sha(sealed),script=sha(Path(__file__)),
                summary=summary,details=details)
    preserve(x.HERE/"measurements"/(x.NAME+".json"),packed(output)+b"\n")
    for k,a in sorted(summary.items()):
        print(k, *[a[v] for v in ("tested","ok","truncated","auxiliary","matched","correct","wrong","tokens")],
              round(a["seconds"],2))


if __name__=="__main__":
    score()
