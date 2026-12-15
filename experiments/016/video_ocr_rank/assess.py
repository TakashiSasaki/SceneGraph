"""Validate the complete blind rankings first. Only then import the AI reference reader."""
from collections import Counter,defaultdict
import csv
from io import StringIO
from pathlib import Path
import json

from order import (HERE,STORE,RANKS,INDEX,SOURCE,OCR,DOCS,np,p,load,lock,write,digest,require,packed,
                   spec,seal,inputs,BASES,FUSIONS,METHODS,LANGS,confirm_or_write)
import probe_video_rank as video
from protocol import FORMS,PROBE_SEAL

IMAGES = p.run_folder("video-search-v1")
REPORT = HERE/"reports"/"v1"
DETAIL = STORE/"assessment"
MAIN = "thin0/within1000@3"


def entries(end):
    for i in range(72):
        path = RANKS/(f"{i:03}.jsonl")
        require(end["files"][path.name]==digest(path),"changed order")
        data = [json.loads(line) for line in path.read_bytes().splitlines()]
        require([r["method"] for r in data]==METHODS,"incomplete query")
        yield data


def check_previous(data,end):
    original = load(IMAGES/"complete.json")
    require(set(original)=={"frames.json","spec.json","rankings.jsonl"} and
            all(digest(IMAGES/k)==v for k,v in original.items()),"image-only archive changed")
    plan = load(IMAGES/"spec.json")
    require(plan["index_sha256"]==digest(INDEX/"complete.json") and
            plan["source_sha256"]==digest(SOURCE/"complete.json") and
            plan["code"]==digest(Path(video.__file__)) and load(IMAGES/"frames.json")==data["frames"],
            "wrong image baseline")
    def current():
        for batch in entries(end):
            for r in batch:
                if r["method"] in video.BASE:
                    yield r
    old = {(q["query_id"],q["form"],name) for q in data["prompts"] for name in video.BASE}
    # Prior file can have language-first ordering. Keep only the byte offsets.
    offsets = {}
    with (IMAGES/"rankings.jsonl").open("rb") as file:
        while True:
            pos = file.tell()
            line = file.readline()
            if not line:
                break
            r = json.loads(line)
            if r["method"] in video.BASE:
                key = r["query_id"],r["form"],r["method"]
                require(key not in offsets,"duplicate baseline order")
                offsets[key] = pos
        require(set(offsets)==old and len(offsets)==144,"missing visual prompts")
        errors = []
        for row in current():
            k = row["query_id"],row["form"],row["method"]
            file.seek(offsets.pop(k))
            prior_row = json.loads(file.readline())
            require(prior_row["order"]==row["order"] and np.allclose(prior_row["scores"],row["scores"],
                    rtol=1e-10,atol=1e-12),"image-only order differs")
            errors.append(float(np.max(np.abs(np.array(row["scores"])-np.array(prior_row["scores"])))))
    require(not offsets and len(errors)==144,"incomplete control")
    return dict(source=IMAGES.name,seal=digest(IMAGES/"complete.json"),exact_order=len(errors),
                maximum_score_delta=max(errors))


