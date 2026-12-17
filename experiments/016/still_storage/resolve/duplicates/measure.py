"""Examine overlap in all 864 original graphs, preserving both the gains and the losses."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import collapse as d
from collapse import HERE, c, m, require, sha, save_or_check, digest, packed
from importlib.util import module_from_spec, spec_from_file_location

spec = spec_from_file_location("resolve_stored_graphs", HERE.parent/"evaluate.py")
e = module_from_spec(spec)
spec.loader.exec_module(e)

REPORTS = HERE/"reports"
COUNTS = ("ok nodes box typed both hits multiple cyclic found found3 full needs_review "
          "wrong_chain listed count_ok members_ok claims").split()
PAIR = ("full", "found", "found3", "members_ok", "needs_review", "wrong_chain", "top3")


def changed(old,new,name):
    def matched(r):
        return {a["id"] for a in r["objects"] if a.get(name)}
    a,b = matched(old),matched(new)
    return dict(gain=sorted(b-a),loss=sorted(a-b))


def collisions(old, move, name):
    groups = defaultdict(list)
    for x in old["objects"]:
        if x.get(name):
            src = x[name]
            dest = move.get(src,{}).get("dest",src)
            groups[dest].append(x["id"])
    return {k:ids for k,ids in groups.items() if len(ids)>1}


def case(row, original, proof, move):
    deltas, merged = {}, {}
    result = {k:row["counts"].get(k,0) for k in COUNTS}
    for name in ("matched","typed","hit"):
        change = changed(original,row,name)
        deltas[name] = change
        for way, ids in change.items():
            result[name+"_"+way] = len(ids)
        if name!="hit":
            combined = collisions(original,move,name)
            merged[name] = combined
            result[name+"_conflicts"] = sum(len(g)-1 for g in combined.values())
    x, = (a for a in row["answers"] if "candidate_order" in a)
    result.update(removed=len(move), guide=int(x["guide"]),top3=proof["top3_full"],
                  review3=proof["top3_review"], wrong3=proof["top3_wrong"])
    return result, deltas, merged


def summary(cases):
    lookup = {(x["image"],x["condition"],x["variant"]):x for x in cases if x["links"]=="raw"}
    require(len(lookup)==864 and len(cases)==14688,"incomplete plan")
    totals = defaultdict(Counter)
    for r in cases:
        before = lookup[r["image"],r["condition"],r["variant"]]
        key = tuple(r[k] for k in ("condition","variant","priority","threshold","links","medium"))
        row = totals[key]
        row.update(images=1)
        row.update(r["counts"])
        for field in PAIR:
            delta = r["counts"][field]-before["counts"][field]
            require(delta in (-1,0,1),"nonbinary comparison")
            row[field+"_gain"] += int(delta>0)
            row[field+"_loss"] += int(delta<0)
    result = []
    for (cond,variant,p,t,l,medium),total in sorted(totals.items()):
        expect = 16 if medium=="real" else 8
        require(total["images"]==expect,"denominator")
        result.append(dict(condition=cond,variant=variant,priority=p,threshold=t,links=l,medium=medium,**total))
    require(len(result)==1224,"missing group")
    return result


def run(save):
    plan = d.register()
    archive = e.archived()
    refs,qs = c.refs()
    questions = defaultdict(list)
    for q in qs:
        questions[q["image"]].append(q)
    view, answers, prior = [], {}, {}
    for cell in plan:
        i,cond,v = (cell[k] for k in ("image","condition","variant"))
        opt = tuple(cell[k] for k in ("priority","threshold","links"))
        graph, old = archive[i,cond,v]
        require(graph["image"]==cell["sha256"], "changed photograph")
        out, move, trace = d.project(graph,opt)
        fp = digest(out)
        if fp not in answers:
            row = m.score(out,refs[i],questions[i])
            score, details = e.assess(out,row,refs[i],questions[i],[],"raw")
            answers[fp] = row, score, details
        row, score, _ = answers[fp]
        if opt[2]=="raw":
            require(packed(row)==packed(old) and graph==out,"failed baseline")
        counts, values, merged = case(row,old,score,move)
        identity = digest([move,[(x["id"],x["matched"],x["typed"]) for x in row["objects"]]])
        pair = i,cond,opt
        if v=="original":
            prior[pair] = identity
        if v=="reverse":
            require(prior[pair]==identity, "reversal affected object matching")
        view.append(dict(**cell,medium=row["medium"],source=digest(graph),output=fp,counts=counts,
                         changes=values,conflicts=merged,remap=move,edge_indices=trace))
    by_group = summary(view)
    files = {"summary.tsv":c.as_tsv(by_group), "cases.jsonl.gz":e.search.lines(view),
             "outputs.jsonl.gz":e.search.lines(dict(hash=fp,answers=a["answers"],top3=a["top3"])
                                              for fp,(_,_,a) in answers.items())}
    proof = dict(design=sha(HERE/"design.json"),score=sha(Path(__file__)),helpers=sha(Path(e.__file__)),
                 rank=sha(Path(e.search.__file__)),groups=len(by_group),graphs=len(view),
                 different_outputs=len(answers),hashes={k:digest(v) for k,v in files.items()})
    files["proof.json"] = packed(proof)+b"\n"
    for name,content in files.items():
        save_or_check(REPORTS/name,content,save)
    print(len(view),len(by_group),len(answers),digest(proof))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.save)
