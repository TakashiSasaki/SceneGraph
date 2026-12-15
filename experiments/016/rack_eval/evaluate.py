"""Score read-only LOCO development archives. No inference; references load after answer generation."""
import argparse
from collections import Counter,defaultdict
import gzip
import itertools
import json

from archive import HERE,EXP,blind_outputs,rack,sha,packed
from match import CATEGORIES, PROFILES, LABELS, valid, answer, category, localization, grade, need
from reference import load

MODES=("geometry",*PROFILES)


def retain(path, data, create):
    if create:
        path.parent.mkdir(exist_ok=True,parents=True)
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
    need(path.is_file() and path.read_bytes()==data, "missing or different file "+str(path))


def keep_lines(path, rows, create):
    data=b"".join(packed(x)+b"\n" for x in rows)
    if create and not path.exists():
        retain(path,gzip.compress(data,mtime=0),True)
    need(path.is_file() and gzip.decompress(path.read_bytes())==data,"missing or changed records "+path.name)


def check_outputs(observed, gt):
    pairs=defaultdict(set)
    for record in observed:
        group=record["group"]
        key=(group,record["condition"])
        photo=record["id"]
        need(photo in gt and photo not in pairs[key], "wrong image IDs")
        pairs[key].add(photo)
        doc=gt[photo]
        need(record["frame_id"]==doc["frame_id"] and record["image_sha256"]==doc["sha256"], "wrong frame")
        valid(record["nodes"])
        need(record["outcome"]=="ok" or not record["nodes"], "failure exported boxes")
        need(record["outcome"] not in ("planned","running"), "unfinished task")
        need(record["answers"]=={m:answer(record["nodes"],m,record["outcome"]) for m in PROFILES},
             "answer drift")
    need(pairs and all(s==set(gt) for s in pairs.values()),"incomplete coverage")


def evaluate_frame(obs, doc):
    nodes=obs["nodes"]
    targets=doc["objects"]
    gtindex={g["id"]:g for g in targets}
    locs={m:localization(targets,nodes,m) for m in MODES}
    counts=[len(locs[m]["matches"]) for m in MODES]
    need(counts[1]<=counts[2]<=counts[0],"typed count exceeds geometric maximum")
    answers={}
    for profile in PROFILES:
        count,locate = grade(nodes,obs["answers"][profile],[gtindex[t] for t in doc["left"]],
                             gtindex[doc["lowest"]],profile,locs[profile]["matches"])
        answers[profile]=dict(count=dict(query_id=doc["queries"][0],**count),
                              locate=dict(query_id=doc["queries"][1],**locate))
    return dict(group=obs["group"],condition=obs["condition"],id=obs["id"],outcome=obs["outcome"],
                labels=Counter(n["label"] for n in nodes),node_count=len(nodes),box_scores=locs,derived=answers)