def table(rows):
    fp = StringIO()
    out = csv.DictWriter(fp,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return fp.getvalue().encode()


def evidence(batch,frames,targets,answers,groups):
    # An evidence row identifies the same image across all three modalities.
    lookup = {row["method"]:{n:(i+1,v) for i,(n,v) in enumerate(zip(row["order"],row["scores"],strict=True))}
              for row in batch if row["method"].startswith(("siglip_","literal_","e5_"))}
    for row in batch:
        target = targets[answers[row["query_id"]]["key"]]
        scored = video.measure(row,frames,target)
        ids = list(dict.fromkeys(groups[frames[i]["clip_id"]] for i in row["order"]))
        for k in video.SUMMARY:
            scored["flags"]["group@"+str(k)] = target["group_id"] in ids[:k]
        scored["returned"] = len(row["order"])
        scored["frame_evidence"] = []
        top = set(scored["top"]["0"][:3]+scored["top"]["3000"][:3])
        if scored["rank"]:
            top.add(row["order"][scored["rank"]-1])
        for i in sorted(top):
            f = frames[i]
            scored["frame_evidence"].append(dict(index=i,key=f["key"],clip=f["clip_id"],time=f["t_ms"],
                by_method={k:list(v[i]) if i in v else None for k,v in lookup.items()}))
        yield scored


def collect_scores(data,end):
    # The reference files and answer reader first become available at this boundary.
    import score as references
    targets,answers = references.references(data["registered_keys"])
    frames = data["frames"]
    groups = {t["clip_id"]:t["group_id"] for t in targets.values()}
    require(set(groups)=={f["clip_id"] for f in frames} and len(groups)==11 and len(set(groups.values()))==9 and
            all(groups[t["clip_id"]]==t["group_id"] for t in targets.values()),"incorrect group mapping")
    by = defaultdict(list)
    for batch in entries(end):
        for r in evidence(batch,frames,targets,answers,groups):
            by[r["form"]+"/"+r["method"]].append(r)
    require(len(by)==len(FORMS)*len(METHODS) and all(len(v)==len({q["query_id"] for q in v})==36
            for v in by.values()),"incomplete measurements")
    coverage = []
    for qid,ref in sorted(answers.items()):
        t = targets[ref["key"]]
        relevant = [r for r in data["ledger"] if r["clip"]==t["clip_id"]]
        gaps = [abs(r["t_ms"]-t["t_ms"]) for r in relevant]
        ocr = [v for r,v in zip(relevant,gaps,strict=True) if r["nonempty"]]
        item = dict(query_id=qid,clip=t["clip_id"],group=t["group_id"],target=t["t_ms"],nearest=min(gaps),
                    nearest_nonempty=min(ocr) if ocr else "NA")
        for ms in [0,500,*video.MARGINS]:
            item["within"+str(ms)] = sum(x<=ms for x in gaps)
            item["nonempty"+str(ms)] = sum(x<=ms for x in ocr)
        coverage.append(item)
    return by,coverage


def comparisons(by):
    for form in FORMS:
        for lang in LANGS:
            sig = form+"/siglip_"+lang
            for name in (*BASES,*FUSIONS):
                other = form+"/"+name+"_"+lang
                if other!=sig:
                    yield "image",sig,other
        for name in (*BASES,*FUSIONS):
            prefix = form+"/"+name+"_"
            yield "language",prefix+"ja",prefix+"en"
    for method in METHODS:
        yield "form","text/"+method,"paraphrase/"+method


def produce(by,coverage,ledger):
    compact,detail,pairs = [],[],[]
    for key,rows in by.items():
        form,method = key.split("/")
        stats = video.aggregate(rows)
        compact.append(dict(form=form,method=method,**stats))
        for r in rows:
            first = ledger[r["top"]["0"][0]] if r["top"]["0"] else {}
            detail.append(dict(form=form,method=method,query_id=r["query_id"],clip=r["clip"],group=r["group"],
                 target=r["target"],returned=r["returned"],first_within_1s=r["rank"] or "NA",
                 first_clip=first.get("clip","NA"),first_time=first.get("t_ms","NA"),
                 first_index=first.get("index","NA"),first_nonempty=int(first.get("nonempty",False)),
                 within_1s_top3=int(r["flags"][MAIN]),thin3s_top3=int(r["flags"]["thin3000/within1000@3"]),
                 clip_top1=int(r["flags"]["clip@1"]),group_top1=int(r["flags"]["group@1"])))
    for kind,left,right in comparisons(by):
        result = video.paired(by[left],by[right])
        for metric,row in result.items():
            cells = Counter(row["cells"])
            require(sum(cells.values())==36,"incorrect comparison denominator")
            pairs.append(dict(comparison=kind,left=left,right=right,metric=metric,
                        **{k:cells[k] for k in ("both","gain","loss","neither")},delta=row["delta"],
                        ci_low=row["ci"][0],ci_high=row["ci"][1]))
    clips = defaultdict(list)
    for f in ledger:
        clips[f["clip"]].append(f)
    clip_rows = []
    for key,rows in clips.items():
        tokens = [r["tokens"] for r in rows if r["tokens"]]
        clip_rows.append(dict(clip=key,frames=len(rows),nonempty=len(tokens),empty=len(rows)-len(tokens),
                          truncated=sum(t["truncated"] for t in tokens),unknown_tokens=sum(t["unknown"] for t in tokens),
                          median_tokens=float(np.median([t["length"] for t in tokens])) if tokens else "NA"))
    return {"summary.tsv":table(compact),"comparisons.tsv":table(pairs),"queries.tsv":table(detail),
            "coverage.tsv":table(coverage),"clips.tsv":table(clip_rows)}


def assess():
    data = inputs()
    end = seal(data,True)
    control = check_previous(data,end)
    by,coverage = collect_scores(data,end)
    public = produce(by,coverage,data["ledger"])
    private = b"".join(packed(row) for rows in by.values() for row in rows)
    receipts = {"evidence.jsonl":confirm_or_write(DETAIL/"evidence.jsonl",private,False)}
    for name,content in public.items():
        receipts[name] = confirm_or_write(REPORT/name,content,False)
    info = dict(scope="Exploratory time proximity to a single AI screen reference per prompt, not human truth.",
                rank=spec(),receipt=digest(RANKS/"complete.json"),program=digest(Path(__file__)),
                baseline=control,reference_sha256=PROBE_SEAL,nonempty=end["nonempty"],frames=end["frames"],
                ranking_count=end["orders"],questions=36,forms=list(FORMS),units=9,bootstrap=10000,
                margins=video.MARGINS,thin=video.THIN,ks=list(video.SUMMARY),seed=video.SEED,outputs=receipts)
    confirm_or_write(REPORT/"receipt.json",packed(info),False)
    print(control)
    for method,rows in by.items():
        result = video.aggregate(rows)
        print(method,result["thin0/within1000@1"],result[MAIN],result["thin3000/within1000@3"],
              result["clip@1"],result["missing"])


if __name__=="__main__":
    for path in (DETAIL,REPORT):
        require(path.resolve()==path,"unexpected output path")
        path.mkdir(parents=True,exist_ok=True)
    with lock(DETAIL/"writer.lock"):
        assess()
