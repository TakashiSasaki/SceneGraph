"""Post-hoc classification on the same 150 boxes. Freeze answers before replaying reference matches."""
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch
import argparse

import household_rank_score as rank
from household_select import winner
import household_recheck_score as rc
from household_repeat_review import payload_digest
from household_recheck_score import search, h, scoring, refs, read, require, packed, digest, sha, preserve, HERE, PRODUCTS

STEM = "household-search-vote-v1"
BASE = HERE / ".local" / STEM
RECHECK = HERE / ".local" / "household-search-recheck-v1"
MEAS = HERE / "measurements"


def classify(scores):
    require(set(scores) == set(range(1, 22)), "incomplete names")
    result = winner(scores)
    return PRODUCTS[result-1] if result is not None else None


def visual(samples):
    _, regions, entries, seal = rank.replay("solo")
    votes = defaultdict(dict)
    for r in entries:
        if (r["condition"], r["level"], r["alternate"]) != ("oneproduct/R2-D", "I2", 0):
            continue
        for i, _, _, photo, _ in r["scores"]:
            src = regions[i]
            require(src["condition"] == r["condition"] and src["clip"] == r["clip"]
                    and r["query"] not in votes[i], "mixed rankings")
            votes[i][r["query"]] = photo
    index = {regions[i]["id"]+"-"+regions[i]["key"]: i for i in votes}
    require(len(index) == len(votes) == 467, "unexpected proposal set")
    out = {}
    for rec in samples:
        key = rec["region"]
        i = index[key]
        src = regions[i]
        require(src["fid"] == rec["frame"] and src["image_sha256"] == rec["image"]
                and src["bbox"] == rec["bbox"] and src["ref"] == rec["source"], "different region")
        out[key] = dict(index=i, name=classify(votes[i]), similarities=[votes[i][k] for k in range(1,22)])
    return out, seal


def mix(s, q, g):
    """Unknown, other and failures never count as product names, even when two agree."""
    require(all(x in PRODUCTS or x is None for x in (s, q, g)), "unexpected vote")
    common = q if q == g else None
    accepted = s if s in (q, g) else None
    return dict(majority=common or accepted, confirm=accepted, fallback=common or s)


def build(cfg, votes, photos):
    old, _ = rc.predictions(votes)
    out = dict(old)
    for view in h.VIEWS:
        methods = ["S"] if view == h.VIEWS[0] else []
        methods.extend(k+"-"+view for k in mix(None,None,None))
        for method in methods:
            out[method] = []
        for row in out["D-representative"]:
            groups = defaultdict(list)
            for n in row["nodes"]:
                key = row["id"] + "-" + n["id"]
                s = photos[key]["name"]
                def answer(m):
                    x = votes[m+"-"+view+"/"+key]
                    return x["answer"] if x["status"]=="ok" and x["answer"] in PRODUCTS else None
                decisions = mix(s, answer("Q"), answer("G"))
                for m in methods:
                    selected = s if m == "S" else decisions[m.split("-")[0]]
                    if selected:
                        groups[m].append(dict(n, label=selected))
            for m in methods:
                out[m].append(dict(row, nodes=groups[m], condition=m,
                                   source_ref="derived/"+m+"/"+row["id"]))
    pool = {k["region"]: k["bbox"] for k in cfg["items"]}
    require(len(out)==14 and len(pool)==len(photos)==150, "unexpected conditions")
    for method, batch in out.items():
        require(len(batch)==24 and len({r["frame_id"] for r in batch})==24, "unexpected frames")
        assigned = set()
        for r in batch:
            for n in r["nodes"]:
                key = r["id"]+"-"+n["id"]
                require(key not in assigned and pool[key]==n["bbox"] and n["label"] in PRODUCTS, "foreign box")
                assigned.add(key)
    return out


def wire(cfg, votes):
    data = {}
    for tid, tag, key, inputs, meta, image, req in h.tasks(cfg):
        a = votes[tid]
        dest = h.DEST/a["ref"]
        used = read(dest/"output.json")
        result = used["result"]
        body = read(dest/"response.bin")
        first = body["choices"][0]
        message = first["message"]
        require(result["payload_sha256"] == payload_digest(req, image)
                and result["http_status"] == 200 and result["response_sha256"] == sha(dest/"response.bin")
                and result["usage"]==body["usage"] and result["text"]==message["content"]
                and result["finish_reason"]==first["finish_reason"]
                and (a["status"]=="truncated")== (first["finish_reason"]!="stop"), "wire drift")
        data[tid] = dict(attempt=a["attempt"],ref=a["ref"],answer=a["answer"],status=a["status"],
                         generation=result["usage"]["completion_tokens"],seconds=used["duration_s"],
                         auxiliary=bool(message.get("reasoning_content")),empty=not bool(result["text"]),
                         wire=result["payload_sha256"],response=result["response_sha256"])
    require(len(data)==600, "wire coverage")
    return data