def metrics(frames, gt):
    locs={}
    qa={}
    for mode in MODES:
        count=Counter()
        reasons=Counter()
        labels=Counter()
        sizes=Counter()
        overlaps=[]
        untyped_hits=Counter()
        for result in frames:
            doc=gt[result["id"]]
            these=result["box_scores"][mode]
            reasons.update(n["reason"] for n in these["unmatched_candidates"])
            matched={r["target"] for r in these["matches"]}
            for g in doc["objects"]:
                side="short_lt32px" if min(g["xywh"][2:])<32 else "short_ge32px"
                sizes[(side,"total")]+=1
                sizes[(side,"matched")]+=int(g["id"] in matched)
            for hit in these["matches"]:
                count[hit["category"]]+=1
                overlaps.append(hit["iou"])
                labels[hit["label"]]+=1
            if mode in PROFILES:
                for pair in result["box_scores"]["geometry"]["matches"]:
                    if category(pair,mode)==pair["category"]:
                        untyped_hits[pair["category"]]+=1
        n=sum(count.values())
        locs[mode]=dict(matched=n,unmatched_targets=sum(len(d["objects"]) for d in gt.values())-n,
                        by_category={c:count[c] for c in CATEGORIES}, matched_labels=labels,
                        unmatched_candidates=sum(reasons.values()), reasons=reasons,
                        mean_overlap=sum(overlaps)/n if n else None,
                        size={k:dict(n=sizes[k,"total"],matched=sizes[k,"matched"])
                              for k in ("short_lt32px","short_ge32px")})
        if mode in PROFILES:
            locs[mode]["label_correct_on_geometry_assignment"]=sum(untyped_hits.values())
    for p in PROFILES:
        left=[r["derived"][p]["count"] for r in frames]
        loc=[r["derived"][p]["locate"] for r in frames]
        returned=[r for r in left if r["response"] is not None]
        error=sum(r["absolute_error"] for r in returned)
        targets=sum(r["expected_count"] for r in left)
        qa[p]=dict(questions=len(left)+len(loc),
                   exact=sum(r["count_exact"] for r in left)+sum(r["exact"] for r in loc),
                   count_exact=sum(r["count_exact"] for r in left),
                   count_and_all_boxes=sum(r["support_exact"] for r in left),
                   count_returned=len(returned),count_absolute_error=error if returned else None,
                   count_mae=error/len(returned) if returned else None,
                   count_errors_n=len(returned),
                   total_expected_left=targets,total_predicted_left=sum(r["response"] for r in returned),
                   left_supported=sum(r["supported"] for r in left),
                   lowest_returned=sum(r["returned"] is not None for r in loc),
                   lowest_exact=sum(r["exact"] for r in loc),
                   lowest_available=sum(r["candidate_available"] for r in loc),
                   lowest_also_global=sum(r["exact"] and r["also_global_match"] for r in loc),
                   lowest_outcomes=Counter(r["outcome"] for r in loc))
    total=sum(r["node_count"] for r in frames)
    need(all(v["matched"]+v["unmatched_candidates"]==total for v in locs.values()),"candidate accounting")
    return dict(n_images=len(frames),outcomes=Counter(r["outcome"] for r in frames),
                empty_ok=sum(r["outcome"]=="ok" and r["node_count"]==0 for r in frames),candidates=total,
                labels=sum((r["labels"] for r in frames),Counter()), localization=locs,questions=qa)


def paired(parts):
    """Changes are sets of covered annotation IDs within each photo, never inter-photo identities."""
    def covered(rows,mode):
        return {r["id"]+"/"+p["target"] for r in rows for p in r["box_scores"][mode]["matches"]}
    comparisons={}
    for a,b in itertools.combinations(parts,2):
        ga,ca=a.split("/")
        gb,cb=b.split("/")
        if not (ca==cb and ca in rack.D or ga==gb and
                (ca=="R2-D" or ca=="R1-"+cb[-1] or ca=="R6-noD-"+cb[-1] and cb.startswith("R6-withD"))):
            continue
        changes={}
        for mode in MODES:
            x,y=covered(parts[a],mode),covered(parts[b],mode)
            changes[mode]=dict(common=len(x&y),gain=sorted(y-x),loss=sorted(x-y))
        comparisons[a+" -> "+b]=changes
    return comparisons


def score(observed,source_hash):
    gt,refs=load()
    check_outputs(observed,gt)
    frames=[evaluate_frame(r,gt[r["id"]]) for r in observed]
    parts=defaultdict(list)
    for r in frames:
        parts[r["group"]+"/"+r["condition"]].append(r)
    summary=dict(schema=1,source=source_hash,references=refs,profiles=LABELS,
                 typed_rule="maximum-cardinality within class, then maximum sum IoU; labels by exact normalized phrase",
                 scope="Six still photographs. LOCO box annotations only. No inventory, relation or FP labels.",
                 images=len(gt),categories=Counter(g["category"] for doc in gt.values() for g in doc["objects"]),
                 question_ids=sorted(k for d in gt.values() for k in d["queries"]),
                 groups={k:metrics(v,gt) for k,v in parts.items()})
    if any(r["condition"]=="R2-geo" for r in frames):
        for k,rows in parts.items():
            if k.endswith("/R2-geo"):
                original=parts[k.replace("/R2-geo","/R2-D")]
                for f,g in zip(original,rows,strict=True):
                    if f["outcome"]==g["outcome"]=="ok":
                        need(f["id"]==g["id"] and f["box_scores"]==g["box_scores"] and f["derived"]==g["derived"],
                             "geometry-only edges changed localization")
    return frames,summary,paired(parts)


