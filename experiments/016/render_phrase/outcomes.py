"""Break down the first search suggestion without changing any detector, graph or rank."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import sys

from verify_inputs import HERE, EXP, ARCHIVE, save
sys.path.insert(0,str(EXP/"render_tracks"))
import lexical_rank as lr
from lexical_rank import sha, read, require, digest, packed, search

IDENTITY = ("name","alias","mark","location","last")
UNSURE = ("gap","closed","absence_check")
SPLITS = ("queries","paraphrases")
MISTAKES = ("target_misnamed","other_same_kind","other_kind")
UNMAPPED = ("lost_assignment","no_overlap")
ALL_STATES = ("correct",*MISTAKES,*UNMAPPED,"unknown","unsupported")
FLAGS = ("item_1","item_3","kind_right","physical_target","different_item","misdirected",
         "unassigned","when_1","late_miss","last_correct","parent_1","parent_3","wrong_parent",
         "exact_1","exact_3","is_candidate","is_unknown","is_unsupported")
CONTRASTS = (("R2-D","box30-phrase25"),("R2-low","box20-phrase25"),("R2-D","box30-text35"),
             ("box30-phrase25","box20-phrase25"),("box30-text35","box30-phrase25"))
PAIRS = list(CONTRASTS)+[(lr.GEOMETRY[a],lr.GEOMETRY[b]) for a,b in CONTRASTS]+list(lr.GEOMETRY.items())
PROOF = HERE/"reports/input_proof.json"


def inputs():
    proof = read(PROOF)
    require(proof["lock"]==sha(ARCHIVE/"frozen.json") and not proof["denied"]
            and proof["scripts"]["verify_inputs.py"]==sha(HERE/"verify_inputs.py")
            and all(sha(ARCHIVE/k)==v for k,v in proof["matching"].items()),"unverified or changed rankings")
    # Replays locate() twice, once with the full graph and once with the allowed prefix only.
    views,ranks,_ = lr.sealed(ARCHIVE)
    return views,ranks


def group(task):
    if task in IDENTITY:
        return "identity"
    if task in UNSURE:
        return "uncertain"
    if task in ("direct","recursive"):
        return "sets"
    require(task=="move","unknown task")
    return task


def classify(state,member,closest,allowed,predicted,actual,asked):
    if state!="candidate":
        require(state in ("unknown","unsupported") and not member,"missing rank status")
        return state
    if member is None:
        return "lost_assignment" if closest else "no_overlap"
    if member in allowed:
        return "correct" if predicted==actual else "target_misnamed"
    return "other_same_kind" if actual==asked else "other_kind"


def details(row,assessment,answer,refs):
    from render_set_order import ranked_set
    from top_only import single
    head = next(iter(row["ranked"]),None)
    task = assessment["task"]
    require(row["state"]==assessment["state"] and (row["state"]=="candidate")==bool(head),
            "state/choice mismatch")
    out = {k:assessment[k] for k in ("id","condition","level","clip","form","task","state","proposed","failed")}
    out.update(group=group(task),at_ms=row["at_ms"],is_candidate=bool(head),is_unknown=row["state"]=="unknown",
               is_unsupported=row["state"]=="unsupported",reason=row.get("reason"),
               requires_code=bool(row["parsed"].get("code")),parsed=row["parsed"]["category"])
    if head:
        fid = head["frame"]
        frame = refs[fid]
        require(frame["time"]==head["time"]<=row["at_ms"],"out-of-range timestamp")
        node = head["path"][-1]
        out.update(frame=fid,node=head["node"],predicted=node["category"],label=node["label"],
                   observed_ms=head["time"],box=head["bbox"],score=head["score"],issue=head["issue"])
    if task in UNSURE:
        return dict(out,abstention_scored=False)
    if task in ("direct","recursive"):
        check = ranked_set(row,assessment)
        first = next((p for p in assessment["per_frame"] if p["frame"]==check["first_frame"]),None)
        return dict(out,ranked_exact=check["first_exact"],legacy_exact=check["legacy_exact"],
                    reordering=check["legacy_frame"]!=check["first_frame"],scope_ok=bool(first and first["scope"]),
                    count_ok=bool(first and first["correct_count"]),expected_n=assessment["truth_count"],
                    proposed_n=first["count"] if first else None)
    if task=="move":
        epochs = {refs[h["frame"]]["time"]//60000 for h in assessment["candidates"] if h["item"]}
        return dict(out,endpoint_items={0,2}<=epochs,endpoint_paths=assessment["endpoint_both"])
    allowed = {p["item"] for p in answer["paths"]}
    asked, = {p["category"] for p in answer["paths"]}
    record = next(iter(assessment["candidates"]),None)
    require(bool(record)==bool(head),"different candidate sets")
    oid = record["oid"] if record else None
    actual = frame["inv"][oid]["category"] if oid else None
    closest,iou = single(head,frame) if head else (None,None)
    bucket = classify(row["state"],oid,closest,allowed,out.get("predicted"),actual,asked)
    out.update({k:assessment[k] for k in ("item_1","item_3","when_1","when_3","parent_1","parent_3",
                                         "exact_1","exact_3","anywhere","last_pixel_time")})
    require((bucket=="correct")==out["item_1"] and (not oid or closest),"incorrect top assignment")
    last_ok = task=="last" and out["when_1"]
    wrong_time = task=="last" and out["item_1"] and not out["when_1"]
    if wrong_time:
        require(out["observed_ms"]<out["last_pixel_time"]<=row["at_ms"],"invalid last visible time")
    actual_parent,expected_parent = None,None
    parent_state = "not_eligible"
    if out["when_1"]:
        expected_parent = frame["inv"][oid]["parent"]
        if record["issues"]:
            parent_state="path_issue"
        elif len(record["path"])<2:
            parent_state="not_proposed"
        else:
            actual_parent = record["path"][-2]
            parent_state = ("unassigned" if not actual_parent else "wrong_parent" if actual_parent!=expected_parent
                            else "correct" if out["parent_1"] else "wrong_relation")
        require((parent_state=="correct")==out["parent_1"],"immediate edge mismatch")
    return dict(out,bucket=bucket,oid=oid,requested=asked,actual=actual,nearest=closest,best_iou=iou,
                kind_right=bool(oid and actual==out["predicted"]),physical_target=oid in allowed,
                different_item=bucket in ("other_same_kind","other_kind"),misdirected=bucket in MISTAKES,
                unassigned=bucket in UNMAPPED,last_correct=last_ok,late_miss=wrong_time,
                parent_state=parent_state,actual_parent=actual_parent,expected_parent=expected_parent,
                wrong_parent=parent_state in ("wrong_parent","wrong_relation"))


def count(rows,flags):
    return {k:sum(int(r[k]) for r in rows) for k in flags}


def aggregate(rows):
    identity = [r for r in rows if r["group"]=="identity"]
    require(len(rows)==240 and len(identity)==120,"wrong question denominator")
    scores = count(identity,FLAGS)
    buckets = Counter(r["bucket"] for r in identity)
    require(sum(buckets.values())==120 and scores["is_candidate"]==
            scores["item_1"]+scores["misdirected"]+scores["unassigned"],"unclassified top1")
    result = dict(identity_n=120,**scores,**{"head_"+k:buckets[k] for k in ALL_STATES})
    last = [r for r in identity if r["task"]=="last"]
    result.update(last_n=len(last),last_proposed=sum(r["is_candidate"] for r in last),
                  last_item=sum(r["item_1"] for r in last),last_when3=sum(r["when_3"] for r in last),
                  parent_unassigned=sum(r["parent_state"]=="unassigned" for r in identity),
                  parent_omitted=sum(r["parent_state"]=="not_proposed" for r in identity))
    for name in ("sets","move","uncertain",*UNSURE):
        subset = [r for r in rows if name in (r["group"],r["task"])]
        cols = ["is_candidate","is_unsupported","is_unknown"]
        if name=="sets":
            cols.extend(["ranked_exact","count_ok","scope_ok","reordering"])
        if name=="move":
            cols.extend(["endpoint_items","endpoint_paths"])
        values = count(subset,cols)
        result.update({name+"_"+k:v for k,v in values.items()})
        result[name+"_n"] = len(subset)
    require((result["sets_n"],result["move_n"],result["uncertain_n"],result["last_n"])==(48,24,48,24),
            "changed cohort")
    return result


def compare(left,right):
    a,b = [{v["id"]:v for v in rows if v["group"]=="identity"} for rows in (left,right)]
    require(len(a)==len(b)==120 and a.keys()==b.keys(),"unpaired identity questions")
    changes = {}
    for k in FLAGS:
        gained = [ident for ident in sorted(a) if b[ident][k] and not a[ident][k]]
        lost = [ident for ident in sorted(a) if a[ident][k] and not b[ident][k]]
        changes[k] = dict(gained=gained,lost=lost,delta=len(gained)-len(lost))
    flow = Counter((a[i]["bucket"],b[i]["bucket"]) for i in a)
    return changes,[dict(before=x,after=y,n=v) for (x,y),v in sorted(flow.items())]


def csv_bytes(rows):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode("utf-8-sig")


def analyze():
    views,ranks = inputs()
    # No access to generator state or answer files until input verification has completed.
    import lexical_score as ls
    prior = read(ARCHIVE/"summary.json")
    scored,_,groups,pins = ls.evaluate_search(views,ranks)
    require(prior["seal"]==sha(ARCHIVE/"frozen.json") and all(prior[k]==v for k,v in pins.items())
            and groups==prior["groups"] and prior["artifacts"]["search.json.gz"]==sha(ARCHIVE/"search.json.gz")
            and lr.zjson(scored)==(ARCHIVE/"search.json.gz").read_bytes(),"different archived scoring")
    refs = {clip:search.reference(clip) for clip in search.SETS["all"]}
    truth = {r["query_id"]:r for r in search.stream_rows(search.QUERIES/"script_answers.jsonl")}
    correction = read(EXP/"measurements/set-order-v1.json")["counts"]
    details_by = defaultdict(list)
    rows = []
    for r,s in zip(ranks,scored,strict=True):
        require(all(r[k]==s[k] for k in ("condition","id","level","clip","form")),"question mismatch")
        d = details(r,s,truth[r["id"]],refs[r["clip"]])
        details_by[r["condition"],r["form"],r["level"]].append(d)
        rows.append(d)
    require(len(details_by)==80 and len(rows)==19200,"incomplete coverage")
    totals,pairs,migrations = [],[],[]
    for (condition,form,level),sub in sorted(details_by.items()):
        summary = aggregate(sub)
        sets = correction[f"lexical/{condition}/{form}/{level}"]
        require((sets["order"],sets["ranked"])==(summary["sets_reordering"],summary["sets_ranked_exact"]),
                "changed ranked set metric")
        totals.append(dict(condition=condition,form=form,level=level,**summary))
    for left,right in PAIRS:
        for form in SPLITS:
            for level in range(1,5):
                meta = dict(base=left,other=right,form=form,level=level)
                delta,flow = compare(details_by[left,form,level],details_by[right,form,level])
                pairs.append(dict(meta,metrics=delta))
                migrations.extend(dict(meta,**r) for r in flow)
    def compressed(seq):
        return gzip.compress(b"".join(packed(x)+b"\n" for x in seq),mtime=0)
    files = {"totals.csv":csv_bytes(totals),"transitions.csv":csv_bytes(migrations),
             "questions.jsonl.gz":compressed(rows),"changes.jsonl.gz":compressed(pairs)}
    manifest = dict(scope="YCB excluded; development renders only; no human verdicts",
                    rankings=len(rows),groups=len(totals),comparisons=len(pairs),
                    source={**pins,"input_proof":sha(PROOF),"scores":sha(ARCHIVE/"summary.json"),
                            "order":sha(EXP/"measurements/set-order-v1.json")},
                    code={str(p.relative_to(EXP)):sha(p) for p in
                          (HERE/"outcomes.py",EXP/"render_tracks/top_only.py",EXP/"render_set_order.py",
                           EXP/"render_tracks/lexical_score.py")},
                    files={k:digest(v) for k,v in files.items()})
    files["manifest.json"] = (json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    files = analyze()
    for name,data in files.items():
        save(HERE/"reports/dev-v1"/name,data,args.save)
    print("verified",digest(files["manifest.json"]))


if __name__=="__main__":
    main()
