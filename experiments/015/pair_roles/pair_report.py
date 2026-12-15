"""Read-only summaries of the 2x2 responses. Do not turn oracle-selected cells into ordinary graphs."""
from collections import Counter
import json
from baseline import HERE, MODES, CONDITIONS, digest, packed, require, sha, g

CONTRASTS = (("original","swap"),("roles","swap_roles"),("original","roles"),("swap","swap_roles"))


def totals(rows):
    require(all(r["normal_empty"]==(r["first_status"]=="ok" and not r["edges"] and not r["issues"])
                and len(r["details"])==len(r["edges"]) for r in rows),"empty/edge mismatch")
    return dict(n=len(rows),correct=sum(r["hit"] for r in rows),reverse=sum(r["reverse"] for r in rows),
                other_forward_edges=sum(r["other_forward"] for r in rows),
                other_reverse_edges=sum(r["other_reverse"] for r in rows),
                accept_riding_hits=sum(r["accept_riding_hit"] for r in rows),
                accept_riding_reverse=sum(r["accept_riding_reverse"] for r in rows),
                failed=sum(r["first_status"]!="ok" for r in rows),
                retried=sum(r["attempts"]>1 for r in rows),invalid=sum(bool(r["issues"]) for r in rows),
                outcomes=Counter(r["outcome"] for r in rows),edges=sum(len(r["edges"]) for r in rows),
                A_subject=sum(r["first_subject_edges"] for r in rows))


def delta(left,right):
    def edge_set(row):
        return {g.edge_key(e) for e in row["edges"]}
    a,b = edge_set(left),edge_set(right)
    return dict(case=left["case"],model=left["model"],ident=left["ident"],label=left["gold_labels"],
                source=left["mode"],target=right["mode"],gain=right["hit"] and not left["hit"],
                loss=left["hit"] and not right["hit"],from_outcome=left["outcome"],to_outcome=right["outcome"],
                both_valid=left["first_status"]==right["first_status"]=="ok",
                same_edges=a==b and bool(a),pure_reversal=bool(a) and a!=b and b=={(y,p,x) for x,p,y in a})


def summarize(matrix,observations,modes):
    expected = {k for row in matrix for k in row["pairs"]}
    by = {(r["case"],r["mode"]):r for r in observations}
    require(len(by)==len(observations) and set(by)=={(k,mode) for k in expected for mode in modes},
            "unpaired responses")
    measurements = []
    for row in matrix:
        for mode in modes:
            pairs = [by[k,mode] for k in row["pairs"]]
            require(all(row["condition"] in r["conditions"] and row["ident"]==r["ident"] for r in pairs),
                    "foreign membership")
            hit,reverse = any(r["hit"] for r in pairs),any(r["reverse"] for r in pairs)
            if mode=="original":
                require(hit==row["initial_hit"] and reverse==row["initial_reverse"],"initial mismatch")
            measurements.append(dict(row,mode=mode,hit=hit if pairs else None,reverse=reverse if pairs else None,
                                     failed=sum(r["first_status"]!="ok" for r in pairs),
                                     eligible=bool(pairs),alternatives=max(0,len(pairs)-1)))
    strata = {}
    for model in "QG":
        for mode in modes:
            selected = [r for r in observations if r["model"]==model and r["mode"]==mode]
            strata[model+"/"+mode] = dict(total=totals(selected),by_target_subject={v:totals(
                [r for r in selected if r["first_role"]==v]) for v in ("A","B","ambiguous")})
    cells = {}
    for code in CONDITIONS:
        for mode in modes:
            rows = [r for r in measurements if r["condition"]==code and r["mode"]==mode]
            cells[code+"/"+mode] = dict(image_count=len(rows),available=sum(r["both"] for r in rows),
                target_pairs=sum(len(r["pairs"]) for r in rows),hits=sum(r["hit"] is True for r in rows),
                reverse=sum(r["reverse"] is True for r in rows),missing_calls=sum(r["failed"] for r in rows))
    changes = []
    paired = {}
    for a,b in CONTRASTS:
        if a not in modes or b not in modes:
            continue
        for m in "QG":
            subset = [delta(by[k,a],by[k,b]) for k in sorted(expected) if by[k,a]["model"]==m]
            paired[m+"/"+a+"->"+b] = dict(n=len(subset),**{k:sum(int(r[k]) for r in subset)
                for k in ("gain","loss","both_valid","same_edges","pure_reversal")})
            changes.extend(subset)
    interaction = {}
    if len(modes)==4:
        for m in "QG":
            terms = [strata[m+"/"+mode]["total"]["correct"] for mode in MODES]
            interaction[m] = dict(order=list(MODES),hits=terms,interaction=terms[3]-terms[1]-terms[2]+terms[0])
    return dict(unique=strata,by_condition=cells,paired=paired,interaction=interaction),measurements,changes


def report(name,cfg,plan,matrix,units,result,verify):
    original = [dict(u["original"],conditions=u["conditions"],mode="original",case=u["id"]) for u in units]
    measured = original+result
    summary,rows,changes = summarize(matrix,measured,MODES if result else ["original"])
    meta = dict(oracle_selected=True,primary_score=False,phase="dev8",config_sha256=digest(cfg),
                reporter_sha256=sha(__file__),unique_images=len({u["gt"]["id"] for u in units}),
                planned_additional=Counter(r["model"] for r in plan if r["action"]=="new_request"),
                measured_additional=len(result),logical_original=sum(len(x["pairs"]) for x in matrix),
                unique_original=len(units),**summary)
    def lines(seq):
        return b"".join(packed(x)+b"\n" for x in seq)
    files = {"config.json":packed(cfg)+b"\n","requests.jsonl":lines(plan),"image_rows.jsonl":lines(rows),
             "evidence.jsonl":lines(measured)}
    if changes:
        files["paired.jsonl"] = lines(changes)
    meta["files"] = {k:digest(v) for k,v in files.items()}
    files["summary.json"] = (json.dumps(meta,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()
    folder = HERE/"reports"/name
    require(folder.resolve()==folder and folder.parent==HERE/"reports","bad folder")
    if not verify and not folder.exists():
        folder.mkdir(parents=True,exist_ok=False)
        for filename,data in files.items():
            with (folder/filename).open("xb") as stream:
                stream.write(data)
    require(set(files)=={f.name for f in folder.iterdir()} and all(
            (folder/k).resolve()==folder/k and (folder/k).read_bytes()==v for k,v in files.items()),
            "changed report or existing report id")
    print("verified",name,digest(files["summary.json"]),flush=True)
    for k,v in meta["unique"].items():
        print(k,v["total"],flush=True)
