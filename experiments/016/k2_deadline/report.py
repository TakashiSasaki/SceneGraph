"""Apply abstention, lexical filtering, recency and exact-tie controls to saved ranks."""
from collections import defaultdict
from itertools import groupby
import argparse
from selection import HERE, ROOT, BOX, inputs, digest, require, sha, read
from retrieval import execute, rank
from register import tsv, compare

OUT = HERE/"tables"
RULES = ("original","tie","hold","name","recent")


def alternatives(row, pool, method):
    base = row["orders"][method]
    literal = set(row["lexical"])
    def score(i):
        return row["lexical_scores"][str(i)] if method=="lexical" else row[method][i]
    def time_order(ids):
        return sorted(ids,key=lambda i:-pool[i]["t_ms"])
    same = [i for i in base if i in literal]
    require(set(same)==literal and len(base)==len(set(base)) and
            all(0<=i<len(pool) and pool[i]["t_ms"]<=row["at_ms"] for i in base), "invalid rank")
    tied = [i for _,ids in groupby(base,key=score) for i in time_order(ids)]
    return dict(original=base,tie=tied,hold=base if literal else [],name=same,recent=time_order(same))


def choices(job,variant,groups,rows):
    by_condition = {g["info"]["condition"]:g for g in groups}
    for row in rows:
        group = by_condition[row["condition"]]
        pool = group["regions"]
        require(digest(pool)==row["pool"] and row["at_ms"]==job["at"], "different ranking pool")
        latest = max((pool[i]["t_ms"] for i in row["lexical"]),default=None)
        for method in ("lexical","e5","siglip","fusion"):
            orders = alternatives(row,pool,method)
            for rule,ids in orders.items():
                first = pool[ids[0]] if ids else {}
                when = first.get("t_ms")
                literal = bool(ids and ids[0] in row["lexical"])
                status = ("candidate" if ids else group["info"]["note"] if not pool else "no_name")
                yield dict(quarter=job["cut"],at_ms=job["at"],selection=variant,condition=row["condition"],
                           level=row["level"],query=row["id"],target=row["target"],method=method,rule=rule,
                           status=status,native=row["native_state"],pool=row["pool"],pool_size=len(pool),
                           candidates=len(ids),top=ids[0] if ids else None,
                           order_hash=digest(ids),exact_tied=row["method"][method]["tied"],
                           name_count=len(row["lexical"]), latest_name_ms=latest,
                           name_first=literal, latest_name_first=literal and when==latest,
                           t_ms=when,frame=first.get("frame_id"),event=first.get("event_id"),
                           labels=first.get("labels"),route=first.get("route") if row["level"]=="I4" else None)


def compare_sets(before,after):
    left = {r["query"]:r for r in before}
    right = {r["query"]:r for r in after}
    require(left.keys()==right.keys() and len(left)==len(before)==len(after)==10, "unpaired queries")
    pairs = [(left[q],right[q]) for q in sorted(left)]
    both = [(a,b) for a,b in pairs if a["event"] and b["event"]]
    return dict(both=len(both), changed=sum(a["event"]!=b["event"] for a,b in both),
                newer=sum(a["t_ms"]<b["t_ms"] for a,b in both),
                older=sum(a["t_ms"]>b["t_ms"] for a,b in both),
                gained=sum(not a["event"] and bool(b["event"]) for a,b in pairs),
                lost=sum(bool(a["event"]) and not b["event"] for a,b in pairs))


def report():
    data,studies = [],[]
    for job in inputs()[2][BOX]:
        for variant in ("causal","control") if job["cut"]<4 else ("causal",):
            name,parts,rows,path = execute(job,variant,{},"replay")
            data.extend(choices(job,variant,parts,rows))
            receipt = read(path/"receipt.json")
            studies.append(dict(quarter=job["cut"],at_ms=job["at"],selection=variant,
                                frames=len(job[variant]),events=parts[1]["info"]["events"],
                                tracks=parts[1]["info"]["visible_tracks"], study=name,
                                reused=path.parent.parent!=HERE, batches=receipt["tasks"],
                                attempts=receipt["attempts"], seconds=round(receipt["seconds_including_load"],3),
                                receipt=sha(path/"receipt.json"),folder=path.relative_to(ROOT).as_posix()))
    fields = ("quarter","selection","condition","level","method","rule")
    groups = defaultdict(list)
    for r in data:
        groups[tuple(r[k] for k in fields)].append(r)
    stats,changes = [],[]
    for key,rows in groups.items():
        base = groups[key[:-1]+("original",)]
        stats.append(dict(zip(fields,key), n=len(rows),returned=sum(bool(r["event"]) for r in rows),
                          name_any=sum(bool(r["name_count"]) for r in rows),
                          name_first=sum(r["name_first"] for r in rows),
                          latest_name_first=sum(r["latest_name_first"] for r in rows),
                          original_ties=sum(r["exact_tied"]>1 for r in rows),
                          **compare_sets(base,rows)))
        if key[1]=="causal" and key[0]<4:
            control = groups[(key[0],"control")+key[2:]]
            changes.append(dict(zip(fields,key),**compare_sets(control,rows)))
    require(len(data)==7*2*2*4*5*10 and len(changes)==3*2*2*4*5,"unexpected report size")
    return dict(studies=tsv(studies),summary=tsv(stats),changes=tsv(changes)),data


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    save = p.parse_args().save
    tables,rows = report()
    for k,blob in tables.items():
        compare(OUT/(k+".tsv"),blob,save)
    compare(OUT/"choices.jsonl.gz",rank.archive(rows),save)
    print(len(rows),"policy rows verified")