def report(summary):
    lines=["# LOCO 公開枠299件と派生12問","",
           "位置のみ・標準語・拡張語はそれぞれ独立に一対一で対応。分母はパレット89、小型コンテナ208、スチレージ2。未対応候補は誤検出とは断定できない。", "",
           "| 条件 | 正常 / 6 | 候補 | 位置のみ | 標準語 | 拡張語 | パレット | 小型 | スチレージ | 拡張語の未対応候補 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name,group in summary["groups"].items():
        g=group["localization"]
        ex=g["expanded"]
        vals=[name,group["outcomes"].get("ok",0),group["candidates"],*(g[k]["matched"] for k in MODES),
              *(ex["by_category"][k] for k in CATEGORIES),ex["unmatched_candidates"]]
        lines.append("| "+" | ".join(map(str,vals))+" |")
    lines += ["","## 公開された枠から決まる2問を各写真で評価","",
              "左側の小型コンテナの個数、中心が最も下にあるパレットの順に採点。平均絶対誤差は個数を返した写真のみ。集合一致は個数と全ての対象枠が対応した場合。","",
              "| 条件 | 語彙 | 個数一致 / 6 | 集合一致 / 6 | 平均絶対誤差 | 左側の対応 / 71 | 最下パレット / 6 | 候補内 / 6 | 合計 / 12 |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name,group in summary["groups"].items():
        for p in PROFILES:
            q=group["questions"][p]
            mae="—" if q["count_mae"] is None else f"{q['count_mae']:.2f}"
            vals=[name,p,q["count_exact"],q["count_and_all_boxes"],mae,q["left_supported"],
                  q["lowest_exact"],q["lowest_available"],q["exact"]]
            lines.append("| "+" | ".join(map(str,vals))+" |")
    lines += ["","[採点規則と対象外の範囲](../../README.md) ・ [問別の詳細](questions.jsonl) ・ [集計](summary.json)"]
    return ("\n".join(lines)+"\n").encode()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("device",choices=("cpu2","gpu"))
    extra=ap.add_mutually_exclusive_group()
    extra.add_argument("--graphs",action="store_true",help="include R1 and R3/R4/R6 for common")
    extra.add_argument("--r1",action="store_true",help="include R1 for common")
    ap.add_argument("--group",choices=tuple(rack.GROUPS),help="score one complete group into its own folder")
    ap.add_argument("--save",action="store_true",help="allow creation of absent reports; never replace")
    ap.add_argument("--stored",action="store_true",help="verify derivative scores using committed predictions only")
    args=ap.parse_args()
    need(not args.stored or not args.save,"stored replay cannot create output")
    need(not (args.graphs or args.r1) or args.device=="gpu" and args.group in (None,"common"),"graph scope")
    groups=[args.group] if args.group else list(rack.GROUPS)
    suffix=("-"+args.group if args.group else "")+("-graphs" if args.graphs else "-r1" if args.r1 else "")
    dest=HERE/"reports"/(args.device+suffix)
    snapshot=dest/"observed.jsonl.gz"
    frozen=dest/"frozen.json"
    provenance=dest/"evidence.json.gz"
    options=dict(backend=args.device,groups=groups,graphs=args.graphs,r1=args.r1)
    code={f.name:sha(f) for f in [HERE/"archive.py",HERE/"match.py",HERE/"reference.py",HERE/"evaluate.py",
          EXP/"local_compare/records.py",EXP/"rack_run.py",EXP/"recognition.py"]}
    if args.stored:
        rows=gzip.decompress(snapshot.read_bytes()).splitlines()
        observed=[json.loads(x) for x in rows]
    else:
        observed,proof=blind_outputs(args.device,groups,args.graphs,args.r1)
        keep_lines(snapshot,observed,args.save)
        keep_lines(provenance,[proof],args.save)
    seal=dict(settings=options,files={p.name:sha(p) for p in (snapshot,provenance)},code=code)
    retain(frozen,packed(seal)+b"\n",args.save)
    # References only enter after the outputs and both rule-based answers have been frozen.
    frames,summary,changes=score(observed,sha(frozen))
    keep_lines(dest/"localization.jsonl.gz",frames,args.save)
    qrows=[dict(group=f["group"],condition=f["condition"],id=f["id"],outcome=f["outcome"],answers=f["derived"])
           for f in frames]
    retain(dest/"questions.jsonl",b"".join(packed(t)+b"\n" for t in qrows),args.save)
    retain(dest/"summary.json",(json.dumps(summary,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode(),args.save)
    retain(dest/"changes.json",packed(changes)+b"\n",args.save)
    retain(dest/"REPORT.md",report(summary),args.save)
    print(dest, "stored-only" if args.stored else "source verified",len(frames),"records")
    for name,v in summary["groups"].items():
        print(name, v["outcomes"], v["candidates"],[v["localization"][p]["matched"] for p in MODES],
              [v["questions"][p]["exact"] for p in PROFILES])


if __name__=="__main__":
    main()