def locked(score):
    cfg = h.config()
    photos, seal = visual(cfg["items"])
    votes = rc.checked(cfg, True)
    plan = read(RECHECK/"recheck.json")
    require(plan["votes"] == votes and plan["config"] == digest(cfg)
            and plan["code"]==sha(Path(rc.__file__)), "unsealed recheck")
    predictions = build(cfg, votes, photos)
    inputs = dict(vectors=seal, photos=photos, wire=wire(cfg,votes), decisions=sha(RECHECK/"recheck.json"),
                  methods=list(predictions), output=digest(predictions),
                  programs={p.name:sha(p) for p in (Path(__file__), Path(rank.__file__),
                    HERE/"household_select.py", HERE/"household_repeat_review.py",
                    Path(scoring.__file__), Path(refs.__file__))})
    if score:
        require(read(BASE/"answers.json")==inputs, "unstable decisions")
    else:
        preserve(BASE/"answers.json", packed(inputs)+b"\n")
    with patch.object(search, "read_frames", lambda group, c: predictions[c]):
        search.execute(STEM, ["oneproduct"], list(predictions), score)
    return predictions


def fixed(rows):
    samples, _ = refs.load()
    details = []
    metrics = {}
    methods = list(rows)
    baseline = rows["D-representative"]
    for i, (s, r) in enumerate(zip(samples, baseline, strict=True)):
        require(s["frame_id"]==r["frame_id"] and s["sha256"]==r["sha256"], "wrong sample")
        labels = {m:{n["id"]:n["label"] for n in rows[m][i]["nodes"]} for m in methods}
        for d in scoring.score(s, r, search.PROMPTS["oneproduct"]):
            answers = {}
            for m in methods:
                result = labels[m].get(d.get("pred_id"))
                kind, item = scoring.terms(result) if result else (None,None)
                bound = d["status"]=="matched"
                answers[m] = dict(answer=result, product=bound and item==d["obj_id"],
                                  kind=bound and kind==d["gt_category"])
            details.append(dict(frame=d["frame_id"], clip=d["clip_id"], id=d.get("object_id"),
                    truth=d.get("gt_product"), pred=d.get("pred_id"), status=d["status"],
                    multi=d.get("multiple_products"), rival=d.get("other_higher"), answers=answers))
    require(Counter(r["status"] for r in details)==dict(matched=107,missed=13,unassigned=43), "wrong sample counts")
    for m in methods:
        a = Counter()
        for r in details:
            ans = r["answers"][m]
            if r["status"]=="matched":
                a["kind"]+=int(ans["kind"])
                a["correct"]+=int(ans["product"])
                a["correct_multi"]+=int(r["multi"] and ans["product"])
                a["correct_rival"]+=int(r["rival"] and ans["product"])
                a["wrong"]+=int(ans["answer"] is not None and not ans["product"])
                a["held"]+=int(ans["answer"] is None)
                for base in ["D-representative","S"]:
                    prior = r["answers"][base]["product"]
                    a["gain_vs_"+base]+=int(ans["product"] and not prior)
                    a["loss_vs_"+base]+=int(not ans["product"] and prior)
            if r["status"]=="unassigned":
                a["other_boxes"]+=int(ans["answer"] is not None)
        require(a["correct"]+a["wrong"]+a["held"]==107, "incomplete partition")
        metrics[m] = a
    return details, metrics


def score_all():
    rows = locked(True)
    details, metrics = fixed(rows)
    preserve(BASE/"pairs.jsonl", b"".join(packed(r)+b"\n" for r in details))
    new = read(MEAS/(STEM+".json"))["scores"]
    previous = read(MEAS/"household-search-recheck-v1.json")["scores"]
    require(all(new[k]==v for k,v in previous.items()), "changed controls")
    output = dict(matches=sha(BASE/"pairs.jsonl"), seal=sha(BASE/"answers.json"),
                  rankings=sha(BASE/"rankings.jsonl"), reference=sha(refs.TRUTH), metrics=metrics)
    preserve(MEAS/(STEM+"-fixed.json"), packed(output)+b"\n")
    for m,a in metrics.items():
        result = new["oneproduct/"+m+"/product"]
        print(m, *[a[k] for k in ("kind","correct","wrong","held","other_boxes")],
              "|", *[result[k] for k in ("top1","top3","last","unverified_proposals")])


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step",choices=["visual","rank","score"])
    step = p.parse_args().step
    if step=="visual":
        data, seal = visual(h.samples())
        print(seal, len(data), "tied",sum(not r["name"] for r in data.values()))
    elif step=="rank":
        locked(False)
    else:
        score_all()
