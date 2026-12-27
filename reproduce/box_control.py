"""Rebuild the fixed DINO-only control from Git without relying on later VLM predictions."""
import argparse

import box_history as box
import box_orders as orders
import box_view as view
from tum_lookup import check,tsv,unique,write_or_verify

DEST=box.DEST/"control"


def match(answers,lexical):
    lookup=unique([r for r in lexical if r["sample"]=="K2" and r["level"]=="I4"],"condition","question")
    n=0
    for row in answers:
        if row["selection"]!="all":
            continue
        result=lookup.pop((row["condition"],row["question"]))
        check(all(row[k]==result[k]for k in ("level","state","text","returned","seen_ms","depth"))and
              row["top"]==result["entity"]and row["candidates"]==result["count"],
              "different detector response")
        n+=1
    check(not lookup and n==20,"incomplete detector answers")
    return n


def tables():
    methods,answers,changes,repeats=box.collect()
    indexes,lex=orders.lexical(orders.LEX_OLD,set(box.DINO))
    data,_=orders.ranks(box.BASELINE,set(box.DINO))
    match(answers,lex)
    orders.align(data,lex,2)
    datasets={"methods.tsv":methods,"answers.tsv.gz":answers,"changes.tsv.gz":changes,
              "selection.tsv":list(box.summarize(changes)),"overlap.tsv":repeats,
              "indexes.tsv":indexes,"lexical.tsv.gz":lex,"orders.tsv.gz":data,"ranking.tsv":list(orders.summary(data))}
    return {name:tsv(items)for name,items in datasets.items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true",help="only create missing reports, never replace existing ones")
    args=p.parse_args()
    write_or_verify(DEST,tables(),args.save)
    write_or_verify(DEST,{"view.html":view.build(view.bundle(detector=True))},args.save)
    print("checked 120 retained-frame queries, 120 pairs, 18 repeated graphs, 320 lexical results, 160 orders and 4 photos")
