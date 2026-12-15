"""Availability, rank agreement and paired diagnostics. Nothing here scores a physical answer."""
from collections import Counter,defaultdict
import argparse
import csv
import io
from sources import EXP,HERE,enc,read,require,digest,sha,JUDGES
from run_rank import REPORTS,replay,frozen

STUDIES=("tum-v1","ego-v1","box-v1","prefix-v1","causal-v1")
MODES={"lexical":"lexical","e5":"text-vector","siglip":"image-vector","fusion":"fusion"}
PAIRED={"R3-Q","R3-G","R4-Q","R4-G",*JUDGES}
LINK={"R1-Q":"R1/Q-one","R1-G":"R1/G-one","R2-geo":"R2/D-geometry",
      "R3-Q":"R3/D-Q","R3-G":"R3/D-G","R4-Q":"R4/Q+D-Q","R4-G":"R4/G+D-G",
      "R6-noD-both":"R6/Q+G","R6-noD-union":"R6/Q+G",
      "R6-withD-both":"R6/Q+G+D","R6-withD-union":"R6/Q+G+D"}


def tsv(rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def match(group):
    h=group["info"]
    return h["condition"],h["clip"],h["at_ms"]


def check(g,rows,cfg):
    h=g["info"]
    n=len(g["regions"])
    cutoff=h["at_ms"]
    frames={s["frame_id"]:s for s in cfg["provenance"]["frames"].values() if s["clip_id"]==h["clip"]}
    offered={fid for fid,s in frames.items() if s["t_ms"]<=cutoff}
    require(offered==set(h["retained_frames"]) and len(offered)==h["offered"]==sum(h["statuses"].values()),
            "prefix frame leak or missing frame")
    ids={e["event_id"]:e for e in g["events"]}
    require(len(ids)==len(g["events"])==h["events"],"duplicate observation")
    for e in ids.values():
        require(e["frame_id"] in offered and e["t_ms"]==frames[e["frame_id"]]["t_ms"]<=e["knowledge_ms"]<=cutoff
                and set(e["evidence_ids"])<=offered,"late observation or reference")
    for c in g["regions"]:
        require(c["frame_id"] in offered and c["t_ms"]<=cutoff and
                c["event_id"] in ids and ids[c["event_id"]].get("status","observed")=="observed","late candidate")
        require(all(x["event_id"] in ids and x["t_ms"]<=c["t_ms"] for x in c["route"]["links"]),"future link")
        if c["previous"] is not None:
            earlier=ids[c["previous"]]
            require(earlier["t_ms"]==c["previous_ms"]<c["t_ms"] and earlier["entity_id"]==c["entity"],"later prior")
    require(len(rows)==h["question_count"]*2 and n==h["visible_tracks"],"cardinality")
    for r in rows:
        require(r["pool"]==h["pool_sha256"]==digest(g["regions"]),"different pool")
        require(r["level"]=="I4" or r["native_state"]=="unsupported","wrong I2 capability")
        for k,order in r["orders"].items():
            require(len(order)==len(set(order)) and set(order)<=set(range(n)) and
                    (k=="lexical" or len(order)==n),"different candidates")
            if order:
                c=g["regions"][order[0]]
                require(r["method"][k]["event"]==c["event_id"] and r["method"][k]["t_ms"]==c["t_ms"],
                        "incorrect evidence")
    require(Counter((r["id"],r["level"]) for r in rows)==
            Counter((q["id"],q["level"]) for q in g["queries"]),"query mismatch")


def group_metrics(name,g):
    h=g["info"]
    errors=h["statuses"]
    return dict(study=name,condition=h["condition"],clip=h["clip"],at_ms=h["at_ms"],
                offered=h["offered"],input_count=h["source_frames"],expected=h["expected_k2"],status=h["note"],
                **{k:errors.get(k,0) for k in ("usable","empty","invalid","truncated","incomplete","upstream_failed")},
                other_errors=sum(v for k,v in errors.items() if k not in
                                 ("usable","empty","invalid","truncated","incomplete","upstream_failed")),
                events=h["events"],unknown_status=sum(e.get("status")=="unknown" for e in g["events"]),
                tracks=len(g["regions"]),multiple_names=sum(c["conflict"] for c in g["regions"]),
                previous=sum(bool(c["previous"]) for c in g["regions"]),
                parent=sum(bool(c["route"]["path"]) for c in g["regions"]),pool=h["pool_sha256"])


def measure(name,split,condition,level,rows,method):
    def total(f):
        return sum(bool(f(r,r["method"][method])) for r in rows)
    states=Counter(r["native_state"] for r in rows)
    return dict(study=name,subset=split,condition=condition,level=level,method=MODES[method],questions=len(rows),
                population=total(lambda r,m:r["e5"]),with_lexical=total(lambda r,m:r["lexical"]),
                returned=total(lambda r,m:m["returned"]),no_lexical=total(lambda r,m:m["returned"] and not r["lexical"]),
                ties=total(lambda r,m:m["tied"]>1),top_in_lexical=total(lambda r,m:m["lexical_top"]),
                top3_in_lexical=total(lambda r,m:m["literal_in_three"]),
                same_first=total(lambda r,m:r["lexical"] and m["top"]==r["lexical"][0]),
                first_with_parent=total(lambda r,m:m.get("has_parent")) if level=="I4" else "",
                older_than_lexical=total(lambda r,m:r["lexical"] and m["t_ms"]<r["method"]["lexical"]["t_ms"]),
                original_unsupported=states["unsupported"],original_unknown=states["unknown"],
                original_ambiguous=states["ambiguous"],original_confirmed=states["confirmed"])


def changes(name,a,b,axis):
    out=[]
    for m in MODES:
        def key(r):
            return r["condition"],r["id"],r["level"] if axis=="selection" else "-"
        before={key(r):r for r in a}
        after={key(r):r for r in b}
        require(len(before)==len(a)==len(after)==len(b) and before.keys()==after.keys(),"unpaired results")
        for cond,lev in sorted({(k[0],k[2]) for k in before}):
            pairs=[(r["method"][m],after[k]["method"][m]) for k,r in before.items() if k[0]==cond and k[2]==lev]
            both=[(x,y) for x,y in pairs if x["returned"] and y["returned"]]
            out.append(dict(study=name,axis=axis,condition=cond,level=lev,method=MODES[m],total=len(pairs),
                            both=len(both),gained=sum(not x["returned"] and bool(y["returned"]) for x,y in pairs),
                            lost=sum(bool(x["returned"]) and not y["returned"] for x,y in pairs),
                            changed_event=sum(x["event"]!=y["event"] for x,y in both),
                            changed_frame=sum(x["frame"]!=y["frame"] for x,y in both),
                            later=sum(x["t_ms"]<y["t_ms"] for x,y in both)))
    return out


def generate(studies=STUDIES):
    status=[]
    rankings=[]
    comparisons=[]
    coverage=defaultdict(list)
    cut={}
    summary=[]
    for name in studies:
        cfg,parts,rows=replay(name)
        info=read(REPORTS/name/"receipt.json")
        summary.append(dict(study=name,utc=info["utc"],groups=len(parts),queries_indexed=len(rows),
                            encoder_calls=info["tasks"],attempts=info["attempts"],**cfg["inputs"],
                            elapsed_in_calls_s=round(info["seconds_including_load"],3),
                            receipt_sha256=sha(REPORTS/name/"receipt.json")))
        lookup=defaultdict(list)
        usables=defaultdict(set)
        for r in rows:
            lookup[r["condition"],r["clip"],r["at_ms"]].append(r)
        for g in parts:
            check(g,lookup[match(g)],cfg)
            status.append(group_metrics(name,g))
            if g["info"]["note"]=="candidates":
                usables[g["info"]["clip"]].add(g["info"]["condition"])
        paired={clip for clip,seen in usables.items() if PAIRED<=seen}
        slices={"all":rows}
        if paired:
            slices["paired"]=[r for r in rows if r["clip"] in paired]
        for split,subset in slices.items():
            for condition in cfg["provenance"]["conditions"]:
                for level in ("I2","I4"):
                    values=[r for r in subset if r["condition"]==condition and r["level"]==level]
                    for m,ranker in MODES.items():
                        result=measure(name,split,condition,level,values,m)
                        rankings.append(result)
                        if split=="all" and condition in LINK and name not in ("causal-v1","prefix-v1"):
                            code=f"development/search/K2/{LINK[condition]}/{level}/{ranker}"
                            if result["population"]:
                                coverage[code].append(name+"/"+condition)
        comparisons.extend(changes(name,[r for r in rows if r["level"]=="I2"],[r for r in rows if r["level"]=="I4"],
                                   "I2_to_I4"))
        if name in ("prefix-v1","causal-v1"):
            cut[name]=rows
    if len(cut)==2:
        comparisons.extend(changes("prefix_v_causal",cut["prefix-v1"],cut["causal-v1"],"selection"))
    with (EXP/"conditions.tsv").open(encoding="utf-8-sig") as f:
        keys=[r["condition_id"] for r in csv.DictReader(f,delimiter="\t") if
              r["condition_id"].startswith("development/search/K2/") and r["index"] in ("I2","I4")]
    require(set(coverage)<=set(keys),"unplanned coverage")
    mapped=[dict(condition_id=k,status="not_measured" if not coverage[k] else
                 ("target_only" if "/I2/" in k else "ranking_only"),evidence="|".join(coverage[k]) or "-") for k in keys]
    return {"studies.tsv":summary,"groups.tsv":status,"rankings.tsv":rankings,"changes.tsv":comparisons,
            "conditions.tsv":mapped}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    opts=parser.parse_args()
    for fname,rows in generate().items():
        path=HERE/"tables"/fname
        if opts.save:
            frozen(path,tsv(rows))
        require(path.read_bytes()==tsv(rows),"different table "+fname)
        print(fname,len(rows))
