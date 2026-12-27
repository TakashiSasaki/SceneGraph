"""Compare exactly the same submitted boxes for the two 016 diagram verifiers."""
from collections import Counter
import argparse

import diagram_trials as d
from tum_lookup import check,tsv,unique


PAIRED=("R3","R6-noD","R6-withD")


def common_request(a,b):
    if not a and not b:
        return []
    check(a and b and a["model"]!=b["model"] and {k:v for k,v in a.items()if k!="model"}==
          {k:v for k,v in b.items()if k!="model"},"different image, text, schema or proposal set")
    pool={r["new_id"] for r in a["trace"]if r["kept"]}
    check(pool and len(pool)==sum(x["kept"]for x in a["trace"]),"ambiguous proposal")
    return pool


def edges(result):
    data={(v["subject_id"],v["predicate"],v["object_id"])for v in result["edges"]}
    check(len(data)==len(result["edges"]),"duplicate edge")
    return data


def decisions(a,b,ids):
    left,right=[unique(r["nodes"],"id")for r in (a,b)]
    keep=left.keys()&right.keys()
    check(all(key[0]in ids for key in left.keys()|right.keys()),"unknown ID")
    check(all(left[x]["bbox"]==right[x]["bbox"]for x in keep),"shifted box")
    def agree(field):
        return sum(left[x][field]==right[x][field]for x in keep)
    ab,ba=edges(a),edges(b)
    return dict(comparable=len(ids),both=len(keep),q_only=len(left)-len(keep),g_only=len(right)-len(keep),
                neither=len(ids)-len(left.keys()|right.keys()),same_label=agree("label"),same_kind=agree("kind"),
                q_edges=len(ab),g_edges=len(ba),same_edge=len(ab&ba))


def frames():
    requests={}
    data={}
    for model in "QG":
        folder=d.DEST/("verify"+model)
        data[model]=unique(d.read_rows(folder,"predictions"),"condition","frame_id")
        requests[model]=unique(d.read_rows(folder,"responses"),"task")
    keys=sorted({f for k,f in data["Q"]})
    check(len(keys)==288,"missing frames")
    for k in PAIRED:
        for f in keys:
            a,b=[data[m][k+"-"+m,f]for m in "QG"]
            check(a["sha256"]==b["sha256"]and a["id"]==b["id"],"different frames")
            left,right=[requests[m].get((r["task_id"],),{}).get("request")for m,r in zip("QG",(a,b))]
            ids=common_request(left,right)
            q,g=a["outcome"],b["outcome"]
            blocked=q=="upstream_failed"
            check(blocked==(g=="upstream_failed")and
                  (ids or (g==q and q in ("upstream_failed","ok")and not a["nodes"]and not b["nodes"])),
                  "different upstream eligibility")
            ready=(q=="ok"and g=="ok")
            stats=decisions(a,b,ids)if ready else {key:"-"for key in FIELDS}
            yield dict(pool=k,scene=f[:3],frame=f,ms=a["t_ms"],q=q,g=g,
                       branch="blocked"if blocked else "reply"if ids else "empty",
                       offered=len(ids)if not blocked else "-",**stats)


FIELDS=("comparable","both","q_only","g_only","neither","same_label","same_kind","q_edges","g_edges","same_edge")


def summary(batch):
    check(len(batch)==864 and len(unique(batch,"pool","frame"))==864,"missing pairs")
    for pool in PAIRED:
        for scene in ("all",*d.base.SCENES):
            part=[x for x in batch if x["pool"]==pool and scene in ("all",x["scene"])]
            branches=Counter(x["branch"]for x in part)
            valid=[x for x in part if x["q"]==x["g"]=="ok" and x["branch"]=="reply"]
            lost=Counter((x["q"]=="ok",x["g"]=="ok")for x in part if x["branch"]=="reply")
            stats={h:sum(r[h]for r in valid)for h in FIELDS}
            check(len(part)==(288 if scene=="all"else 36)and
                  sum(stats[h]for h in ("both","q_only","g_only","neither"))==stats["comparable"],
                  "wrong number of comparable boxes")
            yield dict(pool=pool,scene=scene,frames=len(part),upstream=branches["blocked"],empty=branches["empty"],
                       calls=branches["reply"],joint=len(valid),q_valid_only=lost[True,False],
                       g_valid_only=lost[False,True],both_failed=lost[False,False],
                       offered=sum(r["offered"]for r in part if r["branch"]=="reply"),**stats)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    rows=list(frames())
    d.write_or_verify(d.DEST/"verifyG",{"same-frames.tsv.gz":tsv(rows),
                      "same-candidates.tsv":tsv(list(summary(rows)))},p.parse_args().save)
