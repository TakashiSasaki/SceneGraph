"""Reusable candidate conflict check. Pass the records explicitly. No split is loaded on import."""
from collections import Counter,defaultdict
import argparse
import csv
from pathlib import Path

from sources import core,require,SIDES


def default_decision(evidence):
    """True means compatible with an existing positive, never a human verdict."""
    return (evidence["same_classes"] and evidence["same_predicate"] and
            all(x>=.50 or abs(x-.50)<1e-15 for x in evidence["ious"]))


def check_candidates(candidates,numbered_vrd,descriptions,decision=default_decision,
                     label=core.norm,predicate=lambda s:core.norm(s,True),overlap=core.iou):
    """No files opened here. numbered_vrd is an iterable of (source CSV line, original row)."""
    require(callable(decision),"pass a decision callable")
    candidates = list(candidates)
    ids = {q["image_id"] for q in candidates}
    require(len({q["candidate_id"] for q in candidates})==len(candidates),"duplicate candidate")
    by_image = defaultdict(list)
    for line,row in numbered_vrd:
        if row["ImageID"] in ids:
            by_image[row["ImageID"]].append((line,row))
    result = []
    for q in candidates:
        image = q["image_id"]
        checks = []
        for line,row in by_image[image]:
            mids = [row["LabelName1"],row["LabelName2"]]
            labels = [descriptions.get(k,"") for k in mids]
            coords = [[float(row[k+j]) for k in ("XMin","YMin","XMax","YMax")] for j in ("1","2")]
            ious = [overlap(q[s]["bbox"],box) for s,box in zip(SIDES,coords,strict=True)]
            same = all(a and label(a)==label(q[s]["label"]) for a,s in zip(labels,SIDES,strict=True))
            test = dict(line=line,image=image,source_mids=mids,source_labels=labels,
                    source_predicate=row["RelationshipLabel"],source_boxes=coords,ious=ious,
                    same_classes=bool(same),same_predicate=predicate(row["RelationshipLabel"])==predicate(q["predicate"]),
                    identical_boxes=all(q[s]["bbox"]==box for s,box in zip(SIDES,coords,strict=True)))
            if decision(test):
                checks.append(test)
        result.append(dict(candidate_id=q["candidate_id"],image=image,kind=q["kind"],predicate=q["predicate"],
                     subject=q["subject"],object=q["object"],source_rows=len(by_image[image]),
                     decision="positive_overlap" if checks else "unresolved",matched_lines=[c["line"] for c in checks],
                     identical_boxes=sum(c["identical_boxes"] for c in checks),matches=checks))
    return result


def development(check_only):
    # The command entry point intentionally uses only the 40 existing development images.
    from sources import OI,LABELS,HERE,dev_inputs,csvrows,sha,packed,digest
    from audit import tabulate
    gt,_,_,candidates = dev_inputs()
    with (OI/"classes.csv").open(encoding="utf-8-sig") as f:
        labels = dict(csv.reader(f))
    source = list(csvrows(OI/"vrd.csv",gt))
    rows = check_candidates(candidates,source,labels)
    chosen = {r["ImageID"]:line for line,r in source if gt[r["ImageID"]]["original"]==r}
    require(set(chosen)==set(gt),"missing selected relation")
    out = HERE/"reports"/"dev-v1"
    require(out.resolve()==out,"wrong output folder")
    with (out/"relation_cases.tsv").open(encoding="utf-8",newline="") as fp:
        existing = {r["candidate"]:r for r in csv.DictReader(fp,delimiter="\t")
                    if r["split"]=="old40" and r["method"]=="Q" and r["kind"]!="positive"}
    require(len(existing)==len(rows),"candidate set differs")
    for r in rows:
        i = r["image"]
        require(existing[r["candidate_id"]]["matching_vrd_lines"]==packed(r["matched_lines"]).decode(),
                "inconsistent relation audit")
        r.update(selected_line=chosen[i],selected_predicate=gt[i]["original"]["RelationshipLabel"],
                 review_status="unreviewed")
    data = tabulate(rows)
    receipt = dict(inventory=len(rows),decisions=Counter(r["decision"] for r in rows),
              candidates=sha(LABELS/"dev-negative-candidates.jsonl"),vrds=sha(OI/"vrd.csv"),
              classes=sha(OI/"classes.csv"),program=sha(Path(__file__)),
              source_audit=sha(out/"receipt.json"),table=digest(data))
    for name,content in (("candidate_check.tsv",data),("candidate_receipt.json",packed(receipt)+b"\n")):
        if check_only or (out/name).exists():
            require((out/name).read_bytes()==content,"different candidate table")
        else:
            with (out/name).open("xb") as fp:
                fp.write(content)
    print(receipt["decisions"])
    for r in rows:
        if r["matches"]:
            print(r["image"],r["candidate_id"],r["selected_line"],r["matched_lines"],r["identical_boxes"])


if __name__=="__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--check",action="store_true")
    development(cmd.parse_args().check)
