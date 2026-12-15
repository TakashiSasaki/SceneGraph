"""Reuse the graph-only book ranker and LOCO label, geometry and question scorers."""
from collections import Counter,defaultdict
import itertools
import sys
from trial import EXP,MODES,require,digest,lines,packed,read,sha
from replay_order import order_probe

sys.path[:0] = [str(EXP/"book_graphs"),str(EXP/"rack_eval")]
import book_search as books
from book_graphs import evaluate as book_eval
from rack_eval import evaluate as rack
import match


def batches():
    for model in "QG":
        for variant in MODES:
            yield f"R1-{model}-{variant}"


def pairs():
    for model in "QG":
        for a,b in itertools.combinations(MODES,2):
            yield f"R1-{model}-{a}",f"R1-{model}-{b}"


def graph_record(r):
    ok = r["outcome"]=="ok"
    nodes = r["nodes"]
    require(all(books.valid(n["bbox"]) and isinstance(n["text"],str) for n in nodes) and
            (ok or not nodes),"invalid book regions")
    status = ("empty" if ok and not nodes else
              "no_text" if ok and not any(n["text"].strip() for n in nodes) else r["outcome"])
    return dict(status=status,nodes=[dict(n,origin="R1-"+r["model"]) for n in nodes])


def rankings(rows,book):
    result = []
    for name in batches():
        group = {r["id"]:graph_record(r) for r in rows if r["condition"]==name and r["group"]=="book"}
        require(len(group)==8 and set(group)==set(book["images"].values()),"incomplete book group")
        records = {photo:group[source] for photo,source in book["images"].items()}
        for question,term in book["questions"].items():
            item = books.rank(name,term,records,[])
            require(item["region_type"]=="graph" and all(not p["ocr"] and p["direct"]
                    for p in item["photos"]),"not graph-only")
            result.append(dict(id=question,**item))
    require(len(result)==144,"wrong number of rankings")
    return result


def rack_predictions(rows):
    records = []
    for r in rows:
        if r["group"]!="rack":
            continue
        match.valid(r["nodes"])
        answers = {p:match.answer(r["nodes"],p,r["outcome"]) for p in match.PROFILES}
        records.append(dict(group="common",condition=r["condition"],id=r["id"],frame_id=r["frame_id"],
                            image_sha256=r["sha256"],run=r["run"],task_id=r["task_id"],source_ref=r["source_ref"],
                            outcome=r["outcome"],nodes=r["nodes"],answers=answers))
    require(len(records)==36 and Counter(r["condition"] for r in records)==Counter({c:6 for c in batches()}),
            "incomplete rack group")
    return records


def rank(rows,proof):
    require(proof["observed"]==digest(lines(rows)) and len(rows)==84,"unverified observations")
    book = books.prepare()
    require(book==read(books.HERE/"plan.json"),"book protocol changed")
    ranks = rankings(rows,book)
    answers = rack_predictions(rows)
    totals = {}
    for group in ("book","rack"):
        for name in batches():
            obs = [r for r in rows if r["group"]==group and r["condition"]==name]
            stats = order_probe.summarize(obs,None)
            del stats["geometry"]
            stats.update(nonempty=sum(bool(r["nodes"]) for r in obs),
                         no_text=sum(bool(r["nodes"]) and not any(n["text"].strip() for n in r["nodes"]) for r in obs),
                         invalid_raw_nodes=sum(r["probe"]["invalid_nodes"] for r in obs),
                         duplicate_ids=sum(r["probe"]["duplicate_ids"] for r in obs))
            totals[group+"/"+name] = stats
    files = {"responses.jsonl":lines(rows),"rankings.jsonl":lines(ranks),"rack_predictions.jsonl":lines(answers)}
    seal = dict(proof,book_plan=digest(book),files={f:digest(v) for f,v in files.items()},transport=totals)
    files["audit.json"] = packed(seal)+b"\n"
    return files,ranks,answers,book


def delta(a,b):
    return dict(common=len(a&b),gained=sorted(b-a),lost=sorted(a-b))


def book_scores(book,ranks):
    refs,labels = book_eval.references(book)
    cases = [book_eval.grade(r,refs,labels) for r in ranks]
    groups = defaultdict(list)
    for row in cases:
        groups[row["method"]].append(row)
    summary = {k:book_eval.summarize(v) for k,v in groups.items()}
    kinds = {k:{q:book_eval.summarize([r for r in group if r["kind"]==q])
                for q in sorted({c["kind"] for c in group})} for k,group in groups.items()}
    changes = {}
    for left,right in pairs():
        changes[left+" -> "+right] = {field:delta(*({c["id"] for c in groups[k] if c[field]} for k in (left,right)))
            for field in ("returned","photo1","photo3","certain1","cover1","small_hit1","exact_iou1")}
    hashes = {f:sha(books.MEDIA/f) for f in ("truth.jsonl","words.jsonl","credits.jsonl")}
    return cases,dict(methods=summary,by_kind=kinds,changes=changes,references=hashes)


def rack_changes(frames):
    def outcomes(name):
        covered = defaultdict(set)
        for f in frames:
            if f["condition"]!=name:
                continue
            for mode in rack.MODES:
                for p in f["box_scores"][mode]["matches"]:
                    covered[mode].add(f["id"]+"/"+p["target"])
            for profile,values in f["derived"].items():
                for key in ("count_exact","support_exact"):
                    if values["count"][key]:
                        covered[profile+"/"+key].add(values["count"]["query_id"])
                if values["locate"]["exact"]:
                    covered[profile+"/lowest_exact"].add(values["locate"]["query_id"])
        return covered
    result = {}
    fields = list(rack.MODES)+[p+"/"+k for p in match.PROFILES for k in ("count_exact","support_exact","lowest_exact")]
    for before,after in pairs():
        a,b = outcomes(before),outcomes(after)
        result[before+" -> "+after] = {k:delta(a[k],b[k]) for k in fields}
    return result


def score(book,ranks,answers,files):
    require(files["rankings.jsonl"]==lines(ranks) and files["rack_predictions.jsonl"]==lines(answers),
            "changed results before scoring")
    lock = digest(files["audit.json"])
    cases,books_summary = book_scores(book,ranks)
    frames,rack_summary,_ = rack.score(answers,lock)
    require(len(frames)==36 and len(rack_summary["groups"])==6 and len(cases)==144 and
            all(v["n"]==24 for v in books_summary["methods"].values()),"missing scores")
    report = dict(scope="post-hoc development photos",audit=lock,book=books_summary,
                  rack=rack_summary,rack_changes=rack_changes(frames))
    fields = ("name","candidates","position","standard","expanded","count_returned","count_exact",
              "count_and_all_boxes","count_mae","lowest_exact")
    table = ["\t".join(fields)]
    for name,group in rack_summary["groups"].items():
        geometry = group["localization"]
        counts = group["questions"]["expanded"]
        table.append("\t".join(map(str,[name,group["candidates"],*(geometry[k]["matched"] for k in rack.MODES),
                                           *(counts[k] for k in fields[5:])])))
    return {"summary.json":packed(report)+b"\n","book_cases.jsonl":lines(cases),
            "book.tsv":book_eval.table(books_summary["methods"]),"rack_cases.jsonl":lines(frames),
            "rack.tsv":("\n".join(table)+"\n").encode()}
