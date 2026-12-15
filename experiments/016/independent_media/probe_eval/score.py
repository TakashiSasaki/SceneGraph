"""Read references only after validating the complete, frozen run and all ranks."""
import argparse
from collections import Counter, defaultdict
import json
import sys

from protocol import (HERE, QUESTIONS, PROBE_SEAL, FORMS, METHODS, LANGS, create,
                      digest, rows, load, run_folder, prompts, verified_plan, require)


UNITS = ("frame","clip","group")
FILES = {"manifest.json","ocr.jsonl","document_order.json","tokens.json","images.npy","documents.npy",
         "siglip_ja.npy","siglip_en.npy","e5_ja.npy","e5_en.npy","rankings.jsonl"}


def validate_end(folder):
    end = load(folder/"complete.json")
    require(set(end["files"]) == FILES,"incomplete retrieval run")
    for filename, value in end["files"].items():
        require(digest(folder/filename)==value,"changed retrieval artifact "+filename)
    return end


def verify_ranking(folder):
    end = validate_end(folder)
    plan = verified_plan()
    manifest = load(folder/"manifest.json")
    require(manifest["plan_sha256"] == digest(HERE/"plan.json") and manifest["device"]=="cpu"
            and manifest["run"]==folder.name, "different run or preregistration")
    import rank
    import numpy as np
    keys = plan["configuration"]["image_sha256"]
    questions = prompts(rows(QUESTIONS),rows(HERE/"english.jsonl"))
    require(manifest["image_order"] == keys
            and manifest["query_order"] == [[q["query_id"],q["form"]] for q in questions],"index changed")
    records = rows(folder/"ocr.jsonl")
    require([r["key"] for r in records]==keys,"missing OCR rows")
    for r in records:
        require([v["angle"] for v in r["views"]]==list(rank.ANGLES)
                and rank.doc(v["text"] for v in r["views"])==r["passage"],"OCR evidence mismatch")
    passages = {r["key"]:r["passage"] for r in records}
    require(load(folder/"document_order.json")==[k for k in keys if passages[k]],"wrong document order")

    def vectors(name):
        x = np.load(folder/(name+".npy"),allow_pickle=False)
        require(x.ndim==2 and np.isfinite(x).all() and np.allclose(np.linalg.norm(x,axis=1),1,atol=1e-4),
                "invalid vectors")
        return x

    replay = rank.all_scores(keys,questions,passages,vectors("images"),
                             {k:vectors("siglip_"+k) for k in LANGS},vectors("documents"),
                             {k:vectors("e5_"+k) for k in LANGS})
    rankings = rows(folder/"rankings.jsonl")
    require(len(rankings)==end["rankings"]==len(questions)*len(METHODS),"missing ranks")
    for a,b in zip(rankings,replay,strict=True):
        require(a["order"]==b["order"] and a["query_id"]==b["query_id"]
                and a["method"]==b["method"] and a["form"]==b["form"]
                and np.allclose(a["scores"],b["scores"],atol=1e-6,rtol=1e-6), "ranking replay failed")
    return rankings, keys


def references(keys):
    probes = HERE.parent/"probes"
    seal = probes/"registration.json"
    require(digest(seal)==PROBE_SEAL,"different reference version")
    ref = load(seal)
    for name in ("candidates.jsonl","audit.json","queries.jsonl"):
        require(digest(probes/name)==ref["files"][name],"changed reference "+name)
    audit = load(probes/"audit.json")["frames"]
    frames = {f["photo_sha256"]:f for f in audit}
    require(set(keys)==set(frames) and len(audit)==len(keys),"wrong source images")
    index = {f["frame_id"]:k for k,f in frames.items()}
    answers = {}
    for a in rows(probes/"candidates.jsonl"):
        k = index[a["frame_id"]]
        require(a["query_id"] not in answers and a["human_judgement"] is None
                and all(a[j]==frames[k][j] for j in ("t_ms","source_frame","rgb_sha256","clip_id","group_id")),
                "ambiguous reference")
        # No boxes are used in a frame retrieval score.
        answers[a["query_id"]] = dict(key=k,kind=a["kind"])
    require({x["key"] for x in answers.values()}==set(keys) and len(answers)==len(keys),"incomplete reference")
    return frames,answers


