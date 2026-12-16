"""Cross-check official test annotations after the fixed analysis. No graph or review edits."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0,str(EXP))
import dataset as ds
import known_overlap as ko
from known_relations import src,ec,sha,digest,packed,stream_rows,check,read,table,signature
from candidate_checker import check_candidates

DATA = EXP/"dataset/evaluation"
CACHE = ds.CACHE/"test"
LABEL = ds.CACHE/"supplement/test-annotations-human-imagelabels.csv"
URL = "https://storage.googleapis.com/openimages/v5/test-annotations-human-imagelabels.csv"
LABEL_HASH = "e45c80b31dadd6a91eda7c36529d7a85ec1c4771fe7d9e07dab9ec2bcf3a3fca"


def save(folder,outputs,save):
    for name,value in outputs.items():
        path = HERE/folder/name
        if save and not path.exists():
            path.parent.mkdir(exist_ok=True,parents=True)
            with path.open("xb") as f:
                f.write(value)
        check(path.read_bytes()==value, "output drift "+name)


def labels(fetch):
    if fetch and not LABEL.exists():
        from urllib.request import urlopen
        with urlopen(URL,timeout=90) as f:
            data = f.read()
        check(digest(data)==LABEL_HASH, "downloaded different official labels")
        LABEL.parent.mkdir(exist_ok=True,parents=True)
        with LABEL.open("xb") as f:
            f.write(data)
    check(sha(LABEL)==LABEL_HASH, "wrong source labels")
    for file in ("classes.csv","vrd.csv","bbox.csv"):
        check(sha(CACHE/file)==ds.PINS["test"][file], "test source "+file)


def collect_truth(ids,subjects,human,boxes,relations,subset):
    rows = []
    for i in sorted(ids):
        for label in src.CLASSES:
            verifications = human.get((i,label),[])
            bbox = boxes.get((i,label),[])
            facts = [r["line"] for r in relations[i] if any(r[s]["label"]==label for s in src.SIDES)]
            present = any(subjects[i][s]["label"]==label for s in src.SIDES)
            state,negative,narrow = src.state(label,verifications,bbox or facts or present)
            def numbers(values):
                return ",".join(map(str,values)) or "-"
            rows.append(dict(image=i,category=label,sample=int(i in subset),state=state,
                             negative=numbers(v["line"] for v in negative),
                             positive=numbers(v["line"] for v in verifications if v["confidence"]==1),
                             narrower=numbers(v["line"] for v in narrow),boxes=numbers(bbox),relations=numbers(facts)))
    return rows


def assemble():
    main = {r["id"]:r for r in stream_rows(DATA/"annotations.jsonl")}
    subset = set(read(DATA/"summary.json")["independent"]["sample_ids"])
    cfg = read(DATA/"freeze.json")
    candidates = list(stream_rows(DATA/"test-negative-candidates.jsonl"))
    missing = list(stream_rows(DATA/"test-missing-alternates.jsonl"))
    check(len(main)==60 and len(subset)==20 and subset<=main.keys() and
          set(main)=={r["id"] for r in stream_rows(EXP/"dataset/images.jsonl")} and
          set(main).isdisjoint(r["id"] for r in stream_rows(EXP/"dataset/dev40.jsonl")), "cohort")
    check(sha(DATA/"annotations.jsonl")==read(EXP/"measurements/test-v1.json")["annotation_sha256"]
          and digest(list(main))==cfg["sample"]["ids_sha256"], "annotations")
    def selected(k):
        return [q for q in candidates if q["kind"]==k]
    check(len(candidates)==83 and len(missing)==17 and
          Counter(q["image_id"] for q in selected("reverse"))==Counter(main.keys()) and
          Counter(q["image_id"] for q in selected("predicate"))==Counter(subset) and
          Counter([q["image_id"] for q in selected("alternate_object")]+[r["id"] for r in missing])==Counter(subset),
          "candidate roster")
    with (CACHE/"classes.csv").open(encoding="utf-8-sig",newline="") as f:
        names = dict(csv.reader(f))
    verified,boxes,all_facts = defaultdict(list),defaultdict(list),defaultdict(list)
    for n,r in src.csvrows(LABEL,main):
        name = names.get(r["LabelName"],"")
        label = ec.norm(name)
        if label in src.CLASSES:
            check(r["Source"] in ("verification","crowdsource-verification") and r["Confidence"] in ("0","1"),
                  "verification source")
            verified[r["ImageID"],label].append(dict(line=n,description=name,confidence=int(r["Confidence"])))
    alt = [r["source_box"] for r in selected("alternate_object")]
    for n,r in src.csvrows(CACHE/"bbox.csv",main):
        label = ec.norm(names.get(r["LabelName"],""))
        if label in src.CLASSES and r["Confidence"]=="1":
            boxes[r["ImageID"],label].append(n)
            if r in alt:
                alt.remove(r)
    check(not alt,"alternate box differs")
    numbered = list(src.csvrows(CACHE/"vrd.csv",main))
    for n,r in numbered:
        i = r["ImageID"]
        def side(j):
            return dict(label=ec.norm(names.get(r["LabelName"+j],"")),
                        bbox=[float(r[k+j]) for k in ("XMin","YMin","XMax","YMax")])
        item = dict(id=i,line=n,group=main[i]["group"],subject=side("1"),object=side("2"),
                    predicate=ec.norm(r["RelationshipLabel"],True),primary=r==main[i]["original"])
        check(not item["primary"] or signature(item)==signature(main[i]),"primary normalization")
        all_facts[i].append(item)
    truth = collect_truth(main,main,verified,boxes,all_facts,subset)
    check(len(truth)==600 and sum(x["sample"] for x in truth)==200,"presence roster")
    refs,cluster = [],[]
    for i in sorted(main):
        items = [r for r in all_facts[i] if r["predicate"] in ec.CONFIG["predicates"]
                 and all(r[s]["label"] in src.CLASSES for s in src.SIDES)]
        check(sum(r["primary"] for r in items)==1, "missing primary "+i)
        refs.extend(items)
        for cut in ko.CUTS:
            reduced,indices = ko.collapse(items,cut)
            check(sum(x["primary"] for x in reduced)==1,"lost primary")
            cluster.extend(dict(image=i,cut=cut,line=n,retained=v) for n,v in sorted(indices.items()))
    audit = check_candidates(candidates,numbered,names)
    return refs,truth,audit,cluster


def make(fetch,write):
    labels(fetch)
    refs,truth,audit,cluster = assemble()
    content = {"relations.jsonl":b"".join(packed(r)+b"\n" for r in refs),"classes.tsv":table(truth),
               "candidates.jsonl":b"".join(packed(r)+b"\n" for r in audit),"grouping.tsv":table(cluster)}
    files = [LABEL,CACHE/"vrd.csv",CACHE/"classes.csv",CACHE/"bbox.csv",Path(__file__),HERE/"PROTOCOL.md",
             Path(ds.__file__),Path(src.__file__),Path(ko.__file__),EXP/"negative_audit/candidate_checker.py",
             EXP/"known_relations.py",EXP/"evaluate_core.py",EXP/"dataset/images.jsonl",EXP/"dataset/dev40.jsonl",
             DATA/"annotations.jsonl",DATA/"test-negative-candidates.jsonl",DATA/"test-missing-alternates.jsonl",
             DATA/"freeze.json",DATA/"summary.json"]
    seal = dict(label_source=URL,inputs={x.relative_to(src.ROOT).as_posix():sha(x) for x in files},
                outputs={k:digest(v) for k,v in content.items()},relations=len(refs),
                classes=Counter(x["state"] for x in truth),sample=Counter(x["state"] for x in truth if x["sample"]),
                candidates=Counter(x["decision"] for x in audit),
                grouped=Counter(str(r["cut"]) for r in cluster if r["line"]==r["retained"]))
    content["receipt.json"] = packed(seal)+b"\n"
    save("references",content,write)
    print({k:v for k,v in seal.items() if k not in ("inputs","outputs","label_source")})


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    make(a.fetch,a.save)