def measure(ranking,frames,answer):
    expected = frames[answer["key"]]
    order = ranking["order"]
    require(len(set(order))==len(order) and set(order)<=set(frames),"bad search universe")
    stats = {}
    for unit in UNITS:
        field = unit+"_id"
        distinct = list(dict.fromkeys(frames[key][field] for key in order))
        rank = distinct.index(expected[field])+1 if expected[field] in distinct else None
        stats[unit] = dict(rank=rank, top1=rank==1,top3=rank is not None and rank<=3,
                           rr=1/rank if rank else 0.,returned=len(distinct),first_three=distinct[:3])
    return dict(query_id=ranking["query_id"],form=ranking["form"],method=ranking["method"],
                kind=answer["kind"],abstain=not order,expected={k:expected[k] for k in
                ("frame_id","clip_id","group_id","source_frame","t_ms")},units=stats)


def summarize(data):
    require(len({r["query_id"] for r in data})==len(data) and data,"unpaired questions")
    counts = dict(n=len(data),abstain=sum(r["abstain"] for r in data))
    for unit in UNITS:
        values = [r["units"][unit] for r in data]
        counts[unit] = dict(top1=sum(v["top1"] for v in values),top3=sum(v["top3"] for v in values),
                            mrr=sum(v["rr"] for v in values)/len(data),
                            not_ranked=sum(v["rank"] is None for v in values))
    return counts


def paired(base, other):
    a = {r["query_id"]:r for r in base}
    b = {r["query_id"]:r for r in other}
    require(set(a)==set(b) and len(a)==len(base)==len(other),"incomplete pairs")
    result = {}
    for u in UNITS:
        for metric in ("top1","top3"):
            counts = Counter()
            for q,r in a.items():
                x,y = r["units"][u][metric],b[q]["units"][u][metric]
                counts["both" if x and y else "gain" if y else "loss" if x else "neither"] += 1
            result[u+"_"+metric] = dict(cells=counts,delta=(counts["gain"]-counts["loss"])/len(a))
    return result


def report(folder):
    rankings,keys = verify_ranking(folder)
    frames,answers = references(keys)
    detail = [measure(r,frames,answers[r["query_id"]]) for r in rankings]
    stats,batches = {},defaultdict(list)
    for item in detail:
        batches[item["form"]+"/"+item["method"]].append(item)
    for key,batch in batches.items():
        require(len(batch)==len(answers),"missing questions")
        groups, kinds = defaultdict(list),defaultdict(list)
        for row in batch:
            groups[row["expected"]["group_id"]].append(row)
            kinds[row["kind"]].append(row)
        stats[key] = dict(**summarize(batch),by_group={g:summarize(v) for g,v in groups.items()},
                          by_kind={k:summarize(v) for k,v in kinds.items()})
    comparisons = {}
    for form in FORMS:
        contrast = [(m+"_ja",m+"_en") for m in ("siglip","literal","e5","fusion")]
        contrast += [(a+"_"+k,b+"_"+k) for a,b in (("literal","e5"),("siglip","fusion")) for k in LANGS]
        for a,b in contrast:
            comparisons[f"{form}/{a}->{b}"] = paired(batches[form+"/"+a],batches[form+"/"+b])
    for m in METHODS:
        comparisons["text->paraphrase/"+m] = paired(batches["text/"+m],batches["paraphrase/"+m])
    output = dict(schema=1, run=folder.name, seal_sha256=digest(folder/"complete.json"),
                  prior_registration_sha256=PROBE_SEAL,summary=stats,paired=comparisons,rows=detail,
                  scope="Exact matches to single AI proposals. No physical, localization, or precision score.")
    path = folder/"evaluation.json"
    if path.exists():
        require(load(path)==output,"existing evaluation differs")
    else:
        create(path,output)
    for k,r in sorted(stats.items()):
        print(k, "N", r["n"], "empty", r["abstain"], *(f"{u} {r[u]['top1']}/{r[u]['top3']}" for u in UNITS))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    report(run_folder(parser.parse_args().run_id))
